"""Konfiguration und Geheimnisse aus dem Datenordner (Standard: ~/.finanzen)."""
from __future__ import annotations

import os
import stat
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


def datenordner() -> Path:
    pfad = Path(os.environ.get("FINANZEN_HOME", "~/.finanzen")).expanduser()
    pfad.mkdir(parents=True, exist_ok=True)
    try:
        pfad.chmod(0o700)
    except OSError:
        pass
    return pfad


@dataclass
class Config:
    roh: dict = field(default_factory=dict)
    geheim: dict = field(default_factory=dict)
    ordner: Path = field(default_factory=datenordner)

    @property
    def haushalt(self) -> dict:
        return {"notgroschen_monate": 6, "tagesgeld_zins": 2.0, "sparquote_ziel": 20,
                **self.roh.get("haushalt", {})}

    def liste(self, name: str) -> list[dict]:
        return list(self.roh.get(name, []))

    def geheimnis(self, abschnitt: str, schluessel: str, pflicht: bool = True) -> str | None:
        """Erst Umgebungsvariable FINANZEN_<ABSCHNITT>_<SCHLUESSEL>, dann secrets.toml."""
        env = f"FINANZEN_{abschnitt}_{schluessel}".upper().replace(" ", "_").replace("-", "_")
        wert = os.environ.get(env) or self.geheim.get(abschnitt, {}).get(schluessel)
        if wert is None and pflicht:
            raise SystemExit(f"Fehlt: [{abschnitt}] {schluessel} in secrets.toml (oder ${env}).")
        return wert


def lade(pfad: Path | None = None) -> Config:
    ordner = datenordner()
    pfad = pfad or ordner / "config.toml"
    roh = tomllib.loads(pfad.read_text("utf-8")) if pfad.exists() else {}
    geheim_pfad = ordner / "secrets.toml"
    geheim = {}
    if geheim_pfad.exists():
        modus = geheim_pfad.stat().st_mode
        if os.name != "nt" and modus & (stat.S_IRWXG | stat.S_IRWXO):
            print(f"Warnung: {geheim_pfad} ist für andere lesbar. Bitte: chmod 600 {geheim_pfad}",
                  file=sys.stderr)
        geheim = tomllib.loads(geheim_pfad.read_text("utf-8"))
    return Config(roh=roh, geheim=geheim, ordner=ordner)
