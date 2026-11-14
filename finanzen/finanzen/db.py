"""Lokale SQLite-Datenbank. Bleibt auf eurem Rechner."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS konten (
  id TEXT PRIMARY KEY, quelle TEXT, institut TEXT, name TEXT,
  typ TEXT,            -- giro | tagesgeld | kreditkarte | depot | krypto | immobilie | kredit
  besitzer TEXT, iban TEXT, waehrung TEXT DEFAULT 'EUR'
);
CREATE TABLE IF NOT EXISTS staende (
  konto_id TEXT, datum TEXT, wert_eur REAL, PRIMARY KEY (konto_id, datum)
);
CREATE TABLE IF NOT EXISTS buchungen (
  id TEXT PRIMARY KEY, konto_id TEXT, datum TEXT, betrag REAL, waehrung TEXT,
  gegenpartei TEXT, gegen_iban TEXT, zweck TEXT, kategorie TEXT
);
CREATE INDEX IF NOT EXISTS idx_buchungen_datum ON buchungen(datum);
CREATE TABLE IF NOT EXISTS positionen (
  konto_id TEXT, datum TEXT, symbol TEXT, name TEXT, menge REAL,
  wert_eur REAL, einstand_eur REAL, PRIMARY KEY (konto_id, datum, symbol)
);
CREATE TABLE IF NOT EXISTS freigaben (
  anbieter TEXT, schluessel TEXT, daten TEXT, gueltig_bis TEXT,
  PRIMARY KEY (anbieter, schluessel)
);
"""


def verbinde(pfad: Path) -> sqlite3.Connection:
    neu = not pfad.exists()
    con = sqlite3.connect(pfad)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    if neu:
        try:
            pfad.chmod(0o600)
        except OSError:
            pass
    return con


def buchungs_id(konto_id: str, datum: str, betrag: float, gegenpartei: str, zweck: str, ref: str = "") -> str:
    roh = "|".join([konto_id, datum, f"{betrag:.2f}", gegenpartei or "", zweck or "", ref or ""])
    return hashlib.sha1(roh.encode()).hexdigest()[:20]


def maskiere_iban(iban: str | None) -> str | None:
    if not iban:
        return None
    iban = iban.replace(" ", "")
    return f"{iban[:4]} •••• {iban[-4:]}"


def speichere_konto(con, **k):
    con.execute(
        "INSERT INTO konten(id, quelle, institut, name, typ, besitzer, iban, waehrung) "
        "VALUES(:id,:quelle,:institut,:name,:typ,:besitzer,:iban,:waehrung) "
        "ON CONFLICT(id) DO UPDATE SET name=excluded.name, typ=excluded.typ, "
        "besitzer=excluded.besitzer, institut=excluded.institut",
        {"besitzer": "gemeinsam", "iban": None, "waehrung": "EUR", **k},
    )


def speichere_stand(con, konto_id: str, datum: str, wert_eur: float):
    con.execute("INSERT OR REPLACE INTO staende VALUES(?,?,?)", (konto_id, datum, round(wert_eur, 2)))


def speichere_buchung(con, b: dict):
    con.execute(
        "INSERT OR IGNORE INTO buchungen(id, konto_id, datum, betrag, waehrung, gegenpartei, gegen_iban, zweck, kategorie) "
        "VALUES(:id,:konto_id,:datum,:betrag,:waehrung,:gegenpartei,:gegen_iban,:zweck,:kategorie)",
        {"waehrung": "EUR", "gegen_iban": None, "kategorie": None, **b},
    )


def speichere_position(con, konto_id, datum, symbol, name, menge, wert_eur, einstand_eur=None):
    con.execute("INSERT OR REPLACE INTO positionen VALUES(?,?,?,?,?,?,?)",
                (konto_id, datum, symbol, name, menge, round(wert_eur, 2),
                 None if einstand_eur is None else round(einstand_eur, 2)))


def freigabe_laden(con, anbieter, schluessel):
    row = con.execute("SELECT daten, gueltig_bis FROM freigaben WHERE anbieter=? AND schluessel=?",
                      (anbieter, schluessel)).fetchone()
    return (json.loads(row["daten"]), row["gueltig_bis"]) if row else (None, None)


def freigabe_speichern(con, anbieter, schluessel, daten: dict, gueltig_bis: str):
    con.execute("INSERT OR REPLACE INTO freigaben VALUES(?,?,?,?)",
                (anbieter, schluessel, json.dumps(daten), gueltig_bis))
