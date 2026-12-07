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
    assert [i["id"] for i in reg["u_issues"]] == [f"U-{n:02d}" for n in range(1, 42)]
    assert not any((REPO_ROOT / "fyp" / "docs" / "phase6").glob("issue_tracker*"))
    assert [i["id"] for i in reg["u_issues"] if i["status"] == "Closed"] == ["U-11", "U-12", "U-13", "U-36"]
    for section in ("master_issues_linked_to_imp601", "master_issues_linked_to_imp602", "master_issues_linked_to_imp501"):
        if section in reg:
            assert all("Closed" not in mi["production_status"] for mi in reg[section])


def test_markdown_view_is_generated_from_json(tmp_path):
    r = subprocess.run(
        [sys.executable, str(BACKEND_ROOT / "scripts" / "render_issue_register.py"), "--check"],
        cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("OK:")


def test_u11_closed_with_real_s2_while_fixture17_stays_historical():
    u11 = u_issue("U-11")
    assert u11["status"] == "Closed"
    assert u11["problem"] == "Expected S2 Fixture Hash Mismatch"
    assert "IMP-501" in u11["main_task"]
    assert u11["imp501_progress"]
    assert "fixture" in u11["remaining"].lower() or "17" in u11["remaining"]


def test_u12_closed_only_with_round1_gap_and_v121_pass_evidence():
    u12 = u_issue("U-12")
    assert u12["status"] == "Closed"
    for field in ("valid_npc_prefabs", "allowed_condition_predicates", "allowed_effect_ops", "allowed_patch_ops"):
        assert field in u12["evidence"][0]
    assert "PARTIAL" in u12["evidence"][0]
    assert any("world_context PASS" in e for e in u12["evidence"])


def test_u13_closed_with_real_capabilities():
    u13 = u_issue("U-13")
    assert u13["status"] == "Closed"
    assert u13["imp501_progress"]
    assert any("capability_admission" in e for e in u13["evidence"])


def test_u10_stays_integration_tested_and_early_open_issues_unchanged():
    assert u_issue("U-10")["status"] == "Integration-tested"
    assert "Experiment Runner" in u_issue("U-10")["remaining"] or "IMP-1001" in u_issue("U-10")["remaining"]
    assert all(u_issue(f"U-{n:02d}")["status"] == "Open" for n in range(2, 9))


def test_imp501_closes_u11_u13_keeps_u19_open_and_records_mi():
    u01 = u_issue("U-01")
    assert u01["status"] == "Unit-tested" and u01["imp602_progress"]
    assert u_issue("U-19")["status"] == "Open" and u_issue("U-19")["imp501_progress"]
    assert all(u_issue(f"U-{n:02d}")["status"] == "Open" for n in (14, 15, 16, 17, 18, 19))
    reg = load_register()
    assert [mi["id"] for mi in reg["master_issues_linked_to_imp501"]] == ["MI-001", "MI-026"]
    assert [i["id"] for i in reg["u_issues"][:22] if i["status"] == "Closed"] == ["U-11", "U-12", "U-13"]


def test_imp602_acceptance_decisions_remain_recorded():
    register = load_register()
    assert [(d["id"], d["status"]) for d in register["open_decisions"]] == [("DEC-U10", "Open")]
    for issue_id in ("U-01", "U-18", "U-19"):
        assert u_issue(issue_id)["researcher_decision"].startswith("Researcher decision 2026-12-04")
    for n in range(13, 20):
        issue = u_issue(f"U-{n:02d}")
        assert issue["blocks_imp501"].startswith("No")
        if n in range(14, 18):
            assert issue["impact"] and issue["follow_up"]


def test_u11_fixture17_hash_evidence_is_current():
    evidence = u_issue("U-11")["evidence"]
    raw = FIXTURE_17.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == evidence["fixture_file_sha256"], "historical fixture 17 was modified"
    world = json.loads(raw)
    assert world["state_hash"] == evidence["recorded_state_hash"]
    assert compute_world_state_hash(world) == evidence["recomputed_state_hash"]
    assert evidence["recorded_state_hash"] != evidence["recomputed_state_hash"]


def test_imp702_results_keep_research_issues_open():
    statuses = {f"U-{n}": u_issue(f"U-{n}")["status"] for n in range(23, 42)}
    assert all(statuses.pop(i) == "Integration-tested" for i in ("U-24", "U-25", "U-26", "U-29", "U-34", "U-35", "U-37", "U-40"))
    assert statuses.pop("U-36") == "Closed"
    assert set(statuses.values()) == {"Open"}
    assert all(u_issue(f"U-{n}")["imp702_progress"] for n in range(23, 42))
    assert "Feedback round 2026-12-05:" in u_issue("U-32")["imp702_progress"]
    assert u_issue("U-32")["imp702_progress"].startswith("Registered at Gate G")
    assert all(u_issue(f"U-{n:02d}")["status"] == "Open" for n in (15, 16, 18, 19, 21, 22))
    assert u_issue("U-20")["status"] == "Unit-tested"


def test_first_real_victory_closes_u36_only_with_existing_evidence_and_no_gold_standard():
    u36 = u_issue("U-36")
    progress = u36["imp702_progress"]
    assert u36["status"] == "Closed" and "First real victory review 2026-12-05:" in progress
    assert "EXTERNAL_VERIFICATION_PENDING" in progress and "no completion rate is inferred" in progress
    for ref in u36["evidence"]:
        assert (REPO_ROOT / ref.split(" ")[0]).exists(), ref
    assert [(u_issue(i)["priority"], u_issue(i)["status"]) for i in ("U-37", "U-38", "U-39", "U-40", "U-41")] == \
        [("P1", "Integration-tested"), ("P2", "Open"), ("P2", "Open"),
         ("P1", "Integration-tested"), ("P2", "Open")]
    for i in ("U-40", "U-41"):
        for ref in u_issue(i)["evidence"]:
            assert (REPO_ROOT / ref.split(" ")[0]).exists(), ref
    review = REPO_ROOT / "fyp" / "results" / "phase7" / "imp702" / "first-real-victory-review"
    samples = json.loads((review / "ncc_dev_samples.json").read_text(encoding="utf-8"))
    assert samples["gold_standard_added"] == 0
    assert all(s["gold_standard"] is False and s["human_truth_review"] == "NOT_DONE" for s in samples["samples"])
