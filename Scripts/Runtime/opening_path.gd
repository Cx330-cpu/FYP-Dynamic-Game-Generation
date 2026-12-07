class_name OpeningPath extends RefCounted

## Verify the backend's semantic witnesses against projected state and real geometry.
static func verify(paths: Array, candidate: Dictionary, staged: Dictionary, runtime: Node) -> Dictionary:
	var player = Globals.player
	if not is_instance_valid(player) or not player.is_inside_tree() or not is_instance_valid(runtime.level_root):
		return {}
	var initial: Dictionary = candidate.runtime_state.player_state
	if initial.current_region_id != runtime.region_id:
		return {}
	var root: Node2D = runtime.level_root
	var actual: Vector2 = root.to_local(player.global_position)
	if WorldRegistry.to_grid(runtime.region_id, actual) != initial.position:
		return {}
	var region: Dictionary = candidate.content_definitions.regions[runtime.region_id]
	var origin: Vector2 = runtime.origin_of(runtime.region_id)
	var occupied := _npc_cells(runtime, runtime.region_id, candidate)
	if occupied.has(_cell(initial.position)):
		return {}
	var reachable := _sanctuary_cells(player, root, origin, region, occupied)
	for path in paths:
		if _verify_steps(path.get("steps", []), candidate, staged, runtime, reachable):
			return path.duplicate(true)
	# The fixed sanctuary switch operates its shipped door. Prove the switch can
	# be reached with the door closed before testing the space the switch opens.
	var door := root.get_node_or_null("Door") as StaticBody2D
	var switch_node := root.get_node_or_null("SwitchDoor") as SwitchObject
	if not is_instance_valid(door) or not is_instance_valid(switch_node) or switch_node.state \
			or door.get("trigger") != switch_node.bool_event_trigger or not switch_node.is_visible_in_tree() \
			or not is_instance_valid(switch_node.interaction_area) or not switch_node.interaction_area.monitorable:
		return {}
	var interaction := switch_node.interaction_area
	var trigger_shape := interaction.get_node_or_null("CollisionShape2D") as CollisionShape2D
	if trigger_shape == null or not trigger_shape.shape is CircleShape2D:
		return {}
	var approach := Vector2.INF
	var finder: CollisionShape2D = player.interaction_finder.get_node("CollisionShape2D")
	for cell in reachable:
		var at := root.to_global(origin + (Vector2(cell) + Vector2(0.5, 0.5)) * RegionBuilder.TILE)
		var finder_pose := finder.global_transform
		finder_pose.origin += at - player.global_position
		if finder.shape.collide(finder_pose, trigger_shape.shape, trigger_shape.global_transform):
			approach = at
			break
	if approach == Vector2.INF:
		return {}
	var opened_cells := _sanctuary_cells(player, root, origin, region, occupied, door.get_rid())
	for path in paths:
		if _verify_steps(path.get("steps", []), candidate, staged, runtime, opened_cells):
			var witness: Dictionary = path.duplicate(true)
			witness["native_steps"] = [{"kind": "sanctuary_switch", "switch": str(switch_node.name), "door": str(door.name),
				"approach": {"x": approach.x, "y": approach.y}}]
			return witness
	return {}


static func _verify_steps(steps: Array, candidate: Dictionary, staged: Dictionary, runtime: Node, home_cells: Dictionary) -> bool:
	if steps.is_empty():
		return false
	var state := candidate.duplicate(true)
	var defs: Dictionary = state.content_definitions
	var ps: Dictionary = state.runtime_state.player_state
	var region: String = ps.current_region_id
	var home := region
	var reachable := home_cells
	var seen := {home: true}
	for step in steps:
		if step.region != region:
			return false
		var id: String = step.id
		if step.kind == "exit":
			var ex: Dictionary = defs.regions[region].get("exits", {}).get(id, {})
			if ex.is_empty() or ex.target_region_id != step.target or seen.has(step.target) \
					or not reachable.has(_cell(ex.entry_coords)) or not runtime.exit_unlocked_in(region, id, state):
				return false
			if region == home:
				var key := "exit:%s:%s" % [region, id]
				var node = staged.nodes.get(key, runtime.nodes.get(key))
				if not node is DynamicExit:
					return false
				# An exit under the spawn must first be stepped off before it can fire.
				if _cell(ex.entry_coords) == _cell(ps.position) and reachable.size() <= 1:
					return false
			var target: Dictionary = defs.regions.get(step.target, {})
			if target.is_empty() or target.get("status", "active") != "active" or runtime.is_static_region(step.target):
				return false
			var plan := RegionBuilder.plan(target)
			var arrival := _cell(ex.target_spawn)
			if not plan.ok or RegionBuilder._cell(ex.target_spawn, plan.w, plan.h) == null or plan.blocked.has(arrival):
				return false
			plan.blocked.merge(_npc_cells(runtime, step.target, state))
			if plan.blocked.has(arrival):
				return false
			region = step.target
			seen[region] = true
			ps.current_region_id = region
			ps.position = ex.target_spawn
			reachable = RegionBuilder.connected_cells(plan, arrival)
			continue
		if step != steps[-1]:
			return false
		if step.kind == "encounter":
			var encounter: Dictionary = defs.encounters.get(id, {})
			if encounter.get("region_id") != region or encounter.get("status", "active") != "active" \
					or state.runtime_state.encounter_runtime.get(id, {}).get("defeated", false):
				return false
			var desired: Array = runtime.desired_specs(region, defs, state.runtime_state)
			for spec in desired:
				if spec.kind != "enemy" or spec.id != id:
					continue
				var anchor: Dictionary = defs.regions[region].poi_anchors[encounter.trigger_anchor]
				var cells: Array = runtime.enemy_cells(region, anchor, spec.index + 1, defs)
				if cells.size() > spec.index and reachable.has(_cell(cells[spec.index])):
					if region != home or is_instance_valid(staged.nodes.get(spec.key, runtime.nodes.get(spec.key))):
						return true
			return false
		var npc: Dictionary = defs.npcs.get(id, {})
		var npc_state: Dictionary = state.runtime_state.npc_runtime.get(id, {})
		if npc.is_empty() or npc.get("status", "active") != "active" or not npc_state.get("alive", true) \
				or npc_state.get("region_id", npc.home_region_id) != region:
			return false
		var cell := _cell(npc_state.get("position", npc.default_position))
		var can_approach := false
		for adjacent in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			if reachable.has(cell + adjacent):
				can_approach = true
				break
		if not can_approach:
			return false
		if region == home and not staged.nodes.get("npc:" + id, runtime.nodes.get("npc:" + id)) is NpcActor:
			return false
		if step.kind == "quest":
			return runtime.quest_can_accept_in(step.quest, state, id) and _quest_meaningful(defs.quests[step.quest])
		if step.kind == "dialogue":
			return _choice_advances(step, state)
		return false
	return false


static func _quest_meaningful(quest: Dictionary) -> bool:
	var rewards: Dictionary = quest.get("rewards", {})
	for goal in quest.get("objectives", {}).values():
		if not goal.get("optional", false):
			return not quest.get("optional", false)
	return not rewards.get("items", []).is_empty() or rewards.get("gold", 0) > 0


static func _choice_advances(step: Dictionary, state: Dictionary) -> bool:
	var defs: Dictionary = state.content_definitions
	var dlg: Dictionary = defs.dialogues.get(step.dialogue, {})
	if defs.npcs[step.id].get("active_dialogue_id") != step.dialogue or dlg.get("speaker_npc_id") != step.id \
			or dlg.get("status", "active") != "active":
		return false
	var node_id = dlg.get("entry_node")
	var rt: Dictionary = state.runtime_state
	var ps: Dictionary = rt.player_state
	var working := {"gold": ps.gold, "inventory": ps.inventory.duplicate(true), "flags": rt.world_flags.duplicate(true),
		"npc_runtime": rt.npc_runtime.duplicate(true), "encounter_runtime": rt.encounter_runtime.duplicate(true),
		"heal": 0, "spawn_encounters": [], "player_present": true}
	for i in step.choices.size():
		var ref: Dictionary = step.choices[i]
		var choices: Array = dlg.get("nodes", {}).get(node_id, {}).get("choices", [])
		if ref.node != node_id or ref.index < 0 or ref.index >= choices.size():
			return false
		var choice: Dictionary = choices[ref.index]
		if choice.id != ref.id or (choice.get("condition") != null and \
				ConditionExecutor.evaluate(choice.condition, state).status != ConditionExecutor.SATISFIED):
			return false
		var effects: Array = choice.get("effects", [])
		if i + 1 < step.choices.size() and not effects.is_empty():
			return false
		for effect in effects:
			# apply_one gets its NPC defaults from live state when absent. Seed a
			# candidate-local default before previewing a newly created NPC.
			if effect.op == "modify_npc_affinity" and not working.npc_runtime.has(effect.npc_id):
				var npc: Dictionary = defs.npcs.get(effect.npc_id, {})
				if npc.is_empty():
					return false
				working.npc_runtime[effect.npc_id] = {"region_id": npc.home_region_id, "position": npc.default_position,
					"alive": true, "disposition_to_player": "neutral", "affinity_to_player": 0}
			if EffectExecutor.apply_one(effect, working, state) != "":
				return false
		node_id = choice.get("next_node")
	for item in working.inventory:
		if int(working.inventory[item]) > int(ps.inventory.get(item, 0)):
			return true
	if not ConditionExecutor.json_equal(working.flags, rt.world_flags):
		return true
	for id in working.npc_runtime:
		if working.npc_runtime[id].get("affinity_to_player", 0) != rt.npc_runtime.get(id, {}).get("affinity_to_player", 0):
			return true
	return false


static func _cell(value: Dictionary) -> Vector2i:
	return Vector2i(value.x, value.y)


static func _npc_cells(runtime: Node, region: String, snapshot: Dictionary) -> Dictionary:
	var occupied := {}
	for spec in runtime.desired_specs(region, snapshot.content_definitions, snapshot.runtime_state):
		if spec.kind == "npc":
			occupied[_cell(spec.cell)] = true
	return occupied


static func _sanctuary_cells(player: Player, root: Node2D, origin: Vector2, region: Dictionary,
		occupied: Dictionary, open_door: RID = RID()) -> Dictionary:
	var size := Vector2i(region.grid_size.width, region.grid_size.height)
	var start := _cell(WorldRegistry.to_grid(region.id, root.to_local(player.global_position)))
	var body: CollisionShape2D = player.get_node("CollisionShape2D")
	var space := player.get_world_2d().direct_space_state
	var query := PhysicsShapeQueryParameters2D.new()
	query.shape = body.shape
	query.collision_mask = player.collision_mask
	query.exclude = [player.get_rid(), open_door] if open_door.is_valid() else [player.get_rid()]
	var offset: Vector2 = body.global_position - player.global_position
	var seen := {start: true}
	var queue: Array[Vector2i] = [start]
	while not queue.is_empty():
		var from: Vector2i = queue.pop_front()
		var pixel := root.to_global(origin + (Vector2(from) + Vector2(0.5, 0.5)) * RegionBuilder.TILE)
		for direction in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			var next: Vector2i = from + direction
			if not Rect2i(Vector2i.ZERO, size).has_point(next) or occupied.has(next) or seen.has(next):
				continue
			query.transform = Transform2D(body.global_rotation, (player.global_position if from == start else pixel) + offset)
			var to := root.to_global(origin + (Vector2(next) + Vector2(0.5, 0.5)) * RegionBuilder.TILE)
			query.motion = to + offset - query.transform.origin
			var motion := space.cast_motion(query)
			query.transform.origin = to + offset
			query.motion = Vector2.ZERO
			if motion.size() != 2 or motion[0] < 0.999 or not space.intersect_shape(query, 1).is_empty():
				continue
			seen[next] = true
			queue.append(next)
	return seen
