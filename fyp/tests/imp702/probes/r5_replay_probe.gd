extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Experiments A1/A2 (Human Output Control, legacy reproduction). Reproduces the exact
# NCC-IMP701-R5 S1 in the legacy_arcane_v1 world (quest demo, slice_v1 seed, herb quest
# turned in at cell (3,2)), then requests one G1 generation through the unchanged
# /v1/world/update chain. The backend replays, at the model-response boundary:
#   --variant=a1  the archived R5 raw output   (ARCHIVED_MODEL_OUTPUT)  -> REJECTED_KEEP_S1
#   --variant=a2  the human-corrected R5 output (HUMAN_CORRECTED_MODEL_OUTPUT) -> S2, then play
# Neither result is an LLM success or an RQ2 repair result.

const R5_HASH := "sha256:c372a0f054e1b5fa5a8b336ae4d9ba958ed6e66e8371afdf66cf3ac7d193b730"


func reach_r5_s1() -> Dictionary:
	get_tree().root.add_child(load("res://Scenes/Debug/imp701_quest_demo.tscn").instantiate())
	for i in 800:
		if scene_is(MENU):
			break
		await ticks(1)
	level().play.pressed.emit()
	if not check("R00", "legacy menu Play enters the original prologue", PROLOGUE, await wait_scene(PROLOGUE)):
		return {}
	var worker = get_tree().root.get_node("IMP701QuestDemoWorker")
	worker.checkpoint_locked = true
	place_player(level().get_node("DialogueAreaTrigger/CollisionShape2D").global_position)
	for i in 120:
		if balloon():
			break
		await ticks(1)
	await finish_balloons()
	for i in 600:
		if worker.seeded or worker.seed_failed:
			break
		await ticks(1)
	if not check("R01", "deterministic slice_v1 seed", worker.seed_result, worker.seeded):
		return {}
	await talk("npc_gen_warden")
	await choose("接受任务")
	await close_dialogue()
	await talk("npc_gen_herbalist")
	await choose("守林人需要一株月光草。")
	await finish_balloons()
	await talk("npc_gen_warden")
	place_player(cell_pos({"x": 3, "y": 2}))
	await ticks(2)
	await choose("提交任务")
	await close_dialogue()
	var context: Dictionary = WorldRegistry.export_world_context().context
	var expected := load_data("r5_recorded_context.json")
	expected.request_id = context.request_id
	artefacts["s1_context"] = context
	if not check("R02", "reproduced S1 context equals the recorded R5 context (all but request_id)", context.world_snapshot.state_hash,
			CanonicalHash.plain_json(context).text == CanonicalHash.plain_json(expected).text
			and context.world_snapshot.state_hash == R5_HASH):
		return {}
	return context


func run() -> Dictionary:
	var variant: String = args.get("variant", "")
	var report := {"variant": variant, "counts_as_llm_success": false, "counts_as_rq2": false}
	check("R-1", "legacy profile and variant selected", {"profile": WorldRegistry.profile_id, "variant": variant},
		WorldRegistry.profile_id == WorldProfiles.LEGACY and variant in ["a1", "a2"])
	var context := await reach_r5_s1()
	if context.is_empty():
		return report
	var s1_version := WorldRegistry.world_version
	var defs_before: String = CanonicalHash.plain_json(WorldRegistry.content_definitions).text
	var result: Dictionary = await ContentRuntime.checkpoint.generate()
	artefacts["generation_result"] = result
	var src: Dictionary = result.get("generation_source", {})
	report["generation_source"] = src
	if variant == "a1":
		check("A1-1", "archived R5 output replays to REJECTED_KEEP_S1 through the unchanged chain",
			{"code": result.get("code"), "label": src.get("label"), "step": src.get("step_id")},
			not result.get("ok", true) and result.get("code") == "REJECTED_KEEP_S1"
			and src.get("label") == "ARCHIVED_MODEL_OUTPUT" and src.get("decision") == "STEP")
		check("A1-2", "S1 stays authoritative (version, hash, definitions unchanged)",
			{"version": WorldRegistry.world_version, "hash": WorldRegistry.last_committed.state_hash},
			WorldRegistry.world_version == s1_version and WorldRegistry.last_committed.state_hash == R5_HASH
			and CanonicalHash.plain_json(WorldRegistry.content_definitions).text == defs_before
			and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
		var greet := await talk("npc_gen_warden")
		await close_dialogue()
		check("A1-3", "play continues on S1 after the rejection (no hidden plot, no retry)", greet,
			not greet.is_empty() and ContentRuntime.checkpoint.active.is_empty()
			and not WorldRegistry.content_definitions.quests.has("quest_gen_fire_key_quest"))
		return report

	check("A2-1", "human-corrected R5 output is validated and committed as S2 through the unchanged chain",
		{"ok": result.get("ok"), "code": result.get("code", ""), "label": src.get("label"), "version": WorldRegistry.world_version},
		result.get("ok", false) and src.get("label") == "HUMAN_CORRECTED_MODEL_OUTPUT" and src.get("decision") == "STEP"
		and result.get("s2_hash_verified", false))
	if not result.get("ok", false):
		return report
	var s2: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	artefacts["s2_snapshot"] = s2
	s2_pairs.append({"label": "HUMAN_CORRECTED_MODEL_OUTPUT", "candidate": ContentRuntime.checkpoint.last_envelope.candidate_world, "s2": s2})
	var counterfactual := load_data("r5_counterfactual_s2.json")
	check("A2-2", "S2 content equals the IMP-701 offline counterfactual S2 content", s2.state_hash,
		s2.world_version == s1_version + 1
		and CanonicalHash.plain_json(s2.content_definitions).text == CanonicalHash.plain_json(counterfactual.content_definitions).text)
	var herb_s2: Dictionary = s2.runtime_state.quest_runtime.get("quest_gen_herb_quest", {})
	check("A2-3", "herb completion and rewards survive the S2 commit", {"herb": herb_s2, "inv": s2.runtime_state.player_state.inventory},
		herb_s2.get("state") == "completed" and int(s2.runtime_state.player_state.inventory.get("item_gen_charm", 0)) >= 1)
	var gold_before: int = int(context.world_snapshot.runtime_state.player_state.gold)

	var greet := await talk("npc_gen_warden")
	artefacts["post_s2_greet"] = greet
	var responses := str(greet.get("responses", []))
	if responses.find("还有其他需要帮忙的事吗？") >= 0:
		await choose("还有其他需要帮忙的事吗？")
	await choose("我去取钥匙。")
	await finish_balloons()
	var inv: Dictionary = WorldRegistry.export_world_context().context.world_snapshot.runtime_state.player_state.inventory
	check("A2-4", "the corrected dialogue grants item_key through a real choice", inv, int(inv.get("item_key", 0)) >= 1)
	var accept := await talk("npc_gen_warden")
	artefacts["accept_talk"] = accept
	if str(accept.get("responses", [])).find("接受任务：火焰之匙") >= 0:
		await choose("接受任务：火焰之匙")
	await finish_balloons()
	var turn := await talk("npc_gen_warden")
	artefacts["turn_talk"] = turn
	var turned := await choose("提交任务")
	await ticks(8)
	await close_dialogue()
	var rt: Dictionary = WorldRegistry.export_world_context().context.world_snapshot.runtime_state
	check("A2-5", "player accepts and completes the added fire key quest", rt.quest_runtime.get("quest_gen_fire_key_quest", {}),
		turned and rt.quest_runtime.get("quest_gen_fire_key_quest", {}).get("state") == "completed")
	check("A2-6", "herb quest stays completed; rewards retained", {"herb": rt.quest_runtime.get("quest_gen_herb_quest", {}),
		"inv": rt.player_state.inventory, "gold": rt.player_state.gold},
		rt.quest_runtime.get("quest_gen_herb_quest", {}).get("state") == "completed"
		and int(rt.player_state.inventory.get("item_gen_charm", 0)) >= 1 and int(rt.player_state.gold) >= gold_before)
	return report
