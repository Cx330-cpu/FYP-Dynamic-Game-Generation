extends "res://fyp_probe_imp501/probe_base.gd"

var client: GeneratedCheckpoint
var completions: Array = []


func run() -> Dictionary:
	client = ContentRuntime.checkpoint
	client.generation_finished.connect(func(result): completions.append(result.duplicate(true)))
	# Boot the same entry and checkpoint listener used for a human play session.
	var demo = load("res://Scenes/Debug/imp701_demo.tscn").instantiate()
	get_tree().root.add_child(demo)
	for i in 800:
		if scene_is(MENU):
			break
		await ticks(1)
	if not check("menu", "701 playable entry loads the menu", scene_is(MENU), scene_is(MENU)):
		return {}
	level().play.pressed.emit()
	if not check("play", "Play enters the prologue", PROLOGUE, await wait_scene(PROLOGUE)):
		return {}
	var trigger = level().get_node("DialogueAreaTrigger/CollisionShape2D")
	place_player(trigger.global_position)
	for i in 120:
		if balloon():
			break
		await ticks(1)
	await finish_balloons()
	var lever = level().get_node("SwitchSecret")
	place_player(lever.global_position + Vector2(0, 40))
	lever.interaction_area.interact.emit()
	var markers = level().get_node("SecretCoins").markers
	var spawn_deadline := Time.get_ticks_msec() + 15000
	while markers[0].get_child_count() == 0 and Time.get_ticks_msec() < spawn_deadline:
		await ticks(1)
	if not check("lever", "switch spawned collectible coins", markers[0].get_child_count(), markers[0].get_child_count() == 1):
		return {}
	var variant: String = args.name
	if variant == "rollback":
		AtomicPatchApplier.test_fault = "after_node_attach"
	var gold: int = Globals.inventory.coins
	place_player(markers[0].global_position)
	for i in 100:
		if Globals.inventory.coins > gold:
			break
		await ticks(1)
	var s1 := snapshot()
	var observation = WorldRegistry.observations.back().observation if not WorldRegistry.observations.is_empty() else {}
	artefacts.s1_context = WorldRegistry.export_world_context().get("context", {})
	check("coin", "real physics pickup commits gold, observation and S1", observation,
		Globals.inventory.coins == gold + 1 and observation.get("action_type") == "coin_pickup" and s1.state_stage == WorldRegistry.STAGE_S1)
	if not check("automatic", "committed signal started a checkpoint", client.active, not client.active.is_empty()):
		return {}
	check("duplicate", "second checkpoint suppressed", "CHECKPOINT_BUSY", (await client.generate()).get("code") == "CHECKPOINT_BUSY")
	var before_nodes := ContentRuntime.nodes.keys()
	if variant == "advance":
		var start: Vector2 = Globals.player.global_position
		Input.action_press("move_right")
		for i in 5:
			await get_tree().physics_frame
		Input.action_release("move_right")
		check("movement", "directional input moves player while generation is pending", Globals.player.global_position,
			Globals.player.global_position.distance_to(start) > 0.1 and not client.active.is_empty())
		place_player(markers[1].global_position)
	elif variant == "late":
		var end := Time.get_ticks_msec() + 6000
		while not FileAccess.file_exists(str(args.out).path_join("terminal_in_transit")) and Time.get_ticks_msec() < end:
			await ticks(1)
		check("in_transit", "backend completed before second coin; terminal GET delivery paused", variant,
			FileAccess.file_exists(str(args.out).path_join("terminal_in_transit")))
		place_player(markers[1].global_position)
	elif variant == "reset":
		WorldRegistry.experiment_reset()
	if not await wait_completions(1):
		return {}
	var r: Dictionary = completions[0]
	artefacts.first_result = r
	if variant in ["advance", "reset", "rollback", "disconnect", "late", "deadline"]:
		# Let a delayed result settle before reading authority and attached nodes.
		await get_tree().create_timer(1.2, true, false, true).timeout
		var current := snapshot()
		var ok := false
		match variant:
			"advance", "late":
				ok = r.code == "STALE_WORLD_REJECTED" and Globals.inventory.coins == gold + 2 and WorldRegistry.world_version == s1.world_version + 1 and WorldRegistry.history_events.back().type == "coin_pickup"
			"reset":
				ok = r.code == "RESET" and WorldRegistry.world_version == 0 and Globals.inventory.coins == 0 and WorldRegistry.history_events.is_empty()
			"deadline":
				ok = r.code == "CHECKPOINT_TIMEOUT" and r.client_ms >= 65000 and r.client_ms < 65500 and current == s1
			"disconnect":
				ok = r.code == "HTTP_TRANSPORT_ERROR" and current == s1 and Globals.inventory.coins == gold + 1
			"rollback":
				ok = r.code == "PUBLISH_FAILED_ROLLED_BACK" and current.state_hash == s1.state_hash and Globals.inventory.coins == gold + 1 and current.world_history == s1.world_history
		check("isolated", "authoritative outcome survives late/failed work", r, ok and WorldRegistry.content_updates.is_empty() and before_nodes == ContentRuntime.nodes.keys())
		return {"variant": variant}
	if not check("s2", "Godot published and re-exported S2", r, r.ok and r.s2_hash_verified and WorldRegistry.world_version == s1.world_version + 1):
		return {}
	var s2 := snapshot()
	if variant == "transient":
		return {"variant": variant}
	s2_pairs.append({"label": "first", "candidate": client.last_envelope.candidate_world, "s2": s2})
	var replay := ContentRuntime.applier.apply(client.last_envelope)
	check("replay", "identical success cannot commit, award or attach twice", replay,
		not replay.ok and snapshot() == s2 and Globals.inventory.coins == gold + 1 and WorldRegistry.content_updates.size() == 1)
	if variant == "real":
		# Select from actual generated changes only after S2 has been committed.
		for id in WorldRegistry.content_definitions.npcs:
			var npc: Dictionary = WorldRegistry.content_definitions.npcs[id]
			var changed: Dictionary = r.changes
			if id in changed.npcs.created + changed.npcs.updated or npc.get("active_dialogue_id") in changed.dialogues.created + changed.dialogues.updated:
				if npc_node(id):
					var real_line := await talk(id)
					check("real_interaction", "opened generated NPC dialogue in engine", real_line, not real_line.get("label_text", "").is_empty())
					return {"variant": variant}
		check("real_interaction", "automated driver found no changed dialogue to exercise", r.changes, false)
		return {"variant": variant}
	var line := await talk("npc_g1_scribe")
	check("node", "generated actor and authored choice visible", line, line.get("responses", []).has("签下记录") and line.get("character") == "巡游书记")
	await choose("签下记录")
	await close_dialogue()
	check("interact", "playing generated choice commits its flag and observation", WorldRegistry.world_flags,
		WorldRegistry.world_flags.get("scribe_signed_%d" % s1.world_version) == true and WorldRegistry.observations.back().observation.action_type == "dialogue_choice")
	if await wait_completions(2):
		var second: Dictionary = completions[1]
		check("continuous", "second accepted update changes the dialogue and advances one more version", second,
			second.ok and second.s2_hash_verified and WorldRegistry.world_version == s2.world_version + 2 and WorldRegistry.content_updates.size() == 2)
		var revised := await talk("npc_g1_scribe")
		check("revised", "same NPC now delivers revised content", revised, revised.get("label_text") != line.get("label_text") and revised.get("responses", []).has("签下记录"))
	artefacts.final_context = WorldRegistry.export_world_context().get("context", {})
	return {"variant": variant, "completions": completions}


func wait_completions(count: int) -> bool:
	var end := Time.get_ticks_msec() + 70000
	while completions.size() < count and Time.get_ticks_msec() < end:
		await ticks(1)
	return check("finished_%d" % count, "checkpoint signalled its terminal result", completions.size(), completions.size() >= count)
