"""Deterministic G4 model-boundary fixture derived from the archived Godot opening replay."""
import json
from pathlib import Path

from app.services.task_coordination import AGENT_DOMAINS

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fyp/tests/imp702/fixtures/g1_opening/e2e.json"
ROLES = dict(zip(AGENT_DOMAINS, ("world", "narrative", "quest"), strict=True))


def archives():
    script = json.loads(FIXTURE.read_bytes())
    return {step["step_id"]: json.loads((ROOT / step["raw_text_from"]["file"]).read_bytes())
            for step in script["steps"]}


def script_for_archive(audit):
    b0 = audit["b0"]
    tasks, outputs = [], {}
    for role, task_id in ROLES.items():
        domains = AGENT_DOMAINS[role]
        operations = [{**op, "agent_id": role, "task_id": task_id} for op in b0["operations"] if op["domain"] in domains]
        adjustments = [{**adj, "agent_id": role, "task_id": task_id} for adj in b0["runtime_adjustments"]
                       if role == "agent_quest_event"]
        if not operations and not adjustments:
            continue
        upstream = ["world", "narrative"] if task_id == "quest" else []
        tasks.append(dict(task_id=task_id, agent_id=role, objective="离线固定响应",
                          allowed_domains=sorted(domains), depends_on=upstream,
                          required_inputs=["$" + dependency + ".candidate" for dependency in upstream],
                          produced_outputs=["candidate"],
                          write_set=sorted({f"{op['domain']}.{op['target_id']}" for op in operations} |
                                           {"runtime_state." + adj["path"] for adj in adjustments})))
        outputs[task_id] = {"summary": "离线固定响应", "operations": operations, "runtime_adjustments": adjustments}
    return {"intent": b0["generation_intent"], "plan": {"tasks": tasks}, "outputs": outputs}


def scenarios():
    replay = archives()
    return {"opening_completed": script_for_archive(replay["archived_playable"]),
            "quest_accepted": script_for_archive(replay["archived_quest_followup"])}
