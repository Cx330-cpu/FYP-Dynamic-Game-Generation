extends StaticBody2D

@export var sprite: AnimatedSprite2D
@export var collision: CollisionShape2D

@export var interaction: InteractionArea

func _ready() -> void:
	interaction.interact.connect(pick_key)

func _exit_tree() -> void:
	interaction.interact.disconnect(pick_key)

func pick_key() -> void:
	var obj_id := WorldRegistry.object_id(self)
	var txn := WorldRegistry.begin_action("key_pickup", [obj_id])
	Globals.inventory_add_key()
	WorldRegistry.set_object_flag(obj_id, true)
	WorldRegistry.commit_action(txn, "玩家拾取了一把钥匙")
	queue_free()
