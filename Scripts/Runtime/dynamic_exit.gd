class_name DynamicExit extends Area2D

## An exit declared in content_definitions (generated regions, or exits added to a
## shipped region by an update). Locked exits open when the player holds
## lock_item_id, when unlock_condition is satisfied, or after an unlock_exit effect.

var region_id := ""
var exit_id := ""


static func create(region: String, id: String, entry: Dictionary, origin: Vector2, destination: String) -> DynamicExit:
	var e := DynamicExit.new()
	e.region_id = region
	e.exit_id = id
	e.name = "Exit_" + id
	e.collision_layer = 0
	e.collision_mask = 8
	e.z_index = 2
	e.position = RegionBuilder.cell_center(entry, origin)
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(40, 40)
	shape.shape = rect
	e.add_child(shape)
	var light := PointLight2D.new()
	light.texture = load("res://Art/Environment/light.png")
	light.texture_scale = 0.3
	light.energy = 0.5
	e.add_child(light)
	var marker := Sprite2D.new()
	marker.texture = load("res://Art/Entities/Objects/door_open.png")
	marker.modulate = Color(1, 1, 1, 0.7)
	e.add_child(marker)
	var signpost := Label.new()
	signpost.name = "Destination"
	signpost.text = "前往 " + destination
	signpost.mouse_filter = Control.MOUSE_FILTER_IGNORE
	signpost.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	signpost.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	signpost.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	signpost.offset_left = -76
	signpost.offset_right = 76
	signpost.offset_top = -70
	signpost.offset_bottom = -24
	signpost.z_index = 4
	signpost.add_theme_font_size_override("font_size", 14)
	signpost.add_theme_color_override("font_color", Color("#fff2cf"))
	signpost.add_theme_color_override("font_outline_color", Color("#17202b"))
	signpost.add_theme_constant_override("outline_size", 5)
	e.add_child(signpost)
	return e


## A player who arrives (or is standing) on the exit cell when the exit appears does not use it
## until they have stepped off; the contract allows a target_spawn on the paired exit's cell.
var _armed := false


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)
	for i in 2:
		await get_tree().physics_frame
		if not is_inside_tree():
			return
	_armed = _armed or not get_overlapping_bodies().any(func(b): return b is Player)


func _on_body_exited(body: Node2D) -> void:
	if body is Player:
		_armed = true


func _on_body_entered(body: Node2D) -> void:
	if body is Player and _armed and not body.generation_locked:
		ContentRuntime.use_exit(region_id, exit_id)
