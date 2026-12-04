class_name NpcActor extends StaticBody2D

## A generated NPC placed by ContentRuntime. It owns no state: identity, name,
## position and liveness come from WorldRegistry; talking opens the NPC's dialogue
## through ContentRuntime.

@export var sprite: Sprite2D
@export var name_label: Label
@export var interaction: InteractionArea

var npc_id := ""


func setup(id: String, display_name: String, tint: Color) -> void:
	npc_id = id
	name = "Npc_" + id
	set_meta("fyp_npc_id", id)
	if is_node_ready():
		_apply(display_name, tint)
	else:
		ready.connect(_apply.bind(display_name, tint), CONNECT_ONE_SHOT)


func _apply(display_name: String, tint: Color) -> void:
	name_label.text = display_name
	sprite.modulate = tint


func _ready() -> void:
	interaction.interact.connect(_on_interact)


func _exit_tree() -> void:
	if interaction.interact.is_connected(_on_interact):
		interaction.interact.disconnect(_on_interact)


func _on_interact() -> void:
	ContentRuntime.talk_to(npc_id)
