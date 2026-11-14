"""Handy-App: kleiner Server, der das Dashboard als installierbare Web-App (PWA) ausliefert.

Sicherheitsmodell
- Standard: lauscht nur auf 127.0.0.1. Von außen erreichbar wird es erst über
  `tailscale serve` (HTTPS, nur eure eigenen Geräte im privaten Tailscale-Netz).
- Jede Adresse enthält einen zufälligen Zugangsschlüssel (~/.finanzen/app-schluessel).
  Ohne ihn liefert der Server nichts aus (404).
- Der Server liest nur die lokale Datenbank. Er ruft keine Bank auf und hat keine
  Schreib-Endpunkte; erlaubt ist ausschließlich GET.
"""
from __future__ import annotations

import datetime as dt
import json
import secrets
import socket
import struct
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import analyse, dashboard, db
from .config import Config

THEME = "#0f5c6e"

SERVICE_WORKER = """
const CACHE = "finanzen-v1";
self.addEventListener("install", (e) => { self.skipWaiting(); });
self.addEventListener("activate", (e) => { e.waitUntil(self.clients.claim()); });
// Netz zuerst (immer aktueller Stand), ohne Netz der zuletzt gesehene Stand.
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(fetch(e.request).then((r) => {
    const kopie = r.clone();
    caches.open(CACHE).then((c) => c.put(e.request, kopie));
    return r;
  }).catch(() => caches.match(e.request)));
});
"""


def schluessel(cfg: Config) -> str:
    pfad = cfg.ordner / "app-schluessel"
    if not pfad.exists():
        pfad.write_text(secrets.token_urlsafe(18))
        pfad.chmod(0o600)
    return pfad.read_text().strip()


def _png(groesse: int) -> bytes:
    """App-Symbol ohne Zusatzbibliothek: Petrol-Fläche mit drei hellen Balken."""
    hg = (0x0F, 0x5C, 0x6E)
    vg = (0xF4, 0xF6, 0xF8)
    akz = (0xEB, 0xA1, 0x00)
    s = groesse
    balken = [(0.22, 0.58), (0.42, 0.40), (0.62, 0.26)]  # (x-Start, y-Oberkante) relativ
    breite, boden = 0.16, 0.78
    zeilen = []
    for y in range(s):
        zeile = bytearray([0])
        fy = y / s
        for x in range(s):
            fx = x / s
            farbe = hg
            for i, (bx, oben) in enumerate(balken):
                if bx <= fx < bx + breite and oben <= fy < boden:
                    farbe = akz if i == 2 else vg
            zeile += bytes(farbe)
        zeilen.append(bytes(zeile))
    roh = zlib.compress(b"".join(zeilen), 9)

    def chunk(typ, daten):
        return struct.pack(">I", len(daten)) + typ + daten + struct.pack(">I", zlib.crc32(typ + daten) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", s, s, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", roh) + chunk(b"IEND", b""))


def manifest(basis: str) -> dict:
    return {
        "name": "Haushaltsbilanz", "short_name": "Finanzen", "lang": "de",
        "start_url": basis + "/", "scope": basis + "/", "display": "standalone",
        "background_color": "#f4f6f8", "theme_color": THEME,
        "icons": [{"src": f"{basis}/icon-{g}.png", "sizes": f"{g}x{g}", "type": "image/png", "purpose": "any maskable"}
                  for g in (192, 512)],
    }


def app_kopf(basis: str) -> str:
    return (f'<link rel="manifest" href="{basis}/manifest.webmanifest">\n'
            f'<meta name="theme-color" content="{THEME}">\n'
            f'<link rel="icon" href="{basis}/icon-192.png">\n'
            f'<script>if("serviceWorker" in navigator)navigator.serviceWorker.register("{basis}/sw.js",{{scope:"{basis}/"}});</script>\n')


def erstelle_handler(cfg: Config, demo_daten: dict | None = None):
    token = schluessel(cfg)
    basis = f"/{token}"
    icons = {192: _png(192), 512: _png(512)}

    class Handler(BaseHTTPRequestHandler):
        server_version = "finanzen"
        sys_version = ""

        def log_message(self, fmt, *args):
            pass  # keine Pfade (mit Schlüssel) ins Terminal schreiben

        def _senden(self, code, typ, inhalt: bytes, cache="no-store"):
            self.send_response(code)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(inhalt)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(inhalt)

        def do_GET(self):
            pfad = self.path.split("?")[0]
            if pfad == basis:
                self.send_response(301)
                self.send_header("Location", basis + "/")
                self.end_headers()
                return
            if not pfad.startswith(basis + "/"):
                return self._senden(404, "text/plain", b"Nicht gefunden")
            rest = pfad[len(basis) + 1:]
            if rest == "":
                if demo_daten is not None:
                    daten = demo_daten
                else:
                    con = db.verbinde(cfg.ordner / "finanzen.db")
                    try:
                        daten = analyse.auswertung(con, cfg)
                    finally:
                        con.close()
                html = dashboard.render(daten, eigenstaendig=True, kopf_extra=app_kopf(basis))
                return self._senden(200, "text/html; charset=utf-8", html.encode())
            if rest == "manifest.webmanifest":
                return self._senden(200, "application/manifest+json", json.dumps(manifest(basis)).encode())
            if rest == "sw.js":
                return self._senden(200, "text/javascript", SERVICE_WORKER.encode())
            if rest in ("icon-192.png", "icon-512.png"):
                return self._senden(200, "image/png", icons[int(rest[5:8])], "max-age=86400")
            return self._senden(404, "text/plain", b"Nicht gefunden")

        def _gesperrt(self):
            self._senden(405, "text/plain", b"Nur Lesen")

        do_POST = do_PUT = do_DELETE = do_PATCH = _gesperrt

    return Handler, token


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def tailscale_name() -> str | None:
    """DNS-Name dieses Rechners im Tailscale-Netz, z. B. 'pc.tail1234.ts.net'."""
    import shutil
    import subprocess
    if not shutil.which("tailscale"):
        return None
    try:
        aus = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=5)
        return (json.loads(aus.stdout).get("Self", {}).get("DNSName") or "").rstrip(".") or None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def zeige_qr(url: str) -> None:
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.print_ascii(invert=True)
    except ImportError:
        print("(Für einen QR-Code: pip install qrcode)")


def starte(cfg: Config, port: int, lan: bool, demo_daten: dict | None = None) -> None:
    handler, token = erstelle_handler(cfg, demo_daten)
    host = "0.0.0.0" if lan else "127.0.0.1"
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Finanz-App läuft ({dt.datetime.now():%H:%M}). Beenden mit Strg+C.\n")
    if lan:
        url = f"http://{lan_ip()}:{port}/{token}/"
        print("Heimnetz-Modus (HTTP): auf dem Handy als Verknüpfung nutzbar, aber nicht als")
        print("vollwertige App installierbar. Für die App bitte den Tailscale-Weg nutzen.\n")
    else:
        name = tailscale_name()
        url = f"https://{name or '<euer-rechner>.<tailnet>.ts.net'}/{token}/"
        print("Einmalig in einem zweiten Terminal ausführen (HTTPS nur für eure eigenen Geräte):")
        print(f"   tailscale serve --bg {port}\n")
        if not name:
            print("Tailscale wurde nicht gefunden. Installieren: https://tailscale.com/download\n")
        print(f"Lokal testen: http://127.0.0.1:{port}/{token}/\n")
    print(f"Adresse fürs Handy: {url}")
    if lan or "<" not in url:
        zeige_qr(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")
