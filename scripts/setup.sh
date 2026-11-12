#!/usr/bin/env bash
# Installs what agents and CI need. Safe to run any time, including before the stack is chosen.
#   bash scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v npm > /dev/null 2>&1; then
  echo "Node.js and npm are required (Node 20 or later)." >&2
  exit 1
fi

echo "Installing template script dependencies (scripts/)..."
npm ci --prefix scripts --no-audit --no-fund

# The backend commands use uv (pinned to the version in backend/Dockerfile).
if [ -d backend ] && ! command -v uv > /dev/null 2>&1; then
  if command -v pipx > /dev/null 2>&1; then
    echo "Installing uv 0.13.7 with pipx..."
    pipx install uv==0.13.7
  else
    echo "uv is required for the backend commands: install Python 3.12 with pipx, then run: pipx install uv==0.13.7" >&2
    exit 1
  fi
fi

install=$(node scripts/project-config.mjs commands.install)
if [ -n "$install" ]; then
  echo "Installing project dependencies: $install"
  bash -c "$install"
else
  echo "No commands.install in project/project.yaml yet: nothing else to install."
fi
