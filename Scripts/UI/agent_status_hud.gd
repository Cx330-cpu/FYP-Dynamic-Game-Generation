class_name AgentStatusHud extends CanvasLayer

## Researcher status panel (top left, goal world only): what the generating architecture is
## doing, what it proposed, and whether the update was committed or rejected and why.
## Read-only: it observes the checkpoint client and policy.
## Off unless FYP_AGENT_HUD=1 or --fyp-agent-hud=1; the title comes from FYP_AGENT_HUD_TITLE.

const ENABLE_ARG := "--fyp-agent-hud=1"
const MAX_OPS := 8
const MAX_CONFLICTS := 3
const MAX_HISTORY := 5
const DOMAINS := {"regions": "区域", "npcs": "NPC", "quests": "任务", "items": "物品", "dialogues": "对话",
	"encounters": "遭遇", "world_events": "世界事件", "factions": "阵营"}
const OPS := {"create": "新建", "update": "修改", "delete": "删除", "deprecate": "停用"}
const CODES := {
	"S2_COMMITTED": "已通过校验并提交",
	"REJECTED_KEEP_S1": "被 Validator 拒绝，世界保持不变",
	"INVALID_MODEL_OUTPUT": "模型输出不合法（无法解析或不符合格式），已拒绝",
	"UPSTREAM_LLM_ERROR": "模型调用失败",
	"BUDGET_EXHAUSTED": "超出本次调用的时间或 token 上限",
	"CONTEXT_LIMIT": "输入超出模型上下文上限",
	"NO_UPDATE_DECLARED": "智能体决定本次不更新",
	"NO_LEGAL_OPERATIONS": "没有可执行的操作",
	"NO_EFFECTIVE_CHANGE": "提议没有产生实际变化",
	"STALE_WORLD_REJECTED": "生成期间玩家状态已变化，本次结果作废",
	"CHECKPOINT_TIMEOUT": "等待超时，已取消",
	"REQUEST_CANCELLED": "请求已取消",
	"HTTP_429": "后端拒绝：会话预算已用尽",
	"S2_HASH_MISMATCH": "提交后状态哈希不一致，已回退",
}
const SUBTYPES := {
	"CANDIDATE_SCHEMA_INVALID": "结构不符合契约",
	"WRITE_CONFLICT": "同一字段被多个操作写入",
	"QUEST_COMPLETION_INFEASIBLE": "任务在当前世界中无法完成",
	"QUEST_FEASIBILITY_UNMODELLED": "无法判定任务能否完成（UNKNOWN，按策略拒绝）",
	"REQUIRED_GOALS_JOINTLY_INFEASIBLE": "必做目标无法同时完成",
	"PROTECTED_PATH_WRITE": "写入了受保护的状态（如玩家背包）",
	"DANGLING_LOCAL_REFERENCE": "引用了不存在的实体",
	"REFERENCE_TO_UNAVAILABLE_ENTITY": "引用了不可用的实体",
	"SPATIAL_LAYOUT_INVALID": "区域布局不合法",
	"SPATIAL_LAYOUT_UNREACHABLE": "区域内有到不了的位置",
	"PLAYER_REGION_INVALID": "玩家所在区域不合法",
	"OBJECTIVE_ITEM_DEFINITION_IMMUTABLE": "宝珠定义不可修改",
	"ENGINE_RESERVED_FLAG_EFFECT": "效果写入了引擎保留旗标",
	"ENGINE_PATCH_OP_UNSUPPORTED": "引擎不支持该修改",
	"ENGINE_RUNTIME_ADJUSTMENT_UNSUPPORTED": "引擎不支持该状态调整",
	"IMMUTABLE_ENTITY_RUNTIME_MODIFIED": "修改了不可变实体的运行状态",
}

var policy: CheckpointPolicy
var _label: RichTextLabel
var _panel: PanelContainer
var _title := ""
var _phase := "idle"
var _started_ms := 0
var _reasons: Array = []
var _last: Array = []
var _history: Array = []
var _count := 0
var _opening_request := ""


static func enabled() -> bool:
	return OS.get_environment("FYP_AGENT_HUD") == "1" or OS.get_cmdline_user_args().has(ENABLE_ARG)


func _ready() -> void:
	layer = 6
	_title = OS.get_environment("FYP_AGENT_HUD_TITLE")
	if _title == "":
		_title = "智能体"
	_panel = PanelContainer.new()
	_panel.name = "AgentStatusPanel"
	_panel.position = Vector2(12, 160)
	_panel.custom_minimum_size = Vector2(440, 0)
	_panel.modulate = Color(1, 1, 1, 0.88)
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_label = RichTextLabel.new()
	_label.bbcode_enabled = true
	_label.fit_content = true
	_label.scroll_active = false
	_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_label.custom_minimum_size = Vector2(440, 0)
	_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_label.add_theme_font_size_override("normal_font_size", 12)
	_label.add_theme_font_size_override("bold_font_size", 12)
	_panel.add_child(_label)
	add_child(_panel)
	policy.generation_opened.connect(_on_opened)
	policy.decision.connect(_on_decision)
	ContentRuntime.checkpoint.generation_started.connect(_on_checkpoint_started)
	ContentRuntime.checkpoint.generation_finished.connect(_on_checkpoint_finished)
	WorldRegistry.experiment_reset_done.connect(func(_g): _reset())
	_reset()


func text() -> String:
	return _label.get_parsed_text() if _label else ""


func _reset() -> void:
	_phase = "idle"
	_reasons = []
	_last = []
	_history = []
	_count = 0
	_opening_request = ""


func _process(_delta: float) -> void:
	_panel.visible = policy.active()
	if _panel.visible:
		# The opening mask is drawn on layer 90 while the player waits.
		var opening: bool = is_instance_valid(ContentRuntime.adventure_start) and ContentRuntime.adventure_start.pending
		layer = 91 if opening else 6
		_panel.position.y = 12 if opening else 160
		_render()


func _on_checkpoint_started(request_id: String) -> void:
	var job: Dictionary = ContentRuntime.checkpoint.active
	if job.get("purpose") == "opening":
		_opening_request = request_id
		_on_opened({"reasons": ["开场第 %d 次" % int(job.attempt)]})


func _on_checkpoint_finished(result: Dictionary) -> void:
	if _opening_request.is_empty() or result.get("request_id") != _opening_request:
		return
	_opening_request = ""
	var row := result.duplicate()
	row["world_version"] = WorldRegistry.world_version
	_on_decision(row)
	var stage: String = result.get("generation_source", {}).get("interactive_stage", "")
	var usage: Dictionary = result.get("model_usage", {})
	var kind: String = {"scoped_repair": "局部补丁", "fresh_generation": "整包生成",
		"opening_patch": "首轮增量补丁", "opening_patch_repair": "增量补丁修正"}.get(stage, "开场尝试")
	_last.push_front("%s · %.2f 秒 · 输出 %d token" % [kind, float(result.get("client_ms", 0)) / 1000.0,
		int(usage.get("output_tokens_used", 0))])
	for error in result.get("errors", []).slice(0, MAX_CONFLICTS):
		_last.append("[color=#fb6]引擎拒绝：%s[/color]" % _esc(str(error).left(140)))


func _on_opened(record: Dictionary) -> void:
	_count += 1
	_phase = "generating"
	_started_ms = Time.get_ticks_msec()
	_reasons = record.get("reasons", [])


func _on_decision(row: Dictionary) -> void:
	_phase = "idle"
	var result: Dictionary = ContentRuntime.checkpoint.last_result
	if result.get("request_id", "") != row.get("request_id", "") or row.get("request_id", "") == "":
		result = {}
	_last = _describe(row, result)
	var ok: bool = row.get("ok", false)
	_history.push_front("#%d %s %s" % [_count, "[color=#7d7]通过[/color]" if ok else "[color=#e77]未通过[/color]",
		"v%d" % int(row.get("world_version", 0)) if ok else str(row.get("code", ""))])
	if _history.size() > MAX_HISTORY:
		_history.resize(MAX_HISTORY)


func _describe(row: Dictionary, result: Dictionary) -> Array:
	var lines: Array = []
	var ok: bool = row.get("ok", false)
	var code := str(row.get("code", ""))
	var proposal: Dictionary = result.get("proposal", {}) if result.get("proposal") is Dictionary else {}
	if ok:
		lines.append("[color=#7d7]结果：%s → 世界 v%d（%.1f s）[/color]" % [CODES.S2_COMMITTED,
			int(row.get("world_version", 0)), float(row.get("client_ms", 0)) / 1000.0])
	else:
		lines.append("[color=#e77]结果：%s[/color]" % _esc(CODES.get(code, code)))
		if code != "" and CODES.has(code):
			lines.append("  [color=gray]%s[/color]" % code)
	var intent := str(proposal.get("generation_intent", "")) if proposal.get("generation_intent") != null else ""
	if intent != "":
		lines.append("意图：" + _esc(intent.left(90)) + ("…" if intent.length() > 90 else ""))
	var ops: Array = proposal.get("operations", [])
	var adjustments := int(proposal.get("runtime_adjustments", 0))
	var temp_ids: Dictionary = ContentRuntime.checkpoint.last_envelope.get("temp_id_map", {}) if ok else {}
	if not ops.is_empty() or adjustments > 0:
		lines.append("%s %d 个操作%s%s" % ["已提交" if ok else "提议了", ops.size(),
			"" if adjustments == 0 else "，%d 个状态调整" % adjustments, "：" if not ops.is_empty() else ""])
		for i in mini(ops.size(), MAX_OPS):
			var op: Dictionary = ops[i]
			var shown_name = op.get("name")
			var target := str(op.get("target_id", ""))
			lines.append("  · %s%s %s%s" % [OPS.get(op.get("op"), str(op.get("op"))), DOMAINS.get(op.get("domain"), str(op.get("domain"))),
				_esc(str(temp_ids.get(target, target))),
				"「%s」" % _esc(str(shown_name)) if shown_name != null and str(shown_name) != "" else ""])
		if ops.size() > MAX_OPS:
			lines.append("  · …另有 %d 个" % (ops.size() - MAX_OPS))
	elif ok:
		lines.append_array(_changes(row.get("changes", {})))
	if proposal.get("model_error") != null:
		lines.append("模型错误：" + _esc(str(proposal.model_error)))
	if not ok:
		lines.append_array(_conflicts(result.get("report")))
		if row.get("detail", "") != "":
			lines.append("  [color=gray]%s[/color]" % _esc(str(row.detail).left(120)))
	return lines


func _changes(changes: Variant) -> Array:
	var lines: Array = []
	if not changes is Dictionary:
		return lines
	for domain in changes:
		if changes[domain] is Dictionary:
			for kind in ["created", "updated"]:
				var ids: Array = changes[domain].get(kind, [])
				if not ids.is_empty():
					lines.append("  · %s%s：%s" % ["新建" if kind == "created" else "修改", DOMAINS.get(domain, domain),
						_esc(", ".join(PackedStringArray(ids.map(func(x): return str(x)))).left(100))])
	return lines


func _conflicts(report: Variant) -> Array:
	var lines: Array = []
	if not report is Dictionary:
		return lines
	var all: Array = report.get("conflicts", [])
	var shown: Array = all.filter(func(c): return c is Dictionary and c.get("severity") == "BLOCKING")
	if shown.is_empty():
		shown = all.filter(func(c): return c is Dictionary)
	for i in mini(shown.size(), MAX_CONFLICTS):
		var c: Dictionary = shown[i]
		var subtype := str(c.get("subtype", ""))
		var who: Array = c.get("involved_entities", [])
		lines.append("[color=#fb6]拒绝原因：%s[/color]" % _esc(SUBTYPES.get(subtype, subtype)))
		lines.append("  [color=gray]%s %s：%s[/color]" % [subtype, str(c.get("severity", "")),
			_esc(str(c.get("evidence", "")).left(140))])
		if not who.is_empty():
			lines.append("  涉及：" + _esc(", ".join(PackedStringArray(who.slice(0, 4).map(func(x): return str(x))))))
	if shown.size() > MAX_CONFLICTS:
		lines.append("  …另有 %d 条" % (shown.size() - MAX_CONFLICTS))
	return lines


func _render() -> void:
	var lines: Array = ["[b]%s[/b]　世界 v%d　已生成 %d 次" % [_esc(_title), WorldRegistry.world_version, _count]]
	if ContentRuntime.goal.achieved():
		lines.append("[color=#7d7]状态：已通关，不再生成[/color]")
	elif policy.budget_exhausted:
		lines.append("[color=#fb6]状态：会话预算已用尽，不再生成；可继续在已提交的世界中游玩[/color]")
	elif _phase == "generating":
		lines.append("[color=#8cf]状态：正在生成世界更新… %d s（触发：%s）[/color]" % [
			(Time.get_ticks_msec() - _started_ms) / 1000, ", ".join(PackedStringArray(_reasons))])
		lines.append("  生成期间角色暂时不能移动")
	elif policy.running or not policy.pending_reasons.is_empty():
		lines.append("[color=#8cf]状态：已触发，等待对话或场景切换结束后开始生成[/color]")
	else:
		lines.append("状态：等待玩家行动触发下一次生成")
	lines.append_array(_last)
	if _phase == "idle" and policy.last_progression == "NO_KNOWN_PROGRESSION" and not ContentRuntime.goal.achieved():
		lines.append("[color=#fb6]当前没有已知的推进路径（没有可接任务、未访问出口或未击败的遭遇）[/color]")
	if _history.size() > 1:
		lines.append("[color=gray]历史：%s[/color]" % "　".join(PackedStringArray(_history)))
	_label.text = "\n".join(PackedStringArray(lines))


static func _esc(s: String) -> String:
	return DialogueAdapter.escape_bbcode(s)
