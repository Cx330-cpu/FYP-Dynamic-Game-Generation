extends "res://fyp_probe_imp501/probe_base.gd"

# Gate C: a generated region reached through a generated exit of a shipped level.
# TileMapLayer + wall collision built from spatial_layout and checked with the
# physics server; an encounter that reuses the shipped enemy, HurtBox damage and
# defeat commit; loot pickup; leaving and re-entering both regions with every
# committed change persisted.

const GLADE := "region_gen_glade"
const ENC := "encounter_gen_glade_enc"


func run() -> Dictionary:
	check("C00", "prologue reached through the main menu", scene_is(PROLOGUE), await start_from_menu())
	var g: Dictionary = WorldRegistry.catalog.geometry.reg_prologue
	var rows := []
	for y in g.size.y:
		var row := ""
		for x in g.size.x:
			row += "." if ContentRuntime._cell_free("reg_prologue", {"x": x, "y": y}, WorldRegistry.content_definitions) else "#"
		rows.append(row)
	artefacts["prologue_free_cells"] = rows
	note("prologue free cells: " + str(rows))
	await move_and_sync({"x": 2, "y": 4})
	var r1 := await update("slice_v1.json")
	await talk("npc_gen_herbalist")
	await choose("守林人需要一株月光草。")
	await finish_balloons()
	await move_and_sync({"x": 3, "y": 3})
	var r2 := await update("slice_v2_seven_domains.json")
	artefacts["v2_result"] = r2
	check("C01", "two consecutive validated updates committed (v1 then seven-domain v2)",
		{"v1": r1.get("code"), "v2": r2.get("code"), "v2_errors": r2.get("errors"), "stage": WorldRegistry.committed_stage()},
		r1.get("ok", false) and r2.get("ok", false) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2)
	artefacts["s2_snapshot"] = snapshot()
	var exit_node = ContentRuntime.nodes.get("exit:reg_prologue:exit_sanctuary_to_glade")
	check("C02", "generated exit attached to the shipped prologue at (5,4)", exit_node.global_position if is_instance_valid(exit_node) else null,
		is_instance_valid(exit_node) and exit_node.global_position.distance_to(cell_pos({"x": 5, "y": 4})) < 1.0)
	check("C03", "prologue static content untouched by the update", WorldRegistry.content_definitions.regions.reg_prologue.exits.keys(),
		WorldRegistry.content_definitions.regions.reg_prologue.exits.has("exit_sanctuary_to_glade")
		and level().get_node_or_null("LevelExit") != null)

	# Shipped content: collect both secret coins before leaving.
	var gold_before_coins := int(Globals.inventory.coins)
	var collected := await _collect_secret_coins()
	check("C04", "secret switch spawns two shipped coins and both are collected", {"collected": collected, "gold": Globals.inventory.coins},
		collected == 2 and int(Globals.inventory.coins) == gold_before_coins + 2)

	# Enter the generated region by walking into the exit.
	place_player(exit_node.global_position)
	var entered := await wait_scene(DYNAMIC)
	var root := level()
	var transition: Dictionary = {}
	for h in WorldRegistry.history_events:
		if h.type == "region_transition":
			transition = h
	check("C10", "walking into the exit loads the generated region in one region_transition commit", {"scene": root.scene_file_path if root else null,
		"region": WorldRegistry.current_region_id, "event": transition},
		entered and WorldRegistry.current_region_id == GLADE and transition.get("region_id") == GLADE and str(transition.get("summary")).contains("林间空地"))
	var player_cell = WorldRegistry._capture_runtime().player_state.position
	check("C11", "player arrives at the exit's target_spawn (2,4)", player_cell, player_cell == {"x": 2, "y": 4})
	var region: Dictionary = WorldRegistry.content_definitions.regions[GLADE]
	var plan := RegionBuilder.plan(region)
	var ground := root.get_node_or_null("Level/Ground") as TileMapLayer
	check("C12", "Ground TileMapLayer covers the whole grid", ground.get_used_cells().size() if ground else -1,
		ground != null and ground.get_used_cells().size() == plan.w * plan.h)
	await _physics_checks(plan)

	# NPC + encounter in the generated region.
	check("C20", "hunter NPC placed in the generated region", is_instance_valid(npc_node("npc_gen_hunter")),
		is_instance_valid(npc_node("npc_gen_hunter")) and npc_node("npc_gen_hunter").global_position.distance_to(cell_pos({"x": 3, "y": 2})) < 1.0)
	var enemies := _enemies()
	check("C21", "two shipped spike_spin enemies spawned with generated hp/damage", {"count": enemies.size(),
		"hp": enemies.map(func(e): return e.health.health_data.max_health), "damage": enemies.map(func(e): return e.get_node("Hitbox").damage_amount)},
		enemies.size() == 2 and enemies.all(func(e): return e.health.health_data.max_health == 2 and e.get_node("Hitbox").damage_amount == 1))
	var v0 := WorldRegistry.world_version
	for e in enemies:
		place_player(e.global_position + Vector2(-40, 0))
		await ticks(2)
		e.hurtbox.take_damage(1, e.global_position + Vector2.LEFT, 0)
		await ticks(6)
	var er: Dictionary = WorldRegistry.encounter_runtime.get(ENC, {})
	check("C22", "first hits recorded, encounter not yet defeated", {"er": er, "v": WorldRegistry.world_version - v0},
		er.get("defeated", false) == false and WorldRegistry.world_version > v0)
	for e in enemies:
		if is_instance_valid(e):
			e.hurtbox.take_damage(1, e.global_position + Vector2.LEFT, 0)
			await ticks(30)
	await ticks(30)
	er = WorldRegistry.encounter_runtime.get(ENC, {})
	var defeat_events := WorldRegistry.history_events.filter(func(h): return h.type == "enemy_defeated" and h.immutable_entity_refs.has(ENC))
	check("C23", "killing both enemies commits the encounter as defeated", {"er": er, "events": defeat_events.size(), "alive": _enemies().size()},
		er.get("defeated", false) == true and defeat_events.size() >= 1 and _enemies().is_empty())
	check("C24", "world event fired in the defeat commit (flag + warden affinity)", {"flag": WorldRegistry.world_flags.get("glade_safe"),
		"affinity": WorldRegistry.npc_runtime.get("npc_gen_warden", {}).get("affinity_to_player"), "evt": WorldRegistry.world_flags.get("__evt__world_event_gen_glade_cleared")},
		WorldRegistry.world_flags.get("glade_safe") == true and int(WorldRegistry.npc_runtime.get("npc_gen_warden", {}).get("affinity_to_player", 0)) == 10
		and WorldRegistry.world_flags.get("__evt__world_event_gen_glade_cleared") == "fired")
	var loot = ContentRuntime.nodes.get("loot:%s:item_gen_moss" % ENC)
	check("C25", "loot pickup spawned at the encounter anchor", is_instance_valid(loot), is_instance_valid(loot))
	if is_instance_valid(loot):
		place_player(loot.global_position + Vector2(0, 20))
		await ticks(3)
		loot.interaction.interact.emit()
		await ticks(5)
	check("C26", "picking up loot grants the generated item once", {"items": Globals.inventory.dynamic_items,
		"flag": WorldRegistry.world_flags.get(ContentRuntime.loot_flag(ENC, "item_gen_moss"))},
		int(Globals.inventory.dynamic_items.get("item_gen_moss", 0)) == 1 and WorldRegistry.world_flags.get(ContentRuntime.loot_flag(ENC, "item_gen_moss")) == true
		and not is_instance_valid(ContentRuntime.nodes.get("loot:%s:item_gen_moss" % ENC)))

	# Hunter dialogue with an item condition and remove_item.
	var line := await talk("npc_gen_hunter")
	check("C30", "hunter offers the herb choice because the player holds the herb", line.get("responses"),
		line.get("responses", []).has("把月光草给你疗伤吧。"))
	var gold0 := int(Globals.inventory.coins)
	await choose("把月光草给你疗伤吧。")
	await finish_balloons()
	check("C31", "remove_item + affinity + gold applied together", {"herb": Globals.inventory.dynamic_items.get("item_gen_herb"), "gold": Globals.inventory.coins,
		"affinity": WorldRegistry.npc_runtime.get("npc_gen_hunter", {}).get("affinity_to_player")},
		int(Globals.inventory.dynamic_items.get("item_gen_herb", 0)) == 0 and int(Globals.inventory.coins) == gold0 + 2
		and int(WorldRegistry.npc_runtime.get("npc_gen_hunter", {}).get("affinity_to_player", 0)) == 20)

	# Leave and come back: everything persists.
	var back_exit = ContentRuntime.nodes.get("exit:%s:exit_glade_to_sanctuary" % GLADE)
	place_player(back_exit.global_position)
	var in_prologue := await wait_scene(PROLOGUE)
	await finish_balloons()
	check("C40", "glade exit returns to the shipped prologue", {"ok": in_prologue, "region": WorldRegistry.current_region_id},
		in_prologue and WorldRegistry.current_region_id == "reg_prologue")
	check("C41", "prologue re-entry restores generated NPCs and exit", ContentRuntime.nodes.keys(),
		is_instance_valid(npc_node("npc_gen_warden")) and is_instance_valid(npc_node("npc_gen_herbalist"))
		and is_instance_valid(ContentRuntime.nodes.get("exit:reg_prologue:exit_sanctuary_to_glade")))
	var gold_back := int(Globals.inventory.coins)
	var again_coins := await _collect_secret_coins()
	check("C44", "re-entered shipped level keeps collected secret coins collected (no duplication)",
		{"collected_again": again_coins, "gold": Globals.inventory.coins, "before": gold_back},
		again_coins == 0 and int(Globals.inventory.coins) == gold_back)
	var dlg_line := await talk("npc_gen_warden")
	check("C42", "updated warden dialogue (cycle 2) is what the player sees", dlg_line.get("label_text"),
		str(dlg_line.get("label_text", "")).begins_with("谢谢你的月光草"))
	await close_dialogue()
	place_player(ContentRuntime.nodes.get("exit:reg_prologue:exit_sanctuary_to_glade").global_position)
	var again := await wait_scene(DYNAMIC)
	check("C43", "glade re-entry: defeated enemies and picked loot stay gone, hunter keeps affinity",
		{"ok": again, "enemies": _enemies().size(), "loot": is_instance_valid(ContentRuntime.nodes.get("loot:%s:item_gen_moss" % ENC)),
		 "hunter": is_instance_valid(npc_node("npc_gen_hunter"))},
		again and _enemies().is_empty() and not is_instance_valid(ContentRuntime.nodes.get("loot:%s:item_gen_moss" % ENC))
		and is_instance_valid(npc_node("npc_gen_hunter")) and int(WorldRegistry.npc_runtime.npc_gen_hunter.affinity_to_player) == 20)
	await _physics_checks(RegionBuilder.plan(WorldRegistry.content_definitions.regions[GLADE]), "C5")
	var ctx := WorldRegistry.export_world_context()
	artefacts["glade_context"] = ctx.get("context", {})
	artefacts["final_snapshot"] = snapshot()
	check("C60", "WorldContext exported from inside the generated region", {"ok": ctx.get("ok"), "region": ctx.get("context", {}).get("world_snapshot", {}).get("runtime_state", {}).get("player_state", {}).get("current_region_id")},
		ctx.get("ok", false))
	return {"probe": "dynamic_region", "history_tail": WorldRegistry.history_events.slice(-12)}


## Steps on the secret switch, waits for the timer, walks over every coin that appears.
func _collect_secret_coins() -> int:
	var sw := level().get_node_or_null("SwitchSecret") as Node2D
	if sw == null:
		return -1
	place_player(cell_pos({"x": 5, "y": 3}))
	await ticks(3)
	sw.interaction_area.interact.emit()
	await ticks(3)
	for i in 12 * 60:
		await get_tree().physics_frame
	var count := 0
	for marker in level().get_node("SecretCoins").get_children():
		for coin in marker.get_children():
			if is_instance_valid(coin) and not coin.is_queued_for_deletion():
				place_player(coin.global_position)
				await ticks(4)
				count += 1
	place_player(cell_pos({"x": 3, "y": 3}))
	await ticks(3)
	return count


func _enemies() -> Array:
	var out := []
	for key in ContentRuntime.nodes:
		var n = ContentRuntime.nodes[key]
		if key.begins_with("enc:%s:" % ENC) and is_instance_valid(n) and n.is_inside_tree() and not n.is_queued_for_deletion() \
				and n.health.health_data.health > 0:
			out.append(n)
	return out


func _physics_checks(plan: Dictionary, prefix := "C1") -> void:
	await get_tree().physics_frame
	await get_tree().physics_frame
	var space := (level() as Node2D).get_world_2d().direct_space_state
	var mismatches := []
	var exits := {}
	for ex in WorldRegistry.content_definitions.regions[GLADE].exits.values():
		exits[Vector2i(ex.entry_coords.x, ex.entry_coords.y)] = true
	for y in plan.h:
		for x in plan.w:
			var q := PhysicsPointQueryParameters2D.new()
			q.position = cell_pos({"x": x, "y": y})
			q.collision_mask = 16
			var solid := not space.intersect_point(q, 4).is_empty()
			var want: bool = plan.blocked.has(Vector2i(x, y))
			if solid != want:
				mismatches.append({"cell": [x, y], "solid": solid, "planned_blocked": want})
	check(prefix + "3", "wall collision equals the planned blocked cells (%d cells)" % (plan.w * plan.h), mismatches, mismatches.is_empty())
	var p: CharacterBody2D = Globals.player
	place_player(cell_pos({"x": 4, "y": 2}))
	await get_tree().physics_frame
	var into_wall := p.test_move(p.global_transform, Vector2(60, 0))
	place_player(cell_pos({"x": 4, "y": 3}))
	await get_tree().physics_frame
	var through_gap := p.test_move(p.global_transform, Vector2(120, 0))
	check(prefix + "4", "player body is stopped by the wall and passes the carved corridor", {"wall_hit": into_wall, "gap_hit": through_gap},
		into_wall and not through_gap)
	place_player(cell_pos({"x": 2, "y": 4}))
	await ticks(2)
