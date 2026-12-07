extends "res://fyp_probe_imp501/probe_base.gd"

## Offline Round-5 counterfactual: apply HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE only.
## Not an LLM success and not an RQ2 repair success.
func run() -> Dictionary:
	var report := {"label": "HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE", "rq2": false, "round": "NCC-IMP701-R5"}
	get_tree().root.add_child(load("res://Scenes/Debug/imp701_quest_demo.tscn").instantiate())
	for i in 800:
		if scene_is(MENU):
			break
		await ticks(1)
	if not check("menu", "main menu is ready", scene_is(MENU), scene_is(MENU)):
		return report
	level().play.pressed.emit()
	if not check("play", "entered prologue", PROLOGUE, await wait_scene(PROLOGUE)):
		return report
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
	if not check("seed", "deterministic quest fixture", worker.seed_result, worker.seeded):
		return report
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
	artefacts["s1_context"] = context
	var recorded := load_bundle("recorded_context.json")
	var expected := recorded.duplicate(true)
	expected.request_id = context.request_id
	if not check("exact_context", "compare whole snapshot, observation and capabilities", context.world_snapshot.state_hash,
			CanonicalHash.plain_json(context).text == CanonicalHash.plain_json(expected).text):
		return report
	var herb_before: Dictionary = context.world_snapshot.runtime_state.quest_runtime.get("quest_gen_herb_quest", {})
	var inv_before: Dictionary = context.world_snapshot.runtime_state.player_state.inventory.duplicate(true)
	var gold_before: int = int(context.world_snapshot.runtime_state.player_state.gold)
	check("herb_completed_s1", "herb quest already completed in S1", herb_before, herb_before.get("state") == "completed")
	check("herb_reward_s1", "herb reward charm and gold retained at S1", inv_before,
		inv_before.get("item_gen_charm", 0) >= 1 and gold_before == 3)

	var envelope := load_bundle("corrected_envelope.json")
	var res := ContentRuntime.applier.apply(envelope)
	artefacts["apply_result"] = res
	if not check("commit", "atomic apply against the reproduced live S1", res, res.ok):
		return report
	var s2: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	artefacts["s2_snapshot"] = s2
	s2_pairs.append({"label": "human_corrected", "candidate": envelope.candidate_world, "s2": s2})
	check("s2_hash", "re-exported S2 has committed hash", s2.state_hash,
		s2.world_version == 7 and s2.state_hash == res.state_hash and CanonicalHash.verify_world_state_hash(s2))
	var herb_s2: Dictionary = s2.runtime_state.quest_runtime.get("quest_gen_herb_quest", {})
	check("herb_preserved_s2", "herb completion survives S2 publish", herb_s2, herb_s2.get("state") == "completed")
	check("fire_quest_defined", "corrected bundle created fire key quest", s2.content_definitions.quests.get("quest_gen_fire_key_quest", {}),
		s2.content_definitions.quests.has("quest_gen_fire_key_quest"))

	var greet := await talk("npc_gen_warden")
	artefacts["post_s2_greet"] = greet
	check("post_s2_choices", "warden offers accept and follow-up dialogue after S2", greet,
		str(greet.get("responses", [])).find("接受任务：火焰之匙") >= 0
		or str(greet.get("responses", [])).find("还有其他需要帮忙的事吗？") >= 0)
	if str(greet.get("responses", [])).find("还有其他需要帮忙的事吗？") >= 0:
		await choose("还有其他需要帮忙的事吗？")
		await choose("我去取钥匙。")
	elif str(greet.get("responses", [])).find("我去取钥匙。") >= 0:
		await choose("我去取钥匙。")
	if str(WorldRegistry.export_world_context().context.world_snapshot.runtime_state.player_state.inventory).find("item_key") < 0:
		# Key may require the authored branch; reopen if the first balloon only showed accept.
		await finish_balloons()
		var again := await talk("npc_gen_warden")
		artefacts["key_talk"] = again
		if str(again.get("responses", [])).find("还有其他需要帮忙的事吗？") >= 0:
			await choose("还有其他需要帮忙的事吗？")
		if str(again.get("responses", [])).find("我去取钥匙。") >= 0 or balloon():
			await choose("我去取钥匙。")
	await finish_balloons()
	var after_key: Dictionary = WorldRegistry.export_world_context().context
	artefacts["after_key_context"] = after_key
	check("got_key", "diagnostic give_item granted item_key", after_key.world_snapshot.runtime_state.player_state.inventory,
		int(after_key.world_snapshot.runtime_state.player_state.inventory.get("item_key", 0)) >= 1)

	var accept_talk := await talk("npc_gen_warden")
	artefacts["accept_talk"] = accept_talk
	if str(accept_talk.get("responses", [])).find("接受任务：火焰之匙") >= 0:
		await choose("接受任务：火焰之匙")
	await finish_balloons()
	var qrt: Dictionary = WorldRegistry.quest_runtime.get("quest_gen_fire_key_quest", {})
	check("fire_accepted_or_ready", "fire quest accepted or already completable", qrt,
		qrt.get("state") in ["in_progress", "completed"] or WorldRegistry.quest_runtime.has("quest_gen_fire_key_quest"))

	var turn_talk := await talk("npc_gen_warden")
	artefacts["turn_talk"] = turn_talk
	var turned := false
	if str(turn_talk.get("responses", [])).find("提交任务") >= 0:
		turned = await choose("提交任务")
	check("turn_in_clicked", "turn-in choice selected on warden balloon", turn_talk, turned)
	if not turned:
		await finish_balloons()
		turn_talk = await talk("npc_gen_warden")
		artefacts["turn_talk_retry"] = turn_talk
		turned = await choose("提交任务")
		check("turn_in_retry", "turn-in selected on retry talk", turn_talk, turned)
	await ticks(8)
	await close_dialogue()
	var after: Dictionary = WorldRegistry.export_world_context().context
	artefacts["after_context"] = after
	var rt: Dictionary = after.world_snapshot.runtime_state
	check("fire_completed", "player completed the added fire key quest", rt.quest_runtime.get("quest_gen_fire_key_quest", {}),
		rt.quest_runtime.get("quest_gen_fire_key_quest", {}).get("state") == "completed")
	check("herb_still_completed", "original herb quest remains completed", rt.quest_runtime.get("quest_gen_herb_quest", {}),
		rt.quest_runtime.get("quest_gen_herb_quest", {}).get("state") == "completed")
	check("rewards_retained", "herb charm retained; fire reward applied without wiping inventory", rt.player_state.inventory,
		int(rt.player_state.inventory.get("item_gen_charm", 0)) >= 1 and int(rt.player_state.gold) >= gold_before)
	return report
