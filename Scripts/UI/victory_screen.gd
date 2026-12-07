extends Control

## Goal-world victory screen (IMP-702, RD-006). Shows only engine-recorded facts from
## GoalObjective.victory_result: orb acquisition order and cause, play time, content
## updates committed and generated regions. It reads state; it never changes it.

const FONT := preload("res://Art/Fonts/chinese_ui.tres")
const MENU := "res://Scenes/main_menu.tscn"
const CREDITS := "res://Scenes/credits.tscn"
const ACTION_NAMES := {"quest_completed": "完成任务", "dialogue_choice": "对话选择", "item_pickup": "拾取",
	"enemy_defeated": "击败敌人", "region_transition": "进入区域", "region_enter": "进入区域"}

@export var victory_music: AudioStream

var menu_button: Button
var credits_button: Button


func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.05, 0.04, 0.09)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 14)
	add_child(box)
	_label(box, "四颗宝珠齐聚，世界得救！", 48, Color(1.0, 0.92, 0.6))
	var r: Dictionary = ContentRuntime.goal.victory_result
	var order: Array = []
	var names := {"item_orb_fire": "火", "item_orb_water": "水", "item_orb_wind": "风", "item_orb_earth": "土"}
	for a in r.get("acquisitions", []):
		order.append("%s（%s，v%d）" % [names.get(a.item_id, a.item_id),
			ACTION_NAMES.get(a.action_type, a.action_type), int(a.world_version)])
	_label(box, "收集顺序：" + "　→　".join(PackedStringArray(order)), 22, Color.WHITE)
	var secs := int(r.get("play_time_s", 0.0))
	_label(box, "游玩时长：%d 分 %02d 秒　　已提交世界更新：%d 次　　生成区域：%d 个" % [
		secs / 60, secs % 60, int(r.get("content_updates", 0)), int(r.get("generated_regions", 0))], 20, Color(0.85, 0.85, 0.85))
	_label(box, "世界版本 v%d　%s" % [int(r.get("world_version", 0)), str(r.get("state_hash", "")).left(23)], 14, Color(0.6, 0.6, 0.6))
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	box.add_child(row)
	menu_button = _button(row, "返回主菜单", MENU)
	credits_button = _button(row, "制作人员", CREDITS)
	box.position = -box.get_combined_minimum_size() / 2.0
	menu_button.grab_focus.call_deferred()
	if victory_music:
		MusicPlayer.play_music(victory_music)


func _label(parent: Node, text: String, size: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_override("font", FONT)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	parent.add_child(l)
	return l


func _button(parent: Node, text: String, target: String) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_override("font", FONT)
	b.add_theme_font_size_override("font_size", 24)
	b.pressed.connect(func(): SceneManager.change_scene(target))
	parent.add_child(b)
	return b
