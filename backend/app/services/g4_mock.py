"""Explicit scripted model responses for local G4 development runs."""
import json
from pathlib import Path

from app.core.version import CONTRACT_VERSION
from app.llm.client import ModelClient
from app.llm.config import ModelProfile, RetryPolicy
from app.llm.providers.mock import MockProvider, mock_response


def scripted_g4_client(path):
    scenarios = json.loads(Path(path).read_text(encoding="utf-8"))

    def respond(request):
        data = json.loads(request.messages[-1]["content"])
        context = data.get("world_context") or data["original_s1"]
        observation = context["player_observation"]
        scenario = scenarios.get(observation["action_type"], {})
        if "target_ids" in scenario and not set(scenario["target_ids"]) <= set(observation["target_ids"]):
            scenario = {}
        intent = scenario.get("intent", "本地模拟模型选择保留世界")
        response = {"contract_version": CONTRACT_VERSION}
        if data["stage"] == "g4_impact":
            response.update(request_id=context["request_id"], observation_id=observation["observation_id"],
                            no_update_needed=not scenario, update_rationale=intent)
        elif data["stage"] == "g4_plan":
            response.update(plan_id=f"plan_{context['request_id']}_{data['replan_count']}",
                            request_id=data["request_id"], base_world_version=data["base_world_version"],
                            base_state_hash=data["base_state_hash"], replan_count=data["replan_count"], **scenario["plan"])
        else:
            task = data["task"]
            response.update(task_id=task["task_id"], agent_id=task["agent_id"], **scenario["outputs"][task["task_id"]])
        return mock_response(json.dumps(response, ensure_ascii=False))

    profile = ModelProfile(profile_id="g4_scripted", model_id="scripted", purpose="mock_test", provider="mock",
                           retry=RetryPolicy(max_network_retries=0, max_format_retries=0),
                           max_output_tokens=8192, concurrency_limit=3)
    return ModelClient(profile, MockProvider(default=respond))
