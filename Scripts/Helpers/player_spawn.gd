extends Node

@export var player: PackedScene
@export var spawn_location: Marker2D
@export var level_music: AudioStream

func _ready() -> void:
	assert(player != null, "Player not set to Spawn")
	assert(spawn_location != null, "Spawn Location not set to Spawn")

	spawn_player()

	MusicPlayer.play_music(level_music)

func spawn_player() -> void:
	var txn := WorldRegistry.begin_region_entry()
	var playerNode = player.instantiate() as Player
	if ContentRuntime.adventure_start.pending:
		playerNode.lock_controls()
		playerNode.process_mode = Node.PROCESS_MODE_DISABLED
	get_parent().add_child.call_deferred(playerNode)
	playerNode.global_position = spawn_location.global_position

	Globals.set_player(playerNode)
	await playerNode.ready
	WorldRegistry.on_player_spawned(self, txn)
