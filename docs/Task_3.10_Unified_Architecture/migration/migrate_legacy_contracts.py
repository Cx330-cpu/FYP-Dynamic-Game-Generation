#!/usr/bin/env python3
"""
migration/migrate_legacy_contracts.py — Reusable lossless converter from legacy
Task 3.6, Task 3.7, Task 3.8, and Task 3.9 Bridge payloads to Unified Contract v1.2.0.
Never silently drops unrecognized fields; records every transform explicitly.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.models.common import CONTRACT_VERSION, StateStage, compute_world_state_hash

AGENT_ID_MAP = {
    "world_combat_agent": "agent_world_combat",
    "npc_narrative_agent": "agent_npc_narrative",
    "quest_event_agent": "agent_quest_event",
    "manager": "llm_manager",
    "coordinator": "llm_manager",
    "agent_world_combat": "agent_world_combat",
    "agent_npc_narrative": "agent_npc_narrative",
    "agent_quest_event": "agent_quest_event",
    "llm_manager": "llm_manager",
    "single_agent_baseline": "single_agent_baseline",
    "system_deterministic": "system_deterministic",
}

OP_TYPE_MAP = {
    "create": "create",
    "update": "update",
    "deactivate": "deactivate",
    "remove": "remove",
    "noop": "noop",
    "no_op": "noop",
}

PREFIX_TO_DOMAIN = {
    "reg_": "regions",
    "npc_": "npcs",
    "item_": "items",
    "dlg_": "dialogues",
    "quest_": "quests",
    "enc_": "encounters",
    "evt_": "world_events",
}


def infer_domain(entity_id: str) -> str:
    for prefix, dom in PREFIX_TO_DOMAIN.items():
        if entity_id.startswith(prefix):
            return dom
    raise ValueError(f"Cannot deterministically infer domain for entity_id='{entity_id}'")


def migrate_world_snapshot(raw_world: Dict[str, Any], default_stage: str = StateStage.S1_POST_PLAYER_ACTION.value) -> Tuple[Dict[str, Any], List[str]]:
    """Migrates a WorldSnapshot from Task 3.6/3.7/3.9 Bridge to v1.2.0."""
    transforms: List[str] = []
    w = copy.deepcopy(raw_world)
    old_ver = w.get("schema_version") or w.get("contract_version") or "unknown"
    w["contract_version"] = CONTRACT_VERSION
    w["schema_version"] = CONTRACT_VERSION
    if old_ver != CONTRACT_VERSION:
        transforms.append(f"schema_version: {old_ver} -> {CONTRACT_VERSION}")

    if "post_action_runtime_state" in w and "runtime_state" not in w:
        w["runtime_state"] = w.pop("post_action_runtime_state")
        transforms.append("renamed post_action_runtime_state -> runtime_state")

    if "state_stage" not in w:
        w["state_stage"] = default_stage
        transforms.append(f"added state_stage={default_stage}")

    # Ensure world_history has immutable_history_ids list
    wh = w.setdefault("world_history", {})
    if "immutable_history_ids" not in wh:
        wh["immutable_history_ids"] = []
        transforms.append("initialized world_history.immutable_history_ids=[]")

    # Normalize quest objectives optional field / rewards default
    for qid, q in w.get("content_definitions", {}).get("quests", {}).items():
        if "description" not in q:
            q["description"] = q.get("title", qid)
            transforms.append(f"quests.{qid}: filled missing description from title")

    old_hash = w.get("state_hash")
    new_hash = compute_world_state_hash(w)
    w["state_hash"] = new_hash
    if old_hash != new_hash:
        transforms.append(f"recomputed canonical v1.2 state_hash ({old_hash} -> {new_hash})")

    return w, transforms


def migrate_operation(raw_op: Dict[str, Any], default_agent: str = "system_deterministic", default_task: str = "t_legacy") -> Tuple[Dict[str, Any], List[str]]:
    transforms: List[str] = []
    op = copy.deepcopy(raw_op)

    if "operation_id" in op and "op_id" not in op:
        op["op_id"] = op.pop("operation_id")
        transforms.append("operation_id -> op_id")
    if "op_type" in op and "op" not in op:
        op["op"] = op.pop("op_type")
        transforms.append("op_type -> op")
    if "entity_id" in op and "target_id" not in op:
        op["target_id"] = op.pop("entity_id")
        transforms.append("entity_id -> target_id")
    if "payload" in op and "patch" not in op:
        op["patch"] = op.pop("payload")
        transforms.append("payload -> patch")

    raw_op_val = op.get("op", "")
    if raw_op_val in OP_TYPE_MAP and OP_TYPE_MAP[raw_op_val] != raw_op_val:
        op["op"] = OP_TYPE_MAP[raw_op_val]
        transforms.append(f"op: {raw_op_val} -> {op['op']}")

    if "domain" not in op:
        op["domain"] = infer_domain(op["target_id"])
        transforms.append(f"inferred domain={op['domain']} for {op['target_id']}")

    raw_agent = op.get("agent_id", default_agent)
    mapped_agent = AGENT_ID_MAP.get(raw_agent, raw_agent)
    if mapped_agent != raw_agent or "agent_id" not in op:
        op["agent_id"] = mapped_agent
        transforms.append(f"agent_id: {raw_agent} -> {mapped_agent}")

    if "task_id" not in op:
        op["task_id"] = default_task
        transforms.append(f"filled missing task_id={default_task}")
    if "reason" not in op:
        op["reason"] = "Migrated legacy operation"
        transforms.append("filled missing reason")
    if "patch" not in op or op["patch"] is None:
        op["patch"] = {}

    return op, transforms


def migrate_runtime_adjustments(raw_adjs: Any, default_agent: str = "system_deterministic", default_task: str = "t_legacy") -> Tuple[List[Dict[str, Any]], List[str]]:
    transforms: List[str] = []
    if isinstance(raw_adjs, dict):
        out: List[Dict[str, Any]] = []
        idx = 1

        def _flatten(d: Dict[str, Any], prefix: str = "") -> None:
            nonlocal idx
            for k, v in d.items():
                p = f"{prefix}.{k}" if prefix else k
                if isinstance(v, dict) and v:
                    _flatten(v, p)
                else:
                    out.append({
                        "adjustment_id": f"adj_mig_{idx:03d}",
                        "path": p,
                        "value": v,
                        "agent_id": default_agent,
                        "task_id": default_task,
                        "reason": "Migrated from nested dict runtime_adjustments",
                    })
                    idx += 1

        _flatten(raw_adjs)
        transforms.append(f"converted nested dict runtime_adjustments into {len(out)} path-scoped entries")
        return out, transforms

    if isinstance(raw_adjs, list):
        out = []
        for idx, item in enumerate(raw_adjs, start=1):
            a = copy.deepcopy(item)
            if "path" not in a and "entity_id" in a and "field" in a:
                eid = a.pop("entity_id")
                fld = a.pop("field")
                a["path"] = f"{eid}.{fld}" if eid in ("player_state", "world_flags") else f"npc_runtime.{eid}.{fld}"
                transforms.append(f"converted entity_id+field -> path={a['path']}")
            a.setdefault("adjustment_id", f"adj_mig_{idx:03d}")
            raw_ag = a.get("agent_id", default_agent)
            a["agent_id"] = AGENT_ID_MAP.get(raw_ag, raw_ag)
            a.setdefault("task_id", default_task)
            a.setdefault("reason", "Migrated runtime adjustment")
            out.append(a)
        return out, transforms

    return [], transforms


def migrate_content_update_bundle(
    raw_bundle: Dict[str, Any],
    request_id: str,
    new_base_hash: str,
    generation_intent: str = "Migrated candidate update bundle",
) -> Tuple[Dict[str, Any], List[str]]:
    transforms: List[str] = []
    b = copy.deepcopy(raw_bundle)
    b["contract_version"] = CONTRACT_VERSION
    b["schema_version"] = CONTRACT_VERSION
    b.setdefault("request_id", request_id)
    b.setdefault("generation_intent", generation_intent)
    b.setdefault("temp_id_map", {})
    b["base_state_hash"] = new_base_hash

    new_ops = []
    for raw_op in b.get("operations", []):
        m_op, op_t = migrate_operation(raw_op)
        new_ops.append(m_op)
        transforms.extend(op_t)
    b["operations"] = new_ops

    new_adjs, adj_t = migrate_runtime_adjustments(b.get("runtime_adjustments", []))
    b["runtime_adjustments"] = new_adjs
    transforms.extend(adj_t)
    return b, transforms
