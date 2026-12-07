#!/bin/zsh
# IMP-702 real Single-Agent four-orb adventure launcher (macOS), goal_world_v1 only.
#
#   fyp/tests/imp702/start_single_agent_adventure.zsh [--bounded --max-calls N --max-cost-usd X]
#       [--profile ID] [--prompt V] [--max-sessions 1] [--max-input-tokens N] [--max-output-tokens N]
#       [--max-wall-clock-s S] [--opening-attempts N] [--port 8794]
#       [--authorize "NAME YYYY-MM-DD"] [--check] [--no-agent-hud]
#
# The top-left researcher status panel (what the agent is doing, what it proposed, committed or
# rejected and why) is on by default; --no-agent-hud hides it. It is display only.
#
# Without --authorize this is a dry run: FYP_LLM_API_KEY is removed and FYP_LLM_REAL_CALLS=0, so
# the real ModelClient blocks every call before sending (zero upstream calls, zero cost) while
# the rest of the chain runs. Only --authorize sets FYP_LLM_REAL_CALLS=1; it then requires
# FYP_LLM_API_KEY (shell export, or the gitignored repo-root .env) and explicit --profile and --prompt.
#
# The default adventure records usage without local call, cost or session budget caps.
# --bounded restores the research budget. --opening-attempts N also selects bounded mode.
# --max-output-tokens sets the provider response size, and --max-wall-clock-s sets the
# per-request timeout. --max-input-tokens is an optional bounded-mode budget.
#   --check   start the backend (always as a dry run), print health and the Godot command,
#             run a headless smoke start, then stop.
# Evidence: fyp/results/phase7/imp702/single-agent-adventure/<real|dry-run>-<UTC time>/.
unsetopt XTRACE VERBOSE
set -eu
setopt PIPE_FAIL

max_calls="" max_cost="" profile="" prompt="" max_sessions=1 max_input="" max_output="" max_wall="" port=8794 authorize="" check=0 agent_hud=1 opening_attempts="" bounded=0
while (( $# )); do
  case $1 in
    --bounded) bounded=1; shift ;;
    --max-calls) max_calls=$2; shift 2 ;;
    --max-cost-usd) max_cost=$2; shift 2 ;;
    --max-input-tokens) max_input=$2; shift 2 ;;
    --max-output-tokens) max_output=$2; shift 2 ;;
    --max-wall-clock-s) max_wall=$2; shift 2 ;;
    --profile) profile=$2; shift 2 ;;
    --prompt) prompt=$2; shift 2 ;;
    --opening-attempts) opening_attempts=$2; shift 2 ;;
    --max-sessions) max_sessions=$2; shift 2 ;;
    --port) port=$2; shift 2 ;;
    --authorize) authorize=$2; shift 2 ;;
    --check) check=1; shift ;;
    --no-agent-hud) agent_hud=0; shift ;;
    *) print -u2 "unknown option $1"; exit 2 ;;
  esac
done
positive_integer='^[1-9][0-9]*$'
if [[ -n $opening_attempts ]]; then
  [[ $opening_attempts =~ $positive_integer ]] || { print -u2 "opening attempts must be a positive integer"; exit 2; }
  bounded=1
fi
if (( bounded )); then
  [[ $max_calls =~ $positive_integer && -n $max_cost ]] || { print -u2 "--bounded requires --max-calls and --max-cost-usd"; exit 2; }
else
  max_output=${max_output:-8192}
fi

cd "${0:A:h:h:h:h}"
repo=$PWD
real=0
if [[ -n $authorize ]] && (( ! check )); then
  [[ -n $profile && -n $prompt ]] || { print -u2 "an authorised run needs explicit --profile and --prompt"; exit 2; }
  if [[ -z ${FYP_LLM_API_KEY:-} && -f .env ]]; then
    set -a
    source .env
    set +a
  fi
  [[ -n ${FYP_LLM_API_KEY:-} ]] || { print -u2 "an authorised run needs FYP_LLM_API_KEY (shell export or .env)"; exit 2; }
  real=1
fi
profile=${profile:-deepseek_flash_dev}
prompt=${prompt:-1.3}

godot=${GODOT_BIN:-/Applications/Godot.app/Contents/MacOS/Godot}
[[ -x $godot ]] || { print -u2 "Godot 4.3 not found at $godot (set GODOT_BIN)"; exit 1; }
[[ -x backend/.venv/bin/python ]] || { print -u2 "backend/.venv missing (see backend/README.md)"; exit 1; }
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
  print -u2 "port $port is in use; pass --port N"; exit 1
fi

kind=$( (( real )) && print real || print dry-run )
if (( check )); then
  run_dir=$(mktemp -d -t imp702_adventure_check)
else
  run_dir=$repo/fyp/results/phase7/imp702/single-agent-adventure/$kind-$(date -u +%Y%m%dT%H%M%SZ)
fi
url=http://127.0.0.1:$port

unset FYP_G1_REPLAY_SCRIPT FYP_G1_REPLAY_LIMITS
if (( real )); then
  export FYP_LLM_REAL_CALLS=1
else
  unset FYP_LLM_API_KEY
  export FYP_LLM_REAL_CALLS=0
fi
export WEB_CONCURRENCY=1 PYTHONDONTWRITEBYTECODE=1 FYP_G1_MODE=real FYP_G1_PROFILE=$profile FYP_G1_PROMPT_VERSION=$prompt \
  FYP_G1_OPENING_GATE=1 FYP_G1_UNCAPPED_ADVENTURE=$(( 1 - bounded )) FYP_G1_UNCAPPED_OPENING=$(( 1 - bounded )) FYP_G1_OPENING_MAX_ATTEMPTS=$opening_attempts FYP_G1_SESSION_MODE=adventure FYP_G1_SESSION_MAX_CALLS=$max_calls FYP_G1_SESSION_MAX_COST_USD=$max_cost \
  FYP_G1_SESSION_MAX_SESSIONS=$max_sessions FYP_G1_EVIDENCE_DIR=$run_dir/backend-audit
unset FYP_G1_SESSION_MAX_INPUT_TOKENS FYP_G1_SESSION_MAX_OUTPUT_TOKENS FYP_G1_SESSION_MAX_WALL_CLOCK_S
[[ -z $max_input ]] || export FYP_G1_SESSION_MAX_INPUT_TOKENS=$max_input
[[ -z $max_output ]] || export FYP_G1_SESSION_MAX_OUTPUT_TOKENS=$max_output
[[ -z $max_wall ]] || export FYP_G1_SESSION_MAX_WALL_CLOCK_S=$max_wall
# The backend builds its jobs lazily on the first checkpoint; validate the configuration now.
session_limits=$(cd backend && .venv/bin/python -B -c '
import os
from app.api.world_update import adventure_sessions
from app.services.adventure_session import adventure_per_call_limits
from app.services.single_agent import REAL_PROFILE_LIMITS, development_client
p = os.environ["FYP_G1_PROFILE"]
per_call = adventure_per_call_limits(REAL_PROFILE_LIMITS[p], development_client("real", p).profile.pricing)
s = adventure_sessions("real", p, os.environ["FYP_G1_PROMPT_VERSION"], per_call, None)
print({**s.limits.as_dict(), "per_call_max_input_tokens": per_call.max_input_tokens,
       "per_call_max_output_tokens": per_call.max_output_tokens, "per_call_max_wall_clock_s": per_call.max_wall_clock_s})' 2>&1) \
  || { print -u2 "invalid adventure configuration: ${session_limits##*$'\n'}"; exit 2; }
mkdir -p "$run_dir/logs"
print -r -- "$session_limits" > "$run_dir/session_limits.txt"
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

godot_env=(FYP_WORLD_PROFILE=goal_world_v1 FYP_TELEMETRY_DIR=$run_dir/telemetry FYP_BACKEND_URL=$url)
if (( agent_hud )); then
  godot_env+=(FYP_AGENT_HUD=1 "FYP_AGENT_HUD_TITLE=单一智能体 G1 · $profile · Prompt $prompt")
fi
godot_args=(--path "$repo" -- "--backend=$url")

{
  print "mode=single_agent_adventure"; print "kind=$kind"; print "authorised_by=${authorize:-none (dry run)}"
  print "world_profile=goal_world_v1"; print "g1_profile=$profile"; print "prompt_version=$prompt"
  if (( bounded )); then
    print "session_limits=max_calls=$max_calls max_cost_usd=$max_cost max_sessions=$max_sessions"
  else
    print "session_limits=accounting-only"
  fi
  print "model_request=output_tokens=${max_output:-profile-default} timeout_s=${max_wall:-profile-default}"
  print "real_calls_enabled=$FYP_LLM_REAL_CALLS"
  print "agent_status_hud=$agent_hud"
  if (( bounded )); then
    print "opening_attempts=${opening_attempts:-session-call-budget}"
  else
    print "opening_attempts=until-playable-or-cancelled"
  fi
  print "backend=$url"; print "evidence=${run_dir#$repo/}"; print "health=$health"
  print "godot=env ${godot_env[*]} $godot ${godot_args[*]}"
} | tee "$run_dir/session.txt"

"$godot" --headless --path "$repo" --import > "$run_dir/logs/import.log" 2>&1 || true
if (( check )); then
  env -u FYP_LLM_API_KEY "${godot_env[@]}" "$godot" --headless --quit-after 240 "${godot_args[@]}" \
    > "$run_dir/logs/smoke.log" 2>&1 || true
  if grep -q "SCRIPT ERROR" "$run_dir/logs/smoke.log"; then
    grep -A2 "SCRIPT ERROR" "$run_dir/logs/smoke.log" | head -20
    print -u2 "check failed: script errors in a headless start ($run_dir/logs/smoke.log)"; exit 1
  fi
  print "check only (dry run): backend healthy in real adventure mode with real calls disabled; headless start has no script errors"
  exit 0
fi
env -u FYP_LLM_API_KEY "${godot_env[@]}" "$godot" "${godot_args[@]}" 2>&1 | tee "$run_dir/logs/godot.log"
