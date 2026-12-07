#!/bin/zsh
# Start the single-worker backend for the separately authorized round-5 manual quest session (PROMPT v1.2).
unsetopt XTRACE VERBOSE
set -eu
setopt PIPE_FAIL
if [[ $# != 1 || $1 != --authorized-once ]]; then
  print -u2 'Requires explicit researcher approval for one Pro request with PROMPT v1.2, then --authorized-once.'
  exit 2
fi
cd "${0:A:h:h:h:h}"
# Load repo-root .env if present (gitignored). Shell export still wins.
if [[ -z ${FYP_LLM_API_KEY:-} && -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
run_dir=fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live
if [[ -e $run_dir ]]; then
  print -u2 'This round-5 directory already exists. Inspect its evidence before any new authorization.'
  exit 1
fi
if [[ -z ${FYP_LLM_API_KEY:-} ]]; then
  [[ -t 0 ]] || { print -u2 'Enter the key in an interactive local terminal.'; exit 1; }
  read -rs 'FYP_LLM_API_KEY?DeepSeek API key (hidden): ' || exit 1
  print
fi
[[ -n ${FYP_LLM_API_KEY//[[:space:]]/} ]] || exit 1
umask 077
# mkdir is the single-launch lock: a second launch stops at the existence check above.
mkdir -p "${run_dir:h}"
mkdir "$run_dir" || exit 1
export FYP_LLM_API_KEY FYP_G1_MODE=real FYP_G1_PROFILE=deepseek_pro_integration_diagnostic FYP_G1_PROMPT_VERSION=1.2
export FYP_LLM_REAL_CALLS=1 WEB_CONCURRENCY=1 FYP_G1_EVIDENCE_DIR="$PWD/$run_dir/requests"
backend/.venv/bin/python -B -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8785 --workers 1 \
  2>&1 | tee "$run_dir/uvicorn.log"
