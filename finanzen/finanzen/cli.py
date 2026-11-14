"""Befehlszeile: finanzen <befehl>

  einrichten            Beispiel-Konfiguration in ~/.finanzen anlegen
  banken                Bei Enable Banking verfügbare deutsche Banken auflisten
  verbinden <Bank>      Lese-Freigabe (PSD2) für eine Bank erteilen, z. B. "ING"
  abrufen               Alle Konten, Depots, Börsen und manuellen Werte aktualisieren
  dashboard             Dashboard erzeugen und im Browser öffnen
  bericht [JJJJ-MM]     Monatsbericht als Text + JSON für die Besprechung mit Claude
  demo                  Dashboard mit Beispieldaten erzeugen
  app                   Dashboard als Handy-App bereitstellen (über Tailscale)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import webbrowser
from importlib import resources
from pathlib import Path

from . import analyse, dashboard, db
from .config import datenordner, lade


def _db(cfg):
    return db.verbinde(cfg.ordner / "finanzen.db")


def einrichten(_args):
    ordner = datenordner()
    vorlagen = resources.files("finanzen").joinpath("vorlagen")
    for name, ziel_name, modus in (("config.example.toml", "config.toml", 0o600),
                                   ("secrets.example.toml", "secrets.toml", 0o600)):
        ziel = ordner / ziel_name
        if ziel.exists():
            print(f"{ziel} existiert schon – nicht überschrieben.")
            continue
        ziel.write_text(vorlagen.joinpath(name).read_text("utf-8"), "utf-8")
        ziel.chmod(modus)
        print(f"✓ Angelegt: {ziel}")
    print("\nNächste Schritte: beide Dateien ausfüllen, dann `finanzen verbinden ING` usw. und `finanzen abrufen`.")


def banken(_args):
    from .providers import enablebanking
    cfg = lade()
    for b in enablebanking.client(cfg).banken("DE"):
        print(b["name"])


def verbinden(args):
    from .providers import enablebanking
    cfg = lade()
    bank = next((b for b in cfg.liste("bank") if b["name"].lower() == args.bank.lower()), None)
    if not bank or bank.get("anbieter") != "enablebanking":
        raise SystemExit(f"'{args.bank}' ist in config.toml nicht als [[bank]] mit anbieter = \"enablebanking\" eingetragen.")
    enablebanking.verbinden(_db(cfg), cfg, bank)


def abrufen(args):
    from .preise import Preise
    from .providers import manuell
    cfg = lade()
    con = _db(cfg)
    ab = dt.date.today() - dt.timedelta(days=args.tage)
    fehler = []
    preise = Preise()
    for bank in cfg.liste("bank"):
        try:
            if bank.get("anbieter") == "enablebanking":
                from .providers import enablebanking
                n = enablebanking.sync(con, cfg, bank, ab)
            elif bank.get("anbieter") == "fints":
                from .providers import fints_provider
                n = fints_provider.sync(con, cfg, bank, ab)
            else:
                raise SystemExit(f"unbekannter anbieter '{bank.get('anbieter')}'")
            con.commit()
            print(f"✓ {bank['name']}: {n} neue Buchungen")
        except (Exception, SystemExit) as e:
            fehler.append(bank["name"])
            print(f"✗ {bank['name']}: {e}", file=sys.stderr)
    for boerse in cfg.liste("krypto"):
        try:
            from .providers import krypto
            wert = krypto.sync(con, cfg, boerse, preise)
            con.commit()
            print(f"✓ {boerse['name']}: {wert:,.0f} €".replace(",", "."))
        except (Exception, SystemExit) as e:
            fehler.append(boerse["name"])
            print(f"✗ {boerse['name']}: {e}", file=sys.stderr)
    manuell.sync(con, cfg, preise)
    con.commit()
    analyse.kategorisiere_alle(con, cfg)
    print("✓ Manuelle Werte (Bison, Haus …) aktualisiert")
    if fehler:
        print(f"\nNicht abgerufen: {', '.join(fehler)}", file=sys.stderr)


def _dashboard(daten, cfg, oeffnen=True):
    ziel = dashboard.schreibe(daten, cfg.ordner / "ausgabe" / "dashboard.html")
    print(f"✓ Dashboard: {ziel}")
    if oeffnen:
        webbrowser.open(ziel.as_uri())
    return ziel


def dashboard_cmd(args):
    cfg = lade()
    _dashboard(analyse.auswertung(_db(cfg), cfg, args.monat), cfg, not args.nicht_oeffnen)


def bericht(args):
    cfg = lade()
    daten = analyse.auswertung(_db(cfg), cfg, args.monat)
    text = bericht_text(daten)
    ordner = cfg.ordner / "ausgabe"
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"bericht-{daten['monat']}.md").write_text(text, "utf-8")
    # Für Claude: ohne IBANs, nur Summen und Kategorien
    export = {k: daten[k] for k in ("monat", "cashflow", "verlauf", "abos", "sparplaene", "hinweise")}
    export["konten"] = [{k: v for k, v in kt.items() if k != "iban"} for kt in daten["konten"]]
    export["positionen"] = daten["positionen"]
    (ordner / f"bericht-{daten['monat']}.json").write_text(json.dumps(export, ensure_ascii=False, indent=1), "utf-8")
    print(text)
    print(f"\n✓ Gespeichert in {ordner}. Für die Monatsbesprechung die JSON-Datei bei Claude hochladen.")


def bericht_text(d: dict) -> str:
    eur = lambda x: f"{x:,.0f} €".replace(",", ".")
    m = d["monat"]
    c = next(x for x in d["cashflow"] if x["monat"] == m)
    v = d["verlauf"][-1]
    zeilen = [f"# Finanzbericht {analyse.monatsname(m)}", "",
              f"Nettovermögen: {eur(v['netto'])}  (Liquidität {eur(v['Liquidität'])}, Wertpapiere {eur(v['Wertpapiere'])}, "
              f"Krypto {eur(v['Krypto'])}, Immobilie netto {eur(v['Immobilie'] + v['Kredite'])})",
              f"Einnahmen {eur(c['einnahmen'])} · Ausgaben {eur(c['ausgaben'])} · investiert {eur(c['investiert'])}"
              + (f" · Sparquote {c['sparquote']:.0f} %" if c["sparquote"] is not None else ""), "",
              "## Größte Ausgaben"]
    zeilen += [f"- {k}: {eur(w)}" for k, w in list(c["kategorien"].items())[:8]]
    zeilen += ["", "## Hinweise"]
    zeilen += [f"- [{h['art']}] {h['titel']}: {h['text']}" for h in d["hinweise"]]
    return "\n".join(zeilen)


def demo(args):
    from . import demo as demo_mod
    ordner = datenordner() / "demo"
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / "demo.db"
    pfad.unlink(missing_ok=True)
    con = db.verbinde(pfad)
    heute = dt.date.fromisoformat(args.heute) if args.heute else dt.date.today()
    cfg = demo_mod.erzeuge(con, heute)
    daten = analyse.auswertung(con, cfg, heute=heute)
    daten["demo"] = True
    ziel = Path(args.ausgabe) if args.ausgabe else ordner / "dashboard.html"
    dashboard.schreibe(daten, ziel, eigenstaendig=not args.fragment)
    print(f"✓ Demo-Dashboard: {ziel}")
    if not args.nicht_oeffnen:
        webbrowser.open(ziel.resolve().as_uri())


def app_cmd(args):
    from . import app
    cfg = lade()
    demo_daten = None
    if args.demo:
        from . import demo as demo_mod
        ordner = datenordner() / "demo"
        ordner.mkdir(parents=True, exist_ok=True)
        (ordner / "demo.db").unlink(missing_ok=True)
        con = db.verbinde(ordner / "demo.db")
        demo_daten = analyse.auswertung(con, demo_mod.erzeuge(con), heute=dt.date.today())
        demo_daten["demo"] = True
    app.starte(cfg, args.port, args.heimnetz, demo_daten)


def main(argv=None):
    p = argparse.ArgumentParser(prog="finanzen", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="befehl", required=True)
    s.add_parser("einrichten").set_defaults(f=einrichten)
    s.add_parser("banken").set_defaults(f=banken)
    v = s.add_parser("verbinden"); v.add_argument("bank"); v.set_defaults(f=verbinden)
    a = s.add_parser("abrufen"); a.add_argument("--tage", type=int, default=400); a.set_defaults(f=abrufen)
    d = s.add_parser("dashboard"); d.add_argument("--monat"); d.add_argument("--nicht-oeffnen", action="store_true")
    d.set_defaults(f=dashboard_cmd)
    b = s.add_parser("bericht"); b.add_argument("monat", nargs="?"); b.set_defaults(f=bericht)
    x = s.add_parser("demo"); x.add_argument("--ausgabe"); x.add_argument("--heute"); x.add_argument("--fragment", action="store_true")
    x.add_argument("--nicht-oeffnen", action="store_true"); x.set_defaults(f=demo)
    ap = s.add_parser("app"); ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--heimnetz", action="store_true", help="im WLAN per HTTP erreichbar machen (ohne Tailscale)")
    ap.add_argument("--demo", action="store_true", help="mit Beispieldaten"); ap.set_defaults(f=app_cmd)
    args = p.parse_args(argv)
    args.f(args)


if __name__ == "__main__":
    main()
