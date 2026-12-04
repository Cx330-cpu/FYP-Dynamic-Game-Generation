extends Node2D

## Root of Scenes/Levels/dynamic_region.tscn. A generated region is built here
## before the children run _ready, so the shipped PlayerSpawn creates the player in
## a finished level and WorldRegistry recognises the root by its region meta.

@export var spawn_point: Marker2D
@export var level: Node2D


func _enter_tree() -> void:
	var req: Dictionary = ContentRuntime.take_region_request()
	var region_id: String = req.get("region_id", "")
	var region: Dictionary = WorldRegistry.content_definitions.get("regions", {}).get(region_id, {})
	if region.is_empty():
		push_error("dynamic region '%s' is not defined" % region_id)
		return
	set_meta(WorldRegistry.DYNAMIC_REGION_META, region_id)
	var p := RegionBuilder.plan(region)
	if not p.ok:
		push_error("dynamic region '%s' cannot be built: %s" % [region_id, p.errors])
		return
	RegionBuilder.build(level, region, p)
	var spawn: Dictionary = req.get("spawn", region.spawn_point)
	if RegionBuilder._cell(spawn, p.w, p.h) == null or p.blocked.has(Vector2i(spawn.x, spawn.y)):
		spawn = region.spawn_point
	spawn_point.position = RegionBuilder.cell_center(spawn)
