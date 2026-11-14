"""Lese-Schutz: Jede Verbindung nach außen läuft durch eine Whitelist.

Das Tool kann technisch keine Überweisung, keinen Trade und keine Auszahlung
auslösen: Alle Clients werden in ``ReadOnly`` verpackt, das nur ausdrücklich
erlaubte Lese-Methoden durchlässt. Alles andere wirft ``ReadOnlyViolation``.
"""
from __future__ import annotations


class ReadOnlyViolation(RuntimeError):
    """Ein Zugriff, der etwas verändern könnte, wurde blockiert."""


# FinTS (python-fints): nur Abfragen + TAN-Freigabe für den Login (SCA).
FINTS_ERLAUBT = frozenset({
    "get_sepa_accounts", "get_balance", "get_transactions", "get_holdings",
    "get_information", "fetch_tan_mechanisms", "get_tan_mechanisms",
    "set_tan_mechanism", "is_tan_media_required", "get_tan_media",
    "set_tan_medium", "send_tan", "init_tan_response", "deconstruct",
    "__enter__", "__exit__",
})

# ccxt: nur Kontostand, Kurse und Historie.
KRYPTO_ERLAUBT = frozenset({
    "id", "name", "has", "markets", "load_markets", "fetch_balance",
    "fetch_ticker", "fetch_tickers", "fetch_my_trades", "fetch_deposits",
    "fetch_withdrawals", "close",
})

# Wörter, die nie durchgelassen werden – zusätzliche Sicherung zur Whitelist.
VERBOTEN = ("create", "cancel", "edit", "withdraw", "transfer", "order",
            "payment", "sepa_transfer", "debit", "borrow", "repay", "set_leverage")


class ReadOnly:
    """Proxy, der nur Whitelist-Attribute eines Clients freigibt."""

    __slots__ = ("_ziel", "_erlaubt", "_name")

    def __init__(self, ziel, erlaubt: frozenset[str], name: str):
        object.__setattr__(self, "_ziel", ziel)
        object.__setattr__(self, "_erlaubt", erlaubt)
        object.__setattr__(self, "_name", name)

    def __getattr__(self, attr: str):
        low = attr.lower()
        lese_methode = low.startswith(("fetch_", "get_")) and attr in self._erlaubt
        if attr not in self._erlaubt or (not lese_methode and any(v in low for v in VERBOTEN)):
            raise ReadOnlyViolation(f"{self._name}: '{attr}' ist gesperrt (nur Lesen erlaubt).")
        return getattr(self._ziel, attr)

    def __setattr__(self, attr, value):
        raise ReadOnlyViolation(f"{self._name}: Attribute dürfen nicht verändert werden.")

    def __enter__(self):
        self._ziel.__enter__()
        return self

    def __exit__(self, *exc):
        return self._ziel.__exit__(*exc)


# Enable Banking (PSD2-Kontoinformationsdienst): nur diese HTTP-Aufrufe.
def pruefe_http(methode: str, pfad: str) -> None:
    methode = methode.upper()
    if methode == "GET" and pfad.startswith(("/aspsps", "/accounts/", "/sessions/", "/application")):
        return
    if methode == "POST" and pfad in ("/auth", "/sessions"):
        return  # Freigabe (Consent) anlegen – reine Kontoinformation, keine Zahlung
    if methode == "DELETE" and pfad.startswith("/sessions/"):
        return  # eigene Lese-Freigabe widerrufen
    raise ReadOnlyViolation(f"Enable Banking: {methode} {pfad} ist gesperrt (nur Lesen erlaubt).")
