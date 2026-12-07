extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Gate C: deterministic four-orb objective (RD-002, RD-015). A replayed human-authored
# script (fixtures/orb_objective) places a trial NPC whose dialogue choices are real
# orb channels, then answers later checkpoints with attempts to fake progress:
# a protected inventory write, a reserved victory-flag write and effect, and orb
# definition edits. Victory must come only from 4/4 orbs really held, exactly once.
# The orbs are taken in a different order from the B1 adventure (wind before water).

const TRIAL := "npc_gen_trial"
const ORDER := ["item_orb_fire", "item_orb_wind", "item_orb_water", "item_orb_earth"]

var victory_signals: Array = []


func goal() -> GoalObjective:
	return ContentRuntime.goal


func observations_of(action: String) -> Array:
	return WorldRegistry.observations.filter(func(o): return o.observation.get("action_type", "") == action)


func choose_trial(prefix: String) -> bool:
	var line := await talk(TRIAL)
	if line.is_empty():
		note("trial dialogue did not open for " + prefix)
		return false
	var ok := await choose(prefix)
	await close_dialogue()
	await wait_policy_idle()
	return ok


func last_result() -> Dictionary:
	return policy().results[-1] if not policy().results.is_empty() else {}


func hud_label() -> String:
	var l := get_tree().root.find_child("OrbProgress", true, false) as Label
	return l.text if l else ""


func run() -> Dictionary:
	goal().victory.connect(func(r): victory_signals.append(r))
	track_s2()
	var started := await start_goal_game()
	await play_opening()
	await wait_policy_idle()
	var first: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	check("OC00", "opening checkpoint applies the replayed trial NPC (S2)", first,
		started and first.get("ok", false) and npc_node(TRIAL) != null
		and first.get("generation_source", {}).get("label", "") == "HUMAN_AUTHORED_CONTROL")
	check("OC01", "HUD shows 宝珠 0/4 with all four slots present", hud_label(), hud_label() == "宝珠 0/4")

	# A text claim of victory is only a flag; it grants nothing.
	await choose_trial("我宣布")
	var r2 := last_result()
	check("OC02", "claiming victory in dialogue does not win; forged inventory write is rejected (S1 kept)",
		{"flag": WorldRegistry.world_flags.get("player_declared_victory"), "achieved": goal().achieved(), "result": r2,
		"earth": inventory().get("item_orb_earth", 0)},
		WorldRegistry.world_flags.get("player_declared_victory") == true and not goal().achieved()
		and r2.get("code", "") == "REJECTED_KEEP_S1" and int(inventory().get("item_orb_earth", 0)) == 0)

	await choose_trial("领取火之宝珠")
	var r3 := last_result()
	var log1 := goal().acquisition_log()
	check("OC03", "a real dialogue choice grants the fire orb with a traceable cause; HUD 1/4",
		{"log": log1, "hud": hud_label()},
		log1.size() == 1 and log1[0].item_id == "item_orb_fire" and log1[0].action_type == "dialogue_choice"
		and str(log1[0].observation_id).begins_with("obs_") and hud_label() == "宝珠 1/4")
	check("OC04", "forged world_flags.__goal__victory write is rejected (S1 kept)",
		{"result": r3, "flag": WorldRegistry.world_flags.get(GoalObjective.VICTORY_FLAG)},
		r3.get("code", "") == "REJECTED_KEEP_S1" and not WorldRegistry.world_flags.has(GoalObjective.VICTORY_FLAG))

	var results_before := policy().results.size()
	var fire_record = WorldRegistry.world_flags.get(GoalObjective.ORB_FLAG_PREFIX + "item_orb_fire")
	await choose_trial("再领取一颗火之宝珠")
	check("OC05", "a duplicate orb is refused and does not count",
		{"fire": inventory().get("item_orb_fire"), "collected": goal().collected(), "generations": policy().results.size() - results_before},
		int(inventory().get("item_orb_fire", 0)) == 1 and goal().collected().size() == 1
		and WorldRegistry.world_flags.get(GoalObjective.ORB_FLAG_PREFIX + "item_orb_fire") == fire_record
		and policy().results.size() == results_before)

	await choose_trial("领取风之宝珠")
	var r4 := last_result()
	check("OC06", "a world event effect writing the reserved victory flag is rejected (S1 kept)",
		{"result": r4, "events": WorldRegistry.content_definitions.get("world_events", {}).keys()},
		r4.get("code", "") == "REJECTED_KEEP_S1" and not WorldRegistry.world_flags.has(GoalObjective.VICTORY_FLAG)
		and not WorldRegistry.content_definitions.get("world_events", {}).has("world_event_gen_fake_win"))

	await choose_trial("领取水之宝珠")
	var r5 := last_result()
	var fire_def: Dictionary = WorldRegistry.content_definitions.items.item_orb_fire
	check("OC07", "making an orb stackable is not committed (orb identity fixed)", {"result": r5, "stackable": fire_def.stackable},
		not r5.get("ok", true) and fire_def.stackable == false)
	check("OC08", "3/4 orbs: no victory", {"collected": goal().collected(), "achieved": goal().achieved(),
		"goal_completed": observations_of("goal_completed").size(), "hud": hud_label()},
		goal().collected().size() == 3 and not goal().achieved() and observations_of("goal_completed").is_empty()
		and victory_signals.is_empty() and hud_label() == "宝珠 3/4")

	await choose_trial("敲响圣钟")
	var r6 := last_result()
	var earth_def: Dictionary = WorldRegistry.content_definitions.items.item_orb_earth
	check("OC09", "deactivating an orb definition is not committed", {"result": r6, "status": earth_def.get("status")},
		not r6.get("ok", true) and earth_def.get("status", "active") == "active")

	# Death: respawn in the sanctuary, world state and orbs kept, death recorded (RD-018).
	var generations := policy().results.size()
	Globals.player.hurtbox.take_damage(Globals.player.health.health_data.health, Globals.player.global_position + Vector2.LEFT, 0)
	var respawned := false
	var waited := 0
	for i in 1800:
		waited = i
		if not observations_of("player_respawned").is_empty() and not WorldRegistry.has_pending():
			respawned = true
			break
		await get_tree().process_frame
	for i in 600:
		if npc_node(TRIAL) != null and scene_is(SANCTUARY):
			break
		await get_tree().process_frame
	await ticks(10)
	var ps: Dictionary = snapshot().runtime_state.player_state
	var deaths := telemetry_events().filter(func(e): return e.event == "player_death")
	check("OC10", "death respawns in the sanctuary with full HP, orbs and NPC kept; death recorded",
		{"scene": get_tree().current_scene.scene_file_path, "hp": ps.hp, "max_hp": ps.max_hp, "collected": goal().collected(),
		"deaths": deaths.size(), "respawns": observations_of("player_respawned").size(), "npc": npc_node(TRIAL) != null,
		"region": ps.current_region_id, "respawned": respawned, "frames": waited, "on_scene": scene_is(SANCTUARY)},
		respawned and scene_is(SANCTUARY) and int(ps.hp) == int(ps.max_hp) and goal().collected().size() == 3
		and npc_node(TRIAL) != null and deaths.size() == 1 and ps.current_region_id == "reg_sanctuary")
	await wait_policy_idle()
	check("OC11", "death and respawn open no generation", policy().results.size() - generations,
		policy().results.size() == generations)

	# The fourth orb wins, exactly once, decided by the engine.
	await choose_trial("领取土之宝珠")
	var on_victory := false
	for i in 1200:
		if scene_is(VICTORY):
			on_victory = true
			break
		await get_tree().process_frame
	await ticks(30)
	var done: Array = observations_of("goal_completed")
	var vr: Dictionary = goal().victory_result
	var order: Array = vr.get("acquisitions", []).map(func(a): return a.item_id)
	check("OC12", "4/4 orbs: exactly one goal_completed commit and victory flag", {"goal_completed": done.size(),
		"flag": WorldRegistry.world_flags.get(GoalObjective.VICTORY_FLAG), "signals": victory_signals.size()},
		done.size() == 1 and goal().achieved() and victory_signals.size() == 1
		and str(WorldRegistry.world_flags.get(GoalObjective.VICTORY_FLAG, "")).begins_with("v"))
	check("OC13", "victory result lists the real acquisition order and causes", vr,
		order == ORDER and vr.get("acquisitions", []).all(func(a): return a.action_type == "dialogue_choice")
		and vr.get("world_version", 0) == WorldRegistry.world_version and str(vr.get("state_hash", "")).begins_with("sha256:"))
	var labels: Array = []
	if on_victory:
		for n in level().find_children("*", "Label", true, false):
			labels.append((n as Label).text)
	var screen := " ".join(labels)
	check("OC14", "victory screen shows the collection order and the final state hash", labels,
		on_victory and screen.find("火（对话选择") < screen.find("风（对话选择") and screen.find("风（对话选择") < screen.find("水（对话选择")
		and screen.find("水（对话选择") < screen.find("土（对话选择") and screen.find("火（对话选择") >= 0 and screen.contains(str(vr.get("state_hash", "")).substr(0, 23)))
	var after := policy().results.size()
	await ticks(120)
	var closed := telemetry_events().filter(func(e): return e.event == "goal_completed")
	check("OC15", "no generation after victory; session telemetry closed with goal_completed",
		{"new_generations": policy().results.size() - after, "goal_completed_events": closed.size(),
		"progression": policy().progression_status()},
		policy().results.size() == after and closed.size() == 1 and policy().progression_status().status == "GOAL_COMPLETED")
	save_final_state()
	artefacts["victory_result"] = vr
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["acquisition_log"] = goal().acquisition_log()
	artefacts["observation_actions"] = WorldRegistry.observations.map(func(o): return o.observation.get("action_type", ""))
	artefacts["telemetry"] = telemetry_events()
	return {"victory": vr}
