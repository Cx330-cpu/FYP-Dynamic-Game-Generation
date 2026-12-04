extends Node

# Shared driver for the IMP-501 runtime probes (fyp/tests/imp501/run_imp501.py).
# Each probe runs as the main scene of a disposable, imported copy of the project;
# a second root child owns the run so SceneManager can replace the main scene.
# Gameplay goes through the shipped SceneManager, PlayerSpawn, interaction signals,
# HurtBox damage and the Dialogue Manager balloon; content updates go through the
# real CheckpointClient -> uvicorn /v1/validate -> AtomicPatchApplier chain.

const MENU = "res://Scenes/main_menu.tscn"
const PROLOGUE = "res://Scenes/Levels/prologue_start.tscn"
const DYNAMIC = "res://Scenes/Levels/dynamic_region.tscn"
const BALLOON = "res://Scenes/UI/Dialogue/balloon.tscn"
const DATA = "res://fyp_probe_imp501/data/"
const PROVENANCE := {"label": "MANUAL_TEST_BUNDLE", "source": "fyp/tests/imp501/bundles", "llm_called": false}

var persistent_worker := false
var args := {}
var notes: Array = []
var results: Array = []
var artefacts := {}
var s2_pairs: Array = []


func _ready() -> void:
	if persistent_worker:
		_start.call_deferred()
	else:
		var worker = Node.new()
		worker.set_script(get_script())
		worker.name = "IMP501Probe"
		worker.persistent_worker = true
		get_tree().root.add_child.call_deferred(worker)


func _start() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.find("=") > 0:
			args[a.substr(2, a.find("=") - 2)] = a.substr(a.find("=") + 1)
	await ticks(3)
	seed(5011)
	var probe_name: String = args.get("name", "probe")
	var report: Dictionary = await run()
	report["probe"] = probe_name
	report["checks"] = results
	report["notes"] = notes
	report["artefacts"] = artefacts
	report["s2_pairs"] = s2_pairs
	report["diagnostics"] = WorldRegistry.diagnostics
	report["applier_log"] = ContentRuntime.applier.log
	report["capability_usage"] = WorldRegistry.capability_usage
	report["engine_capabilities"] = WorldRegistry.engine_capabilities()
	report["godot_version"] = Engine.get_version_info().string
	var err := WorldRegistry.save_json(str(args.get("out", "user://")).path_join(probe_name + "_raw.json"), report)
	print("IMP501_SAVE %s %d" % [probe_name, err])
	print("FYP_IMP501_DONE")
	get_tree().quit(0)


func run() -> Dictionary:
	return {}


# --- scene helpers ----------------------------------------------------------------

func ticks(count: int) -> void:
	for i in count:
		await get_tree().process_frame


func scene_is(path: String) -> bool:
	var scene = get_tree().current_scene
	return scene != null and scene.scene_file_path == path and not SceneManager.is_transitioning


func wait_scene(path: String) -> bool:
	for i in 900:
		if scene_is(path) and is_instance_valid(Globals.player) and Globals.player.is_inside_tree() and not WorldRegistry.has_pending():
			await ticks(3)
			return true
		await get_tree().process_frame
	return false


func start_from_menu() -> bool:
	SceneManager.change_scene(MENU)
	for i in 600:
		if scene_is(MENU):
			break
		await get_tree().process_frame
	await ticks(2)
	get_tree().current_scene.play.pressed.emit()
	var ok := await wait_scene(PROLOGUE)
	# Walk through the prologue's one-shot intro trigger first, as a player does.
	var trigger := level().get_node_or_null("DialogueAreaTrigger/CollisionShape2D") as Node2D
	if trigger:
		place_player(trigger.global_position)
		for i in 120:
			if balloon() != null:
				break
			await get_tree().process_frame
	await finish_balloons()
	var spawn := level().get_node_or_null("PlayerSpawn/SpawnPoint") as Node2D
	if spawn:
		place_player(spawn.global_position)
	await ticks(3)
	return ok


func level() -> Node:
	return get_tree().current_scene


func place_player(at: Vector2) -> void:
	Globals.player.velocity = Vector2.ZERO
	Globals.player.knockback_velocity = Vector2.ZERO
	Globals.player.global_position = at


## Global position of a grid cell of the current region.
func cell_pos(cell: Dictionary) -> Vector2:
	var root := level() as Node2D
	return root.to_global(RegionBuilder.cell_center(cell, ContentRuntime.origin_of(WorldRegistry.current_region_id)))


func finish_balloons() -> void:
	for child in get_tree().current_scene.get_children():
		if child.scene_file_path == BALLOON and not child.is_queued_for_deletion():
			for i in 700:
				if not is_instance_valid(child) or child.is_queued_for_deletion():
					break
				if child.dialogue_label.is_typing:
					child.dialogue_label.skip_typing()
				elif child.is_waiting_for_input:
					var event := InputEventAction.new()
					event.action = "dialogue_next"
					event.pressed = true
					child._on_balloon_gui_input(event)
				await get_tree().process_frame
	await ticks(2)


func balloon() -> Node:
	for child in get_tree().current_scene.get_children():
		if child.scene_file_path == BALLOON and not child.is_queued_for_deletion():
			return child
	return null


## Waits until the balloon shows a line; returns {"character", "text", "responses": [text...]}.
func wait_line() -> Dictionary:
	for i in 300:
		var b := balloon()
		if b and b.dialogue_line and b.balloon.visible:
			if b.dialogue_label.is_typing:
				b.dialogue_label.skip_typing()
				await ticks(1)
			var shown := []
			for r in b.dialogue_line.responses:
				shown.append(r.text)
			return {"character": b.dialogue_line.character, "text": b.dialogue_line.text, "responses": shown,
				"label_text": b.dialogue_label.get_parsed_text()}
		await get_tree().process_frame
	return {}


## Picks the visible response whose text starts with `prefix`.
func choose(prefix: String) -> bool:
	var b := balloon()
	if b == null or b.dialogue_line == null:
		return false
	for r in b.dialogue_line.responses:
		if str(r.text).begins_with(prefix):
			b._on_responses_menu_response_selected(r)
			await ticks(4)
			return true
	return false


func close_dialogue() -> void:
	for i in 300:
		var b := balloon()
		if b == null:
			break
		if b.dialogue_label.is_typing:
			b.dialogue_label.skip_typing()
		elif b.dialogue_line and not b.dialogue_line.responses.is_empty() and b.responses_menu.visible:
			var pick = b.dialogue_line.responses[-1]
			for r in b.dialogue_line.responses:
				if r.text == "离开":
					pick = r
			b._on_responses_menu_response_selected(pick)
		elif b.is_waiting_for_input:
			var event := InputEventAction.new()
			event.action = "dialogue_next"
			event.pressed = true
			b._on_balloon_gui_input(event)
		await get_tree().process_frame
	await ticks(3)


func npc_node(id: String) -> Node:
	return ContentRuntime.nodes.get("npc:" + id)


func talk(id: String) -> Dictionary:
	var n := npc_node(id)
	if not is_instance_valid(n):
		return {}
	place_player(n.global_position + Vector2(0, 40))
	await ticks(2)
	n.interaction.interact.emit()
	return await wait_line()


# --- data and checks ----------------------------------------------------------------

func load_bundle(name: String) -> Dictionary:
	var f := FileAccess.open(DATA + name, FileAccess.READ)
	if f == null:
		note("missing bundle " + name)
		return {}
	var parsed := CanonicalHash.parse_json(f.get_as_text())
	if not parsed.ok:
		note("bundle %s not JSON: %s" % [name, parsed.error])
		return {}
	return parsed.value


func update(bundle_name: String, keep_base := false, mutate: Callable = Callable()) -> Dictionary:
	var b := load_bundle(bundle_name)
	if mutate.is_valid():
		mutate.call(b)
	var r: Dictionary = await ContentRuntime.checkpoint.run_update(b, PROVENANCE, keep_base)
	r["bundle_file"] = bundle_name
	if r.get("ok", false):
		s2_pairs.append({"label": bundle_name, "candidate": ContentRuntime.checkpoint.last_envelope.get("candidate_world"),
			"s2": snapshot()})
	return r


func validate_only(bundle: Dictionary) -> Dictionary:
	var ctx := WorldRegistry.export_world_context()
	if not ctx.ok:
		return {"ok": false, "code": ctx.error}
	var body := CanonicalHash.plain_json({"world_context": ctx.context, "bundle": bundle, "provenance": PROVENANCE})
	return await ContentRuntime.checkpoint.post_json("/v1/validate", body.text)


## "SEVERITY/SUBTYPE/layer: evidence" for every conflict in a /v1/validate report.
func conflicts(r: Dictionary) -> Array:
	var out := []
	var rep = r.get("report")
	if rep is Dictionary:
		for c in rep.get("conflicts", []):
			out.append("%s/%s/%s: %s" % [c.get("severity"), c.get("subtype"), c.get("detection_layer"), str(c.get("evidence")).left(300)])
	return out


func with_base(bundle: Dictionary) -> Dictionary:
	var b := bundle.duplicate(true)
	b.base_world_version = WorldRegistry.world_version
	b.base_state_hash = WorldRegistry.last_committed.state_hash
	return b


func move_and_sync(cell: Dictionary) -> Dictionary:
	place_player(cell_pos(cell))
	await ticks(3)
	var txn := WorldRegistry.begin_action("checkpoint_sync", [])
	return WorldRegistry.commit_action(txn, "检查点：记录玩家当前状态")


func note(msg: String) -> void:
	notes.append(msg)
	print("IMP501_NOTE ", msg)


func check(id: String, description: String, actual: Variant, ok: bool) -> bool:
	results.append({"id": id, "description": description, "actual": plain(actual), "status": "PASS" if ok else "FAIL"})
	print("IMP501_CHECK %s %s" % [id, "PASS" if ok else "FAIL"])
	return ok


## JSON-safe copy of a probe value (vectors become {x, y}, objects their class name).
func plain(v: Variant) -> Variant:
	match typeof(v):
		TYPE_DICTIONARY:
			var d := {}
			for k in v:
				d[str(k)] = plain(v[k])
			return d
		TYPE_ARRAY, TYPE_PACKED_STRING_ARRAY:
			return Array(v).map(plain)
		TYPE_VECTOR2, TYPE_VECTOR2I:
			return {"x": v.x, "y": v.y}
		TYPE_OBJECT:
			return str(v)
		TYPE_STRING_NAME, TYPE_NODE_PATH:
			return str(v)
	return v


func snapshot() -> Dictionary:
	return WorldRegistry.last_committed.duplicate(true)


func state_fingerprint() -> Dictionary:
	return {"world_version": WorldRegistry.world_version, "state_hash": WorldRegistry.last_committed.get("state_hash", ""),
		"stage": WorldRegistry.committed_stage(), "nodes": ContentRuntime.nodes.keys(),
		"content": CanonicalHash.plain_json(WorldRegistry.content_definitions).text.sha256_text(),
		"runtime": CanonicalHash.plain_json(WorldRegistry._capture_runtime()).text.sha256_text()}
