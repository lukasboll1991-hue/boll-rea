"""Krypto-Börsen (Coinbase, KuCoin, Bitget …) über ccxt mit Nur-Lesen-API-Schlüsseln.

Beim Anlegen des API-Schlüssels in der Börse NUR die Lese-Berechtigung
(„View“ / „Read-only“ / „General“) aktivieren – kein Trade, kein Withdraw.
Zusätzlich lässt der Lese-Schutz dieses Tools nur Kontostand und Kurse durch.
"""
from __future__ import annotations

import datetime as dt

from .. import db
from ..preise import Preise
from ..readonly import KRYPTO_ERLAUBT, ReadOnly

# Bei manchen Börsen liegen Guthaben in mehreren Unterkonten.
UNTERKONTEN = {"kucoin": [{"type": "main"}, {"type": "trade"}], "bitget": [{}, {"type": "funding"}]}


def boerse(cfg, eintrag: dict):
    import ccxt
    name = eintrag["name"]
    klasse = getattr(ccxt, eintrag.get("boerse", name.lower()))
    zugang = {"apiKey": cfg.geheimnis(name, "api_key"), "secret": cfg.geheimnis(name, "secret"),
              "enableRateLimit": True}
    passphrase = cfg.geheimnis(name, "passphrase", pflicht=False)
    if passphrase:
        zugang["password"] = passphrase
    return ReadOnly(klasse(zugang), KRYPTO_ERLAUBT, name)


def bestand(b, boerse_id: str) -> dict[str, float]:
    summe: dict[str, float] = {}
    for params in UNTERKONTEN.get(boerse_id, [{}]):
        try:
            total = b.fetch_balance(params).get("total", {})
        except Exception:
            continue
        for coin, menge in total.items():
            if menge:
                summe[coin] = summe.get(coin, 0.0) + float(menge)
    return summe


def speichere_bestand(con, konto_id: str, institut: str, besitzer: str, coins: dict[str, float], preise: Preise):
    heute = dt.date.today().isoformat()
    db.speichere_konto(con, id=konto_id, quelle="krypto", institut=institut, name=institut,
                       typ="krypto", besitzer=besitzer)
    summe = 0.0
    for coin, menge in coins.items():
        kurs = preise.eur(coin)
        if kurs is None:
            print(f"  Hinweis: kein EUR-Kurs für {coin} gefunden – ignoriert.")
            continue
        wert = menge * kurs
        if wert < 1:
            continue
        summe += wert
        db.speichere_position(con, konto_id, heute, coin, coin, menge, wert)
    db.speichere_stand(con, konto_id, heute, summe)
    return summe


def sync(con, cfg, eintrag: dict, preise: Preise) -> float:
    b = boerse(cfg, eintrag)
    coins = bestand(b, eintrag.get("boerse", eintrag["name"].lower()))
    return speichere_bestand(con, f"krypto:{eintrag['name'].lower()}", eintrag["name"],
                             eintrag.get("besitzer", "gemeinsam"), coins, preise)
