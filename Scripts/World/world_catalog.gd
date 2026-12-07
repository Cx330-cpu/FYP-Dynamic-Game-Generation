class_name WorldCatalog extends RefCounted

## Static content of the research world, read from the shipped level scenes.
##
## Each level PackedScene is instantiated without entering the tree (no _ready
## runs), so regions that are not loaded still have definitions. Identity comes
## from the explicit region table plus the node path inside the level scene; it
## never uses instance IDs or display text.

const TILE_SIZE := 60.0
const STABLE_ID := "^[a-z][a-z0-9_]{1,127}$"

const REGIONS := [
	{"id": "reg_prologue", "key": "prologue", "scene": "res://Scenes/Levels/prologue_start.tscn",
		"name": "序章圣殿", "region_type": "hub", "description": "旅程开始的圣殿，圣殿之声在此交代宝珠的使命。"},
	{"id": "reg_level1_fireorb", "key": "level1_fireorb", "scene": "res://Scenes/Levels/Level1-Fireorb.tscn",
		"name": "火焰之境", "region_type": "dungeon", "description": "火之宝珠所在的地牢，包含钥匙门、开关门与弓箭宝箱。"},
	{"id": "reg_level2_waterorb", "key": "level2_waterorb", "scene": "res://Scenes/Levels/Level2-Waterorb.tscn",
		"name": "水流之境", "region_type": "dungeon", "description": "水之宝珠所在的地牢，包含首领房间、炸弹宝箱与可破坏墙。"},
	{"id": "reg_level_final", "key": "level_final", "scene": "res://Scenes/Levels/LevelFinal.tscn",
		"name": "终焉之地", "region_type": "dungeon", "description": "最终首领与风、土宝珠所在的区域，包含剑宝箱与镜面激光机关。"},
	{"id": "reg_epilogue", "key": "epilogue", "scene": "res://Scenes/Levels/epilogue.tscn",
		"name": "尾声", "region_type": "exploration", "description": "旅程结束的区域，根据宝珠收集情况播放不同结局。"},
]

## Inventory items that exist in Globals.Inventory. The archetype is the scene
## that grants or represents the item in the shipped game.
const ITEMS := {
	"item_sword": {"name": "基础剑", "item_type": "weapon", "archetype_prefab": "weapon_basic_sword", "stackable": false,
		"description": "近战武器，由终焉之地的宝箱获得。"},
	"item_bow": {"name": "弓", "item_type": "weapon", "archetype_prefab": "weapon_bow", "stackable": false,
		"description": "远程武器，由火焰之境的宝箱获得。"},
	"item_bomb": {"name": "炸弹", "item_type": "weapon", "archetype_prefab": "bomb", "stackable": false,
		"description": "可放置的炸弹，能炸开可破坏墙；由水流之境首领房间的宝箱获得。"},
	"item_key": {"name": "钥匙", "item_type": "key", "archetype_prefab": "key", "stackable": true,
		"description": "打开钥匙门，使用后消耗；最多持有 8 把。"},
	"item_boss_key": {"name": "首领钥匙", "item_type": "key", "archetype_prefab": "treasure_chest", "stackable": false,
		"description": "背包中存在的首领钥匙标记；当前关卡中没有发放它的宝箱。"},
	"item_orb_fire": {"name": "火之宝珠", "item_type": "relic", "archetype_prefab": "orb", "stackable": false,
		"description": "四颗远古宝珠之一。"},
	"item_orb_water": {"name": "水之宝珠", "item_type": "relic", "archetype_prefab": "orb", "stackable": false,
		"description": "四颗远古宝珠之一。"},
	"item_orb_wind": {"name": "风之宝珠", "item_type": "relic", "archetype_prefab": "orb", "stackable": false,
		"description": "四颗远古宝珠之一。"},
	"item_orb_earth": {"name": "土之宝珠", "item_type": "relic", "archetype_prefab": "orb", "stackable": false,
		"description": "四颗远古宝珠之一。"},
}

const CHEST_KIND := ["coins", "sword", "bow", "bomb", "key", "boss_key"]

## Region table of the active environment profile; REGIONS is the legacy table.
var regions: Array = []
var content_definitions := {}
## obj_id -> {"region_id", "kind", "path", "flag", "initial", "grid"}
var objects := {}
## enc_id -> {"region_id", "path"}
var encounters := {}
## scene path -> region_id
var region_by_scene := {}
## region_id -> {"origin": Vector2, "size": Vector2i, "spawn": Vector2, "tile_theme": String}
var geometry := {}
var item_prefabs: Array = []
var enemy_prefabs: Array = []
var tile_themes: Array = []
var errors: Array = []

var _id_re := RegEx.create_from_string(STABLE_ID)
var _all_ids := {}


func build(region_specs: Array = REGIONS, item_descriptions: Dictionary = {}) -> bool:
	regions = region_specs.duplicate(true)
	content_definitions = {"regions": {}, "npcs": {}, "items": {}, "dialogues": {}, "quests": {}, "encounters": {}, "world_events": {}}
	for item_id in ITEMS:
		var spec: Dictionary = ITEMS[item_id]
		_claim(item_id)
		content_definitions.items[item_id] = {
			"id": item_id, "name": spec.name, "item_type": spec.item_type, "archetype_prefab": spec.archetype_prefab,
			"status": "active", "description": item_descriptions.get(item_id, spec.description), "value_gold": 0,
			"stackable": spec.stackable, "effects": [],
		}
	var exits_pending: Array = []
	for spec in regions:
		region_by_scene[spec.scene] = spec.id
		_claim(spec.id)
	for spec in regions:
		var packed: PackedScene = load(spec.scene)
		if packed == null:
			errors.append("REGION_SCENE_MISSING: %s" % spec.scene)
			continue
		var root: Node = packed.instantiate()
		_build_region(spec, root, exits_pending)
		_free_off_tree(root)
	for pending in exits_pending:
		var region: Dictionary = content_definitions.regions.get(pending.region_id, {})
		var target_id = region_by_scene.get(pending.target_scene)
		if target_id == null or not geometry.has(target_id):
			errors.append("EXIT_TARGET_UNKNOWN: %s -> %s" % [pending.exit_id, pending.target_scene])
			continue
		region.exits[pending.exit_id] = {
			"target_region_id": target_id, "entry_coords": pending.entry, "target_spawn": content_definitions.regions[target_id].spawn_point,
			"locked": false,
		}
	item_prefabs.sort()
	enemy_prefabs.sort()
	tile_themes.sort()
	return errors.is_empty()


func region_for_scene(scene_path: String) -> String:
	return region_by_scene.get(scene_path, "")


## Grid coordinates of a pixel position inside a region; null when outside the region grid.
func to_grid(region_id: String, pos: Vector2) -> Variant:
	var g: Dictionary = geometry.get(region_id, {})
	if g.is_empty():
		return null
	var x := int(floor((pos.x - g.origin.x) / TILE_SIZE))
	var y := int(floor((pos.y - g.origin.y) / TILE_SIZE))
	if x < 0 or y < 0 or x >= g.size.x or y >= g.size.y:
		return null
	return {"x": x, "y": y}


## Object id for a node of a loaded level scene (path relative to the level root).
func object_id_for(region_id: String, rel_path: String) -> String:
	return "obj_%s_%s" % [region_key(region_id), sanitize(rel_path)]


func encounter_id_for(region_id: String, rel_path: String) -> String:
	return "enc_%s_%s" % [region_key(region_id), sanitize(rel_path)]


func region_key(region_id: String) -> String:
	for spec in regions:
		if spec.id == region_id:
			return spec.key
	return ""


func region_spec(region_id: String) -> Dictionary:
	for spec in regions:
		if spec.id == region_id:
			return spec
	return {}


static func sanitize(text: String) -> String:
	var lower := text.to_lower()
	var out := PackedStringArray()
	var last_us := false
	for i in lower.length():
		var c := lower.unicode_at(i)
		var ok := (c >= 97 and c <= 122) or (c >= 48 and c <= 57)
		if ok:
			out.append(lower[i])
			last_us = false
		elif not last_us:
			out.append("_")
			last_us = true
	return "".join(out).strip_edges().trim_prefix("_").trim_suffix("_")


func initial_world_flags() -> Dictionary:
	var flags := {}
	for obj_id in objects:
		flags[objects[obj_id].flag] = objects[obj_id].initial
	return flags


func initial_world_flags_for(region_id: String) -> Dictionary:
	var flags := {}
	for obj_id in objects:
		if objects[obj_id].region_id == region_id:
			flags[objects[obj_id].flag] = objects[obj_id].initial
	return flags


func initial_encounter_runtime() -> Dictionary:
	var out := {}
	for enc_id in encounters:
		out[enc_id] = {"defeated": false, "engaged": false}
	return out


# --- internals ---------------------------------------------------------------

func _claim(id: String) -> bool:
	if _id_re.search(id) == null:
		errors.append("INVALID_STABLE_ID: %s" % id)
		return false
	if _all_ids.has(id):
		errors.append("DUPLICATE_STABLE_ID: %s" % id)
		return false
	_all_ids[id] = true
	return true


func _local_pos(root: Node, n: Node) -> Vector2:
	var t := Transform2D.IDENTITY
	var cur := n
	while cur != null and cur != root:
		if cur is Node2D:
			t = (cur as Node2D).transform * t
		cur = cur.get_parent()
	return t.origin


## ProCam2D's PCam creates its Camera2D in _init and attaches it with a deferred
## add_child, which never runs for a level that is freed without entering the tree.
func _free_off_tree(root: Node) -> void:
	var nodes: Array = []
	_collect(root, nodes)
	for n in nodes:
		var cam = n.get("_camera")
		if cam is Camera2D and is_instance_valid(cam) and cam.get_parent() == null:
			cam.free()
	root.free()


func _collect(n: Node, out: Array) -> void:
	out.append(n)
	for c in n.get_children():
		_collect(c, out)


func _script_file(n: Node) -> String:
	var s = n.get_script()
	return s.resource_path.get_file() if s else ""


func _build_region(spec: Dictionary, root: Node, exits_pending: Array) -> void:
	var nodes: Array = []
	_collect(root, nodes)
	# Region grid: union of every TileMapLayer's used rectangle.
	var bounds := Rect2()
	var have := false
	var theme := ""
	for n in nodes:
		if n is TileMapLayer and n.tile_set != null:
			var r: Rect2i = n.get_used_rect()
			if r.size == Vector2i.ZERO:
				continue
			var px := Rect2(_local_pos(root, n) + Vector2(r.position) * TILE_SIZE, Vector2(r.size) * TILE_SIZE)
			bounds = px if not have else bounds.merge(px)
			have = true
			if theme == "" or n.name == "Ground":
				theme = sanitize(n.tile_set.resource_path.get_file().get_basename()) if n.tile_set.resource_path != "" else ""
	if not have:
		errors.append("REGION_WITHOUT_TILES: %s" % spec.id)
		return
	if theme == "":
		theme = "embedded_tileset"
	var size := Vector2i(int(ceil(bounds.size.x / TILE_SIZE)), int(ceil(bounds.size.y / TILE_SIZE)))
	if size.x < 4 or size.y < 4 or size.x > 256 or size.y > 256:
		errors.append("REGION_GRID_OUT_OF_CONTRACT_RANGE: %s %s" % [spec.id, size])
	geometry[spec.id] = {"origin": bounds.position, "size": size, "tile_theme": theme}
	if not tile_themes.has(theme):
		tile_themes.append(theme)
	var spawn_px := Vector2.ZERO
	var spawn_found := false
	for n in nodes:
		if _script_file(n) == "player_spawn.gd":
			var marker = n.get("spawn_location")
			if marker is Node:
				spawn_px = _local_pos(root, marker)
				spawn_found = true
	if not spawn_found:
		errors.append("REGION_WITHOUT_SPAWN: %s" % spec.id)
	geometry[spec.id].spawn = spawn_px
	var spawn_grid = to_grid(spec.id, spawn_px)
	if spawn_grid == null:
		errors.append("SPAWN_OUTSIDE_GRID: %s" % spec.id)
		spawn_grid = {"x": 0, "y": 0}
	var region := {
		"id": spec.id, "name": spec.name, "region_type": spec.region_type, "status": "active",
		"description": spec.description, "grid_size": {"width": size.x, "height": size.y}, "tile_theme": theme,
		"spawn_point": spawn_grid, "exits": {}, "poi_anchors": {}, "managed_by": "developer_base",
	}
	content_definitions.regions[spec.id] = region
	for n in nodes:
		var rel := str(root.get_path_to(n))
		var file := _script_file(n)
		var kind := ""
		var flag_suffix := ""
		var initial = false
		var prefab := ""
		match file:
			"treasure_chest.gd":
				kind = "chest_" + CHEST_KIND[n.chest_type]
				flag_suffix = "opened"
				initial = bool(n.is_open)
				prefab = "treasure_chest"
			"key.gd":
				kind = "key"
				flag_suffix = "collected"
				prefab = "key"
			"coin.gd":
				kind = "coin"
				flag_suffix = "collected"
				prefab = "coin"
			"orb.gd":
				kind = "orb"
				flag_suffix = "collected"
				prefab = "orb"
			"door.gd":
				if n.door_type == 2:
					kind = "key_door"
					flag_suffix = "unlocked"
					initial = bool(n.is_open)
			"secret_coins.gd":
				var coin_root := "Coin"
				if n.coin_scene:
					var probe: Node = n.coin_scene.instantiate()
					coin_root = probe.name
					probe.free()
				for m in n.markers:
					if m is Node:
						_add_object(spec.id, str(root.get_path_to(m)) + "/" + coin_root, "secret_coin", "collected", false,
							to_grid(spec.id, _local_pos(root, m)))
				if not item_prefabs.has("coin"):
					item_prefabs.append("coin")
			"level_exit.gd":
				var target: String = n.target_scene.resource_path if n.target_scene else ""
				var exit_id := "exit_%s_%s" % [spec.key, sanitize(rel)]
				if _claim(exit_id):
					var entry = to_grid(spec.id, _local_pos(root, n))
					if entry == null:
						errors.append("EXIT_OUTSIDE_GRID: %s" % exit_id)
						entry = {"x": 0, "y": 0}
					exits_pending.append({"region_id": spec.id, "exit_id": exit_id, "target_scene": target, "entry": entry})
		if n is Enemy:
			var enc_id := encounter_id_for(spec.id, rel)
			if _claim(enc_id):
				var enemy_prefab := sanitize(n.scene_file_path.get_file().get_basename()) if n.scene_file_path != "" else "enemy"
				var hitbox = n.get_node_or_null("Hitbox")
				var damage: int = int(hitbox.damage_amount) if hitbox is HitBox else 0
				var hp: int = int(n.health.health_data.max_health) if n.health and n.health.health_data else 1
				var poi := "poi_" + enc_id
				var grid = to_grid(spec.id, _local_pos(root, n))
				if grid == null:
					errors.append("ENEMY_OUTSIDE_GRID: %s" % enc_id)
					grid = {"x": 0, "y": 0}
				region.poi_anchors[poi] = {"x": grid.x, "y": grid.y, "label": "enemy:" + str(n.name)}
				content_definitions.encounters[enc_id] = {
					"id": enc_id, "region_id": spec.id, "status": "active", "trigger_anchor": poi,
					"enemies": [{"archetype_prefab": enemy_prefab, "count": 1, "hp": maxi(hp, 1), "damage": maxi(damage, 0)}],
					"loot_table": [],
				}
				encounters[enc_id] = {"region_id": spec.id, "path": rel}
				if not enemy_prefabs.has(enemy_prefab):
					enemy_prefabs.append(enemy_prefab)
		if kind != "":
			_add_object(spec.id, rel, kind, flag_suffix, initial, to_grid(spec.id, _local_pos(root, n)))
			if prefab != "" and not item_prefabs.has(prefab):
				item_prefabs.append(prefab)
	for item in ITEMS.values():
		if not item_prefabs.has(item.archetype_prefab):
			item_prefabs.append(item.archetype_prefab)


func _add_object(region_id: String, rel: String, kind: String, flag_suffix: String, initial: bool, grid) -> void:
	var obj_id := object_id_for(region_id, rel)
	if not _claim(obj_id):
		return
	if grid == null:
		errors.append("OBJECT_OUTSIDE_GRID: %s" % obj_id)
		grid = {"x": 0, "y": 0}
	objects[obj_id] = {"region_id": region_id, "kind": kind, "path": rel, "flag": obj_id + "__" + flag_suffix,
		"initial": initial, "grid": grid}
	content_definitions.regions[region_id].poi_anchors[obj_id] = {"x": grid.x, "y": grid.y, "label": kind + ":" + rel.get_file()}
