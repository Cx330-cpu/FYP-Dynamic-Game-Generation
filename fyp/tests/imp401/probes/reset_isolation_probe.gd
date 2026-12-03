extends "res://fyp_probe_imp401/probe_base.gd"

# U-10: experiment runs must not contaminate each other.
#   1. Original game path (no experiment reset): death -> menu -> Play keeps the inventory.
#   2. Run A -> experiment_reset -> Run B with identical inputs gives identical hashes.
#   3. Three consecutive resets from a dirty state give the same baseline, and
#      signal connection counts do not grow.
#   4. A delayed timer (prologue secret coins, 10 s) started before a reset does not
#      change the next run; a region transition opened before a reset is discarded.


func run() -> Dictionary:
	var r := {"checks": []}
	var c: Array = r.checks

	# 1. Original behaviour without an experiment reset.
	WorldRegistry.experiment_reset()
	await start_from_menu()
	await exit_to(FIRE)
	node("Key").interaction.interact.emit()
	node("TreasureChest").interaction.interact.emit()
	await ticks(3)
	var inv_before_death := inventory_values()
	var reg_inventory_before: Dictionary = WorldRegistry.last_committed.runtime_state.player_state.inventory.duplicate()
	var p: Player = Globals.player
	p.hurtbox.take_damage(p.health.health_data.health, p.global_position + Vector2.LEFT, 0)
	var death_obs: Dictionary = last_obs().get("observation", {})
	var menu_ok := await wait_menu()
	if menu_ok:
		get_tree().current_scene.play.pressed.emit()
	var replay_ok := await wait_scene(PROLOGUE)
	r["death_without_reset"] = {"inventory_before_death": inv_before_death, "death_observation": death_obs,
		"inventory_after_new_game": inventory_values(), "world_version_after_new_game": WorldRegistry.world_version,
		"history_len_after_new_game": WorldRegistry.history_events.size(), "new_game_observation": last_obs().get("observation", {})}
	check(c, "u10_original_death_keeps_inventory", "shipped game: death -> menu -> Play keeps the previous inventory (U-10 confirmed, behaviour unchanged)",
		r.death_without_reset, menu_ok and replay_ok and inventory_values() == inv_before_death and inv_before_death != fresh())
	check(c, "u10_death_recorded", "the lethal hit is a player_damaged commit with hp 0",
		death_obs, death_obs.get("action_type") == "player_damaged" and death_obs.get("committed_state_deltas", {}).get("runtime_state.player_state.hp", {}).get("to") == 0)

	# Re-entering Fire reloads its PackedScene: the authored chest and key are back in
	# the live scene, while the persistent Globals inventory is kept.
	var content_before: String = CanonicalHash.canonical_json(WorldRegistry.catalog.content_definitions).text
	var reentered := await exit_to(FIRE)
	var committed: Dictionary = WorldRegistry.last_committed
	var flags: Dictionary = committed.runtime_state.world_flags
	var chest = node("TreasureChest")
	r["region_reentry"] = {
		"reentered": reentered, "inventory_globals": inventory_values(), "inventory_committed": committed.runtime_state.player_state.inventory,
		"inventory_committed_before_death": reg_inventory_before,
		"chest_node_present": chest != null, "chest_node_open": chest.is_open if chest else null,
		"chest_flag": flags.get("obj_level1_fireorb_treasurechest__opened"), "key_node_present": node("Key") != null,
		"key_flag": flags.get("obj_level1_fireorb_key__collected"),
		"content_definitions_unchanged": CanonicalHash.canonical_json(committed.content_definitions).text == content_before,
	}
	var rr: Dictionary = r.region_reentry
	check(c, "packed_scene_does_not_overwrite_persistent_state", "re-entering a region restores only scene-lifetime objects; inventory and content definitions are kept",
		rr, reentered and rr.inventory_globals == inv_before_death and rr.inventory_committed == reg_inventory_before
		and rr.content_definitions_unchanged)
	check(c, "registry_mirrors_reloaded_scene", "the registry flags for the reloaded chest and key match the live nodes (present, not opened)",
		rr, rr.chest_node_present and rr.chest_node_open == false and rr.chest_flag == false and rr.key_node_present and rr.key_flag == false)

	# 2. Run A -> reset -> Run B.
	var a := await scripted_run("A")
	var b := await scripted_run("B")
	r["run_a"] = a
	r["run_b"] = b
	check(c, "run_b_starts_clean", "Run B starts with a fresh inventory, version 1, empty history and no observations",
		b.start, b.start.inventory == fresh() and b.start.world_version == 1 and b.start.history_len == 0 and b.start.observations == 0)
	check(c, "run_a_b_baseline_equal", "baseline hash of Run A equals Run B", [a.baseline_hash, b.baseline_hash], a.baseline_hash == b.baseline_hash)
	check(c, "run_a_b_final_equal", "final hash and history of Run A equal Run B (logical clock)",
		[a.final_hash, b.final_hash, a.final_version, b.final_version], a.final_hash == b.final_hash and a.history == b.history and a.final_version == b.final_version)

	# 3. Repeated resets from a dirty state.
	var repeated: Array = []
	var baseline_hashes := {}
	for i in 3:
		var dirty := WorldRegistry.begin_action("probe_dirty_state", [])
		Globals.inventory_add_key()
		Globals.inventory_set_orb(Globals.Inventory.ORB_TYPE.GREEN_ORB)
		Globals.inventory_add_coins(5)
		WorldRegistry.commit_action(dirty, "探针在重置前修改状态")
		var dirty_version: int = WorldRegistry.world_version
		WorldRegistry.experiment_reset()
		var inv := inventory_values()
		SceneManager.change_scene(PROLOGUE)
		var ok := await wait_scene(PROLOGUE)
		var snap: Dictionary = WorldRegistry.export_world_snapshot().get("snapshot", {})
		baseline_hashes[snap.get("state_hash", "")] = true
		repeated.append({"iteration": i + 1, "dirty_version_before_reset": dirty_version, "loaded": ok, "inventory": inv,
			"world_version": WorldRegistry.world_version, "state_stage": snap.get("state_stage", ""), "state_hash": snap.get("state_hash", ""),
			"history_len": WorldRegistry.history_events.size(), "observations": WorldRegistry.observations.size(),
			"pending": WorldRegistry.has_pending(), "signal_connections": signal_connection_counts()})
	r["repeated_resets"] = repeated
	var all_clean := repeated.all(func(x): return x.loaded and x.inventory == fresh() and x.world_version == 1 and x.history_len == 0 and x.observations == 0 and not x.pending and x.dirty_version_before_reset > 1)
	check(c, "repeated_resets_clean", "three consecutive resets from a dirty state each give a clean v1 baseline", repeated.size(), all_clean)
	check(c, "repeated_resets_same_hash", "all reset baselines have the same hash", baseline_hashes.keys(), baseline_hashes.size() == 1)
	var counts: Array = repeated.map(func(x): return x.signal_connections)
	check(c, "signal_connections_stable", "signal connection counts do not grow across resets", counts, counts[0] == counts[1] and counts[1] == counts[2])

	# 4a. Delayed timer started before a reset.
	node("SwitchSecret").interaction_area.interact.emit()
	await ticks(2)
	var secret_started: bool = node("SecretCoins").spawned
	WorldRegistry.experiment_reset()
	SceneManager.change_scene(PROLOGUE)
	await wait_scene(PROLOGUE)
	var hash_after_reset: String = WorldRegistry.last_committed.get("state_hash", "")
	for i in 11 * 60 + 30:
		await get_tree().process_frame
	var coins_in_new_scene := 0
	for m in node("SecretCoins").markers:
		coins_in_new_scene += m.get_child_count()
	r["delayed_timer"] = {"secret_timer_started": secret_started, "coins_spawned_in_new_run": coins_in_new_scene,
		"world_version": WorldRegistry.world_version, "hash_unchanged": WorldRegistry.last_committed.get("state_hash", "") == hash_after_reset,
		"new_scene_secret_spawned": node("SecretCoins").spawned}
	check(c, "delayed_timer_isolated", "a 10 s secret-coin timer started before the reset changes nothing in the next run",
		r.delayed_timer, secret_started and coins_in_new_scene == 0 and WorldRegistry.world_version == 1 and r.delayed_timer.hash_unchanged)

	# 4b. Region transition opened before a reset.
	var gen_before: int = WorldRegistry.generation
	place_player(node("LevelExit/CollisionShape2D").global_position)
	for i in 60:
		if WorldRegistry.has_pending():
			break
		await get_tree().process_frame
	var opened := WorldRegistry.has_pending()
	WorldRegistry.experiment_reset()
	var reached := await wait_scene(FIRE)
	r["stale_transition"] = {"transition_opened": opened, "generation_before": gen_before, "generation_after": WorldRegistry.generation,
		"reached_fire": reached, "world_version": WorldRegistry.world_version, "history_len": WorldRegistry.history_events.size(),
		"observations": WorldRegistry.observations.size(),
		"baseline_region": WorldRegistry.last_committed.get("runtime_state", {}).get("player_state", {}).get("current_region_id", "")}
	check(c, "stale_transition_discarded", "a LevelExit transaction opened before the reset never commits into the new run",
		r.stale_transition, opened and reached and WorldRegistry.world_version == 1 and WorldRegistry.history_events.is_empty() and WorldRegistry.observations.is_empty())
	r["diagnostics"] = WorldRegistry.diagnostics.duplicate(true)
	return r


func fresh() -> Array:
	return [0, 0, false, false, false, false, false, false, false, false]


func scripted_run(label: String) -> Dictionary:
	WorldRegistry.experiment_reset()
	var start := {"inventory": inventory_values()}
	SceneManager.change_scene(PROLOGUE)
	await wait_scene(PROLOGUE)
	start.world_version = WorldRegistry.world_version
	start.history_len = WorldRegistry.history_events.size()
	start.observations = WorldRegistry.observations.size()
	var baseline_hash: String = WorldRegistry.last_committed.get("state_hash", "")
	await exit_to(FIRE)
	var p: Player = Globals.player
	p.hurtbox.take_damage(2, p.global_position + Vector2.LEFT, 0)
	node("Key").interaction.interact.emit()
	node("Door").interaction_area.interact.emit()
	node("TreasureChest").interaction.interact.emit()
	node("Orb").interaction.interact.emit()
	await ticks(3)
	return {"label": label, "start": start, "baseline_hash": baseline_hash, "final_hash": WorldRegistry.last_committed.get("state_hash", ""),
		"final_version": WorldRegistry.world_version, "history": WorldRegistry.history_events.duplicate(true),
		"signal_connections": signal_connection_counts()}
