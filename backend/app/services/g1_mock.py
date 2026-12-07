"""Explicitly synthetic local playtest provider. Never loaded by the real profile."""
import json

from app.llm.client import ModelClient
from app.llm.providers.mock import MockProvider, mock_response


def playtest_response(request):
    snap = json.loads(request.messages[-1]["content"])["world_snapshot"]
    region = snap["runtime_state"]["player_state"]["current_region_id"]
    npc, dialogue = "npc_g1_scribe", "dlg_g1_scribe"
    version = snap["world_version"]
    line = f"我已记下你在这里的行动。这是第 {version} 卷记录。"
    nodes = {"start": {"text": line, "choices": [
        {"id": "sign", "text": "签下记录", "effects": [{"op": "set_flag", "key": f"scribe_signed_{version}", "value": True}]},
        {"id": "leave", "text": "告辞", "effects": []}]}}
    operations = []

    def operation(domain, target, op, patch):
        operations.append(dict(op_id="op_" + target, domain=domain, target_id=target, op=op, patch=patch,
                               agent_id="single_agent_baseline", task_id="g1", reason="本地模拟试玩"))

    if npc in snap["content_definitions"]["npcs"]:
        operation("dialogues", dialogue, "update", {"nodes": nodes})
    else:
        operation("npcs", npc, "create", dict(name="巡游书记", role="scribe", faction="travellers", personality="好奇",
                  archetype_prefab="npc_guard", home_region_id=region, default_position={"x": 2, "y": 3},
                  active_dialogue_id=dialogue, allowed_behaviors=["talk"]))
        operation("dialogues", dialogue, "create", dict(speaker_npc_id=npc, entry_node="start", nodes=nodes))
    return mock_response(json.dumps(dict(decision="update", generation_intent="本地模拟记录玩家行动",
                                        operations=operations, runtime_adjustments=[]), ensure_ascii=False))


class MockModelClient(ModelClient):
    def __init__(self, profile):
        super().__init__(profile, MockProvider(default=playtest_response, delay_s=0.35))
