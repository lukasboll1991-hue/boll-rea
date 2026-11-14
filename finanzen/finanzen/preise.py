"""EUR-Kurse für Kryptowerte über öffentliche Börsen-Kurse (ohne Login)."""
from __future__ import annotations

from .readonly import KRYPTO_ERLAUBT, ReadOnly

STABIL_USD = {"USDT", "USDC", "DAI", "FDUSD", "PYUSD"}


class Preise:
    def __init__(self, feste: dict[str, float] | None = None):
        self._cache: dict[str, float | None] = {"EUR": 1.0, **(feste or {})}
        self._boersen = None

    def _quellen(self):
        if self._boersen is None:
            import ccxt
            self._boersen = [ReadOnly(getattr(ccxt, n)({"enableRateLimit": True}), KRYPTO_ERLAUBT, n)
                             for n in ("kraken", "coinbase", "kucoin")]
        return self._boersen

    def _ticker(self, paar: str) -> float | None:
        for b in self._quellen():
            try:
                kurs = b.fetch_ticker(paar).get("last")
                if kurs:
                    return float(kurs)
            except Exception:
                continue
        return None

    def eur(self, coin: str) -> float | None:
        coin = coin.upper()
        if coin in self._cache:
            return self._cache[coin]
        kurs = self._ticker(f"{coin}/EUR")
        if kurs is None:
            usdt_eur = self._ticker("USDT/EUR")
            if coin in STABIL_USD:
                kurs = usdt_eur
            elif usdt_eur:
                usdt = self._ticker(f"{coin}/USDT")
                kurs = usdt * usdt_eur if usdt else None
        self._cache[coin] = kurs
        return kurs
