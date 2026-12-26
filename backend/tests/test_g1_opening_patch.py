import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'fyp/tests/imp702'))
from live_opening_patch import OpeningPatch, compile_opening, merge_patch


def test_opening_patch_preserves_other_fields_and_uses_fixed_geometry():
    draft = merge_patch({}, OpeningPatch(name='风蚀回廊', description='沙尘吹过石柱',
                                        guard_label='巡守者', exit_slot='hall', orb='wind'))
    repaired = merge_patch(draft, OpeningPatch(exit_slot='door'))
    assert draft['exit_slot'] == 'hall'
    assert repaired == dict(draft, exit_slot='door')
    proposal = compile_opening(repaired)
    region, entry, encounter = proposal.operations
    assert region.patch['spatial_layout'] == {'layout_template': 'open_chamber'}
    assert entry.patch['exits']['exit_g1_opening']['entry_coords'] == {'x': 3, 'y': 1}
    assert encounter.patch['loot_table'] == ['item_orb_wind']


def test_opening_patch_rejects_raw_coordinates_and_requires_a_complete_draft():
    with pytest.raises(ValueError):
        OpeningPatch.model_validate({'exit_slot': 'hall', 'entry_coords': {'x': 6, 'y': 3}})
    with pytest.raises(ValueError, match='缺少'):
        compile_opening({'name': '回廊'})
