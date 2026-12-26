extends "res://fyp_probe_imp702/goal_probe_base.gd"

## Exercises the main menu, spawned player, physics movement and dialogue controls.
## Model responses are supplied by the explicit offline replay server.
func run() -> Dictionary:
	var variant: String = args.variant
	var started := await start_goal_game()
	var player = Globals.player
	var spawn: Vector2 = player.global_position
	await _move("move_up", 20)
	check("G1O01", "new adventure starts masked at actual spawn with controls blocked", snapshot(),
		started and ContentRuntime.adventure_start.pending and not player.controls_enabled
		and player.global_position == spawn and WorldRegistry.world_version == 1)
	await _read_dialogue()
	if variant == "exit_experiment":
		return await _exit_experiment()
	if variant == "cancel":
		await _test_cancel()
		return {}
	if variant == "uncapped_cancel":
		await _wait_for(func(): return policy().telemetry.count("opening_attempt_finished") == 1)
		ContentRuntime.adventure_start._button.pressed.emit()
		await _wait_for(func(): return scene_is(MENU))
		await get_tree().create_timer(2.0).timeout
		check("G1O19", "cancelling between attempts stops unbounded retries", telemetry_events(),
			scene_is(MENU) and policy().telemetry.count("opening_attempt_started") == 1
			and WorldRegistry.content_updates.is_empty())
		return {}
	var expected: int = {"retry": 2, "third_attempt": 3, "uncapped": 3, "exhausted": 2}.get(variant, 1)
	await _wait_for(func(): return policy().telemetry.count("opening_finished") > 0)
	var rows := telemetry_events()
	artefacts["opening"] = rows
	var attempts: Array = rows.filter(func(row): return row.event == "opening_attempt_finished")
	check("G1O02", "each attempt is separately recorded", attempts, attempts.size() == expected)
	if attempts.size() != expected:
		return {}
	if variant in ["exhausted", "rejected", "dry_run", "budget", "timeout"]:
		var last: Dictionary = attempts[-1].data
		var codes := {"exhausted": "OPENING_NO_PROGRESS_PATH", "rejected": "REJECTED_KEEP_S1",
			"dry_run": "UPSTREAM_LLM_ERROR", "budget": "HTTP_429", "timeout": "HTTP_TRANSPORT_ERROR"}
		var terminal := {"dry_run": "REAL_CALLS_DISABLED", "timeout": "SERVICE_UNAVAILABLE"}
		var status: String = terminal.get(variant, "NO_PLAYABLE_OPENING")
		check("G1O03", "rejected candidate left no S2 or partial world and player is gated", last.code,
			last.code == codes[variant] and ContentRuntime.adventure_start.pending and not player.controls_enabled
			and WorldRegistry.content_updates.is_empty() and WorldRegistry.world_version == 2
			and WorldRegistry.content_definitions.regions.size() == 1 and ContentRuntime.nodes.is_empty())
		check("G1O11", "terminal status distinguishes unavailable service from unplayable opening",
			rows[-1].data, rows[-1].data.status == status)
		if variant == "dry_run":
			var message: String = ContentRuntime.adventure_start._status.text
			check("G1O18", "disabled calls explain dry-run and do not consume the remaining attempt slots", message,
				message.contains("真实模型调用已禁用") and last.model_usage.calls_sent == 0
				and ContentRuntime.adventure_start.max_attempts() == 5)
		ContentRuntime.adventure_start._button.pressed.emit()
		await _wait_for(func(): return scene_is(MENU))
		check("G1O04", "terminal failure can return to the main menu", {}, scene_is(MENU))
		return {}
	var result: Dictionary = attempts[-1].data
	check("G1O05", "S2 hash, opening path and audit precede control release", result,
		result.get("ok", false) and result.get("s2_hash_verified", false) and player.controls_enabled
		and not result.get("opening_path", {}).is_empty() and WorldRegistry.world_version == 3
		and policy().telemetry.count("player_control_released") == 1 and WorldRegistry.content_updates.size() == 1)
	if not result.get("ok", false):
		return {}
	s2_pairs.append({"label": "opening", "candidate": ContentRuntime.checkpoint.last_envelope.candidate_world, "s2": snapshot()})
	track_s2()
	if variant in ["retry", "third_attempt", "uncapped"]:
		var rejected: Dictionary = attempts[0].data
		var paths: Dictionary = WorldRegistry.content_definitions.regions
		check("G1O06", "archive rejection and regeneration have distinct sources and one base", attempts,
			rejected.code == "REJECTED_KEEP_S1" and rejected.request_id != result.request_id
			and rejected.base_state_hash == result.base_state_hash and policy().telemetry.count("opening_finished") == 1
			and paths.has("reg_whisper_paths") and paths.size() == 2)
		if variant in ["third_attempt", "uncapped"]:
			check("G1O17", "third attempt is the only committed opening", attempts,
				attempts[1].data.code == "OPENING_NO_PROGRESS_PATH" and attempts[1].data.base_state_hash == result.base_state_hash
				and attempts[1].data.request_id != rejected.request_id and result.attempt == 3)
		if variant == "uncapped":
			check("G1O20", "no local opening cap applied", ContentRuntime.adventure_start.max_attempts(),
				ContentRuntime.adventure_start.max_attempts() == 0)
		var whisper_exit: DynamicExit = ContentRuntime.nodes.get("exit:reg_sanctuary:exit_to_whisper_paths")
		await _walk_towards(whisper_exit.global_position, "move_right")
		await _wait_for(func(): return scene_is(DYNAMIC))
		await _wait_for(func(): return policy().telemetry.count("checkpoint_eligible") > 0)
		check("G1O07", "partial chapter permits normal entry and an eligible follow-up", WorldRegistry.current_region_id,
			WorldRegistry.current_region_id == "reg_whisper_paths" and policy().telemetry.count("checkpoint_eligible") > 0)
		return {}
	var exit_node: DynamicExit = ContentRuntime.nodes.get("exit:reg_sanctuary:exit_to_crossroads")
	if variant == "generation_freeze":
		check("G1L01", "sanctuary door displays the committed destination name", exit_node.get_node("Destination").text,
			_exit_labels_match())
	if not result.opening_path.get("native_steps", []).is_empty():
		var switch_node: SwitchObject = level().get_node("SwitchDoor")
		var approach: Dictionary = result.opening_path.native_steps[0].approach
		await _align_axis(1, approach.y)
		await _align_axis(0, approach.x)
		await _move("move_up", 21)
		var nearest = Globals.player.interaction_finder.nearest_interaction
		await _tap("primary")
		await ticks(6)
		check("G1O10", "normal interaction opened the shipped sanctuary door",
			{"position": str(Globals.player.global_position), "approach": approach,
			"switch": str(switch_node.global_position), "nearest": str(nearest)}, switch_node.state)
		await _align_axis(1, approach.y)
	await _walk_towards(exit_node.global_position, "move_up")
	if variant == "generation_freeze":
		await _check_generation_freeze()
	await _wait_for(func(): return scene_is(DYNAMIC) and policy().results.size() > 0)
	if variant == "generation_freeze":
		check("G1L03", "every exit in the generated crossroads names its destination", ContentRuntime.nodes.keys(),
			_exit_labels_match())
	check("G1O08", "normal movement entered the generated crossroads",
		{"region": WorldRegistry.current_region_id, "player": str(Globals.player.global_position),
			"last_exit_target": result.opening_path.steps[0]},
		WorldRegistry.current_region_id == "reg_crossroads" and policy().results.size() > 0)
	var npc = ContentRuntime.nodes.get("npc:npc_crossroads_guard")
	if not is_instance_valid(npc):
		return {}
	await _move("move_up", 12)
	await _tap("primary")
	await _wait_for(func(): return balloon() != null)
	if variant == "recovery":
		# Inject only a no-delta failure record in the actual action signal turn.
		# The accepted quest and its generation still come from real input.
		WorldRegistry.committed.connect(_record_failed_interaction)
	await _read_dialogue("接受任务")
	if variant in ["followup_auto_retry", "followup_auto_cancel"]:
		await _check_auto_followup(variant)
		return {}
	var needs_recovery := variant in ["recovery", "uncapped_continuation"]
	if needs_recovery:
		await _wait_for(func(): return policy().results.size() >= 2)
		var failed: Dictionary = policy().results[-1]
		var base: Dictionary = snapshot()
		var previous_pose: Vector2 = Globals.player.global_position
		if variant == "recovery":
			var latest_obs := WorldRegistry.export_world_context()
			check("G1O12", "failed observation does not mask the committed quest action (U-37)", latest_obs,
				latest_obs.ok and latest_obs.context.player_observation.action_type == "quest_accepted"
				and WorldRegistry.observations[-1].observation.action_type == "generation_probe_failed_interaction")
		var failure_code := "REJECTED_KEEP_S1" if variant == "recovery" else "HTTP_429"
		check("G1O13", "failed follow-up kept S1 and recovery stayed enabled", failed,
			failed.code == failure_code and Globals.player.controls_enabled and WorldRegistry.content_updates.size() == 1
			and base.runtime_state.quest_runtime.quest_four_orbs.state == "in_progress"
			and not policy().budget_exhausted and not policy()._recovery_button.disabled)
		policy()._recovery_button.pressed.emit()
		await _wait_for(func(): return WorldRegistry.content_updates.size() == 2)
		check("G1O14", "recovery used latest version and preserved quest, pose and bag", WorldRegistry.content_updates,
			WorldRegistry.content_updates.size() == 2 and snapshot().runtime_state.player_state.inventory == base.runtime_state.player_state.inventory
			and snapshot().runtime_state.quest_runtime == base.runtime_state.quest_runtime and Globals.player.global_position == previous_pose
			and WorldRegistry.content_updates[-1].base_state_hash == base.state_hash)
	else:
		await _wait_for(func(): return WorldRegistry.content_updates.size() == 2)
	var followup: Dictionary = policy().results[-1] if not policy().results.is_empty() else {}
	check("G1O09", "actual quest choice triggers next archived response and S2", followup,
		followup.get("ok", false) and followup.get("generation_source", {}).get("step_id") == "archived_quest_followup"
		and followup.get("reasons", []).has("player_requested_recovery" if needs_recovery else "quest_state")
		and WorldRegistry.content_updates.size() == 2)
	artefacts["events"] = telemetry_events()
	artefacts["content_updates"] = WorldRegistry.content_updates
	save_final_state()
	return {}


func _exit_experiment() -> Dictionary:
	var deadline := Time.get_ticks_msec() + 45000
	while policy().telemetry.count("opening_finished") == 0 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var timed_out := policy().telemetry.count("opening_finished") == 0
	if timed_out:
		ContentRuntime.checkpoint.invalidate("EXPERIMENT_TIMEOUT")
	var rows := telemetry_events()
	var attempts: Array = rows.filter(func(row): return row.event == "opening_attempt_finished")
	var releases: Array = rows.filter(func(row): return row.event == "player_control_released")
	var commits := WorldRegistry.content_updates.size()
	var s2_ok: bool = not timed_out and not attempts.is_empty() and attempts[-1].data.get("s2_hash_verified", false)
	var witness: Dictionary = attempts[-1].data.get("opening_path", {}) if s2_ok else {}
	var exits: Array = witness.get("steps", []).filter(func(step):
		return step.kind == "exit" and step.region == "reg_sanctuary" and step.target != "reg_sanctuary")
	var validated: bool = s2_ok and not exits.is_empty() and commits == 1 and releases.size() == 1
	if validated:
		s2_pairs.append({"label": "opening", "candidate": ContentRuntime.checkpoint.last_envelope.candidate_world, "s2": snapshot()})
	return {"events": rows, "timed_out": timed_out, "playable_exit_committed": validated,
		"destination": exits[0].target if validated else "", "commit_count": commits}


func _exit_labels_match() -> bool:
	var defs: Dictionary = WorldRegistry.content_definitions
	var checked := 0
	for door in ContentRuntime.nodes.values():
		if not door is DynamicExit:
			continue
		var target: String = defs.regions[door.region_id].exits[door.exit_id].target_region_id
		var label: Label = door.get_node_or_null("Destination")
		if label == null or label.text != "前往 " + defs.regions[target].name or not label.is_visible_in_tree():
			return false
		checked += 1
	return checked > 0


func _check_generation_freeze() -> void:
	var in_flight := await _wait_for(func(): return not ContentRuntime.checkpoint.active.is_empty())
	if not in_flight:
		check("G1L02", "player is locked while generation is active", {}, false)
		return
	var player: Player = Globals.player
	var pose := player.global_position
	var version := WorldRegistry.world_version
	await _move("move_up", 12)
	await _tap("primary")
	check("G1L02", "attempted movement and interaction leave the player and world still",
		{"locked": player.generation_locked, "position": str(player.global_position), "version": WorldRegistry.world_version},
		player.generation_locked and not player.controls_enabled and player.global_position == pose
		and WorldRegistry.world_version == version and balloon() == null)
	await _wait_for(func(): return not policy().running)
	check("G1L04", "player control resumes once the reply is processed", {"locked": player.generation_locked},
		player.controls_enabled and not player.generation_locked and not policy().running)


func _check_auto_followup(variant: String) -> void:
	if variant == "followup_auto_cancel":
		var scheduled := await _wait_for(func(): return policy().telemetry.count("generation_retry_scheduled") == 1)
		var version := WorldRegistry.world_version
		var locked_between_attempts: bool = Globals.player.generation_locked and not Globals.player.controls_enabled
		if scheduled:
			policy()._recovery_button.pressed.emit()
		await get_tree().create_timer(2.0).timeout
		check("G1F02", "cancelling the queued follow-up does not send another request", telemetry_events(),
			scheduled and locked_between_attempts and policy().telemetry.count("generation_retry_cancelled") == 1
			and policy().telemetry.count("generation_started") == 2 and WorldRegistry.world_version == version
			and WorldRegistry.content_updates.size() == 1 and Globals.player.controls_enabled)
		return
	await _wait_for(func(): return WorldRegistry.content_updates.size() == 2)
	var rows: Array = policy().results
	var retries := int(policy().telemetry.count("generation_retry_scheduled"))
	var succeeded: bool = rows.size() == 4 and rows[0].code == "NO_UPDATE_DECLARED" \
		and rows[1].code == "REJECTED_KEEP_S1" and rows[2].code == "REJECTED_KEEP_S1" \
		and rows[3].code == "S2_COMMITTED" and rows[3].attempt == 3
	check("G1F01", "two rejected candidates are automatically replaced by one committed follow-up", rows,
		succeeded and retries == 2 and rows[1].base_world_version == rows[3].base_world_version
		and rows[1].observation_id == rows[3].observation_id and rows[1].request_id != rows[2].request_id
		and rows[2].request_id != rows[3].request_id and WorldRegistry.content_updates.size() == 2
		and Globals.player.controls_enabled)
	artefacts["events"] = telemetry_events()
	artefacts["content_updates"] = WorldRegistry.content_updates


func _test_cancel() -> void:
	if not await _wait_for(func(): return not ContentRuntime.checkpoint.active.is_empty()):
		check("G1O15", "first opening request is in flight", {}, false)
		return
	var old_id: String = ContentRuntime.checkpoint.active.id
	var old_telemetry := policy().telemetry.path
	await get_tree().create_timer(0.25).timeout
	ContentRuntime.adventure_start._button.pressed.emit()
	await _wait_for(func(): return scene_is(MENU))
	check("G1O15", "cancel returned to menu without releasing the old player or committing",
		WorldRegistry.content_updates, scene_is(MENU) and WorldRegistry.content_updates.is_empty())
	get_tree().current_scene.play.pressed.emit()
	await wait_scene(SANCTUARY)
	await _read_dialogue()
	await _wait_for(func(): return policy().telemetry.count("player_control_released") == 1)
	var deadline := Time.get_ticks_msec() + 1700
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var updates: Array = WorldRegistry.content_updates
	check("G1O16", "late old reply cannot publish over the one new opening", updates,
		updates.size() == 1 and updates[0].provenance.request_id != old_id
		and policy().telemetry.count("player_control_released") == 1)
	artefacts["old_request"] = old_id
	artefacts["old_telemetry"] = old_telemetry
	artefacts["new_telemetry"] = policy().telemetry.path


func _record_failed_interaction(_version: int) -> void:
	if WorldRegistry.observations[-1].observation.action_type != "quest_accepted":
		return
	WorldRegistry.committed.disconnect(_record_failed_interaction)
	var token := WorldRegistry.begin_action("generation_probe_failed_interaction")
	WorldRegistry.fail_action(token, "U-37 test injection: failed interaction with no world change")


func _wait_for(condition: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 6500
	while not condition.call() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	return condition.call()


func _move(action: String, frames: int) -> void:
	Input.action_press(action)
	for i in frames:
		await get_tree().physics_frame
	Input.action_release(action)
	await ticks(3)


func _align_axis(axis: int, target: float) -> void:
	var p = Globals.player
	for attempt in 3:
		if not is_instance_valid(p) or SceneManager.is_transitioning:
			return
		var delta: float = target - p.global_position[axis]
		if absf(delta) <= 5:
			return
		var direction := ("move_left" if delta < 0 else "move_right") if axis == 0 \
			else ("move_up" if delta < 0 else "move_down")
		for i in 160:
			if not is_instance_valid(p) or SceneManager.is_transitioning:
				break
			var remaining: float = signf(delta) * (target - p.global_position[axis])
			if remaining <= 3:
				break
			Input.action_press(direction, 0.98 if remaining > 55 else 0.58)
			await get_tree().physics_frame
		Input.action_release(direction)
		await ticks(15)


func _walk_towards(target: Vector2, main_direction: String) -> void:
	var axis := 1 if main_direction == "move_up" else 0
	await _align_axis(1 - axis, target[1 - axis])
	var original := WorldRegistry.current_region_id
	Input.action_press(main_direction)
	for i in 180:
		if WorldRegistry.current_region_id != original or SceneManager.is_transitioning:
			break
		await get_tree().physics_frame
	Input.action_release(main_direction)


func _tap(action: String) -> void:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = true
	Input.parse_input_event(event)
	await ticks(2)
	var release := event.duplicate() as InputEventAction
	release.pressed = false
	Input.parse_input_event(release)


func _read_dialogue(response_prefix: String = "") -> void:
	await _wait_for(func(): return balloon() != null)
	for i in 30:
		var b := balloon()
		if b == null:
			return
		var line := await wait_line()
		if line.is_empty() or not is_instance_valid(b):
			return
		if not b.dialogue_line.responses.is_empty():
			var menu = b.responses_menu
			var items: Array = menu.get_menu_items()
			for j in items.size():
				if b.dialogue_line.responses[j].text.begins_with(response_prefix):
					items[j].grab_focus()
					await _tap(str(menu.next_action))
					response_prefix = "离开"
					break
		else:
			# Route a click through the balloon Control, the same path as a player.
			var click := InputEventMouseButton.new()
			click.button_index = MOUSE_BUTTON_LEFT
			click.pressed = true
			b.balloon.gui_input.emit(click)
			await ticks(2)
		await ticks(3)
