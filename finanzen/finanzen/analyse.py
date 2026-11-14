"""Auswertung: Cashflow, Vermögen, Abos und konkrete Hinweise."""
from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict

from .kategorien import KEIN_KONSUM, kategorisiere, normalisiere_haendler

KLASSEN = {
    "giro": "Liquidität", "tagesgeld": "Liquidität", "kreditkarte": "Liquidität",
    "depot": "Wertpapiere", "krypto": "Krypto", "immobilie": "Immobilie", "kredit": "Kredite",
}
STREAMING = ("netflix", "disney", "prime", "dazn", "sky", "joyn", "rtl", "paramount", "wow", "youtube")


def _monat(d: str) -> str:
    return d[:7]


def _monate_bis(ende: str, anzahl: int) -> list[str]:
    j, m = map(int, ende.split("-"))
    out = []
    for _ in range(anzahl):
        out.append(f"{j:04d}-{m:02d}")
        m -= 1
        if m == 0:
            j, m = j - 1, 12
    return out[::-1]


def kategorisiere_alle(con, cfg) -> None:
    eigene = cfg.roh.get("kategorien", {})
    ibans = {r["iban"].replace(" ", "") for r in con.execute("SELECT iban FROM konten WHERE iban IS NOT NULL")}
    ibans |= {i.replace(" ", "") for i in cfg.haushalt.get("eigene_ibans", [])}
    for b in con.execute("SELECT * FROM buchungen").fetchall():
        kat = kategorisiere(b["gegenpartei"], b["zweck"], b["betrag"], eigene, ibans, b["gegen_iban"])
        if kat != b["kategorie"]:
            con.execute("UPDATE buchungen SET kategorie=? WHERE id=?", (kat, b["id"]))
    con.commit()


def cashflow(con, monate: list[str]) -> dict[str, dict]:
    daten = {m: {"einnahmen": 0.0, "ausgaben": 0.0, "investiert": 0.0, "kategorien": defaultdict(float)}
             for m in monate}
    for b in con.execute("SELECT datum, betrag, kategorie FROM buchungen WHERE datum >= ?", (monate[0] + "-01",)):
        m = _monat(b["datum"])
        if m not in daten:
            continue
        kat, betrag = b["kategorie"], b["betrag"]
        if kat == "Umbuchung":
            continue
        if kat == "Sparen & Investieren":
            daten[m]["investiert"] -= betrag  # Einzahlung ins Depot = positiv
            continue
        if betrag > 0:
            daten[m]["einnahmen"] += betrag
        else:
            daten[m]["ausgaben"] -= betrag
            daten[m]["kategorien"][kat] -= betrag
    for d in daten.values():
        d["ueberschuss"] = d["einnahmen"] - d["ausgaben"]
        d["sparquote"] = (d["ueberschuss"] / d["einnahmen"] * 100) if d["einnahmen"] else None
        d["kategorien"] = {k: round(v, 2) for k, v in sorted(d["kategorien"].items(), key=lambda kv: -kv[1])}
    return daten


def vermoegen(con, monate: list[str]) -> tuple[list[dict], list[dict]]:
    """Monatsend-Werte je Klasse (letzter bekannter Stand je Konto) + aktuelle Kontenliste."""
    konten = {k["id"]: dict(k) for k in con.execute("SELECT * FROM konten")}
    staende = defaultdict(list)
    for s in con.execute("SELECT * FROM staende ORDER BY datum"):
        staende[s["konto_id"]].append((s["datum"], s["wert_eur"]))
    verlauf = []
    for m in monate:
        grenze = m + "-31"
        summe = defaultdict(float)
        for kid, reihe in staende.items():
            werte = [w for d, w in reihe if d <= grenze]
            if werte and kid in konten:
                summe[KLASSEN.get(konten[kid]["typ"], "Liquidität")] += werte[-1]
        eintrag = {"monat": m, **{k: round(summe.get(k, 0.0), 2) for k in
                                  ("Liquidität", "Wertpapiere", "Krypto", "Immobilie", "Kredite")}}
        eintrag["netto"] = round(sum(summe.values()), 2)
        verlauf.append(eintrag)
    liste = []
    for kid, k in konten.items():
        if staende[kid]:
            datum, wert = staende[kid][-1]
            liste.append({"institut": k["institut"], "name": k["name"], "typ": k["typ"],
                          "klasse": KLASSEN.get(k["typ"], "Liquidität"), "besitzer": k["besitzer"],
                          "iban": k["iban"] and f"{k['iban'][:4]} •••• {k['iban'][-4:]}",
                          "wert": round(wert, 2), "stand": datum})
    liste.sort(key=lambda k: (list(KLASSEN.values()).index(k["klasse"]), -abs(k["wert"])))
    return verlauf, liste


def positionen(con) -> list[dict]:
    rows = con.execute("""
        SELECT p.*, k.institut, k.typ FROM positionen p JOIN konten k ON k.id = p.konto_id
        WHERE p.datum = (SELECT MAX(datum) FROM positionen q WHERE q.konto_id = p.konto_id)
        ORDER BY p.wert_eur DESC""").fetchall()
    return [{"symbol": r["symbol"], "name": r["name"], "institut": r["institut"], "typ": r["typ"],
             "menge": r["menge"], "wert": r["wert_eur"],
             "rendite": (r["wert_eur"] / r["einstand_eur"] - 1) * 100 if r["einstand_eur"] else None}
            for r in rows]


def abos(con, bis: dt.date) -> list[dict]:
    """Erkennt wiederkehrende Abbuchungen (monatlich, quartalsweise, jährlich)."""
    ab = (bis - dt.timedelta(days=400)).isoformat()
    gruppen = defaultdict(list)
    for b in con.execute("SELECT datum, betrag, gegenpartei, zweck, kategorie FROM buchungen "
                         "WHERE betrag < 0 AND datum >= ? AND kategorie NOT IN "
                         "('Umbuchung','Sparen & Investieren','Lebensmittel','Bargeld','Restaurant & Lieferung','Mobilität','Drogerie')",
                         (ab,)):
        gruppen[normalisiere_haendler(b["gegenpartei"] or b["zweck"])].append(b)
    gefunden = []
    for name, bs in gruppen.items():
        if len(bs) < 2:
            continue
        bs.sort(key=lambda b: b["datum"])
        betraege = [-b["betrag"] for b in bs]
        median = statistics.median(betraege)
        if any(abs(x - median) > max(0.15 * median, 2) for x in betraege[-3:]):
            continue
        tage = [(dt.date.fromisoformat(b2["datum"]) - dt.date.fromisoformat(b1["datum"])).days
                for b1, b2 in zip(bs, bs[1:])]
        abstand = statistics.median(tage)
        for rhythmus, (lo, hi), faktor, mind in (("monatlich", (26, 35), 12, 3), ("quartalsweise", (85, 97), 4, 2),
                                                 ("jährlich", (355, 375), 1, 2)):
            if lo <= abstand <= hi and len(bs) >= mind:
                letzte = dt.date.fromisoformat(bs[-1]["datum"])
                if (bis - letzte).days > abstand * 1.6:
                    break  # gekündigt / ausgelaufen
                gefunden.append({"name": bs[-1]["gegenpartei"] or name, "rhythmus": rhythmus,
                                 "betrag": round(betraege[-1], 2), "pro_jahr": round(betraege[-1] * faktor, 2),
                                 "kategorie": bs[-1]["kategorie"], "zuletzt": bs[-1]["datum"]})
                break
    return sorted(gefunden, key=lambda a: -a["pro_jahr"])


MONATSNAMEN = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
               "Oktober", "November", "Dezember"]


def monatsname(m: str) -> str:
    return f"{MONATSNAMEN[int(m[5:7]) - 1]} {m[:4]}"


def _dez(x: float, n: int = 2) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def _eur(x: float) -> str:
    return f"{x:,.0f} €".replace(",", ".")


def hinweise(cfg, cf: dict, verlauf: list[dict], konten: list[dict], pos: list[dict],
             abo_liste: list[dict], monat: str, heute: dt.date) -> list[dict]:
    h = []
    hh = cfg.haushalt
    monate = list(cf)
    akt = cf[monat]
    idx = monate.index(monat)
    vorher = [cf[m] for m in monate[max(0, idx - 3):idx]]
    letzte6 = [cf[m] for m in monate[-6:] if cf[m]["einnahmen"]]
    ausgaben_schnitt = statistics.mean([c["ausgaben"] for c in letzte6]) if letzte6 else akt["ausgaben"]
    ueberschuss_schnitt = statistics.mean([c["ueberschuss"] for c in letzte6]) if letzte6 else 0
    v = verlauf[-1]

    def add(art, prio, titel, text, wirkung=None):
        h.append({"art": art, "prio": prio, "titel": titel, "text": text, "wirkung_jahr": wirkung})

    # 1 Sparquote
    if akt["sparquote"] is not None:
        ziel = hh["sparquote_ziel"]
        sq = akt["sparquote"]
        if sq < 0:
            add("warnung", 1, "Mehr ausgegeben als eingenommen",
                f"Im {monatsname(monat)} lagen die Ausgaben {_eur(-akt['ueberschuss'])} über den Einnahmen.")
        elif sq < ziel:
            add("info", 2, f"Sparquote {sq:.0f} % – Ziel {ziel} %",
                f"Für {ziel} % fehlen monatlich ca. {_eur((ziel - sq) / 100 * akt['einnahmen'])}. "
                f"Die größten Hebel stehen unten bei den Kategorien.")
        else:
            add("gut", 3, f"Sparquote {sq:.0f} %", f"Über eurem Ziel von {ziel} %. Weiter so.")

    # 2 Notgroschen
    tagesgeld = sum(k["wert"] for k in konten if k["typ"] == "tagesgeld")
    giro = sum(k["wert"] for k in konten if k["typ"] == "giro")
    ziel_ng = hh["notgroschen_monate"] * ausgaben_schnitt
    liquide = tagesgeld + giro
    if liquide < 3 * ausgaben_schnitt:
        add("warnung", 1, "Notgroschen zu klein",
            f"Liquide {_eur(liquide)} decken nur {liquide / ausgaben_schnitt:.1f} Monatsausgaben. "
            f"Empfehlung: erst auf {hh['notgroschen_monate']} Monate ({_eur(ziel_ng)}) aufbauen, dann investieren.")
    elif liquide > 1.5 * ziel_ng and ziel_ng > 0:
        add("investment", 2, "Viel Geld liegt ungenutzt",
            f"Liquide {_eur(liquide)} sind {liquide / ausgaben_schnitt:.0f} Monatsausgaben. Über den Notgroschen "
            f"({_eur(ziel_ng)}) hinaus könnten ca. {_eur(liquide - ziel_ng)} langfristig angelegt werden.",
            (liquide - ziel_ng) * 0.05)

    # 3 Girokonto zu voll
    puffer = 1.5 * ausgaben_schnitt
    if giro > puffer + 1000:
        zins = hh["tagesgeld_zins"]
        add("spartipp", 2, "Girokonto-Überhang aufs Tagesgeld",
            f"Auf den Girokonten liegen {_eur(giro)}; 1,5 Monatsausgaben ({_eur(puffer)}) reichen als Puffer. "
            f"{_eur(giro - puffer)} auf Tagesgeld bringen bei {_dez(zins)} % rund {_eur((giro - puffer) * zins / 100)} im Jahr.",
            (giro - puffer) * zins / 100)

    # 4 Abos
    if abo_liste:
        summe = sum(a["pro_jahr"] for a in abo_liste if a["kategorie"] in ("Abos & Medien", "Telefon & Internet", "Gesundheit & Sport"))
        streams = [a for a in abo_liste if any(s in a["name"].lower() for s in STREAMING)]
        if summe:
            add("spartipp", 2, f"Abos kosten {_eur(summe)} im Jahr",
                f"{len(abo_liste)} wiederkehrende Zahlungen erkannt. Einmal durchgehen: was wurde im letzten Monat nicht genutzt?")
        if len(streams) >= 3:
            billigste = sorted(streams, key=lambda a: a["pro_jahr"])[: len(streams) - 2]
            add("spartipp", 2, f"{len(streams)} Streaming-Dienste parallel",
                "Rotieren statt parallel abonnieren (monatlich kündbar). Pausieren z. B.: "
                + ", ".join(a["name"] for a in billigste) + ".", sum(a["pro_jahr"] for a in billigste))

    # 5 Ausreißer je Kategorie
    if vorher:
        for kat, wert in akt["kategorien"].items():
            schnitt = statistics.mean([c["kategorien"].get(kat, 0) for c in vorher])
            if wert > schnitt * 1.3 and wert - schnitt > 75:
                add("info", 2, f"{kat}: +{(wert / schnitt - 1) * 100:.0f} %" if schnitt else f"{kat}: neu",
                    f"{_eur(wert)} im {monatsname(monat)} gegenüber Ø {_eur(schnitt)} der drei Vormonate.")

    # 6 Gebühren
    gebuehren = sum(cf[m]["kategorien"].get("Gebühren & Zinsen", 0) for m in monate[-12:])
    if gebuehren > 30:
        add("spartipp", 2, f"{_eur(gebuehren)} Bankgebühren & Zinsen in 12 Monaten",
            "Kontoführung, Dispo- oder Auslandseinsatzentgelte lassen sich mit kostenlosem Konto bzw. "
            "passender Kreditkarte meist vermeiden.", gebuehren)

    # 7 Versicherungen
    vers = sum(cf[m]["kategorien"].get("Versicherungen", 0) for m in monate[-12:])
    if vers > 0.08 * sum(cf[m]["einnahmen"] for m in monate[-12:]) and vers > 1500:
        add("spartipp", 3, f"Versicherungen: {_eur(vers)} im Jahr",
            "Über 8 % des Einkommens. Jährlicher Check lohnt sich: Doppelungen, Selbstbeteiligung, Kfz-Wechsel bis 30.11.")

    # 8 Krypto-Anteil
    finanz = v["Liquidität"] + v["Wertpapiere"] + v["Krypto"]
    if finanz > 0 and v["Krypto"] / finanz > 0.15:
        add("warnung", 2, f"Krypto-Anteil {v['Krypto'] / finanz * 100:.0f} % am Finanzvermögen",
            "Sehr schwankungsanfällig. Viele Fachleute empfehlen höchstens 5–10 %. Gewinne ggf. nach "
            "Ablauf der einjährigen Haltefrist (dann steuerfrei) teilweise umschichten.")

    # 9 Klumpenrisiko Depot
    depot = [p for p in pos if p["typ"] == "depot"]
    depot_summe = sum(p["wert"] for p in depot)
    for p in depot:
        breit = any(w in (p["name"] or "").lower() for w in ("world", "all-world", "acwi", "all country", "msci em", "s&p 500"))
        if depot_summe and p["wert"] / depot_summe > 0.25 and not breit:
            add("warnung", 2, f"Klumpenrisiko: {p['name']}",
                f"{p['wert'] / depot_summe * 100:.0f} % des Depots stecken in einem Einzelwert.")
    if depot and not any(any(w in (p["name"] or "").lower() for w in ("world", "acwi", "all country", "all-world"))
                         for p in depot):
        add("investment", 2, "Kein weltweit gestreuter ETF im Depot",
            "Ein breiter Welt-ETF (z. B. auf MSCI World, MSCI ACWI oder FTSE All-World, TER unter 0,25 %) "
            "eignet sich als Basis für den Großteil eines langfristigen Depots.")

    # 10 Sparplan erhöhen
    # Sparplan-Einzahlungen sind bereits als „investiert“ herausgerechnet.
    if ueberschuss_schnitt > 200 and liquide >= ziel_ng:
        frei = ueberschuss_schnitt
        add("investment", 2, "Sparplan erhöhen",
            f"Ø {_eur(frei)} monatlich bleiben ungeplant auf dem Konto, obwohl der Notgroschen steht. "
            f"Ein Teil davon automatisch per Sparplan anlegen (z. B. {_eur(round(frei * 0.6, -1))}/Monat).",
            frei * 0.6 * 12 * 0.05)

    # 11 Immobilie
    for imm in cfg.liste("immobilie"):
        if imm.get("zinsbindung_bis"):
            ende = dt.date.fromisoformat(imm["zinsbindung_bis"])
            monate_rest = (ende.year - heute.year) * 12 + ende.month - heute.month
            if monate_rest <= 48:
                add("warnung" if monate_rest <= 18 else "info", 1 if monate_rest <= 18 else 2,
                    f"Zinsbindung {imm['name']} endet in {monate_rest} Monaten",
                    f"Restschuld {_eur(imm.get('restschuld', 0))}. Ab ca. 36 Monaten vorher Forward-Darlehen "
                    "vergleichen; spätestens 12 Monate vorher Anschlussfinanzierung festmachen.")
        zins = imm.get("zins")
        if zins and imm.get("restschuld") and zins > hh["tagesgeld_zins"] + 0.5 and liquide > 1.2 * ziel_ng:
            add("investment", 3, "Sondertilgung prüfen",
                f"Darlehenszins {_dez(zins)} % liegt über dem Tagesgeld ({_dez(hh['tagesgeld_zins'])} %). "
                "Überschüssige Liquidität als Sondertilgung ist eine risikolose Rendite in Höhe des Darlehenszinses.")
        if imm.get("marktwert") and imm.get("restschuld"):
            beleihung = imm["restschuld"] / imm["marktwert"] * 100
            add("info", 3, f"{imm['name']}: Beleihung {beleihung:.0f} %",
                f"Eigenkapital in der Immobilie: {_eur(imm['marktwert'] - imm['restschuld'])}.")

    # 12 Steuer-Erinnerungen
    if heute.month in (11, 12, 1):
        add("info", 3, "Freistellungsaufträge prüfen",
            "Sparerpauschbetrag 1.000 € pro Person bzw. 2.000 € für Verheiratete – auf ING, Consorsbank, "
            "Tagesgeld und N26 sinnvoll verteilen, damit nichts verfällt.")

    reihenfolge = {"warnung": 0, "spartipp": 1, "investment": 2, "info": 3, "gut": 4}
    h.sort(key=lambda x: (x["prio"], reihenfolge[x["art"]]))
    return h


def auswertung(con, cfg, monat: str | None = None, anzahl: int = 12, heute: dt.date | None = None) -> dict:
    heute = heute or dt.date.today()
    if monat is None:
        erster = heute.replace(day=1)
        monat = (erster - dt.timedelta(days=1)).strftime("%Y-%m")
    monate = _monate_bis(monat, anzahl)
    kategorisiere_alle(con, cfg)
    cf = cashflow(con, monate)
    verlauf, konten = vermoegen(con, monate + ([heute.strftime("%Y-%m")] if heute.strftime("%Y-%m") > monat else []))
    pos = positionen(con)
    ende = dt.date.fromisoformat(monat + "-01").replace(day=28) + dt.timedelta(days=4)
    abo_liste = abos(con, ende - dt.timedelta(days=ende.day))
    return {
        "erstellt": heute.isoformat(),
        "monat": monat,
        "cashflow": [{"monat": m, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in cf[m].items()}}
                     for m in monate],
        "verlauf": verlauf,
        "konten": konten,
        "positionen": pos,
        "abos": abo_liste,
        "sparplaene": cfg.liste("sparplan"),
        "hinweise": hinweise(cfg, cf, verlauf, konten, pos, abo_liste, monat, heute),
    }
