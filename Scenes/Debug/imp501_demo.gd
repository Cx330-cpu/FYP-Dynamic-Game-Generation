extends Node

## Manual IMP-501 demo. Must survive SceneManager.change_scene, so the first
## instance (the main scene) only spawns a persistent worker under the root; the
## worker owns the whole run. Same pattern as fyp/tests/imp501/probes/probe_base.gd.
##
## Requires a local validator:
##   cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765

const MENU := "res://Scenes/main_menu.tscn"
const PROLOGUE := "res://Scenes/Levels/prologue_start.tscn"
const BUNDLE := "res://Scenes/Debug/imp501_demo_data/core_minimal.json"
const PROVENANCE := {"label": "MANUAL_TEST_BUNDLE", "source": "Scenes/Debug/imp501_demo_data", "llm_called": false}

var persistent_worker := false
var _label: Label


func _ready() -> void:
	if persistent_worker:
		_run.call_deferred()
		return
	# Become a root child so change_scene does not free this script mid-await.
	var worker := Node.new()
	worker.set_script(get_script())
	worker.name = "IMP501DemoWorker"
	worker.persistent_worker = true
	get_tree().root.add_child.call_deferred(worker)
	print("IMP501_DEMO: spawned persistent worker on root")


func _status(msg: String) -> void:
	print("IMP501_DEMO: ", msg)
	# Also append to a project-relative log so GUI/redirected runs leave evidence.
	var f := FileAccess.open("res://fyp/results/phase5/imp501/demo_last_run.log", FileAccess.READ_WRITE)
	if f == null:
		f = FileAccess.open("res://fyp/results/phase5/imp501/demo_last_run.log", FileAccess.WRITE)
	if f != null:
		f.seek_end()
		f.store_line("[%s] %s" % [Time.get_datetime_string_from_system(), msg])
		f.close()
	if is_instance_valid(_label):
		_label.text = msg


func _ensure_label() -> void:
	if is_instance_valid(_label):
		return
	var layer := CanvasLayer.new()
	layer.name = "IMP501DemoHUD"
	layer.layer = 100
	_label = Label.new()
	_label.name = "IMP501DemoLabel"
	_label.position = Vector2(16, 16)
	_label.add_theme_font_size_override("font_size", 18)
	_label.add_theme_color_override("font_color", Color(1, 1, 0.85))
	_label.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	_label.add_theme_constant_override("outline_size", 4)
	_label.text = "IMP-501 演示启动中…"
	layer.add_child(_label)
	get_tree().root.add_child(layer)


func _run() -> void:
	# Historical IMP-501 scenario: legacy environment (IMP-702 RD-001).
	WorldRegistry.select_profile(WorldProfiles.LEGACY)
	_ensure_label()
	_status("IMP-501 演示：切换到主菜单…")
	await get_tree().process_frame
	await get_tree().process_frame
	SceneManager.change_scene(MENU)
	var menu: Node = null
	for i in 900:
		menu = get_tree().current_scene
		if menu != null and menu.scene_file_path == MENU and menu.get("play") != null \
				and not SceneManager.is_transitioning:
			break
		await get_tree().process_frame
	if menu == null or menu.get("play") == null:
		_status("失败：未能打开主菜单（检查 SceneManager）。")
		return
	await get_tree().create_timer(0.35).timeout
	_status("点击 Play，进入序章…")
	menu.play.pressed.emit()
	var ok_prologue := false
	for i in 1200:
		var scene = get_tree().current_scene
		if scene != null and scene.scene_file_path == PROLOGUE \
				and is_instance_valid(Globals.player) and Globals.player.is_inside_tree() \
				and not WorldRegistry.has_pending() and not SceneManager.is_transitioning:
			ok_prologue = true
			break
		await get_tree().process_frame
	if not ok_prologue:
		_status("失败：未能进入序章或玩家未生成。")
		return
	await get_tree().create_timer(0.35).timeout
	_status("走过序章 intro 对话…")
	var trigger := get_tree().current_scene.get_node_or_null("DialogueAreaTrigger/CollisionShape2D") as Node2D
	if trigger and is_instance_valid(Globals.player):
		Globals.player.global_position = trigger.global_position
		for i in 180:
			if _balloon() != null:
				break
			await get_tree().process_frame
		for i in 400:
			var balloon := _balloon()
			if balloon == null:
				break
			if balloon.get("dialogue_label") and balloon.dialogue_label.is_typing:
				balloon.dialogue_label.skip_typing()
			elif balloon.get("is_waiting_for_input") and balloon.is_waiting_for_input:
				var event := InputEventAction.new()
				event.action = "dialogue_next"
				event.pressed = true
				if balloon.has_method("_on_balloon_gui_input"):
					balloon._on_balloon_gui_input(event)
			await get_tree().process_frame
	# Same placement path as probes: cell center in level space, then checkpoint_sync.
	# Raw Vector2(tile*60) is wrong when the level root is offset — sync then cancels
	# with an empty delta and leaves the world at S0 (BASE_NOT_S1 on /v1/validate).
	if not is_instance_valid(Globals.player):
		_status("失败：玩家节点无效，无法记录 S1。")
		return
	var level := get_tree().current_scene as Node2D
	var cell := {"x": 2, "y": 4}
	var origin := ContentRuntime.origin_of(WorldRegistry.current_region_id)
	Globals.player.velocity = Vector2.ZERO
	Globals.player.knockback_velocity = Vector2.ZERO
	Globals.player.global_position = level.to_global(RegionBuilder.cell_center(cell, origin))
	for i in 3:
		await get_tree().process_frame
	var txn := WorldRegistry.begin_action("checkpoint_sync", [])
	if txn == 0:
		_status("失败：无法开启 checkpoint_sync（可能已有未结束事务）。")
		return
	var commit := WorldRegistry.commit_action(txn, "演示：记录玩家当前位置为 S1")
	if not commit.get("ok", false) or commit.get("cancelled", false) \
			or WorldRegistry.committed_stage() != WorldRegistry.STAGE_S1:
		_status("失败：未能进入 S1（commit=%s stage=%s pos=%s）。" % [
			str(commit), WorldRegistry.committed_stage(),
			str(WorldRegistry._capture_runtime().get("player_state", {}).get("position"))])
		return
	_status("S1 已记录（v%d, %s）。正在 POST /v1/validate…" % [
		WorldRegistry.world_version, WorldRegistry.committed_stage()])
	if ContentRuntime.checkpoint == null:
		_status("失败：ContentRuntime.checkpoint 未初始化。")
		return
	ContentRuntime.checkpoint.base_url = "http://127.0.0.1:8765"
	var env_url := OS.get_environment("FYP_BACKEND_URL")
	if env_url != "":
		ContentRuntime.checkpoint.base_url = env_url
	var file := FileAccess.open(BUNDLE, FileAccess.READ)
	if file == null:
		_status("找不到演示包 " + BUNDLE)
		return
	var parsed := CanonicalHash.parse_json(file.get_as_text())
	if not parsed.ok:
		_status("演示包不是合法 JSON：" + str(parsed.error))
		return
	var r: Dictionary = await ContentRuntime.checkpoint.run_update(parsed.value, PROVENANCE)
	if r.get("ok", false):
		_status("内容更新已提交（%s，世界版本 %d）。\n走到网格 (2,3) 的看门人洛克，按 Space 互动，选择「我能拿到令牌吗？」。" % [
			str(r.get("bundle_id", "")), WorldRegistry.world_version])
		return
	_status("HTTP 校验未成功：code=%s envelope=%s\n请确认 uvicorn 在 127.0.0.1:8765，然后重开本场景。\n详情：%s" % [
		str(r.get("code", "?")), str(r.get("envelope_status", "?")), str(r).left(400)])


func _balloon() -> Node:
	var n = get_tree().root.find_child("Balloon", true, false)
	return n if n != null else get_tree().get_first_node_in_group("dialogue_balloon")
