"""Depots (und optional Konten) per FinTS/HBCI – z. B. ING- und Consorsbank-Depot.

PSD2 deckt keine Wertpapierdepots ab, deshalb nutzen wir dafür FinTS. Das Tool
ruft nur Lese-Segmente auf (Konten, Salden, Umsätze, Depotbestand). Die PIN wird
bei jedem Abruf abgefragt und nie gespeichert. Ein Login kann eine Freigabe in
der Banking-App verlangen (Pflicht seit PSD2, etwa alle 90 Tage).

Für FinTS braucht ihr eine kostenlose Produkt-Registrierungsnummer der
Deutschen Kreditwirtschaft (https://www.hbci-zka.de/register/prod_register.htm).
"""
from __future__ import annotations

import datetime as dt
import getpass
import os

from .. import db
from ..readonly import FINTS_ERLAUBT, ReadOnly

# Bekannte Zugänge – vor Nutzung bitte mit der Bank-Webseite abgleichen.
BEKANNT = {
    "ing": {"blz": "50010517", "server": "https://fints.ing.de/fints/"},
    "consorsbank": {"blz": "76030080", "server": "https://brokerage-hbci.consorsbank.de/hbci"},
}


def _tan(client, antwort):
    from fints.client import NeedTANResponse
    while isinstance(antwort, NeedTANResponse):
        if getattr(antwort, "decoupled", False):
            input("Bitte den Login in der Banking-App bestätigen, dann Enter drücken … ")
            antwort = client.send_tan(antwort, "")
        else:
            print(antwort.challenge)
            antwort = client.send_tan(antwort, input("TAN für den Login: "))
    return antwort


def sync(con, cfg, bank: dict, ab: dt.date) -> int:
    from fints.client import FinTS3PinTanClient
    from fints.utils import minimal_interactive_cli_bootstrap

    vorlage = BEKANNT.get(bank.get("vorlage", "").lower(), {})
    blz, server = bank.get("blz", vorlage.get("blz")), bank.get("server", vorlage.get("server"))
    login = bank.get("login") or cfg.geheimnis(bank["name"], "login")
    pin_env = f"FINANZEN_{bank['name']}_PIN".upper().replace(" ", "_").replace("-", "_")
    pin = os.environ.get(pin_env) or getpass.getpass(f"PIN für {bank['name']} (wird nicht gespeichert): ")
    produkt = cfg.roh.get("fints", {}).get("produkt_id") or cfg.geheimnis("fints", "produkt_id")

    roh = FinTS3PinTanClient(blz, login, pin, server, product_id=produkt)
    minimal_interactive_cli_bootstrap(roh)
    f = ReadOnly(roh, FINTS_ERLAUBT, f"FinTS {bank['name']}")
    heute = dt.date.today().isoformat()
    neu = 0
    nur_depot = bank.get("nur_depot", True)
    with f:
        if f.init_tan_response:
            _tan(f, f.init_tan_response)
        for konto in _tan(f, f.get_sepa_accounts()):
            basis = f"fints:{blz}:{konto.accountnumber}"
            # Depot?
            try:
                bestand = _tan(f, f.get_holdings(konto)) or []
            except Exception:
                bestand = []
            if bestand:
                kid = basis + ":depot"
                db.speichere_konto(con, id=kid, quelle="fints", institut=bank["name"], name=f"Depot {konto.accountnumber[-4:]}",
                                   typ="depot", besitzer=bank.get("besitzer", "gemeinsam"))
                summe = 0.0
                for h in bestand:
                    wert = float(h.total_value or 0)
                    summe += wert
                    einstand = float(h.acquisitionprice) * float(h.pieces) if h.acquisitionprice and h.pieces else None
                    db.speichere_position(con, kid, heute, h.ISIN, h.name, float(h.pieces or 0), wert, einstand)
                db.speichere_stand(con, kid, heute, summe)
                continue
            if nur_depot:
                continue
            kid = basis
            db.speichere_konto(con, id=kid, quelle="fints", institut=bank["name"], name=f"Konto {konto.accountnumber[-4:]}",
                               typ=bank.get("typ", "giro"), besitzer=bank.get("besitzer", "gemeinsam"), iban=konto.iban)
            saldo = _tan(f, f.get_balance(konto))
            if saldo is not None:
                db.speichere_stand(con, kid, heute, float(saldo.amount.amount))
            vorher = con.total_changes
            for t in _tan(f, f.get_transactions(konto, ab, dt.date.today())) or []:
                d = t.data
                betrag = float(d["amount"].amount)
                datum = str(d.get("date") or d.get("entry_date"))
                name = d.get("applicant_name") or ""
                zweck = d.get("purpose") or ""
                db.speichere_buchung(con, {
                    "id": db.buchungs_id(kid, datum, betrag, name, zweck, d.get("bank_reference") or ""),
                    "konto_id": kid, "datum": datum, "betrag": betrag, "gegenpartei": name,
                    "gegen_iban": d.get("applicant_iban"), "zweck": zweck,
                })
            neu += con.total_changes - vorher
    return neu
