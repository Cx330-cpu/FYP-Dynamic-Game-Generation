"""Evidence review of a real Single-Agent adventure session that reached victory (IMP-702, U-36). Offline, no LLM.

    backend/.venv/bin/python fyp/tests/imp702/analyse_real_victory.py SESSION [--out DIR]
    backend/.venv/bin/python fyp/tests/imp702/analyse_real_victory.py SESSION --verify [--out DIR]

Reads the session directory only (session.txt, session_limits.txt, telemetry, backend audits, session ledger) and
writes separate review products to DIR (default fyp/results/phase7/imp702/first-real-victory-review/):

  archive_manifest.json  every raw file with size and SHA-256, the run identity (configuration, prompt and Validator
                         versions, model, ledger) and the source files of the game environment at review time;
                         --verify re-hashes the raw files against it and changes nothing;
  victory_analysis.json  committed updates (S1 -> S2 field changes, change classes, later player interaction),
                         failed candidates (with an offline counterfactual for blocking findings that name their
                         operations/adjustments, never committed), content diversity, checkpoint concurrency,
                         resource accounting and the descriptive B1 comparison;
  ncc_dev_samples.json   development diagnostic samples; never Gold Standard without independent human truth.

Change classes are rule-based on the field that changed (see CHANGE_RULES); the report interprets them.
"""
import argparse
import collections
import copy
import datetime
import hashlib
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "backend"))
R = ROOT / "fyp/results/phase7/imp702"
DEFAULT_OUT = R / "first-real-victory-review"
B1_ANALYSIS = R / "manual-playtest/analysis/manual_playtest_analysis.json"
B1_RESULTS = R / "human-control-full-adventure/b1_full_adventure_results.json"
RULESET_REPLAY = R / "objective-rule/historical_replay.json"
ENVIRONMENT_SOURCES = [
    "project.godot", "Scripts/World/world_profiles.gd", "Scripts/World/world_registry.gd",
    "Scripts/World/checkpoint_policy.gd", "Scripts/World/generated_checkpoint.gd", "Scripts/World/checkpoint_client.gd",
    "Scripts/World/session_telemetry.gd", "Scripts/World/goal_objective.gd", "Scripts/World/atomic_patch_applier.gd",
    "Scripts/Runtime/content_runtime.gd", "Scripts/Runtime/dynamic_exit.gd", "Scripts/Runtime/region_builder.gd",
    "backend/app/api/world_update.py", "backend/app/services/single_agent.py", "backend/app/services/adventure_session.py",
    "backend/app/services/validator.py", "backend/app/services/validation_rules.py",
    "backend/app/services/functional_validation.py", "backend/app/llm/prompts.py", "backend/app/llm/budget.py",
    "backend/app/core/version.py", "backend/config/llm_profiles.json"]
MECHANICAL, VISIBLE, HIDDEN, EVENT, NOOP, ENTITY = ("MECHANICAL", "PLAYER_VISIBLE_TEXT", "NOT_RENDERED_TEXT",
                                                   "NARRATIVE_EVENT", "NO_EFFECTIVE_CHANGE", "INTERACTIVE_ENTITY")
CHANGE_RULES = {
    MECHANICAL: "changes what the runtime builds or executes (exits, geometry, encounters, loot, quest objectives/rewards, "
                "dialogue/event conditions and effects, NPC placement or active dialogue, a referenced POI)",
    VISIBLE: "text the player can read in the game (dialogue text and choices without effects, quest tracker text, NPC name)",
    HIDDEN: "stored but not rendered by the runtime (region description/name, unreferenced POI labels and coordinates, NPC "
            "personality/goals/role/faction/relationships, world-event title and description)",
    EVENT: "a world event without effects: it fires and is written to the history, nothing else changes",
    NOOP: "the value equals S1",
    ENTITY: "a new talkable NPC (a new interaction, no change to progression requirements)"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load(session):
    info = dict(line.split("=", 1) for line in (session / "session.txt").read_text(encoding="utf-8").splitlines() if "=" in line)
    telemetry = [json.loads(line) for p in sorted((session / "telemetry").glob("*.jsonl")) for line in p.open(encoding="utf-8")]
    audits = []
    for p in sorted((session / "backend-audit").rglob("*.json")):
        if p.parent.name != "sessions":
            a = json.loads(p.read_bytes())
            a["_path"] = str(p.relative_to(ROOT))
            a["_v"] = a["world_context"]["world_snapshot"]["world_version"]
            audits.append(a)
    audits.sort(key=lambda a: a["_v"])
    ledger = [json.loads(p.read_bytes()) for p in sorted((session / "backend-audit").rglob("sessions/*.json"))]
    return info, telemetry, audits, ledger


def session_start_utc(session):
    m = re.search(r"(\d{8}T\d{6}Z)$", session.name)
    return datetime.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.timezone.utc) if m else None


# --- 1. archive manifest -------------------------------------------------------------------------------------------

def raw_files(session):
    return {p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size, "sha256": sha256(p.read_bytes())}
            for p in sorted(session.rglob("*")) if p.is_file() and p.name != ".DS_Store"}


def git(*args):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def archive_manifest(session, info, telemetry, audits, ledger):
    start = session_start_utc(session)
    replay = json.loads(RULESET_REPLAY.read_text(encoding="utf-8"))
    imp702_1 = sorted({r["rule_set_imp702_1"]["config_fingerprint"] for r in replay["rows"]})
    fingerprints = sorted({(a.get("validation") or {}).get("config_fingerprint") for a in audits} - {None})
    env = []
    for rel in ENVIRONMENT_SOURCES:
        p = ROOT / rel
        mtime = datetime.datetime.fromtimestamp(p.stat().st_mtime, datetime.timezone.utc)
        row = {"path": rel, "sha256": sha256(p.read_bytes()), "mtime_utc": mtime.isoformat(timespec="seconds"),
               "unchanged_since_session_start": bool(start and mtime < start)}
        if not row["unchanged_since_session_start"]:
            row["post_session_diff_vs_head"] = (git("diff", "--unified=0", "--", rel) or "")[:2000]
        env.append(row)
    derived = [p for p in sorted(session.parent.glob(session.name + "-*")) if p.is_file()]
    first = audits[0]
    return {
        "schema": "imp702.real_victory_archive_manifest.v1",
        "session": str(session.relative_to(ROOT)), "session_start_utc": start.isoformat() if start else None,
        "raw_evidence_policy": "read only; nothing under the session directory is modified, moved or deleted",
        "raw_files": raw_files(session),
        "derived_products_outside_session": [{"path": str(p.relative_to(ROOT)), "sha256": sha256(p.read_bytes())} for p in derived],
        "identity": {
            "session_config": info,
            "session_limits": (session / "session_limits.txt").read_text(encoding="utf-8").strip(),
            "telemetry_session_start": next(e["data"] for e in telemetry if e["event"] == "session_start"),
            "backend_health": info.get("health"),
            "contract_versions": sorted({a["world_context"].get("contract_version") for a in audits}),
            "prompts": sorted({json.dumps(a["model_call"].get("prompt"), sort_keys=True) for a in audits}),
            "validator": {"config_fingerprints": fingerprints, "rule_set_imp702_1_fingerprints": imp702_1,
                          "is_rule_set_imp702_1": fingerprints == imp702_1, "unknown_policy": "reject",
                          "semantic_layer": "NOT_EXECUTED (no semantic validator configured)"},
            "model": {"profile": info.get("g1_profile"),
                      "requested_models": sorted({(a["model_call"].get("attempts") or [{}])[0].get("requested_model") or "" for a in audits} - {""}),
                      "returned_models": sorted({(a["model_call"].get("provider_metadata") or {}).get("returned_model") or "" for a in audits} - {""}),
                      "system_fingerprints": sorted({(a["model_call"].get("provider_metadata") or {}).get("system_fingerprint") or "" for a in audits} - {""}),
                      "effective_config": first["model_call"].get("effective_config"),
                      "model_snapshot_confirmed": first["model_call"].get("model_snapshot_confirmed")},
            "session_ledger": [{k: v for k, v in s.items() if k != "entries"} for s in ledger],
        },
        "game_environment": {"git_head": git("rev-parse", "HEAD"), "git_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                             "working_tree": "uncommitted IMP-702 changes present (nothing committed or staged by the "
                                             "review); source hashes below are taken at review time; files not modified "
                                             "since the session started carry the code that ran, and any later "
                                             "modification is shown with its diff against HEAD",
                             "sources": env},
        "contents_map": {
            "original_session_configuration": ["session.txt", "session_limits.txt"],
            "real_requests_and_raw_model_output": "backend-audit/real/<sha>.json: model_call.raw_text, parsed_json, "
                                                  "provider_metadata, attempts[].usage/cost, prompt {id, version, sha256}",
            "world_context_and_player_observation": "backend-audit/real/<sha>.json: world_context (S1 snapshot + "
                                                    "player_observation + engine_capabilities)",
            "s1_b0_validation_report_s2": "world_context.world_snapshot (S1), b0, validation.validation_report, "
                                          "validation.candidate_world (validated S2 content before the Godot commit)",
            "cas_and_atomic_commit": "telemetry generation_started (base_world_version, base_state_hash) and "
                                     "generation_finished (code S2_COMMITTED, world_version, state_hash, request_id)",
            "game_telemetry": "telemetry/<run>_g1.jsonl",
            "orb_events_and_goal_completed": "telemetry orb_acquired x4, goal_completed, session_end",
            "final_authoritative_world_state": "not exported by the game (see victory_analysis.final_state)",
            "usage_and_cost": "attempts[0].usage/cost per audit; backend-audit/real/sessions/<session>.json ledger",
            "region_provenance": "region_provenance.json (this directory)"},
    }


def verify(manifest_path, session):
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))["raw_files"]
    now = raw_files(session)
    changed = sorted(k for k in saved if k in now and now[k] != saved[k])
    missing = sorted(k for k in saved if k not in now)
    added = sorted(k for k in now if k not in saved)
    return {"status": "PASS" if not (changed or missing or added) else "FAIL", "files": len(saved),
            "changed": changed, "missing": missing, "added": added}


# --- 2. committed updates ------------------------------------------------------------------------------------------

def leaf_changes(before, after, path=()):
    if isinstance(before, dict) and isinstance(after, dict):
        out = []
        for k in sorted(set(before) | set(after)):
            out += leaf_changes(before.get(k), after.get(k), path + (k,))
        return out
    return [] if before == after else [(path, before, after)]


def referenced_pois(defs):
    refs = {(e.get("region_id"), e.get("trigger_anchor")) for e in (defs.get("encounters") or {}).values()}
    return refs


def classify(domain, eid, path, defs):
    head = path[0] if path else ""
    if domain == "regions":
        if head in ("description", "name"):
            return HIDDEN
        if head == "poi_anchors":
            return MECHANICAL if len(path) > 1 and (eid, path[1]) in referenced_pois(defs) else HIDDEN
        return MECHANICAL
    if domain == "dialogues":
        if any(p in ("effects", "condition", "conditions") for p in path) or head in ("speaker_npc_id", "entry_node", "status"):
            return MECHANICAL
        return VISIBLE
    if domain == "npcs":
        if head in ("personality", "goals", "role", "faction", "relationships"):
            return HIDDEN
        return VISIBLE if head == "name" else MECHANICAL
    if domain == "world_events":
        if head in ("title", "description"):
            return HIDDEN
        return MECHANICAL if (defs.get("world_events", {}).get(eid) or {}).get("effects") else EVENT
    if domain == "quests":
        if head in ("title", "description") or (head == "objectives" and path[-1:] == ("description",)):
            return VISIBLE
        return MECHANICAL
    if domain == "items":
        return VISIBLE if head in ("name", "description") else MECHANICAL
    return MECHANICAL


def dialogue_has_effects(d):
    return any(c.get("effects") for n in (d.get("nodes") or {}).values() for c in n.get("choices") or [])


def created_class(domain, entity):
    if domain == "npcs":
        return ENTITY
    if domain == "world_events":
        return MECHANICAL if entity.get("effects") else EVENT
    if domain == "dialogues":
        return MECHANICAL if dialogue_has_effects(entity) else VISIBLE
    return MECHANICAL


def flags_in_conditions(defs):
    text = json.dumps(defs, ensure_ascii=False)
    return lambda key: f'"key": "{key}"' in text or f'"flag": "{key}"' in text


def history(audits, telemetry):
    """Committed player and content events: the last exported S1 history, then telemetry for later versions."""
    events = list(audits[-1]["world_context"]["world_snapshot"]["world_history"]["recent_events"])
    last = events[-1]["world_version"] if events else 0
    for e in telemetry:
        if e["world_version"] > last and e["event"] in ("orb_acquired", "goal_completed", "region_visit"):
            events.append({"world_version": e["world_version"], "type": "telemetry:" + e["event"],
                           "summary": json.dumps(e["data"], ensure_ascii=False)[:300], "immutable_entity_refs": []})
    return events


def choice_texts(summary):
    return re.findall(r"选择「(.+?)」", summary or "")


def commit_records(audits, telemetry):
    hist = history(audits, telemetry)
    finished = {e["data"].get("request_id"): e for e in telemetry if e["event"] == "generation_finished"}
    commits = [a for a in audits if a["termination_status"] == "VALIDATED_UPDATE"]
    authored_text = {}
    for a in commits:
        raw = a["model_call"]["raw_text"]
        for e in hist:
            for t in choice_texts(e["summary"]):
                if t in raw and t not in authored_text:
                    authored_text[t] = a["request_id"]
    records = []
    for idx, a in enumerate(commits):
        ctx = a["world_context"]
        s1 = ctx["world_snapshot"]
        s1d = s1["content_definitions"]
        cand = a["validation"]["candidate_world"]
        s2d = cand["content_definitions"]
        pj = a["model_call"]["parsed_json"]
        changes, created, updated, removed = [], [], [], []
        for domain in sorted(set(s1d) | set(s2d)):
            before, after = s1d.get(domain) or {}, s2d.get(domain) or {}
            for eid in sorted(set(before) | set(after)):
                if eid not in before:
                    created.append(f"{domain}.{eid}")
                    changes.append({"entity": f"{domain}.{eid}", "change": "created",
                                    "class": created_class(domain, after[eid])})
                elif eid not in after:
                    removed.append(f"{domain}.{eid}")
                    changes.append({"entity": f"{domain}.{eid}", "change": "removed", "class": MECHANICAL})
                elif before[eid] != after[eid]:
                    updated.append(f"{domain}.{eid}")
                    if (after[eid].get("status") != before[eid].get("status")) and after[eid].get("status") in ("inactive", "completed", "removed"):
                        removed.append(f"{domain}.{eid} (status {before[eid].get('status')} -> {after[eid].get('status')})")
                    for path, b, v in leaf_changes(before[eid], after[eid]):
                        changes.append({"entity": f"{domain}.{eid}", "change": "updated", "field": ".".join(path),
                                        "class": classify(domain, eid, path, s2d)})
        noop_ops = [f"{o['domain']}.{o['target_id']}" for o in pj["operations"] if o["op"] == "update"
                    and isinstance(o.get("patch"), dict) and all((s1d.get(o["domain"], {}).get(o["target_id"]) or {}).get(k) == v
                                                                 for k, v in o["patch"].items())]
        for name in noop_ops:
            changes.append({"entity": name, "change": "updated", "field": "(patch equals S1)", "class": NOOP})
        rt_changes = leaf_changes({k: v for k, v in s1["runtime_state"].items() if k != "player_state"},
                                  {k: v for k, v in cand["runtime_state"].items() if k != "player_state"})
        referenced = flags_in_conditions(s2d)
        runtime = [{"path": ".".join(p), "before": b, "after": v,
                    "referenced_by_any_condition": referenced(p[-1]) if p and p[0] == "world_flags" else None}
                   for p, b, v in rt_changes]
        classes = collections.Counter(c["class"] for c in changes)
        touched = {c["entity"].split(".", 1)[1] for c in changes if c["class"] != NOOP}
        nxt = next((b for b in audits if b["_v"] > a["_v"]), None)
        row = finished.get(a["request_id"], {}).get("data", {})
        later = [e for e in hist if e["world_version"] > row.get("world_version", a["_v"] + 1)
                 and (set(e.get("immutable_entity_refs") or []) & touched
                      or any(authored_text.get(t) == a["request_id"] for t in choice_texts(e["summary"])))]
        later_model = sorted({f"{o['domain']}.{o['target_id']}" for b in audits if b["_v"] > a["_v"] and b["termination_status"]
                              in ("VALIDATED_UPDATE", "REJECTED_KEEP_S1") for o in (b["model_call"].get("parsed_json") or {}).get("operations") or []
                              if o.get("target_id") in touched})
        quest_or_orb = [c for c in changes if c["class"] == MECHANICAL and (c["entity"].startswith(("quests.", "encounters.", "regions."))
                        and (c.get("field") is None or c["field"].startswith(("objectives", "loot_table", "exits", "rewards", "enemies"))))]
        mechanical = [c for c in changes if c["class"] in (MECHANICAL, ENTITY)]
        fired = [k for k in (audits[-1]["world_context"]["world_snapshot"]["runtime_state"]["world_flags"] or {})
                 if k.startswith("__evt__") and k[len("__evt__"):] in touched]
        rec = {
            "request_id": a["request_id"], "audit": a["_path"], "checkpoint": {
                "world_version_s1": a["_v"], "s1_state_hash": s1["state_hash"], "checkpoint_type": ctx["checkpoint_type"],
                "observation_id": ctx["player_observation"]["observation_id"],
                "telemetry_reasons": row.get("reasons")},
            "player_observation": {k: ctx["player_observation"][k] for k in ("action_type", "region_id", "target_ids", "summary",
                                                                             "committed_state_deltas")},
            "s1_summary": {d: len(v or {}) for d, v in s1d.items()},
            "generation_intent": pj.get("generation_intent"), "decision": pj.get("decision"),
            "domains": sorted({o["domain"] for o in pj["operations"]}),
            "operations": [{k: o.get(k) for k in ("op_id", "op", "domain", "target_id", "reason")} |
                           {"patch_keys": sorted(o["patch"]) if isinstance(o.get("patch"), dict) else None} for o in pj["operations"]],
            "runtime_adjustments": pj.get("runtime_adjustments"),
            "created": created, "updated": updated, "deactivated_or_removed": removed,
            "field_changes": changes, "change_class_counts": dict(classes), "runtime_state_changes": runtime,
            "s2": {"godot_code": row.get("code"), "world_version": row.get("world_version"), "state_hash": row.get("state_hash"),
                   "validated_candidate_hash": a["validation"].get("candidate_state_hash"),
                   "next_exported_s1_content_equals_candidate": (nxt["world_context"]["world_snapshot"]["content_definitions"] == s2d) if nxt else None,
                   "next_exported_s1_world_version": nxt["_v"] if nxt else None},
            "later_player_interaction": [{k: e.get(k) for k in ("world_version", "type", "summary", "immutable_entity_refs")} for e in later],
            "touched_entities_events_fired": fired,
            "later_model_candidates_targeting_touched_entities": later_model,
            "classes": {
                "A_initial_world_generation": idx == 0 and any(c.startswith("regions.") for c in created),
                "B_new_content_after_opening": idx > 0 and bool(created),
                "C_adjusts_existing_content": idx > 0 and bool(updated),
                "D_gameplay_effect": bool(mechanical),
                "D_detail": [f"{c['entity']}{'.' + c['field'] if c.get('field') else ''} ({c['class']})" for c in mechanical],
                "E_text_or_description_only": not mechanical and not runtime,
                "F_runtime_state_changed_by_commit": bool(runtime),
                "F_triggered_later_state_change_or_recorded_interaction": bool(fired or later),
                "F_note": "later_model_candidates_targeting_touched_entities is informational only: a later candidate "
                          "editing the same entity does not show that this commit influenced it",
                "progression_requirements_changed": [f"{c['entity']}{'.' + c['field'] if c.get('field') else ''}" for c in quest_or_orb]},
        }
        records.append(rec)
    return records, authored_text, hist


# --- 3. failed candidates ------------------------------------------------------------------------------------------

def counterfactual(a):
    """Re-validate the archived B0 without the operations/adjustments named by BLOCKING findings. Offline diagnostic."""
    from app.services.validator import REAL_RUNTIME_CAPABILITIES, ValidationConfig, validate_update
    conflicts = a["validation"]["validation_report"]["conflicts"]
    blocking = [c for c in conflicts if c["severity"] == "BLOCKING"]
    ops = {o for c in blocking for o in c["involved_operations"]}
    adjs = {j for c in blocking for j in c["involved_adjustments"]}
    if not blocking or not (ops or adjs):
        return {"executed": False, "reason": "no BLOCKING finding names operations or adjustments"}
    b0 = copy.deepcopy(a["b0"])
    dropped_adj = [j for j in b0.get("runtime_adjustments") or [] if j["adjustment_id"] in adjs]
    b0["runtime_adjustments"] = [j for j in b0.get("runtime_adjustments") or [] if j["adjustment_id"] not in adjs]
    r = validate_update(copy.deepcopy(a["world_context"]), b0, capability_profile=REAL_RUNTIME_CAPABILITIES, config=ValidationConfig())
    rep = r.validation_report
    return {"executed": True, "label": "OFFLINE_COUNTERFACTUAL_DIAGNOSTIC (not committed, not a repair, not shown to any game)",
            "removed_adjustments": [j["adjustment_id"] for j in dropped_adj],
            "operations_named_by_blocking_findings_kept": sorted(ops),
            "result": {"overall_valid": r.overall_valid, "failure_class": r.failure_class,
                       "conflicts": [{"subtype": c.subtype, "severity": c.severity.value} for c in (rep.conflicts if rep else [])]}}


def s1_functional(a):
    from app.services.functional_validation import validate_functional
    from app.services.validator import ValidationConfig
    res = validate_functional(copy.deepcopy(a["world_context"]["world_snapshot"]), ValidationConfig().functional)
    return {"status": res.status, "detail": res.detail}


def failures(audits):
    out = []
    for a in audits:
        st = a["termination_status"]
        if st not in ("INVALID_MODEL_OUTPUT", "REJECTED_KEEP_S1"):
            continue
        mc = a["model_call"]
        ctx = a["world_context"]
        rec = {"request_id": a["request_id"], "audit": a["_path"], "world_version_s1": a["_v"], "termination_status": st,
               "provider_response_id": (mc.get("provider_metadata") or {}).get("response_id"),
               "finish_reason": (mc.get("provider_metadata") or {}).get("finish_reason"),
               "player_observation": {k: ctx["player_observation"][k] for k in ("observation_id", "action_type", "summary")},
               "output_tokens": (mc.get("attempts") or [{}])[0].get("usage", {}).get("output_tokens")}
        if st == "INVALID_MODEL_OUTPUT":
            raw = mc["raw_text"]
            err = (mc.get("contract_errors") or [{}])[0]
            pos = err.get("position") or 0
            rec.update(failure_stage="model output parsing (strict JSON), before contract and Validator",
                       error=err, raw_excerpt_at_error=raw[max(0, pos - 60):pos + 40], raw_chars=len(raw),
                       brace_balance={"{": raw.count("{"), "}": raw.count("}")},
                       candidate_domains_visible_in_raw=sorted(set(re.findall(r'"domain":"(\w+)"', raw))),
                       retried=False)
        else:
            val = a["validation"]
            rep = val["validation_report"]
            stages = {s["name"]: s["status"] for s in val["stages"]}
            rec.update(failure_stage=[n for n, s in stages.items() if s in ("FAILED", "UNKNOWN")],
                       stages=stages, functional_status=rep["functional_status"], failure_class=val.get("failure_class"),
                       conflicts=rep["conflicts"],
                       operations=[{k: o.get(k) for k in ("op_id", "op", "domain", "target_id")} for o in a["b0"]["operations"]],
                       runtime_adjustments=a["b0"].get("runtime_adjustments"),
                       generation_intent=a["b0"].get("generation_intent"),
                       counterfactual=counterfactual(a))
            if rep["functional_status"] == "UNKNOWN_INCONCLUSIVE":
                rec["s1_functional_same_config"] = s1_functional(a)
        out.append(rec)
    return out


# --- 4. concurrency ------------------------------------------------------------------------------------------------

def concurrency(audits, telemetry, hist):
    by_v = {a["_v"]: a for a in audits}
    used_obs = {a["world_context"]["player_observation"]["observation_id"] for a in audits
                if a["termination_status"] not in ("REQUEST_CANCELLED",)}
    started = [e for e in telemetry if e["event"] == "generation_started"]
    rows = []
    for i, e in enumerate(started):
        fin = next((f for f in telemetry[telemetry.index(e) + 1:] if f["event"] == "generation_finished"), None)
        trig = e["data"]["triggers"]
        base = e["data"]["base_world_version"]
        code = fin["data"]["code"] if fin and fin["data"]["base_world_version"] == base else None
        audit = by_v.get(base)
        if code is None and audit is not None and audit["termination_status"] == "REQUEST_CANCELLED":
            code = "NOT_IN_TELEMETRY (backend REQUEST_CANCELLED)"
        if not code or not (code.startswith(("STALE", "HTTP_422", "NOT_IN_TELEMETRY"))):
            continue
        current = fin["world_version"] if fin and fin["data"]["base_world_version"] == base else None
        moved = [h for h in hist if base < h["world_version"] <= (current or base + 2)]
        rows.append({
            "base_world_version": base, "code": code, "trigger_observations": sorted({t["observation_id"] for t in trig}),
            "trigger_reasons": e["data"]["reasons"],
            "request_id_sent": (fin or {}).get("data", {}).get("request_id") or (audit or {}).get("request_id"),
            "world_version_at_result": current,
            "state_changes_during_request": [{k: h.get(k) for k in ("world_version", "type", "summary")} for h in moved],
            "upstream_sent": bool(audit and audit["termination_status"] == "REQUEST_CANCELLED"),
            "backend_status": audit["termination_status"] if audit and audit["termination_status"] == "REQUEST_CANCELLED" else
                              ("HTTP 422 STALE_WORLD_VERSION at intake, no job, no upstream call" if code == "HTTP_422" else None),
            "exported_observation": (re.findall(r"obs_\d+", (fin or {}).get("data", {}).get("request_id") or "") or [None])[-1]
                                    if code == "HTTP_422" else None,
            "trigger_observation_reached_model_as_player_observation": sorted(set(t["observation_id"] for t in trig) & used_obs),
            "requeued": any(x["event"] == "checkpoint_deferred" and x["data"].get("code", "").startswith("REQUEUED")
                            and x["t_ms"] == (fin or {}).get("t_ms") for x in telemetry),
            "later_request_world_version": next((a["_v"] for a in audits if a["_v"] > base), None)})
    ledger_ids = [a["request_id"] for a in audits]
    return {"rows": rows,
            "duplicate_request_ids": [k for k, n in collections.Counter(ledger_ids).items() if n > 1],
            "duplicate_provider_response_ids": [k for k, n in collections.Counter(
                (a["model_call"].get("provider_metadata") or {}).get("response_id") for a in audits).items() if k and n > 1],
            "retries": sum(a["budget"].get("retries") or 0 for a in audits),
            "generation_started": len(started),
            "generation_finished_in_telemetry": sum(1 for e in telemetry if e["event"] == "generation_finished")}


# --- 5. accounting -------------------------------------------------------------------------------------------------

def dist(xs):
    xs = [x for x in xs if x is not None]
    return {"n": len(xs), "min": min(xs), "median": round(statistics.median(xs), 1), "max": max(xs), "sum": round(sum(xs), 1)} if xs else None


def accounting(audits, telemetry, ledger):
    measured = [a for a in audits if (a["model_call"].get("provider_metadata") or {}).get("response_id")]
    cancelled = [a for a in audits if a["termination_status"] == "REQUEST_CANCELLED"]
    usage = lambda a, k: (a["model_call"].get("attempts") or [{}])[0].get("usage", {}).get(k) or 0
    cost = lambda a: ((a["model_call"].get("attempts") or [{}])[0].get("cost") or {}).get("amount") or 0
    statuses = collections.Counter(a["termination_status"] for a in audits)
    fin = [e["data"] for e in telemetry if e["event"] == "generation_finished"]
    started = sum(1 for e in telemetry if e["event"] == "generation_started")
    stale_422 = sum(1 for d in fin if d["code"] == "HTTP_422")
    candidates = statuses["VALIDATED_UPDATE"] + statuses["REJECTED_KEEP_S1"]
    end = next(e for e in telemetry if e["event"] == "session_end")
    return {
        "upstream_sends": len(audits), "with_provider_response_id": len(measured), "sent_without_final_response": len(cancelled),
        "not_sent_http_422": stale_422,
        "measured": {"input_tokens": sum(usage(a, "input_tokens") for a in measured),
                     "cached_input_tokens": sum(usage(a, "cached_input_tokens") for a in measured),
                     "output_tokens": sum(usage(a, "output_tokens") for a in measured),
                     "estimated_cost_usd": round(sum(cost(a) for a in measured), 8),
                     "cost_basis": "local estimate at deepseek-flash PEAK rates (upper bound), not the provider bill"},
        "cancelled_requests": {"provider_tokens": "UNKNOWN", "provider_cost": "UNKNOWN",
                               "ledger_reserved_upper_bound_usd": round(sum(a["budget"]["cost_used"] for a in cancelled), 8),
                               "ledger_rule": "unknown usage is never treated as zero: the estimated input and the full output "
                                              "ceiling stay charged"},
        "session_ledger_settled_usd": [s.get("cost_settled_usd") for s in ledger],
        "final_bill": "UNKNOWN until the provider's usage records are checked (EXTERNAL_VERIFICATION_PENDING)",
        "billed_input_tokens_by_world_version": [(a["_v"], usage(a, "input_tokens")) for a in measured],
        "local_estimated_input_tokens_by_world_version": [(a["_v"], a["model_call"].get("input_size", {}).get("estimated_tokens")) for a in audits],
        "rates": {
            "checkpoint_openings": started,
            "commit_rate_per_upstream_send": [statuses["VALIDATED_UPDATE"], len(audits)],
            "commit_rate_per_response": [statuses["VALIDATED_UPDATE"], len(measured)],
            "commit_rate_per_checkpoint_opening": [statuses["VALIDATED_UPDATE"], started],
            "validation_pass_rate_per_parsed_update_candidate": [statuses["VALIDATED_UPDATE"], candidates],
            "update_intent_success_incl_invalid_output": [statuses["VALIDATED_UPDATE"], candidates + statuses["INVALID_MODEL_OUTPUT"]],
            "no_update_per_response": [statuses["NO_UPDATE_DECLARED"], len(measured)],
            "invalid_output_per_response": [statuses["INVALID_MODEL_OUTPUT"], len(measured)],
            "validator_rejection_per_parsed_update_candidate": [statuses["REJECTED_KEEP_S1"], candidates],
            "cancel_rate_per_upstream_send": [len(cancelled), len(audits)],
            "http_422_per_checkpoint_opening": [stale_422, started]},
        "latency_ms": {
            "model_call_total_responses": dist([a["model_call"].get("timings_ms", {}).get("total") for a in measured]),
            "godot_client_ms_commits": dist([d["client_ms"] for d in fin if d["code"] == "S2_COMMITTED"]),
            "godot_client_ms_all_finished": dist([d["client_ms"] for d in fin if d["client_ms"]]),
            "player_controls_locked_ms": dist([d["locked_ms"] for d in fin]),
            "validation_ms": dist([a.get("validation_ms") for a in audits if a.get("validation_ms")])},
        "session": {"duration_s": end["data"]["duration_s"], "reason": end["data"]["reason"],
                    "locked_share_of_session": round(sum(d["locked_ms"] for d in fin) / 1000 / end["data"]["duration_s"], 3)},
    }


# --- 6. diversity, final state, B1 ---------------------------------------------------------------------------------

def diversity(audits, telemetry, hist, commits):
    final_defs = audits[-1]["world_context"]["world_snapshot"]["content_definitions"]
    rs = audits[-1]["world_context"]["world_snapshot"]["runtime_state"]
    orbs = [e["data"] for e in telemetry if e["event"] == "orb_acquired"]
    refs = collections.Counter(r for h in hist for r in h.get("immutable_entity_refs") or [])
    visits = {e["data"]["region_id"] for e in telemetry if e["event"] == "region_visit"}
    generated = {d: [k for k, v in (final_defs.get(d) or {}).items() if v.get("managed_by") != "developer_base"]
                 for d in ("regions", "npcs", "dialogues", "quests", "encounters", "world_events", "items")}
    orb_sources = {}
    for d in ("encounters", "quests", "dialogues", "world_events", "npcs"):
        for k, v in (final_defs.get(d) or {}).items():
            for orb in sorted(set(re.findall(r"item_orb_\w+?(?=\")", json.dumps(v)))):
                orb_sources.setdefault(orb, []).append(f"{d}.{k}")
    used = {
        "regions": {k: k in visits for k in generated["regions"]},
        "npcs": {k: refs[k] > 0 for k in generated["npcs"]},
        "encounters": {k: (rs["encounter_runtime"].get(k) or {}).get("defeated", False) for k in generated["encounters"]},
        "quests": {k: k in rs["quest_runtime"] for k in generated["quests"]},
        "world_events": {k: ("__evt__" + k) in rs["world_flags"] for k in generated["world_events"]}}
    return {"orb_order": [o["item_id"] for o in orbs],
            "orb_acquisitions": orbs,
            "acquisition_mechanisms": sorted({o["action_type"] for o in orbs}),
            "orb_definitions_in_final_content": orb_sources,
            "generated_entities_final": generated,
            "used_by_player": used,
            "dialogue_choices_recorded": [{"world_version": h["world_version"], "choices": choice_texts(h["summary"]),
                                           "refs": h.get("immutable_entity_refs")} for h in hist if h["type"] == "dialogue_choice"],
            "recording_limit": "dialogue navigation without a state change is not recorded by the engine, so read-only "
                               "dialogue use is a lower bound",
            "region_graph": {k: sorted(e["target_region_id"] for e in (v.get("exits") or {}).values())
                             for k, v in final_defs["regions"].items()},
            "quest_objectives": {q: {o: v["completion_condition"] for o, v in d["objectives"].items()}
                                 for q, d in final_defs["quests"].items()},
            "encounter_loot": {k: v.get("loot_table") for k, v in final_defs["encounters"].items()},
            "exits_locked": [f"{k}.{x}" for k, v in final_defs["regions"].items() for x, e in (v.get("exits") or {}).items() if e.get("locked")]}


def final_state(audits, telemetry):
    last = audits[-1]["world_context"]["world_snapshot"]
    later = [e for e in telemetry if e["world_version"] > last["world_version"]]
    return {"status": "PARTIAL_RECONSTRUCTION",
            "last_exported_snapshot": {"world_version": last["world_version"], "state_hash": last["state_hash"],
                                       "audit": audits[-1]["_path"]},
            "content_definitions_final": "equal to the last exported S1: no S2 was committed after v30",
            "after_last_export": [{"world_version": e["world_version"], "event": e["event"], "data": e["data"]} for e in later
                                  if e["event"] in ("orb_acquired", "goal_completed", "session_end")],
            "not_captured": "the full runtime snapshot at the final world version (the game does not export a final "
                            "snapshot at session end)"}


def b1_comparison(accounting_rec, div, commits):
    b1 = json.loads(B1_ANALYSIS.read_text(encoding="utf-8"))["b1"]
    return {
        "b1_source": str(B1_ANALYSIS.relative_to(ROOT)),
        "b1_label": "developer-curated scripted control (HUMAN_AUTHORED_CONTROL, written by the coding agent; U-31), replayed "
                    "at the model-response boundary; not an independent human-authored benchmark",
        "comparison_kind": "descriptive; different content, player behaviour and budget configuration, not a controlled experiment",
        "b1": {"generation_source": b1["generation_labels"], "model_call_modes": b1["model_call_modes"],
               "real_api_calls": b1["real_api_calls"], "checkpoints": b1["checkpoints"]["generations"],
               "termination_counts": b1["termination_counts"], "dynamic_regions": len(b1["dynamic_regions_created"]),
               "orb_order": [o["item_id"] for o in b1["orb_acquisitions"]],
               "orb_mechanisms": sorted({o["action_type"] for o in b1["orb_acquisitions"]}),
               "goal_completed": b1["goal_completed"], "session_to_goal_s": b1["play_time"]["session_start_to_goal_s"]},
        "real": {"orb_order": div["orb_order"], "orb_mechanisms": div["acquisition_mechanisms"],
                 "dynamic_regions": len(div["generated_entities_final"]["regions"]),
                 "commits": len(commits), "tokens": accounting_rec["measured"],
                 "session_s": accounting_rec["session"]["duration_s"]}}


def ncc_samples(fails, conc):
    out = []
    for f in fails:
        if f["termination_status"] != "REJECTED_KEEP_S1":
            continue
        blocking = [c for c in f["conflicts"] if c["severity"] == "BLOCKING"]
        out.append({"sample_id": "IMP702-RV-v" + re.search(r"_v(\d+)_obs_", f["request_id"]).group(1),
                    "source": f["audit"], "generation_source": "REAL_MODEL_OUTPUT", "world_version_s1": f["world_version_s1"],
                    "kind": "natural deterministic conflict" if blocking else "validator inconclusive (not a content conflict)",
                    "subtypes": [c["subtype"] for c in f["conflicts"]],
                    "evidence_status": [c["evidence_status"] for c in f["conflicts"]],
                    "suitable_as_ncc_candidate": bool(blocking),
                    "gold_standard": False, "human_truth_review": "NOT_DONE",
                    "counts_as_rq2": False, "notes": "development diagnostic sample; requires independent human ground-truth "
                                                     "review before any Gold Standard use"})
    return {"schema": "imp702.ncc_dev_samples.v1", "gold_standard_added": 0, "samples": out,
            "excluded": "INVALID_JSON (format failure, no world conflict) and HTTP 422 / cancellations (runtime events, no candidate)"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("session", type=Path)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    session, out = args.session.resolve(), args.out.resolve()
    if not session.is_dir() and len(args.session.parts) == 1:
        session = R / "single-agent-adventure" / args.session
    if not session.is_dir():
        sys.exit(f"session directory not found: {args.session}")
    if args.verify:
        res = verify(out / "archive_manifest.json", session)
        (out / "archive_verify.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(res))
        return 0 if res["status"] == "PASS" else 1
    info, telemetry, audits, ledger = load(session)
    out.mkdir(parents=True, exist_ok=True)
    manifest = archive_manifest(session, info, telemetry, audits, ledger)
    commits, authored, hist = commit_records(audits, telemetry)
    fails = failures(audits)
    conc = concurrency(audits, telemetry, hist)
    acc = accounting(audits, telemetry, ledger)
    div = diversity(audits, telemetry, hist, commits)
    analysis = {"schema": "imp702.real_victory_analysis.v1", "session": manifest["session"], "llm_called": False,
                "change_class_rules": CHANGE_RULES, "commits": commits, "dialogue_choice_authors": authored,
                "failed_candidates": fails, "concurrency": conc, "accounting": acc, "diversity": div,
                "final_state": final_state(audits, telemetry), "b1_comparison": b1_comparison(acc, div, commits),
                "external_verification": "EXTERNAL_VERIFICATION_PENDING"}
    for name, value in (("archive_manifest.json", manifest), ("victory_analysis.json", analysis),
                        ("ncc_dev_samples.json", ncc_samples(fails, conc))):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"raw_files": len(manifest["raw_files"]), "validator": manifest["identity"]["validator"],
                      "commits": [{"v": c["checkpoint"]["world_version_s1"], "classes": {k: v for k, v in c["classes"].items() if k not in ("D_detail",)},
                                   "counts": c["change_class_counts"], "next_s1_equal": c["s2"]["next_exported_s1_content_equals_candidate"]}
                                  for c in commits],
                      "failures": [{"v": f["world_version_s1"], "status": f["termination_status"],
                                    "cf": f.get("counterfactual"), "s1_functional": f.get("s1_functional_same_config")} for f in fails],
                      "concurrency": [{k: r[k] for k in ("base_world_version", "code", "trigger_observations", "exported_observation",
                                                          "trigger_observation_reached_model_as_player_observation", "requeued")} for r in conc["rows"]],
                      "accounting": {k: acc[k] for k in ("measured", "cancelled_requests", "rates", "session")}},
                     ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
