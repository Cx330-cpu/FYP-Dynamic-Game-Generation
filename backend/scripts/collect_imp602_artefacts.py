"""
Collect the IMP-602 verification artefacts into fyp/results/phase6/imp602/.

Runs the backend test suite (JUnit XML) on every given interpreter and the existing check scripts,
then writes the named artefacts by aggregating outputs that already exist:

- demo_a_real_context/, demo_b_synthetic/, demo_c_model_client_mock/ (from run_imp602_demos.py; run it first)
- real_smoke/ (from llm_smoke_test.py; real DeepSeek development run, or a BLOCKED record)
- real_semantic_v2/ (from semantic_prompt_v2_check.py; the single authorised U-18 prompt-v2 request)

Nothing here calls a model or fabricates results: every value is copied from a file or a command
that was just executed, and each artefact names its source and label.

    python backend/scripts/collect_imp602_artefacts.py [--python backend/.venv/bin/python --python backend/.venv314/bin/python]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import _bootstrap

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
OUT = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602"
SCRIPTS = _bootstrap.BACKEND_ROOT / "scripts"
GODOT_EXPORT = REPO_ROOT / "fyp" / "results" / "phase4" / "imp401"


def _load(rel: str) -> Optional[Any]:
    p = OUT / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _dump(name: str, data: Any) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_pytest(python: str) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "junit.xml"
        cmd = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}"]
        proc = subprocess.run(cmd, cwd=_bootstrap.BACKEND_ROOT, capture_output=True, text=True, timeout=900)
        version = subprocess.run([python, "-c", "import platform;print(platform.python_version())"], capture_output=True, text=True).stdout.strip()
        cases: Dict[str, Dict[str, str]] = defaultdict(dict)
        totals = {"tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0}
        if xml.exists():
            for tc in ET.parse(xml).getroot().iter("testcase"):
                module = tc.get("classname", "").split(".")[-1]
                outcome = "passed"
                if tc.find("failure") is not None:
                    outcome = "failed"
                elif tc.find("error") is not None:
                    outcome = "errors"
                elif tc.find("skipped") is not None:
                    outcome = "skipped"
                cases[module][tc.get("name", "")] = outcome
                totals["tests"] += 1
                totals[outcome] += 1
    shown = str(Path(python).relative_to(REPO_ROOT)) if Path(python).is_relative_to(REPO_ROOT) else Path(python).name
    return {"python": version, "interpreter": shown, "command": " ".join(["python", "-m", "pytest", "-q"]) + "  (cwd backend/)",
            "exit_code": proc.returncode, "totals": totals, "summary_line": proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "",
            "cases": dict(cases)}


def run_checks(python: str) -> List[Dict[str, Any]]:
    checks = [
        ["export_schemas.py", "--check"],
        ["generate_hash_vectors.py", "--check"],
        ["generate_godot_boundary_vectors.py", "--check"],
        ["run_integration_check.py"],
        ["render_issue_register.py", "--check"],
    ]
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        godot = ["validate_godot_export.py", "--s0", str(GODOT_EXPORT / "actual_world_s0.json"),
                 "--observation", str(GODOT_EXPORT / "actual_player_observation.json"), "--s1", str(GODOT_EXPORT / "actual_world_s1.json"),
                 "--context", str(GODOT_EXPORT / "actual_world_context.json"), "--out", str(Path(tmp) / "godot_export_validation.json")]
        for args in checks + [godot]:
            proc = subprocess.run([python, str(SCRIPTS / args[0]), *args[1:]], cwd=REPO_ROOT, capture_output=True, text=True, timeout=600)
            lines = (proc.stdout + proc.stderr).strip().splitlines()
            shown = [a if not a.startswith(str(REPO_ROOT)) else str(Path(a).relative_to(REPO_ROOT)) for a in args]
            if args[0] == "validate_godot_export.py":
                shown[-1] = "<temporary file>"
            last = (lines[-1] if lines else "").replace(str(REPO_ROOT) + "/", "")
            out.append({"command": "python backend/scripts/" + " ".join(shown), "exit_code": proc.returncode, "last_line": last})
    return out


def _suite(runs: List[Dict[str, Any]], *modules: str) -> Dict[str, Any]:
    first = runs[0]
    selected = {m: first["cases"].get(m, {}) for m in modules}
    counts = defaultdict(int)
    for cases in selected.values():
        for outcome in cases.values():
            counts[outcome] += 1
    return {"python": first["python"], "counts": dict(counts), "cases": selected}


def _rows(summary: Optional[Dict[str, Any]], names: List[str]) -> List[Dict[str, Any]]:
    if not summary:
        return []
    return [r for r in summary.get("cases", []) if r.get("case") in names]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--python", action="append", default=None, help="interpreter(s) to run pytest with (default: current)")
    args = parser.parse_args()
    pythons = [str(Path(p).absolute()) for p in (args.python or [sys.executable])]
    runs = [run_pytest(p) for p in pythons]
    checks = run_checks(pythons[0])
    a_sum, b_sum, c_sum = _load("demo_a_real_context/summary.json"), _load("demo_b_synthetic/summary.json"), _load("demo_c_model_client_mock/summary.json")
    real_sum = _load("real_smoke/summary.json")
    blocked = _load("real_smoke/blocked_record.json")
    stamp = {"task": "IMP-602", "collected_at_utc": _now(), "collector": "python backend/scripts/collect_imp602_artefacts.py"}

    _dump("regression_results.json", {**stamp, "label": "ACTUAL_COMMAND_RESULTS", "pytest": [{k: v for k, v in r.items() if k != "cases"} for r in runs],
                                      "per_module": {m: len(c) for m, c in sorted(runs[0]["cases"].items())}, "check_scripts": checks})
    _dump("real_world_context_validation.json", {
        **stamp, "label": "REAL_GODOT_EXPORTED_CONTEXT", "source": "fyp/results/phase4/imp401/actual_world_context.json",
        "demo_a": a_sum, "tests": _suite(runs, "test_imp602_real_world_context"),
        "godot_export_validation": next(c for c in checks if "validate_godot_export" in c["command"])})
    det_cases = ["b1_legal_cross_domain", "b2_dangling_reference", "b3_illegal_domain_field", "b4_player_fact_rewrite",
                 "b4b_player_hp_rewrite", "b8_candidate_failure_s1_preserved"]
    _dump("deterministic_validation_results.json", {
        **stamp, "label": "SYNTHETIC_VALIDATION_FIXTURE", "capability_profile": "SYNTHETIC_TEST_CAPABILITIES (labelled; real capabilities reject every effective change)",
        "demo_cases": _rows(b_sum, det_cases),
        "tests": _suite(runs, "test_imp602_validator_structural", "test_imp602_rules", "test_imp602_raw_json")})
    fn_cases = ["b5_lock_key_deadlock", "b6_legal_alternative_path", "b7_functional_budget_exhausted"]
    _dump("functional_validation_results.json", {
        **stamp, "label": "SYNTHETIC_VALIDATION_FIXTURE", "scope": "symbolic reachability over the modelled primitives; not full gameplay playability",
        "demo_cases": _rows(b_sum, fn_cases),
        "demo_functional_details": {n: (_load(f"demo_b_synthetic/{n}.json") or {}).get("functional") for n in fn_cases},
        "tests": _suite(runs, "test_imp602_functional")})
    examples = {}
    for n in ("b2_dangling_reference", "b4_player_fact_rewrite", "b5_lock_key_deadlock"):
        doc = _load(f"demo_b_synthetic/{n}.json") or {}
        examples[n] = {"validation_report": doc.get("validation_report"), "conflict_traces": doc.get("conflict_traces")}
    _dump("conflict_report_examples.json", {**stamp, "label": "SYNTHETIC_VALIDATION_FIXTURE", "contract": "ValidationReport / ConflictRecord v1.2.1",
                                            "examples": examples, "tests": _suite(runs, "test_imp602_validation_report")})
    _dump("model_client_mock_results.json", {**stamp, "label": "MOCK_MODEL_CALL", "note": "scripted MockProvider and in-process HTTP transport; no network",
                                             "demo_c": c_sum, "tests": _suite(runs, "test_imp602_model_client", "test_imp602_openai_adapter", "test_imp602_redaction")})
    _dump("resource_budget_results.json", {
        **stamp, "label": "MOCK_MODEL_CALL (tests, demo c7) + REAL_MODEL_CALL (real smoke budget snapshot)",
        "tests": _suite(runs, "test_imp602_budget_accounting", "test_imp602_fairness"),
        "demo_c7": _rows(c_sum, ["c7_budget_exhausted"]),
        "real_smoke_budget": {"hard_limits": (real_sum or {}).get("hard_limits"), "snapshot": (real_sum or {}).get("budget_snapshot"),
                              "ledger_totals": (real_sum or {}).get("ledger_totals")} if real_sum else {"status": "NOT_RUN", "blocked_record": blocked}})
    real_struct = {}
    for k in ("A", "B", "C"):
        doc = _load(f"real_smoke/smoke_{k}.json")
        if doc:
            res = doc["result"]
            real_struct[k] = {"status": res["status"], "error_class": res["error_class"], "raw_text": res["raw_text"], "parsed_json": res["parsed_json"],
                              "contract": res["output_contract"], "schema_adaptation": res["schema_adaptation"],
                              "checks": doc.get("type_checks") or doc.get("fact_checks")}
    v2 = _load("real_semantic_v2/semantic_v2_result.json")
    v2_sum = _load("real_semantic_v2/summary.json")
    sem = _load("real_smoke/smoke_semantic.json")
    if sem:
        call = sem["semantic"]["call"]
        real_struct["SEMANTIC"] = {"status": call["status"], "raw_text": call["raw_text"], "parsed_json": call["parsed_json"],
                                   "contract": call["output_contract"], "semantic_status": sem["semantic_status"],
                                   "evidence_checks": sem["semantic"]["evidence_checks"]}
    if v2:
        call = v2["semantic"]["call"]
        real_struct["SEMANTIC_PROMPT_V2"] = {"status": call["status"], "raw_text": call["raw_text"], "parsed_json": call["parsed_json"],
                                             "contract": call["output_contract"], "semantic_status": v2["semantic_status"],
                                             "evidence_checks": v2["semantic"]["evidence_checks"]}
    _dump("structured_output_results.json", {
        **stamp, "label": "MOCK_MODEL_CALL (c1-c4, tests) + REAL_MODEL_CALL (real smoke)",
        "mock_cases": _rows(c_sum, ["c1_success", "c2_schema_violation", "c3_duplicate_key", "c4_truncated"]),
        "tests": _suite(runs, "test_imp602_raw_json", "test_imp602_model_client"),
        "real": real_struct or {"status": "NOT_RUN", "blocked_record": blocked}})
    _dump("semantic_validation_results.json", {
        **stamp, "label": "MOCK_SEMANTIC (c8, tests) + REAL_LLM_SEMANTIC (development model, synthetic fixture)",
        "mock_c8": {k: (_load("demo_c_model_client_mock/c8_semantic_validation_mock.json") or {}).get(k)
                    for k in ("label", "overall_valid", "validation_report", "semantic")},
        "real": {k: sem.get(k) for k in ("label", "case", "overall_valid", "semantic_status", "validation_mode", "semantic")} if sem else {"status": "NOT_RUN"},
        "offline_replay": _load("real_smoke/offline_replay_semantic_evidence.json"),
        "real_prompt_v2": {"source": "real_semantic_v2/", "input_identity": v2.get("input_identity"), "overall_valid": v2.get("overall_valid"),
                           "semantic_status": v2.get("semantic_status"), "analysis": v2.get("analysis"),
                           "validation_report": v2.get("validation_report")} if v2 else {"status": "NOT_RUN"},
        "tests": _suite(runs, "test_imp602_semantic")})
    if real_sum:
        _dump("real_model_smoke_test.json", {**stamp, "label": "REAL_MODEL_CALL", "source": "real_smoke/summary.json",
                                             **{k: real_sum[k] for k in ("mode", "recorded_at_utc", "profile", "sdk", "python", "contract_version", "hard_limits",
                                                                         "per_call_output_cap", "output_ceilings", "provider_docs", "results",
                                                                         "model_snapshot_confirmed", "cost_note", "note")}})
        ledger = [json.loads(line) for line in (OUT / "real_smoke" / "usage_ledger.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        _dump("real_model_usage.json", {**stamp, "label": "REAL_MODEL_CALL", "source": "real_smoke/usage_ledger.jsonl",
                                        "calls": [{k: r.get(k) for k in ("stage", "attempt_kind", "status", "finish_reason", "requested_model", "returned_model",
                                                                         "system_fingerprint", "usage", "cost", "timings", "started_at_utc", "effective_params")}
                                                  for r in ledger],
                                        "totals": real_sum["ledger_totals"], "budget_snapshot": real_sum["budget_snapshot"],
                                        "u18_prompt_v2_check": {k: v2_sum.get(k) for k in ("recorded_at_utc", "limits", "retry_override", "budget_snapshot",
                                                                                           "ledger_totals")} if v2_sum else {"status": "NOT_RUN"},
                                        "all_real_requests": (real_sum["ledger_totals"]["requests_sent"]
                                                              + ((v2_sum or {}).get("ledger_totals") or {}).get("requests_sent", 0))})
        _dump("real_model_structured_output.json", {**stamp, "label": "REAL_MODEL_CALL", "outputs": real_struct})
    named = sorted(p for p in OUT.glob("*.json") if p.name != "manifest.json")
    raw_real = sorted(p for d in ("real_smoke", "real_semantic_v2") for p in (OUT / d).rglob("*") if p.is_file())
    _dump("artefact_index.json", {**stamp, "files": [{"path": p.name, "sha256": _sha(p)} for p in named if p.name != "artefact_index.json"],
                                  "raw_real_call_records": [{"path": str(p.relative_to(OUT)), "sha256": _sha(p)} for p in raw_real]})
    print(json.dumps({"pytest": [{"python": r["python"], "exit": r["exit_code"], **r["totals"]} for r in runs],
                      "checks": [(c["command"].split()[1].split("/")[-1], c["exit_code"]) for c in checks],
                      "written": [p.name for p in named]}, indent=1))
    return 0 if all(r["exit_code"] == 0 for r in runs) and all(c["exit_code"] == 0 for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
