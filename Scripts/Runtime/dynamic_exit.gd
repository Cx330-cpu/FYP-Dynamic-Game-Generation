class_name DynamicExit extends Area2D

## An exit declared in content_definitions (generated regions, or exits added to a
## shipped region by an update). Locked exits open when the player holds
## lock_item_id, when unlock_condition is satisfied, or after an unlock_exit effect.

var region_id := ""
var exit_id := ""


static func create(region: String, id: String, entry: Dictionary, origin: Vector2) -> DynamicExit:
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
	return e


func _ready() -> void:
	body_entered.connect(_on_body_entered)


func _on_body_entered(body: Node2D) -> void:
	if body is Player:
		ContentRuntime.use_exit(region_id, exit_id)
