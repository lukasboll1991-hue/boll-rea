"""Automatische Kategorisierung von Buchungen (deutsche Händler & Begriffe)."""
from __future__ import annotations

import re

# Reihenfolge zählt: erste passende Regel gewinnt.
REGELN: list[tuple[str, tuple[str, ...]]] = [
    ("Umbuchung", ("umbuchung", "kreditkartenabrechnung", "abrechnung kreditkarte", "kreditkarte abrechnung", "übertrag", "uebertrag", "eigenes konto", "kontoübertrag")),
    ("Sparen & Investieren", ("sparplan", "wertpapier", "depot", "coinbase", "bitget", "kucoin", "bison",
                              "boerse stuttgart digital", "börse stuttgart digital", "trade republic",
                              "scalable", "bausparkasse", "lbs ", "wüstenrot", "schwäbisch hall")),
    ("Einkommen", ("gehalt", "lohn", "bezüge", "bezuege", "kindergeld", "elterngeld", "rente ",
                   "familienkasse", "honorar")),
    ("Steuern", ("finanzamt", "steuerverwaltung")),
    ("Immobilie & Kredit", ("darlehen", "tilgung", "baufinanzierung", "annuität", "hypothek",
                            "grundsteuer", "hausgeld", "gebäudeversicherung", "schornsteinfeger")),
    ("Wohnen & Energie", ("miete", "nebenkosten", "stadtwerke", "strom", " gas ", "e.on", "eon energie",
                          "vattenfall", "enbw", "wasser", "abfall", "tibber", "octopus", "naturstrom", "heizöl")),
    ("Versicherungen", ("versicherung", "allianz", "huk", "axa", "ergo", "devk", "generali", "debeka",
                        "signal iduna", "cosmosdirekt", "r+v", "hanse merkur", "check24 vers")),
    ("Abos & Medien", ("netflix", "spotify", "disney", "prime video", "amazon prime", "apple.com", "itunes",
                       "youtube", "dazn", "sky deutschland", "audible", "openai", "chatgpt", "adobe",
                       "microsoft", "rundfunk", "ard zdf", "joyn", "rtl+", "wow ", "paramount", "google one",
                       "icloud", "claude.ai", "anthropic")),
    ("Telefon & Internet", ("telekom", "vodafone", " o2 ", "telefonica", "1&1", "congstar", "freenet", "pyur")),
    ("Lebensmittel", ("rewe", "edeka", "aldi", "lidl", "kaufland", "netto", "penny", "norma", "tegut",
                      "globus", "hit markt", "denns", "alnatura", "bäckerei", "baeckerei", "metzgerei")),
    ("Drogerie", ("dm-drogerie", "dm drogerie", "rossmann", "müller", "douglas")),
    ("Mobilität", ("leasing", "aral", "shell", "esso", "jet ", "total energies", "tankstelle", "db vertrieb",
                   "deutsche bahn", "bvg", "mvg", "hvv", "kvb", "uber", "bolt", "flixbus", "kfz-steuer",
                   "adac", "sixt", "deutschlandticket", "ladestation", "enbw mobility", "parken", "atu")),
    ("Restaurant & Lieferung", ("lieferando", "wolt", "restaurant", "mcdonald", "burger king", "starbucks",
                                "café", "cafe ", "pizzeria", "kfc", "subway")),
    ("Gesundheit & Sport", ("apotheke", "arzt", "zahnarzt", "physio", "fitness", "urban sports", "mcfit",
                            "clever fit", "optiker", "fielmann")),
    ("Kinder & Familie", ("kita", "kindergarten", "schule", "jako-o", "mytoys", "babyone")),
    ("Reisen", ("booking.com", "airbnb", "lufthansa", "ryanair", "eurowings", "condor", "hotel", "tui",
                "expedia", "check24 reise")),
    ("Shopping", ("amazon", "zalando", "otto ", "ebay", "ikea", "mediamarkt", "saturn", "h&m", "about you",
                  "decathlon", "obi ", "hornbach", "bauhaus", "toom", "paypal")),
    ("Gebühren & Zinsen", ("entgelt", "gebühr", "gebuehr", "kontoführung", "kontofuehrung", "sollzins",
                           "auslandseinsatz", "dispo")),
    ("Bargeld", ("geldautomat", "bargeld", "auszahlung gaa", "atm ")),
    ("Spenden", ("spende", "unicef", "greenpeace", "ärzte ohne grenzen")),
]

# Kategorien, die nicht als Konsum zählen
KEIN_KONSUM = {"Umbuchung", "Sparen & Investieren", "Einkommen"}


def _norm(text: str) -> str:
    kompakt = re.sub(r"\s+", " ", (text or "").lower())
    return f" {kompakt} "


def kategorisiere(gegenpartei: str, zweck: str, betrag: float, eigene: dict[str, str] | None = None,
                  eigene_ibans: set[str] | None = None, gegen_iban: str | None = None) -> str:
    text = _norm(f"{gegenpartei} {zweck}")
    for muster, kat in (eigene or {}).items():
        if muster.lower() in text:
            return kat
    if gegen_iban and eigene_ibans and gegen_iban.replace(" ", "") in eigene_ibans:
        return "Umbuchung"
    for kat, woerter in REGELN:
        if kat == "Einkommen" and betrag <= 0:
            continue
        if any(w in text for w in woerter):
            return kat
    if betrag > 0:
        return "Sonstige Einnahmen"
    return "Sonstiges"


def normalisiere_haendler(name: str) -> str:
    """Für die Abo-Erkennung: 'NETFLIX.COM 866-579' → 'netflix'."""
    n = (name or "").lower()
    n = re.sub(r"\b(gmbh|ag|se|kg|co|ug|ltd|inc|sarl|s\.a\.r\.l|bv|eu|de|com|www)\b", " ", n)
    n = re.sub(r"[^a-zäöüß ]+", " ", n)
    teile = [t for t in n.split() if len(t) > 1]
    return " ".join(teile[:2]) or (name or "?").lower()
