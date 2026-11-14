# boll-rea

Dieses Repo stellt **REA – Reverse Engineer Anything** ([morluto/rea](https://github.com/morluto/rea), MIT) für Claude-Code-Sitzungen bereit.

## Was hier liegt
- `.claude/skills/reverse-engineer-anything/` – offizieller REA-Skill (Arbeitsanleitung). Wird automatisch geladen.
- `.mcp.json` – registriert den REA-MCP-Server (`npx -y rea-agents@6.7.0 mcp`), freigegeben in `.claude/settings.json`.

## Wann REA nutzen
Nutze REA bei Bedarf, wenn eine Aussage von ausgelieferten Artefakten abhängt statt von Quellcode:
Binaries (ELF/PE/Mach-O), Electron/ASAR- und JavaScript-Apps, .NET-Assemblies, APKs, Firmware,
Archive/Pakete, Webseiten im Browser, Netzwerk-Mitschnitte (HAR/PCAP) usw.
Für normale Analyse eines Quellcode-Repos REA **nicht** verwenden.

## Fallback ohne MCP
Falls die `rea`-Tools fehlen: `npm install --global rea-agents@6.7.0`, dann z. B.
`rea analyze-javascript-application /abs/pfad --json` oder `rea doctor --json`.
## Dekompilieren (Ghidra)
Der SessionStart-Hook `.claude/hooks/install-rea.sh` installiert in Cloud-Sitzungen automatisch
`rea-agents` und Ghidra 12.1.4 nach `/opt/ghidra_12.1.4_PUBLIC` (SHA-256 geprüft, ~570 MB, ca. 1–2 Min.).
Java 21 ist im Container vorhanden. Beispiel:
`rea decompile /abs/pfad/binary funktionsname --provider ghidra`
Über MCP: `open_binary` → `analyze_function` / Pseudocode-Tools → `close_binary`.
Erste Analyse eines Binaries dauert länger (Ghidra-Import).

Updates: Version in `.mcp.json` und hier anheben, Skill aus `morluto/rea` (`.agents/skills/reverse-engineer-anything`) neu kopieren.

## Finanz-Cockpit (`finanzen/`)
Lokales Python-Tool (nur lesend) für Konten, Depots, Krypto und Immobilie – siehe `finanzen/README.md`.
Echte Finanzdaten, Zugangsdaten und Berichte gehören **nie** ins Repo (liegen in `~/.finanzen`).
Tests: `cd finanzen && python3 -m pytest -q`. Monatsbesprechung: Nutzer lädt `bericht-JJJJ-MM.json` hoch.
