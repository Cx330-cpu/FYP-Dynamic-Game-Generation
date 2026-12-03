extends "res://fyp_probe_imp401/probe_base.gd"

# Real gameplay from the main menu: prologue -> Fire (damage, locked door with and
# without a key, key, coin, bow chest, orb, enemy) -> Water (boss defeat, bomb
# chest, orb). Exports S0 / PlayerObservation / S1 / WorldContext of the bow-chest
# action and every observation of the run.


func run() -> Dictionary:
	var r := {"steps": [], "checks": [], "artefact_action": {}}
	WorldRegistry.experiment_reset()
	r["inventory_after_reset"] = inventory_values()
	if not await start_from_menu():
		note("prologue not reached from the menu")
		return r
	r["baseline"] = WorldRegistry.export_world_snapshot().get("snapshot", {})
	step(r.steps, "baseline after menu Play", "v1 S0, no observation")

	if not await exit_to(FIRE):
		note("Fire level not reached")
		return finish(r)
	step(r.steps, "LevelExit prologue -> Fire", "region_transition commit")

	var p: Player = Globals.player
	p.hurtbox.take_damage(3, p.global_position + Vector2.LEFT, 0)
	await ticks(2)
	step(r.steps, "player HurtBox damage 3", "player_damaged commit")

	var door = node("Door")
	door.interaction_area.interact.emit()
	await ticks(2)
	step(r.steps, "key door without key", "failed observation, no version change")

	node("Key").interaction.interact.emit()
	await ticks(2)
	step(r.steps, "key pickup", "key_pickup commit")

	door.interaction_area.interact.emit()
	await ticks(2)
	step(r.steps, "key door with key", "door_unlock commit")

	var coin = node("Coins/Coin")
	var stand := p.global_position
	place_player(coin.global_position)
	await ticks(5)
	place_player(stand)
	await ticks(2)
	step(r.steps, "coin body overlap", "coin_pickup commit")

	var chest = node("TreasureChest")
	chest.interaction.interact.emit()
	chest.interaction.interact.emit()
	await ticks(3)
	step(r.steps, "bow chest interaction emitted twice", "one chest_open commit")
	var art := last_obs()
	r.artefact_action = {"s0": art.get("s0", {}), "observation": art.get("observation", {}), "s1": art.get("s1", {}),
		"world_context": WorldRegistry.export_world_context().get("context", {})}
	if args.get("artefacts", "0") == "1":
		var dir := str(args.get("out", "user://"))
		WorldRegistry.save_json(dir.path_join("actual_world_s0.json"), r.artefact_action.s0)
		WorldRegistry.save_json(dir.path_join("actual_player_observation.json"), r.artefact_action.observation)
		WorldRegistry.save_json(dir.path_join("actual_world_s1.json"), r.artefact_action.s1)
		WorldRegistry.save_json(dir.path_join("actual_world_context.json"), r.artefact_action.world_context)

	# equipped_weapon_id follows the weapon in hand (CombatManager), not ownership.
	await finish_balloons()
	var cm: CombatManager = p.combat_manager
	var weapon := {"owns_bow": Globals.inventory.bow, "owns_sword": Globals.inventory.sword,
		"after_bow_chest": art.get("s1", {}).get("runtime_state", {}).get("player_state", {}).get("equipped_weapon_id")}
	aim(true)
	await ticks(3)
	weapon.bow_active_while_aiming = cm.bow._active

	node("Orb").interaction.interact.emit()
	await ticks(2)
	step(r.steps, "fire orb (bow drawn)", "orb_pickup commit")
	weapon.orb_s1_while_aiming = WorldRegistry.last_committed.runtime_state.player_state.equipped_weapon_id
	aim(false)
	await ticks(3)
	weapon.bow_active_after_release = cm.bow._active

	var enemy: Enemy = node("SpikeSpin")
	var enemy_hp: int = enemy.health.health_data.health
	enemy.hurtbox.take_damage(1, enemy.global_position + Vector2.LEFT, 0)
	await ticks(2)
	step(r.steps, "enemy hit 1", "enemy_engaged commit")
	weapon.enemy_hit_s1_after_release = WorldRegistry.last_committed.runtime_state.player_state.equipped_weapon_id
	r["weapon_in_hand"] = weapon
	check(r.checks, "equipped_not_inferred_from_ownership", "owning the bow without drawing it leaves equipped_weapon_id null",
		weapon, weapon.owns_bow and not weapon.owns_sword and weapon.after_bow_chest == null)
	check(r.checks, "equipped_follows_bow_in_hand", "while the bow state has the bow active the committed state says item_bow; after release null",
		weapon, weapon.bow_active_while_aiming and weapon.orb_s1_while_aiming == "item_bow"
		and not weapon.bow_active_after_release and weapon.enemy_hit_s1_after_release == null)
	enemy.hurtbox.take_damage(1, enemy.global_position + Vector2.LEFT, 0)
	await ticks(2)
	step(r.steps, "enemy hit 2", "no runtime delta, cancelled")
	enemy.hurtbox.take_damage(enemy_hp, enemy.global_position + Vector2.LEFT, 0)
	await ticks(2)
	step(r.steps, "enemy lethal hit", "enemy_defeated commit")

	if not await exit_to(WATER):
		note("Water level not reached")
		return finish(r)
	step(r.steps, "LevelExit Fire -> Water", "region_transition commit (new player actor)")

	var boss: Enemy = node("LeftRoom/BOSS-SpikeSpin")
	node("LeftRoom/Boss-Trigger").body_entered.emit(Globals.player)
	await ticks(3)
	var boss_hp: int = boss.health.health_data.health
	boss.hurtbox.take_damage(boss_hp, boss.global_position + Vector2.LEFT, 0)
	await ticks(4)
	step(r.steps, "Water boss lethal hit", "enemy_defeated commit (engaged and defeated)")
	r["boss_defeat_observation"] = last_obs().get("observation", {})
	r["boss_defeat_context"] = WorldRegistry.export_world_context().get("context", {})
	await finish_balloons()
	node("LeftRoom/Bombs-TreasureChest").interaction.interact.emit()
	await ticks(3)
	step(r.steps, "bomb chest after boss", "chest_open commit")
	node("Orb").interaction.interact.emit()
	await ticks(2)
	step(r.steps, "water orb", "orb_pickup commit")
	return finish(r)


func aim(pressed: bool) -> void:
	var ev := InputEventAction.new()
	ev.action = "aim"
	ev.pressed = pressed
	Input.parse_input_event(ev)


func finish(r: Dictionary) -> Dictionary:
	r["final_snapshot"] = WorldRegistry.export_world_snapshot().get("snapshot", {})
	r["final_context"] = WorldRegistry.export_world_context().get("context", {})
	r["observations"] = WorldRegistry.observations.duplicate(true)
	r["diagnostics"] = WorldRegistry.diagnostics.duplicate(true)
	r["inventory_final"] = inventory_values()
	var verified := []
	for o in WorldRegistry.observations:
		if not o.s1.is_empty():
			verified.append({"id": o.observation.observation_id, "s1_hash_valid": CanonicalHash.verify_world_state_hash(o.s1),
				"s0_hash_valid": o.s0.is_empty() or CanonicalHash.verify_world_state_hash(o.s0)})
	r["godot_hash_self_check"] = verified
	return r
