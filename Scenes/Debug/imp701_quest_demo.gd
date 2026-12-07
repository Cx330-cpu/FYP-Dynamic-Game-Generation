extends Node

## Meaningful quest-milestone scenario entry for IMP-701 (reusing IMP-501 slice_v1).
## Seeds slice_v1 deterministically via POST /v1/validate (0 LLM calls), lets the player
## accept/fetch/turn in "药草委托" through real gameplay, and triggers POST /v1/world/update
## on quest_completed (checkpoint_type = "quest_milestone").
signal slice_seeded(result: Dictionary)

const MENU := "res://Scenes/main_menu.tscn"
const PROLOGUE := "res://Scenes/Levels/prologue_start.tscn"
const BALLOON := "res://Scenes/UI/Dialogue/balloon.tscn"
const SLICE_CANDIDATES := [
	"res://fyp/tests/imp501/bundles/slice_v1.json",
	"res://fyp_probe_imp501/data/slice_v1.json",
]
const SEED_PROVENANCE := {
	"label": "MANUAL_TEST_BUNDLE",
	"source": "fyp/tests/imp501/bundles/slice_v1.json",
	"llm_called": false,
}

var hud: Label
var worker := false
var played := false
var seeding := false
var seeded := false
var seed_failed := false
var seed_result: Dictionary = {}
var checkpoint_armed := false
var checkpoint_locked := false
var single_checkpoint_only := false
var last_requested := -1
var published: Dictionary = {}
var interactions: Array = []
var journal: FileAccess


func _ready() -> void:
	if not worker:
		var control := Node.new()
		control.name = "IMP701QuestDemoWorker"
		control.set_script(get_script())
		control.worker = true
		get_tree().root.add_child.call_deferred(control)
		return
	# Historical IMP-701 scenario (also the A1/A2 replay entry): legacy environment.
	WorldRegistry.select_profile(WorldProfiles.LEGACY)
	single_checkpoint_only = OS.get_environment("FYP_G1_SINGLE_CHECKPOINT") == "1" \
		or OS.get_environment("FYP_G1_MODE") == "real" \
		or OS.get_environment("FYP_LLM_REAL_CALLS") == "1" \
		or OS.get_cmdline_user_args().has("--single-checkpoint")
	var layer := CanvasLayer.new()
	layer.name = "IMP701QuestHUD"
	layer.layer = 105
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(16, 12)
	hud.add_theme_font_size_override("font_size", 17)
	hud.add_theme_color_override("font_color", Color(1.0, 0.98, 0.85))
	hud.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	hud.add_theme_constant_override("outline_size", 5)
	layer.add_child(hud)
	var path := "user://imp701_quest_%s.jsonl" % ContentRuntime.checkpoint.run_id
	journal = FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
	if journal:
		journal.seek_end()
	hud.text = "IMP-701 任务里程碑场景　点击「开始游戏」进入序章圣殿。"
	WorldRegistry.committed.connect(_action)
	WorldRegistry.experiment_reset_done.connect(_reset)
	ContentRuntime.checkpoint.generation_started.connect(_on_started)
	ContentRuntime.checkpoint.generation_finished.connect(_finished)
	SceneManager.change_scene(MENU)


func _process(_delta: float) -> void:
	if not worker:
		return
	var scene := get_tree().current_scene
	if scene == null:
		return
	if scene.scene_file_path == PROLOGUE:
		if not played:
			played = true
			if not seeded and not seeding and not seed_failed:
				hud.text = "IMP-701 任务场景　向上走一步完成圣殿开场对话（空格/回车推进），结束后自动挂载圣殿委托。"
		if not seeded and not seeding and not seed_failed and _intro_done(scene):
			_seed_slice_v1()
	elif played and scene.scene_file_path == MENU:
		ContentRuntime.checkpoint.invalidate("EXIT")
		queue_free()


func _notification(what: int) -> void:
	if worker and what == NOTIFICATION_WM_CLOSE_REQUEST and is_instance_valid(ContentRuntime.checkpoint):
		ContentRuntime.checkpoint.invalidate("EXIT")


func _intro_done(scene: Node) -> bool:
	if SceneManager.is_transitioning or WorldRegistry.has_pending():
		return false
	if not is_instance_valid(Globals.player) or not Globals.player.is_inside_tree():
		return false
	if scene.get_node_or_null("DialogueAreaTrigger") != null:
		return false
	return _active_balloon() == null


func _active_balloon() -> Node:
	var scene := get_tree().current_scene
	if scene != null:
		for child in scene.get_children():
			if child.scene_file_path == BALLOON and not child.is_queued_for_deletion():
				return child
	return get_tree().get_first_node_in_group("dialogue_balloon")


func _seed_slice_v1() -> void:
	seeding = true
	hud.text = "正在通过 POST /v1/validate 加载圣殿初始动态世界（slice_v1，0 次 LLM 调用）…"
	await get_tree().process_frame
	await get_tree().process_frame
	if WorldRegistry.committed_stage() != WorldRegistry.STAGE_S1 and WorldRegistry.live_matches_committed():
		var level := get_tree().current_scene as Node2D
		if level != null and is_instance_valid(Globals.player):
			var origin := ContentRuntime.origin_of(WorldRegistry.current_region_id)
			Globals.player.velocity = Vector2.ZERO
			Globals.player.knockback_velocity = Vector2.ZERO
			Globals.player.global_position = level.to_global(RegionBuilder.cell_center({"x": 3, "y": 4}, origin))
			await get_tree().process_frame
			await get_tree().process_frame
	var bundle := _load_slice_bundle()
	if bundle.is_empty():
		seeding = false
		seed_failed = true
		seed_result = {"ok": false, "code": "SLICE_BUNDLE_MISSING"}
		hud.text = "加载失败：未找到 slice_v1.json。"
		slice_seeded.emit(seed_result)
		return
	var r: Dictionary = await ContentRuntime.checkpoint.run_update(bundle, SEED_PROVENANCE)
	seeding = false
	seed_result = r
	_record("seed_slice_v1", r)
	if r.get("ok", false):
		seeded = true
		hud.text = "步骤 1/3：前往右上 (4,2) 找「守林人艾琳」，按空格对话并选择「接受任务：药草委托」。"
	else:
		seed_failed = true
		hud.text = "初始世界校验失败（%s）。请确认本地后端已启动于 %s。" % [
			str(r.get("code", "?")), ContentRuntime.checkpoint.base_url]
	slice_seeded.emit(r)


func _load_slice_bundle() -> Dictionary:
	for p in SLICE_CANDIDATES:
		if FileAccess.file_exists(p):
			var f := FileAccess.open(p, FileAccess.READ)
			if f != null:
				var parsed := CanonicalHash.parse_json(f.get_as_text())
				if parsed.ok and parsed.value is Dictionary:
					return parsed.value
	return {}


func _record(event: String, data: Dictionary) -> void:
	if journal:
		var line := CanonicalHash.plain_json({"event": event, "data": data, "at_ms": Time.get_ticks_msec()})
		if line.ok:
			journal.store_line(line.text)
			journal.flush()


func _reset(_generation: int) -> void:
	seeding = false
	seeded = false
	seed_failed = false
	checkpoint_armed = false
	checkpoint_locked = false
	last_requested = -1
	published.clear()
	interactions.clear()


func _on_started(req_id: String) -> void:
	hud.text = "任务已完成（S1 v%d）！正在请求 G1 生成后续世界更新…\n请在当前格稍候（保持 live CAS 一致，request=%s）。" % [
		WorldRegistry.world_version, req_id.right(24)]


func _action(version: int) -> void:
	if not played or not seeded or seeding or version == last_requested or WorldRegistry.observations.is_empty():
		return
	var observation: Dictionary = WorldRegistry.observations[-1].observation
	if not published.is_empty():
		var matched := _match_published_interaction(observation)
		if matched != "":
			var rec := {
				"request_id": published.request_id,
				"target_id": matched,
				"observation": observation,
				"world_version": version,
			}
			interactions.append(rec)
			_record("generated_content_interaction", rec)
	if checkpoint_locked:
		return
	if not checkpoint_armed:
		if observation.get("action_type", "") == "quest_accepted":
			hud.text = "步骤 2/3：前往左上 (2,2) 找「药师米拉」，按空格对话并选择「守林人需要一株月光草。」"
			return
		if observation.get("action_type", "") == "dialogue_choice" \
				and WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {}).get("completed_objectives", []).has("fetch"):
			hud.text = "步骤 3/3：已取得月光草！回到 (4,2) 找「守林人艾琳」，选择「提交任务：药草委托」触发 G1 世界演化。"
			return
		if observation.get("action_type", "") != "quest_completed":
			return
		checkpoint_armed = true
	if observation.world_version_before == version or not ContentRuntime.checkpoint.active.is_empty():
		return
	if ContentRuntime.checkpoint.last_result.get("code") == "STALE_WORLD_REJECTED" \
			and ContentRuntime.checkpoint.last_result.get("generation") == WorldRegistry.generation \
			and ContentRuntime.checkpoint.last_result.get("base_world_version") == version - 1:
		return
	last_requested = version
	_trigger_after_dialogue(version)


func _trigger_after_dialogue(expected_version: int) -> void:
	for i in 240:
		if ContentRuntime.session.is_empty() and _active_balloon() == null:
			break
		await get_tree().process_frame
	await get_tree().process_frame
	if checkpoint_locked or WorldRegistry.world_version != expected_version:
		return
	if not ContentRuntime.checkpoint.active.is_empty():
		return
	ContentRuntime.checkpoint.generate()


func _match_published_interaction(observation: Dictionary) -> String:
	var targets: Array = published.get("targets", [])
	for id in observation.get("target_ids", []):
		if targets.has(id):
			return str(id)
	if not WorldRegistry.history_events.is_empty():
		for r in WorldRegistry.history_events[-1].get("immutable_entity_refs", []):
			if targets.has(r):
				return str(r)
	if targets.has(WorldRegistry.current_region_id):
		return WorldRegistry.current_region_id
	return ""


func _finished(result: Dictionary) -> void:
	_record("engine_result", result)
	if single_checkpoint_only or str(result.get("source", "")) == "REAL_MODEL_CALL":
		checkpoint_locked = true
	if result.get("ok", false):
		var changes: Dictionary = result.get("changes", {})
		var targets: Array = []
		for domain in changes:
			if changes[domain] is Dictionary:
				targets.append_array(changes[domain].get("created", []))
				targets.append_array(changes[domain].get("updated", []))
		for rid in WorldRegistry.content_definitions.get("regions", {}):
			var reg: Dictionary = WorldRegistry.content_definitions.regions[rid]
			if targets.has(rid):
				for ex_id in reg.get("exits", {}):
					if not targets.has(ex_id):
						targets.append(ex_id)
		published = {"request_id": result.request_id, "targets": targets, "changes": changes}
		hud.text = "%s　已提交 S2 v%d！涉及变更：%s\n现在可直接与更新后的 NPC / 新任务 / 新出口 / 新事件互动。" % [
			str(result.get("source", "G1")), int(result.get("world_version", WorldRegistry.world_version)),
			", ".join(PackedStringArray(targets)).left(100)]
	else:
		hud.text = "本次检查点未产生 S2 提交（%s）。权威世界保持 v%d，可继续游玩。" % [
			str(result.get("code", "?")), WorldRegistry.world_version]
