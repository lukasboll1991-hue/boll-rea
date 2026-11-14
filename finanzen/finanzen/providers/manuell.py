"""Werte ohne Schnittstelle: Bison (keine API), Immobilie, Darlehen, Sonstiges.

Bison bietet keine offizielle API. Tragt dort einmalig die Stückzahlen in
config.toml ein – die Kurse holt das Tool live. Für Sparpläne einfach die
Stückzahl gelegentlich aktualisieren (oder die Einzahlungen werden über die
Kontobuchungen automatisch als „Sparen & Investieren“ erkannt).
"""
from __future__ import annotations

import datetime as dt

from .. import db
from ..preise import Preise
from .krypto import speichere_bestand


def sync(con, cfg, preise: Preise) -> None:
    heute = dt.date.today().isoformat()
    for e in cfg.liste("manuell"):
        kid = f"manuell:{e['name'].lower().replace(' ', '-')}"
        besitzer = e.get("besitzer", "gemeinsam")
        if e.get("typ") == "krypto":
            speichere_bestand(con, kid, e["name"], besitzer, e.get("bestand", {}), preise)
        else:
            db.speichere_konto(con, id=kid, quelle="manuell", institut=e.get("institut", e["name"]),
                               name=e["name"], typ=e.get("typ", "tagesgeld"), besitzer=besitzer)
            db.speichere_stand(con, kid, heute, float(e["wert"]))

    for h in cfg.liste("immobilie"):
        kid = f"immobilie:{h['name'].lower().replace(' ', '-')}"
        db.speichere_konto(con, id=kid, quelle="manuell", institut="Eigentum", name=h["name"],
                           typ="immobilie", besitzer=h.get("besitzer", "gemeinsam"))
        db.speichere_stand(con, kid, heute, float(h["marktwert"]))
        if h.get("restschuld"):
            did = kid + ":darlehen"
            db.speichere_konto(con, id=did, quelle="manuell", institut=h.get("bank", "Darlehen"),
                               name=f"Darlehen {h['name']}", typ="kredit", besitzer=h.get("besitzer", "gemeinsam"))
            db.speichere_stand(con, did, heute, -abs(float(h["restschuld"])))
