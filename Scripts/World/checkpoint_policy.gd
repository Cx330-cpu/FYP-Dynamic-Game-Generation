class_name CheckpointPolicy extends Node

## When to generate in the goal world (IMP-702, RD-016). Deterministic rules decide only
## *when*: an eligible committed player action opens a checkpoint on the latest S1.
## *What* is generated (including no_update) is decided from the full WorldContext and
## latest PlayerObservation. Uncapped playtests can regenerate after a rejection using
## the latest S1. Each attempt is independently validated and audited. Victory needs no call.
## Inactive outside the goal profile (legacy debug scenes keep their own triggers).

signal decision(record: Dictionary)
signal generation_opened(record: Dictionary)

const NON_TRIGGER_ACTIONS := ["checkpoint_sync", "goal_completed", "player_respawned", "player_damaged",
	"enemy_engaged", "manual_debug"]
const REQUEUE_CODES := ["STALE_WORLD_REJECTED", "LIVE_STATE_DIVERGED", "BASE_NOT_S1", "CHECKPOINT_BUSY",
	"TRANSACTION_IN_PROGRESS", "APPLIER_BUSY"]
const REGENERATE_CODES := ["REJECTED_KEEP_S1", "INVALID_MODEL_OUTPUT", "CONTENT_CONVERSION_REJECTED",
	"GODOT_PROJECTION_REJECTED", "REFERENCE_UNRESOLVED", "RUNTIME_INCOMPATIBLE", "RUNTIME_ADJUSTMENT_NOT_SUPPORTED"]
const NO_UPDATE_CODES := ["NO_UPDATE_DECLARED", "NO_LEGAL_OPERATIONS", "NO_EFFECTIVE_CHANGE"]
const RETRY_DELAY_S := 1.0
const BALLOON_SCENE := "res://Scenes/UI/Dialogue/balloon.tscn"
const HOTKEY_ARG := "--fyp-dev-hotkey=1"

var telemetry: SessionTelemetry
var hotkey_enabled := false
var pending_reasons: Array = []
var running := false
var served_versions: Array = []
var results: Array = []
var visited := {}
var last_progression := ""
## Set once the backend refuses a request for budget reasons (HTTP 429, *BUDGET_EXHAUSTED):
## no further generation is opened in this game session; play continues on the committed world.
var budget_exhausted := false
var _session_open := false
var _recovery_requested := false
var _automatic_attempt := 0
var _automatic_cancelled := false
var _generation_player: Player
var _recovery_panel: HBoxContainer
var _recovery_message: Label
var _recovery_button: Button


func _ready() -> void:
	hotkey_enabled = OS.get_cmdline_user_args().has(HOTKEY_ARG) or OS.get_environment("FYP_DEV_HOTKEY") == "1"
	telemetry = SessionTelemetry.new()
	telemetry.name = "SessionTelemetry"
	add_child(telemetry)
	if AgentStatusHud.enabled():
		var hud := AgentStatusHud.new()
		hud.name = "AgentStatusHud"
		hud.policy = self
		add_child(hud)
	WorldRegistry.committed.connect(_on_committed)
	WorldRegistry.experiment_reset_done.connect(_on_reset)
	visited = {WorldRegistry.home_region_id(): true}


func active() -> bool:
	return WorldRegistry.profile.get("checkpoint_policy", false) == true


func config() -> Dictionary:
	return {"profile": WorldRegistry.profile_id, "non_trigger_actions": NON_TRIGGER_ACTIONS,
		"dedup": "one trigger per committed version; explicit retries allowed",
		"automatic_followup_retry": ContentRuntime.adventure_start.uncapped_adventure(), "concurrency": 1, "queue": "coalesce into one slot",
		"cooldown": "none", "manual_hotkey": hotkey_enabled, "backend": ContentRuntime.checkpoint.base_url,
		"architecture": "G4" if OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4" else "G1",
		"g1_mode": OS.get_environment("FYP_G1_MODE"), "replay_script": OS.get_environment("FYP_G1_REPLAY_SCRIPT"),
		"session_mode": OS.get_environment("FYP_G1_SESSION_MODE"),
		"session_budget_enabled": not ContentRuntime.adventure_start.uncapped_adventure(),
		"freeze_player_during_generation": ContentRuntime.adventure_start.enabled(),
		"opening_gate": ContentRuntime.adventure_start.enabled(), "opening_max_attempts": ContentRuntime.adventure_start.max_attempts()}


func _open_session(cause: String) -> void:
	if not active():
		return
	if _session_open:
		telemetry.close_session(cause, _session_summary())
	_session_open = true
	telemetry.open_session("%s_g%d" % [ContentRuntime.checkpoint.run_id, WorldRegistry.generation], config())


func _session_summary() -> Dictionary:
	var p := ContentRuntime.goal.progress()
	return {"orbs": p.count, "achieved": p.achieved, "generations": telemetry.count("generation_finished"),
		"s2_commits": results.filter(func(r): return r.get("ok", false)).size(), "budget_exhausted": budget_exhausted}


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST and _session_open:
		_session_open = false
		ContentRuntime.checkpoint.invalidate("WINDOW_CLOSED")
		telemetry.close_session("window_closed", _session_summary())


func _unhandled_input(event: InputEvent) -> void:
	if hotkey_enabled and active() and event is InputEventKey and event.pressed and not event.echo \
			and event.keycode == KEY_F9:
		request_manual()


## Development / Human Control / demonstration only; off unless --fyp-dev-hotkey=1.
func request_manual() -> void:
	if not hotkey_enabled or ContentRuntime.goal.achieved() or ContentRuntime.adventure_start.enabled():
		return
	_enqueue([{"reason": "manual_debug", "world_version": WorldRegistry.world_version}])


## Reasons a committed observation is eligible to open a generation. Empty = not eligible.
func eligibility(obs: Dictionary) -> Array:
	var action: String = obs.get("action_type", "")
	if NON_TRIGGER_ACTIONS.has(action):
		return []
	var out: Array = []
	if action == "opening_completed":
		out.append("opening_completed")
	var deltas: Dictionary = obs.get("committed_state_deltas", {})
	for key in deltas:
		var parts: PackedStringArray = key.split(".")
		var d: Dictionary = deltas[key]
		if key.begins_with("runtime_state.quest_runtime."):
			_add(out, "quest_state")
		elif key == "runtime_state.player_state.inventory":
			if _gained_item(d.get("from", {}), d.get("to", {})):
				_add(out, "item_gained")
		elif key.begins_with("runtime_state.npc_runtime.") and parts.size() >= 4 \
				and parts[3] in ["alive", "disposition_to_player", "affinity_to_player"]:
			_add(out, "npc_state")
		elif key.begins_with("runtime_state.faction_affinity."):
			_add(out, "npc_state")
		elif key.begins_with("runtime_state.encounter_runtime.") and key.ends_with(".defeated") and d.get("to") == true:
			_add(out, "enemy_defeated")
		elif key.begins_with("runtime_state.world_flags."):
			var flag: String = str(key).substr("runtime_state.world_flags.".length())
			if flag.begins_with("__evt__"):
				_add(out, "world_event")
			elif flag.begins_with("__exit__"):
				_add(out, "exit_unlocked")
			elif flag.begins_with("__goal__orb__"):
				_add(out, "orb_acquired")
			elif not flag.begins_with("__") and not _is_static_object_flag(flag):
				_add(out, "game_flag")
	if action in ["region_enter", "region_transition"] and not visited.has(obs.get("region_id", "")):
		_add(out, "first_region_visit")
	return out


func _add(out: Array, reason: String) -> void:
	if not out.has(reason):
		out.append(reason)


func _gained_item(before: Variant, after: Variant) -> bool:
	if not after is Dictionary:
		return false
	for item in after:
		if int(after[item]) > int((before if before is Dictionary else {}).get(item, 0)):
			return true
	return false


func _is_static_object_flag(flag: String) -> bool:
	if not flag.begins_with("obj_"):
		return false
	for s in EffectExecutor.OBJECT_FLAG_SUFFIXES:
		if flag.ends_with(s):
			return true
	return false


func _on_committed(version: int) -> void:
	if not active() or ContentRuntime.adventure_start.pending or WorldRegistry.observations.is_empty():
		return
	var obs: Dictionary = WorldRegistry.observations[-1].observation
	if obs.get("world_version_after") != version:
		return
	var reasons := eligibility(obs)
	_record_facts(obs)
	if obs.get("action_type") in ["region_enter", "region_transition", "player_respawned"]:
		visited[obs.get("region_id", "")] = true
	if ContentRuntime.goal.achieved():
		return
	if reasons.is_empty():
		if not pending_reasons.is_empty() and not running:
			_serve.call_deferred()
		return
	var items: Array = []
	for r in reasons:
		items.append({"reason": r, "world_version": version, "observation_id": obs.get("observation_id", ""),
			"action_type": obs.get("action_type", "")})
	telemetry.record("checkpoint_eligible", {"reasons": reasons, "observation_id": obs.get("observation_id", ""),
		"action_type": obs.get("action_type", ""), "target_ids": obs.get("target_ids", [])})
	_enqueue(items)


func _enqueue(items: Array) -> void:
	pending_reasons.append_array(items)
	if running:
		telemetry.record("checkpoint_deferred", {"code": "COALESCED", "pending": pending_reasons.size()})
		return
	_serve.call_deferred()


func _blocked() -> String:
	if not ContentRuntime.session.is_empty() or _balloon_open():
		return "DEFERRED_DIALOGUE"
	if SceneManager.is_transitioning or WorldRegistry.has_pending() \
			or not is_instance_valid(Globals.player) or not Globals.player.is_inside_tree():
		return "DEFERRED_TRANSITION"
	if not ContentRuntime.checkpoint.active.is_empty() or not ContentRuntime.applier.active_ticket().is_empty():
		return "BUSY"
	return ""


func _balloon_open() -> bool:
	var scene := get_tree().current_scene
	if scene == null:
		return false
	for child in scene.get_children():
		if child.scene_file_path == BALLOON_SCENE and not child.is_queued_for_deletion():
			return true
	return false


func _serve() -> void:
	if running or pending_reasons.is_empty() or not active() or ContentRuntime.adventure_start.pending:
		return
	var epoch := WorldRegistry.generation
	var adventure_flow := ContentRuntime.adventure_start.enabled()
	var recovery := _recovery_requested
	var auto_retry := adventure_flow and ContentRuntime.adventure_start.uncapped_adventure()
	var attempt := maxi(_automatic_attempt, 1) if auto_retry else 0
	if _automatic_attempt == 0:
		_automatic_cancelled = false
	_recovery_requested = false
	if budget_exhausted:
		telemetry.record("checkpoint_skipped", {"code": "BUDGET_EXHAUSTED",
			"reasons": pending_reasons.map(func(r): return r.reason)})
		pending_reasons.clear()
		return
	running = true
	var logged := {}
	while true:
		if ContentRuntime.goal.achieved() or not active():
			pending_reasons.clear()
			_finish_automatic_retry()
			running = false
			return
		var why := _blocked()
		if why == "":
			break
		if not logged.has(why):
			logged[why] = true
			telemetry.record("checkpoint_deferred", {"code": why, "pending": pending_reasons.size()})
		await get_tree().process_frame
		if epoch != WorldRegistry.generation:
			return
		if _automatic_cancelled:
			break
	if _automatic_cancelled:
		_finish_automatic_retry()
		if _session_open and not ContentRuntime.goal.achieved():
			_update_recovery("FOLLOWUP_RETRY_CANCELLED", last_progression)
		running = false
		return
	var t_wait := Time.get_ticks_msec()
	var locked := false if adventure_flow else _lock(true)
	if not adventure_flow and not WorldRegistry.live_matches_committed():
		var txn := WorldRegistry.begin_action("checkpoint_sync", [])
		WorldRegistry.commit_action(txn, "检查点：记录玩家当前状态")
	if WorldRegistry.committed_stage() != WorldRegistry.STAGE_S1 \
			or (served_versions.has(WorldRegistry.world_version) and not recovery):
		# Already served (or S2 already on top): wait for the next committed action.
		if locked:
			_lock(false)
		if adventure_flow:
			pending_reasons.clear()
		_finish_automatic_retry()
		running = false
		return
	if adventure_flow:
		_freeze_generation_player()
		_update_recovery("", last_progression, _automatic_attempt, true)
	var serving := pending_reasons
	pending_reasons = []
	if not served_versions.has(WorldRegistry.world_version):
		served_versions.append(WorldRegistry.world_version)
	var record := {"reasons": serving.map(func(r): return r.reason), "triggers": serving, "attempt": attempt,
		"base_world_version": WorldRegistry.world_version, "base_state_hash": WorldRegistry.last_committed.state_hash}
	telemetry.record("generation_started", record)
	generation_opened.emit(record)
	var result: Dictionary = await ContentRuntime.checkpoint.generate("followup" if adventure_flow else "", attempt)
	if epoch != WorldRegistry.generation:
		return
	if locked:
		_lock(false)
	var code := str(result.get("code", "")) if not result.get("ok", false) else "S2_COMMITTED"
	var row := {"ok": result.get("ok", false), "code": code, "attempt": attempt, "base_world_version": record.base_world_version,
		"world_version": WorldRegistry.world_version, "state_hash": WorldRegistry.last_committed.get("state_hash", ""),
		"source": result.get("source", ""), "generation_source": result.get("generation_source", {}),
		"request_id": result.get("request_id", ""), "model_usage": result.get("model_usage", {}),
		"bundle_id": result.get("bundle_id", ""), "observation_id": result.get("observation_id", ""),
		"client_ms": result.get("client_ms", 0), "locked_ms": Time.get_ticks_msec() - t_wait,
		"reasons": record.reasons, "changes": result.get("changes", {})}
	if result.has("detail"):
		row["detail"] = str(result.detail)
	results.append(row)
	telemetry.record("generation_finished", row)
	if not ContentRuntime.adventure_start.uncapped_adventure() and code == "HTTP_429" \
			and str(result.get("detail", "")).contains("BUDGET_EXHAUSTED"):
		budget_exhausted = true
		telemetry.record("generation_budget_exhausted", {"detail": str(result.detail), "generations": results.size()})
	if not adventure_flow and REQUEUE_CODES.has(code):
		# The world moved on (or the slot was taken): serve these reasons on the latest S1.
		pending_reasons = serving + pending_reasons
		telemetry.record("checkpoint_deferred", {"code": "REQUEUED_" + code, "pending": pending_reasons.size()})
	var prog := progression_status()
	telemetry.record("progression_status", prog)
	last_progression = prog.status
	var retry: bool = auto_retry and not _automatic_cancelled and _session_open and not ContentRuntime.goal.achieved() \
		and (REGENERATE_CODES.has(code) or code == "STALE_WORLD_REJECTED" \
		or (NO_UPDATE_CODES.has(code) and prog.status == "NO_KNOWN_PROGRESSION"))
	if retry:
		_automatic_attempt = attempt + 1
		_update_recovery(code, prog.status, _automatic_attempt)
		telemetry.record("generation_retry_scheduled", {"code": code, "attempt": _automatic_attempt,
			"previous_request_id": row.request_id, "base_world_version": record.base_world_version})
		decision.emit(row)
		await get_tree().create_timer(RETRY_DELAY_S, true, false, true).timeout
		if epoch != WorldRegistry.generation:
			return
		if not _automatic_cancelled and _session_open and not ContentRuntime.goal.achieved():
			if pending_reasons.is_empty():
				pending_reasons = serving
			_recovery_requested = true
			running = false
			_serve.call_deferred()
			return
	else:
		decision.emit(row)
	_finish_automatic_retry()
	if adventure_flow and not ContentRuntime.goal.achieved() and _session_open:
		_update_recovery(code, prog.status)
	running = false
	if not pending_reasons.is_empty() and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1 \
			and not served_versions.has(WorldRegistry.world_version):
		_serve.call_deferred()


## Heuristic record only; it never generates or grants anything.
func progression_status() -> Dictionary:
	var defs: Dictionary = WorldRegistry.content_definitions
	var open: Array = []
	for q in defs.get("quests", {}):
		if ContentRuntime.quest_can_accept(q) or WorldRegistry.quest_runtime.get(q, {}).get("state", "") == "in_progress":
			open.append(q)
	for rid in defs.get("regions", {}):
		for ex_id in defs.regions[rid].get("exits", {}):
			var target := str(defs.regions[rid].exits[ex_id].get("target_region_id", ""))
			if target != "" and not visited.has(target):
				open.append(ex_id)
	for e in WorldRegistry.encounter_runtime:
		if WorldRegistry.encounter_runtime[e].get("defeated", false) != true \
				and defs.get("encounters", {}).get(e, {}).get("status", "active") == "active":
			open.append(e)
	var inv: Dictionary = WorldRegistry.last_committed.get("runtime_state", {}).get("player_state", {}).get("inventory", {})
	for n in defs.get("npcs", {}):
		for item_id in defs.npcs[n].get("inventory_stock", []):
			var item: Dictionary = defs.get("items", {}).get(item_id, {})
			if int(item.get("value_gold", 0)) > 0 and (item.get("stackable", false) or int(inv.get(item_id, 0)) == 0):
				open.append("%s:%s" % [n, item_id])
	var done := ContentRuntime.goal.achieved()
	return {"status": "GOAL_COMPLETED" if done else ("PROGRESSION_AVAILABLE" if not open.is_empty() else "NO_KNOWN_PROGRESSION"),
		"open": open, "orbs": ContentRuntime.goal.collected().size()}


func _record_facts(obs: Dictionary) -> void:
	var action: String = obs.get("action_type", "")
	if action in ["region_enter", "region_transition", "player_respawned"]:
		telemetry.record("region_visit", {"region_id": obs.get("region_id", ""), "action_type": action,
			"first_visit": not visited.has(obs.get("region_id", ""))})
	if action == "player_respawned":
		telemetry.record("player_death", {"region_id": obs.get("region_id", "")})
	for key in obs.get("committed_state_deltas", {}):
		if key.begins_with("runtime_state.quest_runtime.") and key.ends_with(".state"):
			telemetry.record("quest_state", {"quest_id": key.split(".")[2], "to": obs.committed_state_deltas[key].get("to")})
		elif key.begins_with("runtime_state.world_flags.__goal__orb__"):
			telemetry.record("orb_acquired", {"item_id": key.trim_prefix("runtime_state.world_flags.__goal__orb__"),
				"record": obs.committed_state_deltas[key].get("to"), "action_type": action,
				"observation_id": obs.get("observation_id", ""), "count": ContentRuntime.goal.collected().size()})
	if action == "goal_completed":
		if is_instance_valid(_recovery_panel):
			_recovery_panel.hide()
		telemetry.record("goal_completed", ContentRuntime.goal.progress())
		_session_open = false
		telemetry.close_session("goal_completed", _session_summary())


func _lock(on: bool) -> bool:
	var p = Globals.player
	if not is_instance_valid(p) or not p.is_inside_tree():
		return false
	if on:
		p.lock_controls()
	else:
		p.unlock_controls()
	return true


func _on_reset(_generation: int) -> void:
	pending_reasons.clear()
	served_versions.clear()
	results.clear()
	running = false
	budget_exhausted = false
	visited = {WorldRegistry.home_region_id(): true}
	last_progression = ""
	_recovery_requested = false
	_finish_automatic_retry()
	if is_instance_valid(_recovery_panel):
		_recovery_panel.hide()
	_open_session("experiment_reset")

func _update_recovery(code: String, progression: String, next_attempt: int = 0, generating: bool = false) -> void:
	if not generating and next_attempt == 0 and (code == "S2_COMMITTED" or (NO_UPDATE_CODES.has(code) and progression != "NO_KNOWN_PROGRESSION")):
		if is_instance_valid(_recovery_panel):
			_recovery_panel.hide()
		return
	if not is_instance_valid(_recovery_panel):
		var layer := CanvasLayer.new()
		layer.layer = 8
		add_child(layer)
		_recovery_panel = HBoxContainer.new()
		layer.add_child(_recovery_panel)
		_recovery_panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
		_recovery_panel.position += Vector2(20, -70)
		_recovery_message = Label.new()
		_recovery_panel.add_child(_recovery_message)
		_recovery_button = Button.new()
		_recovery_button.text = "重试生成"
		_recovery_button.pressed.connect(_recover)
		_recovery_panel.add_child(_recovery_button)
	_recovery_button.text = "取消重试" if next_attempt > 0 else "重试生成"
	if next_attempt > 0:
		_recovery_message.text = "正在重新生成后续章节（第 %d 次） · 操作暂停" % next_attempt
	elif generating:
		_recovery_message.text = "正在生成后续章节 · 操作暂停"
	else:
		_recovery_message.text = "本局生成预算已用完" if budget_exhausted else "后续生成受阻，当前进度已保留"
	_recovery_button.visible = not generating or next_attempt > 0
	_recovery_button.disabled = budget_exhausted
	_recovery_panel.show()


func _freeze_generation_player() -> void:
	if is_instance_valid(_generation_player) and _generation_player != Globals.player:
		_generation_player.release_generation_freeze()
	_generation_player = Globals.player
	_generation_player.freeze_for_generation()


func _finish_automatic_retry() -> void:
	if is_instance_valid(_generation_player):
		_generation_player.release_generation_freeze()
	_generation_player = null
	_automatic_attempt = 0
	_automatic_cancelled = false


func _recover() -> void:
	if _automatic_attempt > 0:
		_automatic_cancelled = true
		_recovery_button.disabled = true
		_recovery_message.text = "已取消自动重试，当前进度已保留"
		pending_reasons.clear()
		ContentRuntime.checkpoint.invalidate("FOLLOWUP_RETRY_CANCELLED")
		telemetry.record("generation_retry_cancelled", {"attempt": _automatic_attempt})
		if not running:
			_recovery_requested = false
			_finish_automatic_retry()
			_update_recovery("FOLLOWUP_RETRY_CANCELLED", last_progression)
		return
	if running or budget_exhausted or not active() or ContentRuntime.goal.achieved() \
			or ContentRuntime.adventure_start.pending:
		return
	var ctx := WorldRegistry.export_world_context()
	if not ctx.ok:
		return
	_recovery_requested = true
	_recovery_button.disabled = true
	_recovery_message.text = "正在重试生成…"
	var observation: Dictionary = ctx.context.player_observation
	telemetry.record("generation_recovery_requested", {"world_version": WorldRegistry.world_version,
		"observation_id": observation.observation_id})
	_enqueue([{"reason": "player_requested_recovery", "world_version": WorldRegistry.world_version,
		"observation_id": observation.observation_id, "action_type": observation.action_type}])
