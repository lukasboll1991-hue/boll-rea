"""Erzeugt das Dashboard als einzelne HTML-Datei (offline lesbar)."""
from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

KOPF = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex">
<!--KOPF_EXTRA-->
</head>
<body>
"""


def render(daten: dict, eigenstaendig: bool = True, kopf_extra: str = "") -> str:
    vorlage = resources.files("finanzen").joinpath("dashboard.html").read_text("utf-8")
    json_text = json.dumps(daten, ensure_ascii=False).replace("</", "<\\/")
    html = vorlage.replace("/*__DATEN__*/", json_text)
    return (KOPF.replace("<!--KOPF_EXTRA-->", kopf_extra) + html + "\n</body>\n</html>\n") if eigenstaendig else html


def schreibe(daten: dict, ziel: Path, eigenstaendig: bool = True) -> Path:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(render(daten, eigenstaendig), "utf-8")
    try:
        ziel.chmod(0o600)
    except OSError:
        pass
    return ziel
