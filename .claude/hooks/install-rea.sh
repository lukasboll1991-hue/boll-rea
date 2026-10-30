#!/bin/bash
# Installs REA + Ghidra in Claude Code cloud sessions so REA can decompile.
# Runs at session start; skips anything already installed.
set -euo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0

REA_VERSION=6.7.0
GHIDRA_DIR=/opt/ghidra_12.1.4_PUBLIC
GHIDRA_URL=https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.1.4_build/ghidra_12.1.4_PUBLIC_20260921.zip
GHIDRA_SHA256=ddac49f903da9d5bac833e5cc79395098b9c33cfd3279be5f31bd00387d2d4db

if [ "$(rea --version 2>/dev/null)" != "$REA_VERSION" ]; then
  npm install --global "rea-agents@$REA_VERSION" >/dev/null 2>&1
fi

if [ ! -x "$GHIDRA_DIR/support/analyzeHeadless" ]; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/ghidra.zip" "$GHIDRA_URL"
  echo "$GHIDRA_SHA256  $tmp/ghidra.zip" | sha256sum -c --quiet
  unzip -q "$tmp/ghidra.zip" -d /opt
  rm -rf "$tmp"
fi

if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo "export GHIDRA_INSTALL_DIR=$GHIDRA_DIR" >> "$CLAUDE_ENV_FILE"
fi
