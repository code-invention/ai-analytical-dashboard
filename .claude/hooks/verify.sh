#!/usr/bin/env bash
# SubagentStop hook: engineer agents (backend, frontend, devops) can't finish until the project's lint and test commands pass.
# Exit 2 = keep the agent working (stderr is fed back to it). Exit 0 = allow it to finish.
input=$(cat)
field() { node -e 'let d="";process.stdin.on("data",c=>d+=c).on("end",()=>{const v=JSON.parse(d||"{}")[process.argv[1]];process.stdout.write(v==null?"":String(v))})' "$1" <<<"$input"; }

agent=$(field agent_type)
case "$agent" in
  backend-engineer|frontend-engineer|devops-engineer) ;;
  *) exit 0 ;;
esac

project_dir="${CLAUDE_PROJECT_DIR:-$PWD}"
work_dir=$(field cwd)
work_dir="${work_dir:-$project_dir}"

[ -f "$project_dir/.template-only" ] && exit 0
[ -f "$project_dir/project/project.yaml" ] || exit 0
if [ ! -d "$project_dir/scripts/node_modules" ]; then
  echo "Verification gate: script dependencies are missing. Run: npm ci --prefix scripts" >&2
  exit 2
fi

config() { node "$project_dir/scripts/project-config.mjs" "commands.$1" "$project_dir/project/project.yaml"; }
lint_cmd=$(config lint)
test_cmd=$(config test)
[ -z "$lint_cmd" ] && [ -z "$test_cmd" ] && exit 0

log="$work_dir/.claude/verify.log"
mkdir -p "$(dirname "$log")"
: > "$log"
for step in lint test; do
  cmd=$([ "$step" = lint ] && echo "$lint_cmd" || echo "$test_cmd")
  [ -z "$cmd" ] && continue
  out=$(cd "$work_dir" && bash -c "$cmd" 2>&1)
  status=$?
  if [ $status -ne 0 ]; then
    {
      echo "Verification gate: '$cmd' ($step) failed with exit $status. Fix it before finishing; after 3 failed attempts, report to the Orchestrator."
      echo "$out" | tail -n 60
    } >&2
    exit 2
  fi
  {
    echo "\$ $cmd"
    echo "$out" | tail -n 15
    echo "-> passed"
    echo
  } >> "$log"
done
exit 0
