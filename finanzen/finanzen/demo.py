"""Beispieldaten: ein Haushalt mit Gemeinschaftskonto, Einzelkonten, Depots, Krypto und Haus.

Alle Zahlen sind erfunden und deterministisch (fester Zufalls-Seed). So lässt
sich das Dashboard ausprobieren, bevor echte Konten verbunden sind.
"""
from __future__ import annotations

import calendar
import datetime as dt
import random

from . import db
from .config import Config

DEMO_CONFIG = {
    "haushalt": {"notgroschen_monate": 6, "tagesgeld_zins": 2.25, "sparquote_ziel": 20},
    "sparplan": [
        {"name": "FTSE All-World", "konto": "ING Depot", "betrag": 400},
        {"name": "MSCI World", "konto": "Consorsbank Depot", "betrag": 250},
        {"name": "Bitcoin", "konto": "Bison", "betrag": 100},
    ],
    "immobilie": [{"name": "Haus", "marktwert": 485000, "restschuld": 236400, "zins": 1.45,
                   "zinsbindung_bis": "2029-03-31", "monatsrate": 1150, "bank": "ING Baufinanzierung"}],
}

KONTEN = [
    # id, institut, name, typ, besitzer, iban, startwert
    ("demo:ing-giro", "ING", "Gemeinschaftskonto", "giro", "gemeinsam", "DE12500105170000004711", 2600),
    ("demo:ing-tg", "ING", "Extra-Konto (Tagesgeld)", "tagesgeld", "gemeinsam", "DE12500105170000009922", 14500),
    ("demo:cons-giro", "Consorsbank", "Girokonto Person A", "giro", "Person A", "DE48760300800000123456", 1900),
    ("demo:cons-tg", "Consorsbank", "Tagesgeld Person A", "tagesgeld", "Person A", "DE48760300800000654321", 6000),
    ("demo:n26", "N26", "Hauptkonto Person B", "giro", "Person B", "DE89100110010000777888", 700),
]


def _tag(j, m, d):
    return dt.date(j, m, min(d, calendar.monthrange(j, m)[1]))


def _monate(heute: dt.date, anzahl: int):
    j, m = heute.year, heute.month
    out = []
    for _ in range(anzahl):
        out.append((j, m))
        m -= 1
        if m == 0:
            j, m = j - 1, 12
    return out[::-1]


def erzeuge(con, heute: dt.date | None = None) -> Config:
    heute = heute or dt.date.today()
    rnd = random.Random(42)
    for kid, inst, name, typ, bes, iban, _ in KONTEN:
        db.speichere_konto(con, id=kid, quelle="demo", institut=inst, name=name, typ=typ, besitzer=bes, iban=iban)
    bu: list[tuple] = []  # (konto, datum, betrag, gegenpartei, zweck)

    def b(konto, datum, betrag, wer, zweck=""):
        if datum <= heute:
            bu.append((konto, datum, round(betrag, 2), wer, zweck))

    monate = _monate(heute, 14)
    for i, (j, m) in enumerate(monate):
        # Einnahmen
        b("demo:cons-giro", _tag(j, m, 27), 3480 + (2900 if m == 11 else 0), "Muster Technik GmbH", "Gehalt")
        b("demo:n26", _tag(j, m, 28), 2420, "Klinikum Nord", "Lohn/Gehalt")
        b("demo:ing-giro", _tag(j, m, 5), 255, "Familienkasse", "Kindergeld")
        # Umbuchungen aufs Gemeinschaftskonto
        b("demo:cons-giro", _tag(j, m, 28), -2300, "Gemeinschaftskonto", "Umbuchung Haushalt")
        b("demo:ing-giro", _tag(j, m, 28), 2300, "Person A", "Umbuchung Haushalt")
        b("demo:n26", _tag(j, m, 29), -1650, "Gemeinschaftskonto", "Umbuchung Haushalt")
        b("demo:ing-giro", _tag(j, m, 29), 1650, "Person B", "Umbuchung Haushalt")
        b("demo:ing-giro", _tag(j, m, 2), -150, "ING Extra-Konto", "Übertrag Tagesgeld")
        # Fixkosten Gemeinschaftskonto
        b("demo:ing-giro", _tag(j, m, 1), -1150, "ING Baufinanzierung", "Darlehen 1234567 Zins/Tilgung")
        b("demo:ing-giro", _tag(j, m, 3), -168, "Stadtwerke Musterstadt", "Abschlag Strom/Gas")
        b("demo:ing-giro", _tag(j, m, 3), -44.95, "Telekom Deutschland GmbH", "Festnetz/Internet")
        b("demo:ing-giro", _tag(j, m, 1), -63.40, "HUK-COBURG", "Kfz-Versicherung")
        b("demo:ing-giro", _tag(j, m, 1), -38.20, "Allianz Versicherungs-AG", "Haftpflicht/Hausrat")
        b("demo:ing-giro", _tag(j, m, 6), -400, "ING Sparplan", "Wertpapier-Sparplan FTSE All-World")
        b("demo:ing-giro", _tag(j, m, 10), -310, "Kita Sonnenschein", "Elternbeitrag und Verpflegung")
        b("demo:ing-giro", _tag(j, m, 15), -349, "ALD AutoLeasing D GmbH", "Leasingrate Kfz")
        b("demo:ing-giro", _tag(j, m, 20), -39.98, "congstar", "Mobilfunk 2 Verträge")
        for _ in range(3):
            b("demo:ing-giro", _tag(j, m, rnd.randint(1, 28)), -rnd.uniform(15, 110), "PAYPAL Europe", "Einkauf")
        if m in (2, 5, 8, 11):
            b("demo:ing-giro", _tag(j, m, 15), -142, "Stadt Musterstadt", "Grundsteuer B")
            b("demo:ing-giro", _tag(j, m, 15), -55.08, "Rundfunk ARD ZDF DRadio", "Rundfunkbeitrag")
        if m == 1:
            b("demo:ing-giro", _tag(j, m, 15), -486, "Allianz Versicherungs-AG", "Wohngebäudeversicherung")
        # Alltag
        for _ in range(14):
            wer = rnd.choice(["REWE Markt", "EDEKA Center", "ALDI SUED", "Lidl", "dm-drogerie markt"])
            b("demo:ing-giro", _tag(j, m, rnd.randint(1, 28)), -rnd.uniform(18, 96), wer, "Kartenzahlung")
        for _ in range(3):
            b("demo:ing-giro", _tag(j, m, rnd.randint(1, 28)), -rnd.uniform(55, 85), "ARAL Station", "Tanken")
        b("demo:ing-giro", _tag(j, m, 12), -120, "Geldautomat ING", "Bargeld")
        # Person A
        b("demo:cons-giro", _tag(j, m, 15), -17.99, "Netflix International B.V.", "Netflix Abo")
        b("demo:cons-giro", _tag(j, m, 16), -17.99, "Spotify AB", "Spotify Family")
        b("demo:cons-giro", _tag(j, m, 2), -69, "Urban Sports GmbH", "Mitgliedschaft")
        b("demo:cons-giro", _tag(j, m, 5), -250, "Consorsbank Sparplan", "Sparplan iShares Core MSCI World")
        b("demo:cons-giro", _tag(j, m, 8), -150, "Coinbase Germany GmbH", "Einzahlung")
        b("demo:cons-giro", _tag(j, m, 1), -2.50, "Consorsbank", "Entgelt Kreditkarte")
        for _ in range(2 + (3 if (j, m) == monate[-2] else 0)):
            b("demo:cons-giro", _tag(j, m, rnd.randint(1, 28)), -rnd.uniform(28, 75),
              rnd.choice(["Lieferando.de", "Pizzeria Da Mario", "Restaurant Seeblick"]), "")
        if m == 7:
            b("demo:cons-giro", _tag(j, m, 9), -1260, "Lufthansa", "Flug Lissabon")
            b("demo:cons-giro", _tag(j, m, 10), -890, "Booking.com", "Hotel")
        # Person B
        b("demo:n26", _tag(j, m, 4), -9.99, "Disney Plus", "Abo")
        b("demo:n26", _tag(j, m, 4), -34.99, "DAZN Limited", "Abo")
        b("demo:n26", _tag(j, m, 7), -11.99, "Amazon Prime Video", "Prime Video Channels")
        b("demo:n26", _tag(j, m, 1), -24.90, "McFIT GmbH", "Beitrag")
        b("demo:n26", _tag(j, m, 20), -2.99, "APPLE.COM/BILL", "iCloud+")
        b("demo:n26", _tag(j, m, 3), -100, "Boerse Stuttgart Digital", "Bison Sparplan")
        for _ in range(2 + (3 if (j, m) == monate[-2] else 0)):
            b("demo:n26", _tag(j, m, rnd.randint(1, 28)), -rnd.uniform(25, 140),
              rnd.choice(["Zalando SE", "Amazon EU S.a.r.L.", "IKEA Deutschland"]), "Bestellung")

    # Tagesgeld-Gegenbuchungen
    for (j, m) in monate:
        b("demo:ing-tg", _tag(j, m, 2), 150, "ING Gemeinschaftskonto", "Übertrag Tagesgeld")

    bu.sort(key=lambda x: x[1])
    stand = {k[0]: k[6] for k in KONTEN}
    letzte_monat = None
    for konto, datum, betrag, wer, zweck in bu:
        monat = datum.strftime("%Y-%m")
        if letzte_monat and monat != letzte_monat:
            ende = dt.date.fromisoformat(letzte_monat + "-01")
            ende = _tag(ende.year, ende.month, 31)
            for kid, wert in stand.items():
                db.speichere_stand(con, kid, ende.isoformat(), wert)
        letzte_monat = monat
        stand[konto] += betrag
        db.speichere_buchung(con, {"id": db.buchungs_id(konto, datum.isoformat(), betrag, wer, zweck, str(len(bu))),
                                   "konto_id": konto, "datum": datum.isoformat(), "betrag": betrag,
                                   "gegenpartei": wer, "zweck": zweck})
    for kid, wert in stand.items():
        db.speichere_stand(con, kid, heute.isoformat(), wert)

    # Depots, Krypto, Haus: Monatsverlauf mit leichtem Trend
    depots = {
        "demo:ing-depot": ("ING", "Depot", [("IE00BK5BQT80", "Vanguard FTSE All-World UCITS ETF", 41200, 34800)]),
        "demo:cons-depot": ("Consorsbank", "Depot Person A", [
            ("IE00B4L5Y983", "iShares Core MSCI World UCITS ETF", 22800, 18600),
            ("US0378331005", "Apple Inc.", 13900, 7200),
            ("DE0008404005", "Allianz SE", 5400, 4100)]),
    }
    krypto = {
        "demo:coinbase": ("Coinbase", {"BTC": 0.118, "ETH": 1.45}),
        "demo:kucoin": ("KuCoin", {"SOL": 24.0, "USDT": 410.0}),
        "demo:bitget": ("Bitget", {"BTC": 0.031, "XRP": 900.0}),
        "demo:bison": ("Bison", {"BTC": 0.052, "ETH": 0.8}),
    }
    kurse_jetzt = {"BTC": 84200, "ETH": 2950, "SOL": 158, "USDT": 0.93, "XRP": 2.05}
    n = len(monate)
    for i, (j, m) in enumerate(monate):
        datum = heute if i == n - 1 else _tag(j, m, 31)
        faktor = 1 - (n - 1 - i) * 0.011 + rnd.uniform(-0.02, 0.02)
        for kid, (inst, name, pos) in depots.items():
            db.speichere_konto(con, id=kid, quelle="demo", institut=inst, name=name, typ="depot",
                               besitzer="Person A" if "cons" in kid else "gemeinsam")
            summe = 0
            for isin, titel, wert, einstand in pos:
                w = wert * faktor - (n - 1 - i) * (400 if "ing" in kid else 250) / len(pos)
                summe += w
                if i == n - 1:
                    db.speichere_position(con, kid, datum.isoformat(), isin, titel, round(w / 100, 3), w, einstand)
            db.speichere_stand(con, kid, datum.isoformat(), summe)
        kf = 1 - (n - 1 - i) * 0.025 + rnd.uniform(-0.08, 0.08)
        for kid, (inst, coins) in krypto.items():
            db.speichere_konto(con, id=kid, quelle="demo", institut=inst, name=inst, typ="krypto",
                               besitzer="Person B" if inst == "Bison" else "Person A")
            summe = 0
            for coin, menge in coins.items():
                w = menge * kurse_jetzt[coin] * (1 if coin == "USDT" else kf)
                summe += w
                if i == n - 1:
                    db.speichere_position(con, kid, datum.isoformat(), coin, coin, menge, w)
            db.speichere_stand(con, kid, datum.isoformat(), summe)
        haus = DEMO_CONFIG["immobilie"][0]
        db.speichere_konto(con, id="demo:haus", quelle="demo", institut="Eigentum", name="Haus", typ="immobilie")
        db.speichere_konto(con, id="demo:darlehen", quelle="demo", institut="ING Baufinanzierung",
                           name="Darlehen Haus", typ="kredit")
        db.speichere_stand(con, "demo:haus", datum.isoformat(), haus["marktwert"] - (n - 1 - i) * 400)
        db.speichere_stand(con, "demo:darlehen", datum.isoformat(), -(haus["restschuld"] + (n - 1 - i) * 860))
    con.commit()
    return Config(roh=DEMO_CONFIG)
