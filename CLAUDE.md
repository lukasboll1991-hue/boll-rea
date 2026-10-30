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
Native Dekompilierung braucht zusätzlich Ghidra (`GHIDRA_INSTALL_DIR`) o. ä. – ist hier nicht installiert.

Updates: Version in `.mcp.json` und hier anheben, Skill aus `morluto/rea` (`.agents/skills/reverse-engineer-anything`) neu kopieren.
