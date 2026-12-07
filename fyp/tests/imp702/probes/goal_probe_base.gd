extends "res://fyp_probe_imp501/probe_base.gd"

# Shared driver for the IMP-702 goal-world probes (fyp/tests/imp702/run_imp702.py).
# Starts a game from the real main menu in the goal profile, plays the sanctuary
# opening through the Dialogue Manager balloon, and waits for the CheckpointPolicy to
# serve each eligible commit through the real /v1/world/update chain.

const SANCTUARY = "res://Scenes/Levels/sanctuary_start.tscn"
const VICTORY = "res://Scenes/UI/victory_screen.tscn"
const IMP702_DATA = "res://fyp_probe_imp702/data/"
## Under --fixed-fps 60 headless, frames run unthrottled (Engine.max_fps is ignored) while
## HTTPRequest timeouts count game time, so a 5 s poll timeout can expire in ~35 real ms while the
## single backend worker is busy. While a checkpoint request is in flight, frames are held to at
## most 500 per second, i.e. a 5 s game-time timeout lasts at least 0.6 s of wall-clock.
const IN_FLIGHT_FRAME_DELAY_USEC := 2000


func _process(_delta: float) -> void:
	if persistent_worker and ContentRuntime.checkpoint != null and not ContentRuntime.checkpoint.active.is_empty():
		OS.delay_usec(IN_FLIGHT_FRAME_DELAY_USEC)


func start_goal_game() -> bool:
	SceneManager.change_scene(MENU)
	for i in 600:
		if scene_is(MENU):
			break
		await get_tree().process_frame
	await ticks(2)
	get_tree().current_scene.play.pressed.emit()
	return await wait_scene(SANCTUARY)


## Walks into the opening trigger and reads the opening through; returns its lines.
func play_opening() -> Array:
	var lines: Array = []
	var trigger := level().get_node_or_null("DialogueAreaTrigger/CollisionShape2D") as Node2D
	if trigger == null:
		return lines
	place_player(trigger.global_position)
	for i in 120:
		if balloon() != null:
			break
		await get_tree().process_frame
	for i in 20:
		var b := balloon()
		if b == null:
			break
		var line := await wait_line()
		if line.is_empty():
			break
		lines.append(line)
		if b.dialogue_label.is_typing:
			b.dialogue_label.skip_typing()
		var event := InputEventAction.new()
		event.action = "dialogue_next"
		event.pressed = true
		b._on_balloon_gui_input(event)
		await ticks(3)
	await finish_balloons()
	for i in 120:
		if ContentRuntime.goal.opening_done():
			break
		await get_tree().process_frame
	return lines


func policy() -> CheckpointPolicy:
	return ContentRuntime.policy


## Records every committed S2 with its validated candidate for the Python re-derivation.
func track_s2() -> void:
	policy().decision.connect(func(row: Dictionary):
		if row.get("ok", false):
			var label := "v%d_%s" % [int(row.world_version), str(row.generation_source.get("step_id", row.generation_source.get("label", "")))]
			s2_pairs.append({"label": label, "candidate": ContentRuntime.checkpoint.last_envelope.candidate_world,
				"s2": WorldRegistry.export_world_snapshot().snapshot}))


func save_final_state() -> void:
	artefacts["final_snapshot"] = WorldRegistry.export_world_snapshot().snapshot
	artefacts["final_context"] = WorldRegistry.export_world_context().get("context", {})


## Waits until no generation is running or queued (or a timeout in frames).
func wait_policy_idle(max_frames: int = 3600) -> bool:
	await ticks(2)
	for i in max_frames:
		if not policy().running and policy().pending_reasons.is_empty() and ContentRuntime.checkpoint.active.is_empty() \
				and not WorldRegistry.has_pending() and not SceneManager.is_transitioning:
			await ticks(2)
			if not policy().running and policy().pending_reasons.is_empty():
				return true
		await get_tree().process_frame
	return false


## Waits for the next finished generation after `count` results.
func wait_generation(count: int, max_frames: int = 3600) -> Dictionary:
	for i in max_frames:
		if policy().results.size() > count and not policy().running:
			return policy().results[count]
		await get_tree().process_frame
	return {}


func use_exit_node(rid: String, exit_id: String, scene: String) -> bool:
	var n = ContentRuntime.nodes.get("exit:%s:%s" % [rid, exit_id])
	if not is_instance_valid(n):
		note("exit node missing: %s.%s" % [rid, exit_id])
		return false
	place_player(n.global_position)
	return await wait_scene(scene)


func defeat_encounter(enc_id: String) -> void:
	var enemies: Array = []
	for key in ContentRuntime.nodes:
		if key.begins_with("enc:%s:" % enc_id) and is_instance_valid(ContentRuntime.nodes[key]):
			enemies.append(ContentRuntime.nodes[key])
	for attempt in 4:
		for e in enemies:
			if is_instance_valid(e) and e.health and e.health.health_data.health > 0:
				place_player(e.global_position + Vector2(-40, 0))
				await ticks(2)
				e.hurtbox.take_damage(1, e.global_position + Vector2.LEFT, 0)
				await ticks(8)
	await ticks(30)


func pick_loot(enc_id: String, item_id: String) -> bool:
	var loot = ContentRuntime.nodes.get("loot:%s:%s" % [enc_id, item_id])
	if not is_instance_valid(loot):
		note("loot node missing: %s/%s" % [enc_id, item_id])
		return false
	place_player(loot.global_position + Vector2(0, 20))
	await ticks(3)
	loot.interaction.interact.emit()
	await ticks(6)
	return true


func inventory() -> Dictionary:
	return WorldRegistry.last_committed.get("runtime_state", {}).get("player_state", {}).get("inventory", {})


func telemetry_events() -> Array:
	return policy().telemetry.events.duplicate(true)


func load_data(name: String) -> Dictionary:
	var f := FileAccess.open(IMP702_DATA + name, FileAccess.READ)
	if f == null:
		note("missing data " + name)
		return {}
	var parsed := CanonicalHash.parse_json(f.get_as_text())
	return parsed.value if parsed.ok else {}
