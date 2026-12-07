class_name RegionBuilder extends RefCounted

## Builds generated regions (RegionEntity with managed_by any) from a declarative
## spatial_layout using the shipped tilesets. One grid plan is the single source for
## both the reachability check (BFS) and the collision that is built, so a region that
## passes staging is walkable in the game exactly as checked.
##
## Grid conventions (documented in the IMP-501 report):
##   - the outer ring of the grid is wall, except cells used as exit entry_coords;
##   - walkable_bounds {x, y, w, h}: cells outside are wall;
##   - blocked_zones [{x, y, w, h}]: wall rectangles;
##   - corridors [{from: {x, y}, to: {x, y}, width 1..3}]: carved L-shaped (x first, then y).

const TILE := 60.0
const WALL_LAYER := 16
const TEMPLATES := ["open_chamber"]
const THEMES := {
	"ground_tileset": {"ground": "res://Scenes/Levels/Tilesets/ground_tileset.tres",
		"border": "res://Scenes/Levels/Tilesets/border_tileset.tres", "reference_scene": "res://Scenes/Levels/sanctuary_start.tscn"},
}
const ZONE_KEYS := ["x", "y", "w", "h"]
const CORRIDOR_KEYS := ["from", "to", "width"]

static var _tile_cache := {}


## Returns {"ok", "errors", "w", "h", "blocked": {Vector2i: true}, "spawn": Vector2i}.
static func plan(region: Dictionary) -> Dictionary:
	var errors: Array = []
	var gs: Dictionary = region.get("grid_size", {})
	var w := int(gs.get("width", 0))
	var h := int(gs.get("height", 0))
	if w < 4 or h < 4 or w > 64 or h > 64:
		errors.append("grid_size %dx%d outside the buildable range 4..64" % [w, h])
		return {"ok": false, "errors": errors}
	if not THEMES.has(region.get("tile_theme", "")):
		errors.append("tile_theme '%s' has no tileset" % region.get("tile_theme", ""))
	var layout: Dictionary = region.get("spatial_layout", {}) if region.get("spatial_layout") is Dictionary else {}
	var template: String = layout.get("layout_template", "open_chamber")
	if not TEMPLATES.has(template):
		errors.append("layout_template '%s' is not implemented" % template)
	var blocked := {}
	for x in w:
		for y in h:
			if x == 0 or y == 0 or x == w - 1 or y == h - 1:
				blocked[Vector2i(x, y)] = true
	var wb = layout.get("walkable_bounds")
	if wb != null:
		var r := _rect(wb, w, h, "walkable_bounds", errors)
		if r.size != Vector2i.ZERO:
			for x in w:
				for y in h:
					if not r.has_point(Vector2i(x, y)):
						blocked[Vector2i(x, y)] = true
	for z in layout.get("blocked_zones", []):
		var r := _rect(z, w, h, "blocked_zones", errors)
		for x in range(r.position.x, r.end.x):
			for y in range(r.position.y, r.end.y):
				blocked[Vector2i(x, y)] = true
	for c in layout.get("corridors", []):
		if not c is Dictionary or not _only(c, CORRIDOR_KEYS):
			errors.append("corridor must be {from, to, width}")
			continue
		var a = _cell(c.get("from"), w, h)
		var b = _cell(c.get("to"), w, h)
		var width = c.get("width", 1)
		if a == null or b == null or typeof(width) != TYPE_INT or width < 1 or width > 3:
			errors.append("corridor endpoints must be inside the grid and width 1..3")
			continue
		for cell in _l_path(a, b, width):
			if cell.x > 0 and cell.y > 0 and cell.x < w - 1 and cell.y < h - 1:
				blocked.erase(cell)
	for exit_id in region.get("exits", {}):
		var e = _cell(region.exits[exit_id].get("entry_coords"), w, h)
		if e == null:
			errors.append("exit %s entry_coords outside the grid" % exit_id)
		else:
			blocked.erase(e)
	var spawn = _cell(region.get("spawn_point"), w, h)
	if spawn == null or blocked.has(spawn):
		errors.append("spawn_point is outside the grid or blocked")
	return {"ok": errors.is_empty(), "errors": errors, "w": w, "h": h, "blocked": blocked, "spawn": spawn}


## Every exit entry, POI and listed extra cell must be reachable from spawn (4-neighbour BFS).
static func reachability_errors(region: Dictionary, p: Dictionary, extra: Dictionary = {}) -> Array:
	var seen := connected_cells(p, p.spawn)
	var errors: Array = []
	var targets := {}
	for exit_id in region.get("exits", {}):
		targets["exit " + exit_id] = region.exits[exit_id].entry_coords
	for poi in region.get("poi_anchors", {}):
		targets["poi " + poi] = region.poi_anchors[poi]
	targets.merge(extra)
	for label in targets:
		var cell = _cell(targets[label], p.w, p.h)
		if cell == null or not seen.has(cell):
			errors.append("%s at %s is not reachable from spawn" % [label, str(targets[label])])
	errors.sort()
	return errors


static func connected_cells(p: Dictionary, start: Vector2i) -> Dictionary:
	var seen := {start: true}
	var queue: Array = [start]
	while not queue.is_empty():
		var c: Vector2i = queue.pop_front()
		for d in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var n: Vector2i = c + d
			if n.x >= 0 and n.y >= 0 and n.x < p.w and n.y < p.h and not p.blocked.has(n) and not seen.has(n):
				seen[n] = true
				queue.append(n)
	return seen


## Builds tile layers and wall collision under `root` (which may be off-tree).
static func build(root: Node2D, region: Dictionary, p: Dictionary) -> void:
	var theme: Dictionary = THEMES[region.tile_theme]
	var tiles := reference_tiles(region.tile_theme)
	WorldRegistry.note_capability("valid_tile_themes", region.tile_theme)
	var ground := TileMapLayer.new()
	ground.name = "Ground"
	ground.tile_set = load(theme.ground)
	ground.collision_enabled = false
	var border := TileMapLayer.new()
	border.name = "Border"
	border.tile_set = load(theme.border)
	border.collision_enabled = false
	root.add_child(ground)
	root.add_child(border)
	for x in p.w:
		for y in p.h:
			var c := Vector2i(x, y)
			ground.set_cell(c, tiles.ground_source, tiles.floor)
			if p.blocked.has(c):
				border.set_cell(c, tiles.border_source, tiles.wall)
	var walls := Node2D.new()
	walls.name = "Walls"
	root.add_child(walls)
	# Horizontal runs of blocked cells become one rectangle each.
	for y in p.h:
		var x := 0
		while x < p.w:
			if not p.blocked.has(Vector2i(x, y)):
				x += 1
				continue
			var start := x
			while x < p.w and p.blocked.has(Vector2i(x, y)):
				x += 1
			var body := StaticBody2D.new()
			body.collision_layer = WALL_LAYER
			body.collision_mask = 0
			var shape := CollisionShape2D.new()
			var rect := RectangleShape2D.new()
			rect.size = Vector2((x - start) * TILE, TILE)
			shape.shape = rect
			body.position = Vector2((start + x) * TILE / 2.0, (y + 0.5) * TILE)
			body.add_child(shape)
			walls.add_child(body)


static func cell_center(cell: Dictionary, origin: Vector2 = Vector2.ZERO) -> Vector2:
	return origin + Vector2((int(cell.x) + 0.5) * TILE, (int(cell.y) + 0.5) * TILE)


## The most frequent floor and wall tiles of the shipped reference level, so that
## generated regions use the same art as the hand-made ones.
static func reference_tiles(theme_id: String) -> Dictionary:
	if _tile_cache.has(theme_id):
		return _tile_cache[theme_id]
	var out := {"ground_source": 0, "floor": Vector2i(0, 0), "border_source": 0, "wall": Vector2i(10, 0)}
	var packed: PackedScene = load(THEMES[theme_id].reference_scene)
	var root := packed.instantiate()
	for layer_name in ["Ground", "Border"]:
		var layer := root.find_child(layer_name, true, false) as TileMapLayer
		if layer == null:
			continue
		var counts := {}
		var tiles := {}
		for c in layer.get_used_cells():
			var src := layer.get_cell_source_id(c)
			var atlas := layer.get_cell_atlas_coords(c)
			var key := "%d|%d|%d" % [src, atlas.x, atlas.y]
			counts[key] = counts.get(key, 0) + 1
			tiles[key] = [src, atlas]
		var best := ""
		for k in counts:
			if best == "" or counts[k] > counts[best]:
				best = k
		if best != "":
			if layer_name == "Ground":
				out.ground_source = tiles[best][0]
				out.floor = tiles[best][1]
			else:
				out.border_source = tiles[best][0]
				out.wall = tiles[best][1]
	_free_off_tree(root)
	_tile_cache[theme_id] = out
	return out


## A cell of a shipped level is blocked when a Border tile with collision covers it.
## Grid cell -> pixel uses the catalog geometry origin.
static func static_cell_blocked(scene_path: String, origin: Vector2, cell: Dictionary) -> bool:
	var packed: PackedScene = load(scene_path)
	var root := packed.instantiate()
	var center := cell_center(cell, origin)
	var blocked := false
	for layer in root.find_children("*", "TileMapLayer", true, false):
		if layer.tile_set == null or layer.tile_set.get_physics_layers_count() == 0 or not layer.collision_enabled:
			continue
		var local: Vector2 = center - _local_pos(root, layer)
		var map_cell: Vector2i = layer.local_to_map(local)
		var data: TileData = layer.get_cell_tile_data(map_cell)
		if data != null and data.get_collision_polygons_count(0) > 0:
			blocked = true
	_free_off_tree(root)
	return blocked


static func _local_pos(root: Node, n: Node) -> Vector2:
	var t := Transform2D.IDENTITY
	var cur := n
	while cur != null and cur != root:
		if cur is Node2D:
			t = (cur as Node2D).transform * t
		cur = cur.get_parent()
	return t.origin


static func _free_off_tree(root: Node) -> void:
	for n in root.find_children("*", "", true, false):
		var cam = n.get("_camera")
		if cam is Camera2D and is_instance_valid(cam) and cam.get_parent() == null:
			cam.free()
	root.free()


static func _only(d: Dictionary, keys: Array) -> bool:
	for k in d:
		if not keys.has(k):
			return false
	return true


static func _rect(z: Variant, w: int, h: int, label: String, errors: Array) -> Rect2i:
	if not z is Dictionary or not _only(z, ZONE_KEYS):
		errors.append("%s entries must be {x, y, w, h}" % label)
		return Rect2i()
	for k in ZONE_KEYS:
		if typeof(z.get(k)) != TYPE_INT or z[k] < 0:
			errors.append("%s.%s must be a non-negative integer" % [label, k])
			return Rect2i()
	var r := Rect2i(z.x, z.y, z.w, z.h)
	if r.size.x < 1 or r.size.y < 1 or r.end.x > w or r.end.y > h:
		errors.append("%s %s exceeds the %dx%d grid" % [label, str(z), w, h])
		return Rect2i()
	return r


static func _cell(c: Variant, w: int, h: int) -> Variant:
	if not c is Dictionary or typeof(c.get("x")) != TYPE_INT or typeof(c.get("y")) != TYPE_INT:
		return null
	if c.x < 0 or c.y < 0 or c.x >= w or c.y >= h:
		return null
	return Vector2i(c.x, c.y)


static func _l_path(a: Vector2i, b: Vector2i, width: int) -> Array:
	var cells: Array = []
	var sx := 1 if b.x >= a.x else -1
	var sy := 1 if b.y >= a.y else -1
	for x in range(a.x, b.x + sx, sx):
		for k in width:
			cells.append(Vector2i(x, a.y + k))
	for y in range(a.y, b.y + sy, sy):
		for k in width:
			cells.append(Vector2i(b.x + k, y))
	return cells
