class_name AdventureStart extends CanvasLayer

## The normal menu owns this gate until a playable opening has committed.
const MENU := "res://Scenes/main_menu.tscn"
var pending := false
var _epoch := 0
var _status: Label
var _button: Button


func enabled() -> bool:
	return WorldRegistry.uses_goal_objective() and (OS.get_environment("FYP_G1_OPENING_GATE") == "1" \
		or real_session() or OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4")


func uncapped_adventure() -> bool:
	if OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4":
		return false
	return OS.get_environment("FYP_G1_UNCAPPED_ADVENTURE") == "1"


func max_attempts() -> int:
	if OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4":
		return 1
	if uncapped_adventure():
		return 0
	var configured := OS.get_environment("FYP_G1_OPENING_MAX_ATTEMPTS").to_int()
	if configured <= 0 and OS.get_environment("FYP_G1_UNCAPPED_OPENING") == "1":
		return 0
	var session_limit := OS.get_environment("FYP_G1_SESSION_MAX_CALLS").to_int() if real_session() else 0
	if session_limit > 0:
		return mini(configured, session_limit) if configured > 0 else session_limit
	return configured if configured > 0 else 2


func real_session() -> bool:
	if OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4":
		return OS.get_environment("FYP_G4_MODE") == "real"
	return OS.get_environment("FYP_G1_MODE") == "real" and OS.get_environment("FYP_G1_SESSION_MODE") == "adventure"


func start() -> void:
	if pending:
		return
	pending = true
	_epoch += 1
	var epoch := _epoch
	_show_panel("正在准备新冒险…")
	await SceneManager.change_scene(WorldRegistry.start_new_game())
	if epoch != _epoch:
		return
	var scene := get_tree().current_scene
	if scene == null or not WorldRegistry.region_of_root(scene) == WorldRegistry.home_region_id() \
			or not is_instance_valid(Globals.player) or WorldRegistry.world_version != 1:
		_end("SERVICE_UNAVAILABLE", "无法初始化圣殿。请返回开始界面重试。")
		return
	_status.text = "序章 · 阅读圣殿之声"
	var opening := scene.get_node("DialogueTrigger")
	opening.play_opening()
	while epoch == _epoch and not ContentRuntime.goal.opening_done():
		await get_tree().process_frame
	if epoch != _epoch:
		return
	var attempts := max_attempts()
	var telemetry := ContentRuntime.policy.telemetry
	var result := {}
	var attempt := 1
	while attempts == 0 or attempt <= attempts:
		_status.text = "正在生成冒险（第 %d 次）…" % attempt if attempts == 0 \
			else "正在生成冒险（%d/%d）…" % [attempt, attempts]
		telemetry.record("opening_attempt_started", {"attempt": attempt, "base_world_version": WorldRegistry.world_version,
			"base_state_hash": WorldRegistry.last_committed.state_hash})
		result = await ContentRuntime.checkpoint.generate("opening", attempt)
		if epoch != _epoch:
			return
		telemetry.record("opening_attempt_finished", result)
		if result.get("generation_source", {}).get("label") == "REAL_CALL_BLOCKED":
			if result.get("proposal", {}).get("model_error") == "REAL_CALLS_DISABLED":
				_end("REAL_CALLS_DISABLED", "真实模型调用已禁用（试运行）。\n如需立即试玩，请使用离线回放启动器。")
			else:
				_end("MODEL_CONFIGURATION_ERROR", "模型服务配置不完整。\n请核对启动器配置，或使用离线回放试玩。")
			return
		if result.get("ok", false):
			telemetry.record("opening_finished", {"status": "FIRST_PLAYABLE" if attempt == 1 else "REGENERATED_PLAYABLE",
				"request_id": result.request_id, "path": result.opening_path, "world_version": WorldRegistry.world_version})
			_remove_panel()
			pending = false
			Globals.player.process_mode = Node.PROCESS_MODE_INHERIT
			Globals.player.unlock_controls()
			telemetry.record("player_control_released", {"request_id": result.request_id, "path": result.opening_path})
			return
		var code: String = result.get("code", "")
		var model_error: String = result.get("proposal", {}).get("model_error", "")
		if model_error in ["PROVIDER_AUTH", "PROVIDER_PERMISSION", "PROVIDER_QUOTA", "PROVIDER_NOT_FOUND"]:
			_end("MODEL_PROVIDER_REFUSED", "模型服务拒绝请求。请检查服务账号、权限和配额。")
			return
		var refusals: Dictionary = result.get("model_usage", {}).get("refusals", {})
		if code == "CONTEXT_LIMIT" or (code == "BUDGET_EXHAUSTED" and (
				refusals.has("max_input_tokens") or refusals.has("max_output_tokens") or refusals.has("max_cost"))):
			_end("MODEL_REQUEST_LIMIT", "开场请求超过单次模型上限。请检查启动器的输入、输出或单次费用配置。")
			return
		if code in ["GENERATION_SOURCE_MISMATCH", "HTTP_429"] or (attempts > 0 and _is_budget_refusal(result)):
			break
		attempt += 1
		if attempts == 0:
			_status.text = "开场尚未通过，正在准备第 %d 次生成…" % attempt
			await get_tree().create_timer(5.0 if model_error == "RATE_LIMIT" else 1.0).timeout
			if epoch != _epoch:
				return
	if _is_budget_refusal(result) or not _is_service_unavailable(result):
		_end("NO_PLAYABLE_OPENING", "本次未能在生成预算内得到可玩的开场。你可以返回并重新发起。")
	else:
		_end("SERVICE_UNAVAILABLE", "生成服务暂不可用。你可以返回并重新发起。")


func _is_budget_refusal(result: Dictionary) -> bool:
	return str(result.get("code", "")).contains("BUDGET_EXHAUSTED") or result.get("code") == "HTTP_429"


func _is_service_unavailable(result: Dictionary) -> bool:
	var code := str(result.get("code", ""))
	return code.begins_with("HTTP_") or code in ["UPSTREAM_LLM_ERROR", "GENERATION_SERVICE_ERROR",
		"EVIDENCE_WRITE_FAILED", "GENERATION_SOURCE_MISMATCH", "RESPONSE_BINDING_MISMATCH", "CHECKPOINT_TIMEOUT"]


func _end(status: String, message: String) -> void:
	ContentRuntime.policy.telemetry.record("opening_finished", {"status": status})
	_status.text = message
	_button.text = "返回开始界面"


func _return_to_menu() -> void:
	if not pending or _button.disabled:
		return
	_button.disabled = true
	_epoch += 1
	var had_request := not ContentRuntime.checkpoint.active.is_empty()
	ContentRuntime.checkpoint.invalidate("OPENING_CANCELLED")
	var telemetry := ContentRuntime.policy.telemetry
	if had_request:
		telemetry.record("opening_attempt_finished", ContentRuntime.checkpoint.last_result)
	telemetry.record("opening_left", {})
	while SceneManager.is_transitioning:
		await get_tree().process_frame
	await SceneManager.change_scene(MENU)
	_remove_panel()
	pending = false


func _show_panel(message: String) -> void:
	layer = 90
	var shade := ColorRect.new()
	shade.name = "OpeningMask"
	shade.color = Color("#151923")
	add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var center := CenterContainer.new()
	shade.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 24)
	center.add_child(column)
	_status = Label.new()
	_status.text = message
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_status.add_theme_font_size_override("font_size", 24)
	column.add_child(_status)
	_button = Button.new()
	_button.name = "CancelOpening"
	_button.text = "取消冒险"
	column.add_child(_button)
	_button.pressed.connect(_return_to_menu)


func _remove_panel() -> void:
	var shade := get_node_or_null("OpeningMask")
	if shade:
		remove_child(shade)
		shade.queue_free()
