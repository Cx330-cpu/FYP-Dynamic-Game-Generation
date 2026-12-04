class_name QuestTracker extends CanvasLayer

## Read-only HUD panel listing quests and generated items from the committed
## registry state. It never changes state.

var _label: RichTextLabel


func _ready() -> void:
	layer = 5
	var panel := PanelContainer.new()
	panel.name = "QuestPanel"
	panel.anchor_left = 1.0
	panel.anchor_right = 1.0
	panel.offset_left = -300
	panel.offset_right = -8
	panel.offset_top = 8
	panel.offset_bottom = 220
	panel.modulate = Color(1, 1, 1, 0.85)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_label = RichTextLabel.new()
	_label.bbcode_enabled = true
	_label.fit_content = true
	_label.scroll_active = false
	_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_label.add_theme_font_size_override("normal_font_size", 12)
	panel.add_child(_label)
	add_child(panel)
	WorldRegistry.committed.connect(func(_v): refresh())
	WorldRegistry.content_published.connect(func(_v): refresh())
	WorldRegistry.experiment_reset_done.connect(func(_g): refresh())
	refresh()


func text() -> String:
	return _label.get_parsed_text() if _label else ""


func refresh() -> void:
	if _label == null:
		return
	var defs: Dictionary = WorldRegistry.content_definitions
	var lines := PackedStringArray()
	var ids: Array = WorldRegistry.quest_runtime.keys()
	ids.sort()
	for q in ids:
		var rt: Dictionary = WorldRegistry.quest_runtime[q]
		var quest: Dictionary = defs.get("quests", {}).get(q, {})
		if quest.is_empty():
			continue
		var title := DialogueAdapter.escape_bbcode(str(quest.get("title", q)))
		match rt.get("state", ""):
			"in_progress":
				lines.append("[b]任务：%s[/b]" % title)
				var obj_ids: Array = quest.get("objectives", {}).keys()
				obj_ids.sort()
				for o in obj_ids:
					var done: bool = rt.get("completed_objectives", []).has(o)
					lines.append("  %s %s" % ["✔" if done else "○", DialogueAdapter.escape_bbcode(str(quest.objectives[o].get("description", o)))])
			"completed":
				lines.append("[color=gray]已完成：%s[/color]" % title)
			"failed":
				lines.append("[color=#c66]已失败：%s[/color]" % title)
	var items := PackedStringArray()
	var dyn: Dictionary = Globals.inventory.dynamic_items
	var keys := dyn.keys()
	keys.sort()
	for i in keys:
		items.append("%s×%d" % [DialogueAdapter.escape_bbcode(str(defs.get("items", {}).get(i, {}).get("name", i))), dyn[i]])
	if not items.is_empty():
		lines.append("背包：" + "、".join(items))
	_label.text = "\n".join(lines)
	get_child(0).visible = not lines.is_empty()
