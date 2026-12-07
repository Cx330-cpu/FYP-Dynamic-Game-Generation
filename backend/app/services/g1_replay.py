"""Human Output Control replay (IMP-702): a scripted source at the model-response boundary.

A replay script supplies the raw text a model would have returned. The text then goes
through exactly the production chain: strict JSON parser -> BaselineProposal contract ->
B0 -> Shared Validator -> envelope -> HTTP -> Godot CAS -> staging -> atomic commit. Calls
are accounted as MOCK_MODEL_CALL (no upstream provider is contacted); the source label of
each response (ARCHIVED_MODEL_OUTPUT, HUMAN_CORRECTED_MODEL_OUTPUT, HUMAN_AUTHORED_CONTROL)
is recorded in the job audit as ``generation_source``.

Script (JSON):
  {"script_id": str, "source_label": str,
   "idle": {"source_label": str, "raw_text_file": str} | absent (=> built-in no_update),
   "steps": [{"step_id": str, "source_label": str,
              "when": {action_type_in, target_ids_include, current_region_id, state_hash, world_version},
              "require": {has_items, lacks_items, quest_state, encounter_defeated, flags_equal, entities_exist},
              "raw_text_file": str | "raw_text_from": {"file": str, "json_pointer": str},
              "expected_sha256": "sha256:..." (optional, verified at load)}]}

Steps are consumed in strict order within one engine session (request_id prefix
"<run_id>_g<generation>"); a request from a new session restarts at step 1. A checkpoint whose context does not match the next
step's ``when`` receives the idle response (a legal no_update) and does not consume the
step. If ``when`` matches but ``require`` does not, the step is not consumed, the idle
response is returned and the decision REPLAY_PRECONDITION_MISMATCH is recorded: the
script never adapts its content to an unexpected state.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.llm.client import ModelClient
from app.llm.config import ModelProfile, RetryPolicy
from app.llm.providers.mock import MockProvider, mock_response

SOURCE_LABELS = ("ARCHIVED_MODEL_OUTPUT", "HUMAN_CORRECTED_MODEL_OUTPUT", "HUMAN_AUTHORED_CONTROL")
IDLE_TEXT = json.dumps({"decision": "no_update", "generation_intent": "人工对照：本检查点不作内容更新",
                        "operations": [], "runtime_adjustments": []}, ensure_ascii=False)
WHEN_KEYS = {"action_type_in", "target_ids_include", "current_region_id", "state_hash", "world_version"}
REQUIRE_KEYS = {"has_items", "lacks_items", "quest_state", "encounter_defeated", "flags_equal", "entities_exist"}


class ReplayScriptError(ValueError):
    pass


def _pointer(value: Any, pointer: str) -> Any:
    if pointer in ("", "/"):
        return value
    for raw in pointer.lstrip("/").split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def _sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _resolve(root: Path, path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else (root / p)


def _load_text(entry: Dict[str, Any], base: Path, repo: Path) -> Dict[str, Any]:
    if "raw_text_file" in entry:
        path = _resolve(base, entry["raw_text_file"])
        text = path.read_text(encoding="utf-8")
        return {"text": text, "origin": {"file": str(path.relative_to(repo)) if path.is_relative_to(repo) else str(path)}}
    if "raw_text_from" in entry:
        src = entry["raw_text_from"]
        path = _resolve(repo, src["file"])
        text = _pointer(json.loads(path.read_bytes()), src["json_pointer"])
        if not isinstance(text, str):
            raise ReplayScriptError(f"{src} does not point at a string")
        return {"text": text, "origin": {"file": src["file"], "json_pointer": src["json_pointer"],
                                         "file_sha256": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()}}
    raise ReplayScriptError("step needs raw_text_file or raw_text_from")


class ReplayScript:
    def __init__(self, path: Path, repo: Optional[Path] = None) -> None:
        self.path = Path(path).resolve()
        self.repo = (repo or Path(__file__).resolve().parents[3]).resolve()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.script_id = data["script_id"]
        self.data = data
        base = self.path.parent
        self.steps: List[Dict[str, Any]] = []
        for step in data["steps"]:
            label = step.get("source_label", data.get("source_label"))
            if label not in SOURCE_LABELS:
                raise ReplayScriptError(f"{step.get('step_id')}: source_label {label!r} not in {SOURCE_LABELS}")
            unknown = (set(step.get("when", {})) - WHEN_KEYS) | (set(step.get("require", {})) - REQUIRE_KEYS)
            if unknown:
                raise ReplayScriptError(f"{step.get('step_id')}: unknown predicates {sorted(unknown)}")
            loaded = _load_text(step, base, self.repo)
            if "expected_sha256" in step and step["expected_sha256"] != _sha(loaded["text"]):
                raise ReplayScriptError(f"{step.get('step_id')}: raw text does not match expected_sha256")
            self.steps.append({**step, "source_label": label, "text": loaded["text"], "origin": loaded["origin"],
                               "raw_sha256": _sha(loaded["text"])})
        idle = data.get("idle")
        if idle:
            loaded = _load_text(idle, base, self.repo)
            self.idle = {"source_label": idle.get("source_label", data.get("source_label")), "text": loaded["text"],
                         "origin": loaded["origin"]}
        else:
            self.idle = {"source_label": data.get("source_label"), "text": IDLE_TEXT, "origin": {"builtin": "no_update"}}
        self.idle["raw_sha256"] = _sha(self.idle["text"])
        self.cursor = 0
        self.session = None
        self.records: Dict[str, Dict[str, Any]] = {}
        self.sha256 = "sha256:" + hashlib.sha256(self.path.read_bytes()).hexdigest()


def _when(cond: Dict[str, Any], ctx: Dict[str, Any]) -> List[str]:
    snap, obs = ctx["world_snapshot"], ctx["player_observation"]
    failed = []
    if "action_type_in" in cond and obs.get("action_type") not in cond["action_type_in"]:
        failed.append("action_type_in")
    if "target_ids_include" in cond and not set(cond["target_ids_include"]).issubset(obs.get("target_ids", [])):
        failed.append("target_ids_include")
    if "current_region_id" in cond and snap["runtime_state"]["player_state"].get("current_region_id") != cond["current_region_id"]:
        failed.append("current_region_id")
    if "state_hash" in cond and snap.get("state_hash") != cond["state_hash"]:
        failed.append("state_hash")
    if "world_version" in cond and snap.get("world_version") != cond["world_version"]:
        failed.append("world_version")
    return failed


def _require(cond: Dict[str, Any], ctx: Dict[str, Any]) -> List[str]:
    snap = ctx["world_snapshot"]
    rt, defs = snap["runtime_state"], snap["content_definitions"]
    inv = rt["player_state"].get("inventory", {})
    failed = []
    for item in cond.get("has_items", []):
        if int(inv.get(item, 0)) <= 0:
            failed.append(f"has_items:{item}")
    for item in cond.get("lacks_items", []):
        if int(inv.get(item, 0)) > 0:
            failed.append(f"lacks_items:{item}")
    for quest, state in cond.get("quest_state", {}).items():
        if rt.get("quest_runtime", {}).get(quest, {}).get("state", "not_started") != state:
            failed.append(f"quest_state:{quest}")
    for enc in cond.get("encounter_defeated", []):
        if rt.get("encounter_runtime", {}).get(enc, {}).get("defeated") is not True:
            failed.append(f"encounter_defeated:{enc}")
    for flag, value in cond.get("flags_equal", {}).items():
        if rt.get("world_flags", {}).get(flag) != value:
            failed.append(f"flags_equal:{flag}")
    for ref in cond.get("entities_exist", []):
        domain, _, entity = ref.partition(":")
        if entity not in defs.get(domain, {}):
            failed.append(f"entities_exist:{ref}")
    return failed


def session_of(request_id: str) -> str:
    """Engine run and reset generation that issued a checkpoint ("<run_id>_g<n>")."""
    return request_id.split("_req_", 1)[0]


def replay_responder(script: ReplayScript):
    def respond(request):
        ctx = json.loads(request.messages[-1]["content"])
        rid = ctx.get("request_id", "")
        session = session_of(rid)
        restarted = script.session is not None and session != script.session and script.cursor > 0
        if session != script.session:
            # A new game (experiment_reset) or a new engine run replays the script from step 1.
            script.session, script.cursor = session, 0
        record: Dict[str, Any] = {"script_id": script.script_id, "script_sha256": script.sha256, "cursor": script.cursor,
                                  "session": session, "script_restarted": restarted,
                                  "base_world_version": ctx["world_snapshot"]["world_version"],
                                  "base_state_hash": ctx["world_snapshot"]["state_hash"],
                                  "observation_action": ctx["player_observation"].get("action_type")}
        chosen = script.idle
        if script.cursor < len(script.steps):
            step = script.steps[script.cursor]
            missed = _when(step.get("when", {}), ctx)
            if missed:
                record.update(decision="IDLE_NO_UPDATE", next_step=step["step_id"], when_not_matched=missed)
            else:
                unmet = _require(step.get("require", {}), ctx)
                if unmet:
                    record.update(decision="REPLAY_PRECONDITION_MISMATCH", step_id=step["step_id"], unmet=unmet)
                else:
                    chosen = step
                    script.cursor += 1
                    record.update(decision="STEP", step_id=step["step_id"])
        else:
            record.update(decision="IDLE_NO_UPDATE", next_step=None, when_not_matched=["script_exhausted"])
        record.update(label=chosen["source_label"], raw_sha256=chosen["raw_sha256"], origin=chosen["origin"],
                      raw_chars=len(chosen["text"]))
        script.records[rid] = record
        return mock_response(chosen["text"], model="replay:" + script.script_id)

    return respond


class ReplayModelClient(ModelClient):
    """MockProvider with a replay responder; nothing is sent upstream."""

    def __init__(self, script: ReplayScript, profile_id: str = "g1_replay") -> None:
        profile = ModelProfile(profile_id=profile_id, model_id="replay:" + script.script_id, purpose="mock_test",
                               provider="mock", retry=RetryPolicy(max_network_retries=0, max_format_retries=0),
                               max_output_tokens=2048)
        super().__init__(profile, MockProvider(default=replay_responder(script)))
        self.script = script

    def generation_source(self, request_id: str) -> Dict[str, Any]:
        return self.script.records.get(request_id, {"label": "UNKNOWN", "decision": "NOT_CALLED"})
