import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'fyp/tests/imp702'))
from app.llm.client import CancellationToken
from app.services.single_agent import REAL_LIMITS
from exit_experiment_backend import ARCHIVE, ExitPatch, TrialBaseline, TrialClient, cases, apply_exit_patch, sanctuary_paths


def test_patch_changes_only_the_reported_exit():
    case = cases()[0]
    patch = ExitPatch(op_id=case.op_id, exit_id=case.exit_id, x=2, y=3)
    result = apply_exit_patch(case, patch)
    original = json.loads(case.raw)
    expected = dict(original)
    for op in expected['operations']:
        if op['op_id'] == case.op_id:
            op['patch']['exits'][case.exit_id]['entry_coords'] = {'x': 2, 'y': 3}
    assert result == expected
    with pytest.raises(ValueError, match='outside'):
        apply_exit_patch(case, patch.model_copy(update={'op_id': 'other'}))


def test_only_paths_leaving_sanctuary_qualify():
    local = {'steps': [{'kind': 'npc', 'region': 'reg_sanctuary'}]}
    exit_path = {'steps': [{'kind': 'exit', 'region': 'reg_sanctuary', 'target': 'other'}]}
    assert sanctuary_paths([local, exit_path]) == [exit_path]


def test_paid_trial_replays_first_attempt_without_money_budget_and_preserves_legacy_patch():
    case = cases()[0]
    client = TrialClient(case, 'feedback_patch', live=False)
    # Exercise live prompts and contract conversion without using a live provider.
    client.live = True
    source = next(audit for path in (ARCHIVE / 'backend-audit/real').glob('*.json')
                  if (audit := json.loads(path.read_bytes())).get('opening_attempt') == case.attempt)
    context = source['world_context']
    limits = REAL_LIMITS.model_copy(update={'max_input_tokens': 60_000, 'max_output_tokens': 4096})
    baseline = TrialBaseline(client, limits)

    async def run():
        first = {}
        status, _, _ = await baseline.generate(context, CancellationToken(), first, require_opening=True)
        assert status == 'completed'
        assert first['budget']['limits']['max_cost'] is None
        assert first['model_call']['raw_text'] == case.raw
        # A mock costs no money and its equivalent offline run uses unpriced limits.
        baseline.limits = limits.model_copy(update={'max_cost': None})
        second = {}
        _, reason, envelope = await baseline.generate(dict(context, request_id='trial-retry'), CancellationToken(),
                                                     second, require_opening=True)
        assert reason == 'VALIDATED_UPDATE'
        assert envelope['opening_paths']
        assert second['model_call']['output_contract'] == 'ExitPatch'
        old = first['b0']['operations']
        new = second['b0']['operations']
        assert [op for op in old if op['op_id'] != case.op_id] == [op for op in new if op['op_id'] != case.op_id]

    asyncio.run(run())
