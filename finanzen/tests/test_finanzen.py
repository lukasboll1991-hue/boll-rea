import datetime as dt

import pytest

from finanzen import analyse, dashboard, db, demo
from finanzen.kategorien import kategorisiere
from finanzen.readonly import FINTS_ERLAUBT, KRYPTO_ERLAUBT, ReadOnly, ReadOnlyViolation, pruefe_http

HEUTE = dt.date(2026, 11, 14)


class FakeBoerse:
    def fetch_balance(self, params=None):
        return {"total": {"BTC": 1}}

    def create_order(self, *a):
        raise AssertionError("darf nie erreicht werden")

    def withdraw(self, *a):
        raise AssertionError("darf nie erreicht werden")


def test_krypto_nur_lesen():
    b = ReadOnly(FakeBoerse(), KRYPTO_ERLAUBT, "Test")
    assert b.fetch_balance()["total"]["BTC"] == 1
    for verboten in ("create_order", "withdraw", "transfer", "cancel_order", "create_market_buy_order"):
        with pytest.raises(ReadOnlyViolation):
            getattr(b, verboten)
    with pytest.raises(ReadOnlyViolation):
        b.apiKey = "x"


def test_fints_nur_lesen():
    class FakeFints:
        def sepa_transfer(self, *a): ...
        def get_balance(self, k): return 1
    f = ReadOnly(FakeFints(), FINTS_ERLAUBT, "FinTS")
    assert f.get_balance(None) == 1
    for verboten in ("sepa_transfer", "sepa_debit", "add_response_callback"):
        with pytest.raises(ReadOnlyViolation):
            getattr(f, verboten)


def test_enablebanking_nur_lesen():
    pruefe_http("GET", "/accounts/abc/transactions")
    pruefe_http("POST", "/auth")
    for m, pfad in (("POST", "/payments"), ("POST", "/accounts/abc"), ("PUT", "/sessions/x"), ("GET", "/payments/1")):
        with pytest.raises(ReadOnlyViolation):
            pruefe_http(m, pfad)


@pytest.mark.parametrize("wer,zweck,betrag,kat", [
    ("REWE Markt GmbH", "", -45, "Lebensmittel"),
    ("Muster GmbH", "Gehalt Oktober", 3200, "Einkommen"),
    ("NETFLIX.COM", "", -17.99, "Abos & Medien"),
    ("Boerse Stuttgart Digital", "Bison", -100, "Sparen & Investieren"),
    ("ING", "Umbuchung Tagesgeld", -500, "Umbuchung"),
    ("Unbekannt", "", -20, "Sonstiges"),
])
def test_kategorien(wer, zweck, betrag, kat):
    assert kategorisiere(wer, zweck, betrag) == kat


def test_eigene_iban_ist_umbuchung():
    assert kategorisiere("Max", "", -300, eigene_ibans={"DE1234"}, gegen_iban="DE12 34") == "Umbuchung"


@pytest.fixture
def auswertung(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANZEN_HOME", str(tmp_path / "home"))
    con = db.verbinde(tmp_path / "t.db")
    cfg = demo.erzeuge(con, HEUTE)
    return analyse.auswertung(con, cfg, heute=HEUTE)


def test_demo_auswertung(auswertung):
    a = auswertung
    assert a["monat"] == "2026-10"
    okt = next(c for c in a["cashflow"] if c["monat"] == "2026-10")
    assert okt["einnahmen"] > 0 and okt["ausgaben"] > 0
    assert "Umbuchung" not in okt["kategorien"]          # interne Überweisungen zählen nicht
    assert okt["investiert"] == pytest.approx(900)       # 400 + 250 + 150 + 100
    namen = {x["name"] for x in a["abos"]}
    assert {"Netflix International B.V.", "Spotify AB", "DAZN Limited"} <= namen
    titel = " ".join(h["titel"] for h in a["hinweise"])
    assert "Streaming" in titel and "Zinsbindung" in titel and "Krypto" in titel
    assert a["verlauf"][-1]["netto"] > 0


def test_dashboard_render(auswertung):
    html = dashboard.render(auswertung)
    assert html.startswith("<!doctype html>") and "/*__DATEN__*/" not in html
    assert "</script><" not in html.split('id="daten"')[1].split("</script>")[0]


def test_app_server(tmp_path, monkeypatch, auswertung):
    import json as _json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    from finanzen import app
    from finanzen.config import Config

    cfg = Config(roh={}, ordner=tmp_path)
    handler, token = app.erstelle_handler(cfg, auswertung)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    basis = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        html = urllib.request.urlopen(f"{basis}/{token}/").read().decode()
        assert "manifest.webmanifest" in html and "serviceWorker" in html
        man = _json.loads(urllib.request.urlopen(f"{basis}/{token}/manifest.webmanifest").read())
        assert man["display"] == "standalone" and len(man["icons"]) == 2
        png = urllib.request.urlopen(f"{basis}/{token}/icon-512.png").read()
        assert png.startswith(b"\x89PNG")
        for falsch in ("/", "/falsch/", f"/{token}x/"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(basis + falsch)
            assert e.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(f"{basis}/{token}/", data=b"x", method="POST"))
        assert e.value.code == 405
    finally:
        srv.shutdown()
