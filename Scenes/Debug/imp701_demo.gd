extends Node

## Opt-in checkpoint controller for this play session. The original game and IMP-501
## stay selectable in the editor. The start button follows the shipped menu flow.
var hud: Label
var worker := false
var played := false
var last_requested := -1
var published: Dictionary = {}
var journal: FileAccess


func _ready() -> void:
	if not worker:
		var control := Node.new()
		control.set_script(get_script())
		control.worker = true
		get_tree().root.add_child.call_deferred(control)
		return
	# Historical IMP-701 scenario: runs in the legacy environment (IMP-702 RD-001).
	WorldRegistry.select_profile(WorldProfiles.LEGACY)
	var layer := CanvasLayer.new()
	layer.layer = 105
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(16, 12)
	hud.add_theme_constant_override("outline_size", 5)
	layer.add_child(hud)
	var path := "user://imp701_%s.jsonl" % ContentRuntime.checkpoint.run_id
	journal = FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
	if journal:
		journal.seek_end()
	hud.text = "IMP-701　点击开始游戏。序章右上方按空格扳动开关，约 10 秒后拾取出生点旁的一枚金币。"
	WorldRegistry.committed.connect(_action)
	WorldRegistry.experiment_reset_done.connect(_reset)
	ContentRuntime.checkpoint.generation_started.connect(func(_id): hud.text = "正在生成世界更新… 可以走动。")
	ContentRuntime.checkpoint.generation_finished.connect(_finished)
	SceneManager.change_scene("res://Scenes/main_menu.tscn")


func _process(_delta: float) -> void:
	if not worker:
		return
	var scene := get_tree().current_scene
	if scene == null:
		return
	if scene.scene_file_path == "res://Scenes/Levels/prologue_start.tscn":
		played = true
	elif played and scene.scene_file_path == "res://Scenes/main_menu.tscn":
		ContentRuntime.checkpoint.invalidate("EXIT")
		queue_free()


func _notification(what: int) -> void:
	if worker and what == NOTIFICATION_WM_CLOSE_REQUEST and is_instance_valid(ContentRuntime.checkpoint):
		ContentRuntime.checkpoint.invalidate("EXIT")


func _record(event: String, data: Dictionary) -> void:
	if journal:
		var line := CanonicalHash.plain_json({"event": event, "data": data, "at_ms": Time.get_ticks_msec()})
		if line.ok:
			journal.store_line(line.text)
			journal.flush()


func _reset(_generation: int) -> void:
	last_requested = -1
	published.clear()


func _action(version: int) -> void:
	if not played or version == last_requested or WorldRegistry.observations.is_empty():
		return
	var observation: Dictionary = WorldRegistry.observations[-1].observation
	if not published.is_empty():
		# Attribute only interactions naming content actually created/updated in this S2.
		for id in observation.target_ids:
			if published.targets.has(id):
				_record("generated_content_interaction", {"request_id": published.request_id,
					"target_id": id, "observation": observation, "world_version": version})
				break
	if observation.world_version_before == version or not ContentRuntime.checkpoint.active.is_empty():
		return
	# A new action during a wait invalidates that checkpoint without starting another.
	if ContentRuntime.checkpoint.last_result.get("code") == "STALE_WORLD_REJECTED" \
			and ContentRuntime.checkpoint.last_result.get("generation") == WorldRegistry.generation \
			and ContentRuntime.checkpoint.last_result.get("base_world_version") == version - 1:
		return
	last_requested = version
	ContentRuntime.checkpoint.generate()


func _finished(result: Dictionary) -> void:
	_record("engine_result", result)
	if result.ok:
		var changes: Dictionary = result.changes
		var targets: Array = []
		for domain in changes:
			if changes[domain] is Dictionary:
				targets.append_array(changes[domain].created)
				targets.append_array(changes[domain].updated)
		published = {"request_id": result.request_id, "targets": targets}
		hud.text = "%s　世界已更新至 v%d。%s" % [result.source, result.world_version,
			"到网格 (2,3) 找巡游书记，按空格并选择「签下记录」。" if result.source == "MOCK_MODEL_CALL" else "涉及：" + ", ".join(targets).left(80)]
	else:
		hud.text = "本次未更新（%s）。当前进度已保留，可继续游戏。" % result.code
