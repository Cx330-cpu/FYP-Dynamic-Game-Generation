class_name StaticRegionState extends RefCounted

## Re-applies committed runtime state to a freshly instantiated shipped level, so
## that re-entering a region shows what the player already did (IMP-501 decision:
## all committed state persists across re-entry). Only removes or opens nodes the
## same way the original scripts do after a real interaction; grants nothing.


static func apply(level_root: Node, region_id: String, registry: Node) -> void:
	var catalog: WorldCatalog = registry.catalog
	for obj_id in catalog.objects:
		var obj: Dictionary = catalog.objects[obj_id]
		if obj.region_id != region_id:
			continue
		var value = registry.world_flags.get(obj.flag, obj.initial)
		if value == obj.initial or value != true:
			continue
		if obj.kind == "secret_coin":
			_suppress_secret_coin(level_root, obj.path)
			continue
		var node := level_root.get_node_or_null(NodePath(obj.path))
		if node == null:
			continue
		match obj.kind:
			"key_door":
				if node.has_method("open"):
					node.open()
				if node.get("interaction_area"):
					node.interaction_area.disable()
			_:
				# Chests, keys, coins and orbs free themselves when used.
				node.queue_free()
	for enc_id in catalog.encounters:
		var enc: Dictionary = catalog.encounters[enc_id]
		if enc.region_id != region_id:
			continue
		if registry.encounter_runtime.get(enc_id, {}).get("defeated", false) == true:
			var enemy := level_root.get_node_or_null(NodePath(enc.path))
			if enemy:
				enemy.queue_free()


## Secret coins are spawned under their marker later (secret_coins.gd); a coin that
## was already collected is freed as soon as it appears.
static func _suppress_secret_coin(level_root: Node, path: String) -> void:
	var marker := level_root.get_node_or_null(NodePath(path.get_base_dir()))
	if marker == null:
		return
	var coin_name := path.get_file()
	marker.child_entered_tree.connect(func(child: Node) -> void:
		if child.name == coin_name:
			child.queue_free())
