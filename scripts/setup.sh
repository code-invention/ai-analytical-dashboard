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

install=$(node scripts/project-config.mjs commands.install)
if [ -n "$install" ]; then
  echo "Installing project dependencies: $install"
  bash -c "$install"
else
  echo "No commands.install in project/project.yaml yet: nothing else to install."
fi
