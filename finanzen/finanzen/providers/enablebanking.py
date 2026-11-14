"""PSD2-Kontoinformation über Enable Banking (ING, Consorsbank, N26 …).

PSD2 trennt Kontoinformation (AIS) strikt von Zahlungsauslösung (PIS). Wir
verwenden ausschließlich AIS: Die Bank stellt eine Freigabe aus, mit der sich
Salden und Umsätze lesen lassen – sonst nichts. Die Freigabe läuft nach max.
180 Tagen ab und muss dann neu bestätigt werden (`finanzen verbinden`).

Einrichtung: kostenloses Konto auf enablebanking.com → Anwendung anlegen
(„Restricted production“ reicht für eigene Konten) → privaten Schlüssel (.pem)
speichern, Application-ID notieren, eigene Konten in der App freischalten.
"""
from __future__ import annotations

import datetime as dt
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import jwt
import requests

from .. import db
from ..readonly import pruefe_http

API = "https://api.enablebanking.com"
TYP_MAP = {"SVGS": "tagesgeld", "CARD": "kreditkarte", "CACC": "giro", "TRAN": "giro"}


class EnableBanking:
    def __init__(self, application_id: str, private_key_pfad: str, redirect_url: str):
        self.app_id = application_id
        self.key = Path(private_key_pfad).expanduser().read_bytes()
        self.redirect_url = redirect_url

    def _token(self) -> str:
        jetzt = int(time.time())
        return jwt.encode(
            {"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": jetzt, "exp": jetzt + 3600},
            self.key, algorithm="RS256", headers={"kid": self.app_id},
        )

    def _http(self, methode: str, pfad: str, **kw) -> dict:
        pruefe_http(methode, pfad)
        r = requests.request(methode, API + pfad, timeout=60,
                             headers={"Authorization": f"Bearer {self._token()}"}, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Enable Banking {methode} {pfad}: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else {}

    # --- Freigabe --------------------------------------------------------
    def banken(self, land: str = "DE") -> list[dict]:
        return self._http("GET", "/aspsps", params={"country": land})["aspsps"]

    def freigabe_starten(self, bank: str, land: str = "DE", tage: int = 180) -> str:
        bis = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=tage)).isoformat()
        antwort = self._http("POST", "/auth", json={
            "access": {"valid_until": bis},
            "aspsp": {"name": bank, "country": land},
            "state": str(uuid.uuid4()),
            "redirect_url": self.redirect_url,
            "psu_type": "personal",
        })
        return antwort["url"]

    def freigabe_abschliessen(self, rueckleitungs_url: str) -> dict:
        code = parse_qs(urlparse(rueckleitungs_url.strip()).query).get("code", [rueckleitungs_url.strip()])[0]
        return self._http("POST", "/sessions", json={"code": code})

    # --- Lesen -----------------------------------------------------------
    def salden(self, uid: str) -> list[dict]:
        return self._http("GET", f"/accounts/{uid}/balances").get("balances", [])

    def umsaetze(self, uid: str, ab: dt.date) -> list[dict]:
        alle, key = [], None
        while True:
            params = {"date_from": ab.isoformat()}
            if key:
                params["continuation_key"] = key
            seite = self._http("GET", f"/accounts/{uid}/transactions", params=params)
            alle += seite.get("transactions", [])
            key = seite.get("continuation_key")
            if not key:
                return alle


def _saldo(salden: list[dict]) -> float | None:
    rang = ["CLBD", "ITBD", "XPCD", "ITAV", "CLAV", "OPBD"]
    salden = sorted(salden, key=lambda s: rang.index(s.get("balance_type")) if s.get("balance_type") in rang else 99)
    return float(salden[0]["balance_amount"]["amount"]) if salden else None


def _buchung(konto_id: str, t: dict) -> dict:
    betrag = float(t["transaction_amount"]["amount"])
    if t.get("credit_debit_indicator") == "DBIT":
        betrag = -abs(betrag)
    gegen = (t.get("creditor") if betrag < 0 else t.get("debtor")) or {}
    gegen_konto = (t.get("creditor_account") if betrag < 0 else t.get("debtor_account")) or {}
    zweck = " ".join(t.get("remittance_information") or [])
    datum = t.get("booking_date") or t.get("value_date") or t.get("transaction_date")
    ref = t.get("entry_reference") or t.get("transaction_id") or ""
    name = gegen.get("name") or ""
    return {
        "id": db.buchungs_id(konto_id, datum, betrag, name, zweck, ref),
        "konto_id": konto_id, "datum": datum, "betrag": betrag,
        "waehrung": t["transaction_amount"].get("currency", "EUR"),
        "gegenpartei": name, "gegen_iban": gegen_konto.get("iban"), "zweck": zweck,
    }


def sync(con, cfg, bank: dict, ab: dt.date) -> int:
    """Liest alle freigegebenen Konten einer Bank. Gibt die Zahl neuer Buchungen zurück."""
    eb = client(cfg)
    sitzung, bis = db.freigabe_laden(con, "enablebanking", bank["name"])
    if not sitzung or (bis and bis < dt.date.today().isoformat()):
        raise SystemExit(f"{bank['name']}: Keine gültige Freigabe. Bitte `finanzen verbinden \"{bank['name']}\"`.")
    neu = 0
    heute = dt.date.today().isoformat()
    for k in sitzung.get("accounts", []):
        uid = k["uid"]
        iban = (k.get("account_id") or {}).get("iban")
        konto_id = f"eb:{uid}"
        typ = bank.get("typen", {}).get(iban) or TYP_MAP.get(k.get("cash_account_type"), "giro")
        db.speichere_konto(con, id=konto_id, quelle="enablebanking", institut=bank["name"],
                           name=k.get("name") or k.get("product") or typ.title(), typ=typ,
                           besitzer=bank.get("besitzer", "gemeinsam"), iban=iban,
                           waehrung=k.get("currency", "EUR"))
        saldo = _saldo(eb.salden(uid))
        if saldo is not None:
            db.speichere_stand(con, konto_id, heute, saldo)
        vorher = con.total_changes
        for t in eb.umsaetze(uid, ab):
            if t.get("status", "BOOK") != "BOOK":
                continue
            db.speichere_buchung(con, _buchung(konto_id, t))
        neu += con.total_changes - vorher
    return neu


def client(cfg) -> EnableBanking:
    eb = cfg.roh.get("enablebanking", {})
    return EnableBanking(
        application_id=eb.get("application_id") or cfg.geheimnis("enablebanking", "application_id"),
        private_key_pfad=eb.get("private_key", str(cfg.ordner / "enablebanking.pem")),
        redirect_url=eb.get("redirect_url", "https://localhost/finanzen"),
    )


def verbinden(con, cfg, bank: dict):
    eb = client(cfg)
    url = eb.freigabe_starten(bank.get("aspsp", bank["name"]), bank.get("land", "DE"))
    print(f"\n1. Diesen Link öffnen und in der Banking-App bestätigen:\n\n   {url}\n")
    print("2. Danach landet ihr auf einer (evtl. leeren) Seite. Deren komplette Adresse hier einfügen:")
    sitzung = eb.freigabe_abschliessen(input("> "))
    bis = (sitzung.get("access") or {}).get("valid_until", "")[:10] or \
        (dt.date.today() + dt.timedelta(days=180)).isoformat()
    db.freigabe_speichern(con, "enablebanking", bank["name"], sitzung, bis)
    con.commit()
    print(f"✓ {bank['name']}: {len(sitzung.get('accounts', []))} Konten freigegeben (nur Lesen) bis {bis}.")
