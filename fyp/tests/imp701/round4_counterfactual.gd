extends "res://fyp_probe_imp501/probe_base.gd"

## Offline, player-driven reconstruction. Only the prevalidated diagnostic envelope
## is applied; the quest controller does not start the generation service.
func run() -> Dictionary:
	var report := {"label": "HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE", "rq2": false}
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
	# The transport prefixes the original request_id with the manual session ID.
	var expected := recorded.duplicate(true)
	expected.request_id = context.request_id
	if not check("exact_context", "compare whole snapshot, observation and capabilities", context.world_snapshot.state_hash,
			CanonicalHash.plain_json(context).text == CanonicalHash.plain_json(expected).text):
		return report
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
	var greet := await talk("npc_gen_warden")
	check("choices", "herb_given enables thanks and hides where", greet,
		greet.get("responses", []).has("我已经带来了月光草。") and not greet.get("responses", []).has("药师在哪里？"))
	await choose("我已经带来了月光草。")
	var thanks := await wait_line()
	artefacts["thanks_observation"] = WorldRegistry.observations.back().observation.duplicate(true)
	check("thanks", "new thanks_done node displayed", thanks, "感谢你" in thanks.get("label_text", ""))
	await choose("接下来我该做什么？")
	var guide := await wait_line()
	check("guide", "authored guide displayed", guide, "东边" in guide.get("label_text", ""))
	await finish_balloons()
	var after: Dictionary = WorldRegistry.export_world_context().context
	artefacts["after_context"] = after
	artefacts["event_log"] = ContentRuntime.event_log.duplicate(true)
	var rt: Dictionary = after.world_snapshot.runtime_state
	var first: Dictionary = artefacts.thanks_observation
	var last: Dictionary = after.player_observation
	check("gameplay", "thanks fired the event once; guide recorded a choice with no state delta or second reward", last,
		first.world_version_before == 7 and first.world_version_after == 8
		and last.world_version_before == 8 and last.world_version_after == 8 and last.committed_state_deltas.is_empty()
		and rt.world_flags.get("__evt__we_herb_quest_completed") == "fired"
		and rt.world_flags.get("we_herb_quest_completed_active") == true
		and rt.player_state.gold == 3 and rt.player_state.inventory == context.world_snapshot.runtime_state.player_state.inventory)
	return report
