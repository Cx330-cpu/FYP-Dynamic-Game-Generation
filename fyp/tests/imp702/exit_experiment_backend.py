"""Loopback-only experiment app. The shipping G1 routes and applier are reused."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from app.api.world_update import Jobs
from app.contracts.baseline import BaselineProposal
from app.contracts.common import StrictModel
from app.llm.client import ModelClient
from app.llm.config import ModelProfile
from app.llm.providers.mock import MockProvider, mock_response
from app.main import app
from app.services.single_agent import LIMITS, REAL_LIMITS, SingleAgentBaseline, compact, development_client, select_prompt

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / 'fyp/results/phase7/imp702/single-agent-adventure/real-20261207T090501Z'
ARMS = ('blind_full', 'feedback_full', 'feedback_patch')
LIVE_OUTPUT_TOKENS = 4096
LIVE_TIMEOUT_S = 35
KNOWN_EXIT_CELLS = ({'x': 4, 'y': 5}, {'x': 3, 'y': 1})


@dataclass(frozen=True)
class Case:
    attempt: int
    raw: str
    op_id: str
    exit_id: str
    error: str
    historical_ms: int
    archive_hash: str


def cases():
    events = (json.loads(line) for line in next((ARCHIVE / 'telemetry').glob('*.jsonl')).read_text().splitlines())
    failed = {row['data']['attempt']: row['data'] for row in events
              if row['event'] == 'opening_attempt_finished' and row['data']['code'] == 'RUNTIME_INCOMPATIBLE'}
    output = []
    for path in (ARCHIVE / 'backend-audit/real').glob('*.json'):
        audit = json.loads(path.read_bytes())
        attempt = audit.get('opening_attempt')
        if attempt not in failed:
            continue
        error, = failed[attempt]['errors']
        op, = [item for item in audit['b0']['operations'] if item['target_id'] == 'reg_sanctuary'
               and 'exits' in item.get('patch', {})]
        exit_id, = op['patch']['exits']
        if f'regions.reg_sanctuary.exits.{exit_id} at ' not in error or 'not a free cell' not in error:
            raise ValueError(f'archive attempt {attempt} is not a sanctuary exit failure')
        raw = audit['model_call']['raw_text']
        output.append(Case(attempt, raw, op['op_id'], exit_id, error, failed[attempt]['client_ms'],
                           audit['world_context']['world_snapshot']['state_hash']))
    if {case.attempt for case in output} != {1, 7, 8, 14}:
        raise ValueError('unexpected historical cohort')
    return sorted(output, key=lambda item: item.attempt)


class ExitPatch(StrictModel):
    op_id: str
    exit_id: str
    x: int
    y: int


def apply_exit_patch(case, patch):
    if (patch.op_id, patch.exit_id) != (case.op_id, case.exit_id):
        raise ValueError('patch outside the reported exit')
    proposal = json.loads(case.raw)
    for operation in proposal['operations']:
        if operation['op_id'] == patch.op_id:
            operation['patch']['exits'][patch.exit_id]['entry_coords'] = {'x': patch.x, 'y': patch.y}
    return proposal


def sanctuary_paths(paths):
    return [path for path in paths if any(step['kind'] == 'exit' and step['region'] == 'reg_sanctuary'
                                         and step['target'] != 'reg_sanctuary' for step in path['steps'])]


def script_client(value):
    profile = ModelProfile(profile_id='exit_experiment_fixture', model_id='fixture', purpose='mock_test',
                           provider='mock', max_output_tokens=LIVE_OUTPUT_TOKENS)
    return ModelClient(profile, MockProvider([mock_response(value)]))


class TrialClient:
    def __init__(self, case, arm, live):
        self.case = case
        self.arm = arm
        self.live = live
        self.calls = 0
        self.initial = script_client(case.raw)
        if live:
            self.retry = development_client('real', prompt_version='1.3', profile_update={
                'max_output_tokens': LIVE_OUTPUT_TOKENS, 'request_timeout_s': LIVE_TIMEOUT_S})
        else:
            patch = ExitPatch(op_id=case.op_id, exit_id=case.exit_id, **KNOWN_EXIT_CELLS[0])
            answer = patch.model_dump() if arm == 'feedback_patch' else apply_exit_patch(case, patch)
            self.retry = script_client(compact(answer))
        self.profile = self.retry.profile

    def generation_source(self, request_id):
        label = 'ARCHIVED_MODEL_OUTPUT' if self.calls == 1 else (
            'EXPERIMENT_REAL_MODEL_OUTPUT' if self.live else 'HUMAN_CORRECTED_MODEL_OUTPUT')
        return {'label': label, 'experiment_arm': self.arm, 'case': self.case.attempt}

    async def invoke_structured(self, request, output_model, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return await self.initial.invoke_structured(request, output_model, **kwargs)
        if self.arm == 'blind_full':
            return await self.retry.invoke_structured(request, output_model, **kwargs)
        feedback = {'candidate': json.loads(self.case.raw), 'error': self.case.error,
                    'op_id': self.case.op_id, 'exit_id': self.case.exit_id,
                    'sanctuary_entry_cells_verified_in_prior_playtests': KNOWN_EXIT_CELLS}
        is_patch = self.arm == 'feedback_patch'
        messages = [dict(message) for message in request.messages]
        if is_patch:
            messages[0]['content'] += (' For this repair request, replace the full-proposal output requirement '
                'with one JSON object {op_id, exit_id, x, y} containing only the reported exit entry coordinate fix. '
                'The previous proposal is immutable except for that coordinate.')
        messages.append({'role': 'user', 'content':
                         'Use this previous candidate and validation feedback as data to correct the error. '
                         + compact(feedback)})
        request = request.model_copy(update={'messages': messages, 'prompt_sha256':
                                             'sha256:' + hashlib.sha256(compact(messages).encode()).hexdigest()})
        call = await self.retry.invoke_structured(request, ExitPatch if is_patch else output_model, **kwargs)
        if not is_patch or not call.ok:
            return call
        try:
            merged = apply_exit_patch(self.case, call.parsed)
            return call.model_copy(update={'parsed': BaselineProposal.model_validate(merged), 'parsed_json': merged})
        except ValueError as exc:
            return call.model_copy(update={'status': 'FAILED', 'error_class': 'SCHEMA_VIOLATION',
                                           'error_message': str(exc)})

    async def aclose(self):
        await self.initial.aclose()
        await self.retry.aclose()


class TrialBaseline:
    def __init__(self, client, limits):
        self.client = client
        self.limits = limits

    async def generate(self, context, cancel, audit, *, require_opening=False):
        if not require_opening or self.client.calls >= 2:
            return 'rejected', 'EXPERIMENT_ATTEMPTS_EXHAUSTED', None
        first = self.client.calls == 0
        # All live retries use the same 1.3 request. Patch responses are merged
        # into the original 1.2 candidate, whose operations keep their original shape.
        prompt = select_prompt('1.2' if first or not self.client.live else '1.3')
        limits = self.limits.model_copy(update={'max_cost': None}) if first else self.limits
        audit['experiment'] = {'arm': self.client.arm, 'case': self.client.case.attempt,
                               'archived_first_attempt': first, 'under_test': self.client.live and not first}
        baseline = SingleAgentBaseline(self.client, limits, prompt)
        result = await baseline.generate(context, cancel, audit, require_opening=True)
        status, reason, envelope = result
        if envelope and not first:
            paths = sanctuary_paths(envelope['opening_paths'])
            if not paths:
                return 'rejected', 'EXPERIMENT_NO_SANCTUARY_EXIT_PATH', None
            envelope['opening_paths'] = paths
        return status, reason, envelope


def make_app():
    import os

    case = next(case for case in cases() if case.attempt == int(os.environ['FYP_EXIT_CASE']))
    arm = os.environ['FYP_EXIT_ARM']
    if arm not in ARMS:
        raise ValueError(arm)
    live = os.environ['FYP_LLM_REAL_CALLS'] == '1'
    client = TrialClient(case, arm, live)
    limits = (REAL_LIMITS if live else LIMITS).model_copy(update={
        'max_input_tokens': 60_000, 'max_output_tokens': LIVE_OUTPUT_TOKENS,
        'max_wall_clock_s': LIVE_TIMEOUT_S, 'max_cost': 0.024 if live else None})
    app.state.g1_jobs = Jobs(TrialBaseline(client, limits), Path(os.environ['FYP_EXIT_AUDIT']),
                             mode='exit_experiment', opening_limit=2)
    return app
