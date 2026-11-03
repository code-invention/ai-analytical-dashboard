#!/usr/bin/env bash
# SessionStart hook: checks the local environment and prints warnings. Never blocks (always exit 0).
# Stdout is added to Claude's context, so Claude can relay the warnings to the Tech Lead.
cat > /dev/null
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
warnings=()

command -v git > /dev/null 2>&1 || warnings+=("git is not installed.")
if ! command -v gh > /dev/null 2>&1; then
  warnings+=("GitHub CLI (gh) is not installed; PRs and workflows can't be managed.")
elif ! gh auth status > /dev/null 2>&1; then
  warnings+=("GitHub CLI is not logged in: run 'gh auth login'.")
fi
if ! command -v node > /dev/null 2>&1; then
  warnings+=("Node.js is not installed; the backlog CLI and validators need Node 20 or later.")
else
  major=$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null)
  [ "${major:-0}" -lt 20 ] && warnings+=("Node.js $(node -v) is too old; use Node 20 or later.")
fi
[ -d "$dir/scripts/node_modules" ] || warnings+=("Script dependencies are missing: run 'bash scripts/setup.sh'.")
if [ ! -f "$dir/.template-only" ] && [ ! -f "$dir/project/project.yaml" ]; then
  warnings+=("project/project.yaml is missing: run /setup-project before /kickoff.")
fi

if [ ${#warnings[@]} -gt 0 ]; then
  echo "Environment check (tell the Tech Lead about these before starting work):"
  for w in "${warnings[@]}"; do echo "- $w"; done
fi
exit 0
