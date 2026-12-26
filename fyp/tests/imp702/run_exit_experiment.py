"""Paired G1 sanctuary exit experiment. Default: controlled offline verification."""

import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shlex
from statistics import median
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from run_imp702 import BACKEND, GOAL, HERE, ROOT, build_project, free_port, install_imp702, run_godot, validate_artefacts
from exit_experiment_backend import ARMS, LIVE_OUTPUT_TOKENS, LIVE_TIMEOUT_S, cases, compact

TRIAL_BUDGET_MS = 50_000


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def api_key():
    key = os.environ.get('FYP_LLM_API_KEY')
    if not key and (ROOT / '.env').is_file():
        for line in (ROOT / '.env').read_text().splitlines():
            if line.strip().startswith('FYP_LLM_API_KEY='):
                values = shlex.split(line.split('=', 1)[1], comments=True)
                key = values[0] if len(values) == 1 else None
                break
    if not key:
        raise SystemExit('Live experiment requires FYP_LLM_API_KEY.')
    return key


@contextmanager
def server(folder, case, arm, key):
    port = free_port()
    env = dict(os.environ, FYP_EXIT_CASE=str(case.attempt), FYP_EXIT_ARM=arm, FYP_EXIT_AUDIT=str(folder / 'audit'),
               FYP_LLM_REAL_CALLS='1' if key else '0', PYTHONDONTWRITEBYTECODE='1')
    env.pop('FYP_LLM_API_KEY', None)
    if key:
        env['FYP_LLM_API_KEY'] = key
    url = f'http://127.0.0.1:{port}'
    with (folder / 'backend.log').open('wb') as log:
        proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', '--app-dir', str(HERE),
                                 'exit_experiment_backend:make_app', '--factory', '--host', '127.0.0.1',
                                 '--port', str(port)], cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT, env=env)
        try:
            for _ in range(80):
                try:
                    with urlopen(url + '/v1/health', timeout=1):
                        break
                except OSError:
                    if proc.poll() is not None:
                        raise RuntimeError(f'backend exited; see {folder / "backend.log"}') from None
                    time.sleep(0.1)
            else:
                raise RuntimeError(f'backend did not start; see {folder / "backend.log"}')
            yield url
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def analyse(case, arm, folder, meta, live):
    row = {'case': case.attempt, 'arm': arm, 'historical_first_ms': case.historical_ms,
           'historical_s1_hash': case.archive_hash, 'fixture_sha256': hashlib.sha256(case.raw.encode()).hexdigest(),
           'success': False, 'outcome': 'HARNESS_TIMEOUT' if meta['killed'] == 'timeout' else 'HARNESS_ERROR'}
    raw_file = folder / 'trial_raw.json'
    if not raw_file.exists():
        return row
    raw = json.loads(raw_file.read_bytes())
    analyses = validate_artefacts(raw)
    write(folder / 'revalidation.json', analyses)
    events = raw['events']
    starts = [event for event in events if event['event'] == 'opening_attempt_started']
    done = [event for event in events if event['event'] == 'opening_attempt_finished']
    audits = {audit['request_id']: audit for file in (folder / 'audit').glob('*.json')
              if (audit := json.loads(file.read_bytes()))}
    row['attempts'] = []
    if starts:
        row['s1_hash'] = starts[0]['data']['base_state_hash']
    for event in done:
        data = event['data']
        audit = audits.get(data['request_id'], {})
        model = audit.get('model_call') or {}
        context = audit.get('world_context')
        if context and data['attempt'] == 1:
            row['input_sha256'] = hashlib.sha256(compact({k: v for k, v in context.items() if k != 'request_id'}).encode()).hexdigest()
        row['attempts'].append({'request_id': data['request_id'], 'client_ms': data['client_ms'],
                                'godot': data.get('code') or 'COMMITTED', 'backend': audit.get('termination_status'),
                                'error': model.get('error_class'), 'runtime_errors': data.get('errors', []),
                                'model': model.get('provider_metadata', {}), 'budget': audit.get('budget', {}),
                                'usage': [item.get('usage') for item in model.get('attempts', [])]})
    row['fixture_reproduced'] = bool(done and done[0]['data']['code'] == 'RUNTIME_INCOMPATIBLE'
                                      and any(case.exit_id in error and 'not a free cell' in error
                                              for error in done[0]['data'].get('errors', [])))
    row['runtime_ms'] = done[-1]['t_ms'] - starts[0]['t_ms'] if done else None
    if len(done) == 2:
        row['retry_to_terminal_ms'] = done[-1]['data']['client_ms']
        row['reconstructed_ms'] = done[-1]['t_ms'] - done[0]['t_ms'] + case.historical_ms
        release = next((event for event in events if event['event'] == 'player_control_released'), None)
        if release:
            row['reconstructed_to_control_ms'] = release['t_ms'] - done[0]['t_ms'] + case.historical_ms
    row['destination'] = raw['destination']
    row['outcome'] = 'FIXTURE_MISMATCH'
    if row['fixture_reproduced']:
        last = row['attempts'][-1]
        if raw['timed_out']:
            row['outcome'] = 'TRIAL_TIMEOUT'
        elif raw['playable_exit_committed'] and analyses and all(item['status'] == 'PASS' for item in analyses.values()):
            row['outcome'] = 'COMMITTED' if not live or row['reconstructed_ms'] <= TRIAL_BUDGET_MS else 'LATE_COMMIT'
        elif raw['playable_exit_committed']:
            row['outcome'] = 'S2_REVALIDATION_FAILED'
        else:
            row['outcome'] = last['error'] or last['godot']
    row['success'] = row['outcome'] == 'COMMITTED'
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--godot', default=os.environ.get('GODOT_BIN', '/Applications/Godot.app/Contents/MacOS/Godot'))
    parser.add_argument('--live', action='store_true', help='execute at most 12 paid model calls after offline verification')
    parser.add_argument('--case', type=int, choices=[1, 7, 8, 14], help='run one three-arm block')
    args = parser.parse_args()
    key = api_key() if args.live else None
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = {'mode': 'live_retries_with_archived_first_attempt' if args.live else 'offline_control',
              'max_attempts': 2, 'max_paid_calls_per_trial': 1, 'retry_timeout_s': LIVE_TIMEOUT_S,
              'trial_budget_ms': TRIAL_BUDGET_MS, 'max_output_tokens': LIVE_OUTPUT_TOKENS,
              'max_input_tokens_estimated': 60_000, 'per_call_reservation_cap_usd': 0.024 if args.live else None,
              'results': []}
    write(out / 'summary.json', report)
    with tempfile.TemporaryDirectory(prefix='fyp-exit-study-') as tmp:
        project, _ = build_project(Path(tmp))
        install_imp702(project)
        env = dict(os.environ, FYP_WORLD_PROFILE=GOAL, FYP_G1_MODE='experiment', FYP_G1_OPENING_GATE='1',
                   FYP_G1_OPENING_MAX_ATTEMPTS='2', FYP_G1_UNCAPPED_ADVENTURE='0', FYP_G1_UNCAPPED_OPENING='0',
                   FYP_G1_SESSION_MODE='', XDG_DATA_HOME=str(Path(tmp) / 'data'))
        env.pop('FYP_LLM_API_KEY', None)
        meta, _ = run_godot(args.godot, project, ['--headless', '--path', str(project), '--import'],
                            out / 'import.log', env, 180, kill_on_parse_error=False)
        if meta['exit'] != 0:
            raise SystemExit(f'Godot import failed: {out / "import.log"}')
        for index, case in enumerate(cases()):
            if args.case is not None and case.attempt != args.case:
                continue
            for arm in ARMS[index % 3:] + ARMS[:index % 3]:
                folder = out / f'case-{case.attempt:02}-{arm}'
                folder.mkdir()
                try:
                    with server(folder, case, arm, key) as url:
                        meta, _ = run_godot(args.godot, project, ['--headless', '--path', str(project),
                            'res://fyp_probe_imp702/g1_opening_probe.tscn', '--', f'--backend={url}',
                            f'--out={folder}', '--name=trial', '--variant=exit_experiment'], folder / 'godot.log',
                            dict(env, FYP_TELEMETRY_DIR=str(folder / 'telemetry')), 65)
                    row = analyse(case, arm, folder, meta, args.live)
                except RuntimeError as exc:
                    row = {'case': case.attempt, 'arm': arm, 'success': False, 'outcome': 'HARNESS_ERROR', 'detail': str(exc)}
                report['results'].append(row)
                write(out / 'summary.json', report)
                print(case.attempt, arm, row['outcome'], row.get('reconstructed_ms'), flush=True)
    report['pairing'] = {}
    for case in sorted({row['case'] for row in report['results']}):
        block = [row for row in report['results'] if row['case'] == case]
        inputs = {row.get('input_sha256') for row in block}
        report['pairing'][case] = len(block) == 3 and len(inputs) == 1 and None not in inputs and all(
            row.get('fixture_reproduced') for row in block)
    report['arms'] = {}
    for arm in ARMS:
        group = [row for row in report['results'] if row['arm'] == arm]
        values = [row['reconstructed_ms'] for row in group if row['success']]
        retry_rows = [row['attempts'][1] for row in group if len(row.get('attempts', [])) == 2]
        version = {(model.get('returned_model'), model.get('system_fingerprint')) for row in retry_rows
                   if (model := row['model'])}
        report['arms'][arm] = {'n': len(group), 'committed': len(values), 'outcomes': dict(Counter(row['outcome'] for row in group)),
                               'retry_model_versions': sorted(version, key=str),
                               'estimated_retry_cost_usd': sum(row['budget'].get('cost_used', 0) for row in retry_rows) if args.live else 0,
                               'successful_reconstructed_median_ms': median(values) if values and args.live else None,
                               'committed_by_ms': {str(t): sum(v <= t for v in values) for t in (15_000, 25_000, 50_000)} if args.live else None}
    write(out / 'summary.json', report)
    if not all(report['pairing'].values()) or any(row['outcome'].startswith('HARNESS_') for row in report['results']):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
