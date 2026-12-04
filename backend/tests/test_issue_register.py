"""The global development issue register is the single source and its Markdown view is generated."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys

from app.core.hashing import compute_world_state_hash

from .conftest import BACKEND_ROOT, REPO_ROOT, TASK310_DIR

REGISTER = REPO_ROOT / "fyp" / "docs" / "development_issue_register.json"
FIXTURE_17 = TASK310_DIR / "examples" / "end_to_end_success" / "17_expected_s2_world_snapshot.json"


def load_register():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def u_issue(issue_id):
    return next(i for i in load_register()["u_issues"] if i["id"] == issue_id)


def test_register_is_the_single_authoritative_list():
    reg = load_register()
    assert reg["authoritative"] is True
    assert [i["id"] for i in reg["u_issues"]] == [f"U-{n:02d}" for n in range(1, 20)]
    assert not any((REPO_ROOT / "fyp" / "docs" / "phase6").glob("issue_tracker*"))
    assert [i["id"] for i in reg["u_issues"] if i["status"] == "Closed"] == ["U-12"]
    for section in ("master_issues_linked_to_imp601", "master_issues_linked_to_imp602"):
        assert all("Closed" not in mi["production_status"] for mi in reg[section])


def test_markdown_view_is_generated_from_json(tmp_path):
    r = subprocess.run(
        [sys.executable, str(BACKEND_ROOT / "scripts" / "render_issue_register.py"), "--check"],
        cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("OK:")


def test_u11_entry_fields():
    u11 = u_issue("U-11")
    assert (u11["priority"], u11["problem"], u11["status"], u11["main_task"]) == (
        "P1", "Expected S2 Fixture Hash Mismatch", "Open", "IMP-401",
    )


def test_u12_closed_only_with_round1_gap_and_v121_pass_evidence():
    u12 = u_issue("U-12")
    assert u12["status"] == "Closed"
    for field in ("valid_npc_prefabs", "allowed_condition_predicates", "allowed_effect_ops", "allowed_patch_ops"):
        assert field in u12["evidence"][0]
    assert "PARTIAL" in u12["evidence"][0]
    assert any("world_context PASS" in e for e in u12["evidence"])


def test_u10_u11_stay_open_pending_their_owning_tasks():
    assert u_issue("U-10")["status"] == "Integration-tested"
    assert "Experiment Runner" in u_issue("U-10")["remaining"]
    assert u_issue("U-11")["status"] == "Open"
    assert all(u_issue(f"U-{n:02d}")["status"] == "Open" for n in range(2, 9))


def test_imp602_raises_u01_without_closing_it_and_keeps_new_issues_open():
    u01 = u_issue("U-01")
    assert u01["status"] == "Unit-tested" and u01["imp602_progress"] and "U-13" in u01["remaining"]
    assert all(u_issue(f"U-{n:02d}")["status"] == "Open" for n in range(13, 20))
    assert [mi["id"] for mi in load_register()["master_issues_linked_to_imp602"]] == ["MI-001", "MI-002", "MI-005", "MI-013"]


def test_imp602_acceptance_decisions_are_recorded_and_nothing_new_is_closed():
    register = load_register()
    assert [(d["id"], d["status"]) for d in register["open_decisions"]] == [("DEC-U10", "Open")]
    for issue_id in ("U-01", "U-18", "U-19"):
        assert u_issue(issue_id)["researcher_decision"].startswith("Researcher decision 2026-12-04")
    for n in range(13, 20):
        issue = u_issue(f"U-{n:02d}")
        assert issue["blocks_imp501"].startswith("No")
        if n in range(13, 18):
            assert issue["impact"] and issue["follow_up"]
    assert [i["id"] for i in register["u_issues"] if i["status"] == "Closed"] == ["U-12"]


def test_u11_fixture17_hash_evidence_is_current():
    evidence = u_issue("U-11")["evidence"]
    raw = FIXTURE_17.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == evidence["fixture_file_sha256"], "historical fixture 17 was modified"
    world = json.loads(raw)
    assert world["state_hash"] == evidence["recorded_state_hash"]
    assert compute_world_state_hash(world) == evidence["recomputed_state_hash"]
    assert evidence["recorded_state_hash"] != evidence["recomputed_state_hash"]
