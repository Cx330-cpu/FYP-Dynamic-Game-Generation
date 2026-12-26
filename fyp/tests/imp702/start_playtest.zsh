#!/bin/zsh
# IMP-702 manual playtest launcher (macOS). No model API is ever called: the key is
# removed from the environment, FYP_LLM_REAL_CALLS=0, and the backend runs in replay mode.
#
#   fyp/tests/imp702/start_playtest.zsh MODE [--port N] [--dev-hotkey] [--check]
#
#   MODE  r5-archived   legacy world, quest demo; archived R5 raw output (ARCHIVED_MODEL_OUTPUT)
#         r5-corrected  legacy world, quest demo; human-corrected R5 output (HUMAN_CORRECTED_MODEL_OUTPUT)
#         b1            goal world from the main menu; four-orb adventure (HUMAN_AUTHORED_CONTROL)
#         g1-opening   normal main menu and opening gate; verbatim historical G1 output
#         choice-key / choice-rumor   same Lin opening, replay the respective recorded response
#   --port N      backend port (defaults: r5-archived 8791, r5-corrected 8792, b1 8793)
#   --dev-hotkey  enable F9 manual checkpoint in the goal world (off by default)
#   --check       start the backend, print its health and the Godot command, then stop
#
# Every launch writes to a new directory fyp/results/phase7/imp702/manual-playtest/<mode>-<UTC time>/
# (backend audits, session telemetry, logs). Reset: choose 开始游戏 again (new game; the replay
# script restarts at step 1 for the new session) or relaunch for a fresh backend.
unsetopt XTRACE VERBOSE
set -eu
setopt PIPE_FAIL

mode=${1:-}
shift || true
port="" hotkey=0 check=0 prompt=1.2
while (( $# )); do
  case $1 in
    --port) port=$2; shift 2 ;;
    --dev-hotkey) hotkey=1; shift ;;
    --check) check=1; shift ;;
    *) print -u2 "unknown option $1"; exit 2 ;;
  esac
done

cd "${0:A:h:h:h:h}"
repo=$PWD
fix=$repo/fyp/tests/imp702/fixtures
case $mode in
  r5-archived)  script=$fix/r5_archived/script_manual.json;  profile=legacy_arcane_v1; limits=deepseek_pro_integration_diagnostic
                scene=res://Scenes/Debug/imp701_quest_demo.tscn; port=${port:-8791} ;;
  r5-corrected) script=$fix/r5_corrected/script_manual.json; profile=legacy_arcane_v1; limits=deepseek_pro_integration_diagnostic
                scene=res://Scenes/Debug/imp701_quest_demo.tscn; port=${port:-8792} ;;
  b1)           script=$fix/full_adventure/script.json;       profile=goal_world_v1;    limits=""
                scene="";                                       port=${port:-8793} ;;
  g1-opening) script=$fix/g1_opening/e2e.json; profile=goal_world_v1; limits=""
              scene=""; port=${port:-8795} ;;
  choice-key|choice-rumor) script=$fix/choice_comparison/${mode#choice-}.json; profile=goal_world_v1; limits=""
                           scene=""; port=${port:-8796}; prompt=1.3 ;;
  *) print -u2 "usage: $0 r5-archived|r5-corrected|b1|g1-opening|choice-key|choice-rumor [--port N] [--dev-hotkey] [--check]"; exit 2 ;;
esac

godot=${GODOT_BIN:-/Applications/Godot.app/Contents/MacOS/Godot}
[[ -x $godot ]] || { print -u2 "Godot 4.3 not found at $godot (set GODOT_BIN)"; exit 1; }
[[ -x backend/.venv/bin/python ]] || { print -u2 "backend/.venv missing (see backend/README.md)"; exit 1; }
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
  print -u2 "port $port is in use; pass --port N"; exit 1
fi

if (( check )); then
  run_dir=$(mktemp -d -t imp702_playtest_check)
else
  run_dir=$repo/fyp/results/phase7/imp702/manual-playtest/$mode-$(date -u +%Y%m%dT%H%M%SZ)
fi
mkdir -p "$run_dir/logs"
url=http://127.0.0.1:$port

unset FYP_LLM_API_KEY FYP_G1_SESSION_MODE FYP_G1_OPENING_GATE FYP_G1_OPENING_MAX_ATTEMPTS
if [[ $mode == g1-opening || $mode == choice-* ]]; then
  export FYP_G1_OPENING_GATE=1 FYP_G1_OPENING_MAX_ATTEMPTS=2
fi
export FYP_LLM_REAL_CALLS=0 WEB_CONCURRENCY=1 PYTHONDONTWRITEBYTECODE=1
export FYP_G1_MODE=replay FYP_G1_REPLAY_SCRIPT=$script FYP_G1_PROMPT_VERSION=$prompt FYP_G1_EVIDENCE_DIR=$run_dir/backend-audit
[[ -n $limits ]] && export FYP_G1_REPLAY_LIMITS=$limits
backend/.venv/bin/python -B -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port $port --workers 1 \
  > "$run_dir/logs/uvicorn.log" 2>&1 &
backend_pid=$!
trap 'kill $backend_pid 2>/dev/null || true' EXIT INT TERM
health=""
for _ in {1..80}; do
  health=$(curl -fsS "$url/v1/health" 2>/dev/null) && break
  sleep 0.25
done
[[ -n $health ]] || { print -u2 "backend did not start; see $run_dir/logs/uvicorn.log"; exit 1; }

godot_env=(FYP_WORLD_PROFILE=$profile FYP_TELEMETRY_DIR=$run_dir/telemetry FYP_BACKEND_URL=$url)
[[ $mode == r5-* ]] && godot_env+=(FYP_G1_SINGLE_CHECKPOINT=1)
godot_args=(--path "$repo")
[[ -n $scene ]] && godot_args+=("$scene")
godot_args+=(-- "--backend=$url")
(( hotkey )) && godot_args+=(--fyp-dev-hotkey=1)

{
  print "mode=$mode"; print "replay_script=${script#$repo/}"; print "world_profile=$profile"; print "backend=$url"
  print "evidence=${run_dir#$repo/}"; print "health=$health"
  print "godot=env ${godot_env[*]} $godot ${godot_args[*]}"
} | tee "$run_dir/session.txt"

# Refresh the local import cache (.godot/, gitignored) so new scripts and class_names are known.
"$godot" --headless --path "$repo" --import > "$run_dir/logs/import.log" 2>&1 || true
if (( check )); then
  env -u FYP_LLM_API_KEY "${godot_env[@]}" "$godot" --headless --quit-after 240 "${godot_args[@]}" \
    > "$run_dir/logs/smoke.log" 2>&1 || true
  if grep -q "SCRIPT ERROR" "$run_dir/logs/smoke.log"; then
    grep -A2 "SCRIPT ERROR" "$run_dir/logs/smoke.log" | head -20
    print -u2 "check failed: script errors in a headless start ($run_dir/logs/smoke.log)"; exit 1
  fi
  print "check only: backend healthy; headless start of the selected scene has no script errors; window not opened"
  exit 0
fi
env -u FYP_LLM_API_KEY "${godot_env[@]}" "$godot" "${godot_args[@]}" 2>&1 | tee "$run_dir/logs/godot.log"
