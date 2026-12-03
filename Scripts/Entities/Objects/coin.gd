extends StaticBody2D

@export var sfx: AudioStream

func collect_coin(body: Node2D) -> void:
	if body is Player:
		var obj_id := WorldRegistry.object_id(self)
		var txn := WorldRegistry.begin_action("coin_pickup", [obj_id])
		Globals.inventory_add_coins(1)
		WorldRegistry.set_object_flag(obj_id, true)
		WorldRegistry.commit_action(txn, "玩家拾取了一枚金币")
		MusicPlayer.play_sfx(sfx, global_position)
		queue_free()
