extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Experiment B1 (Human Output Control, goal world). A human-authored four-orb adventure
# (fixtures/full_adventure, HUMAN_AUTHORED_CONTROL) is replayed at the model-response
# boundary while the player really plays: every response is requested by the
# CheckpointPolicy, validated by the Shared Validator, CAS-checked, staged and committed.
# Checkpoints that do not match the next authored step receive a legal no_update.
# The four orbs arrive through four different mechanisms (encounter loot pickup, quest
# reward, dialogue choice, world event after combat); victory is the engine's 4/4 rule.

const ASH := "region_gen_ash"
const TIDE := "region_gen_tide"
const WIND := "region_gen_wind"
const EXPECTED_STEPS := ["b1_ash_wastes", "b2_tide_caves", "b3_wind_highland", "b4_earth_awakening"]

var timeline: Array = []


func mark(label: String) -> void:
	timeline.append({"label": label, "world_version": WorldRegistry.world_version, "region": WorldRegistry.current_region_id,
		"orbs": ContentRuntime.goal.collected().size(), "generations": policy().results.size()})


func steps_applied() -> Array:
	return policy().results.filter(func(r): return r.ok and r.generation_source.get("decision", "") == "STEP") \
		.map(func(r): return r.generation_source.step_id)


func encounter_defeated(enc: String) -> bool:
	return WorldRegistry.encounter_runtime.get(enc, {}).get("defeated", false) == true


func live_enemies(enc: String) -> int:
	var n := 0
	for key in ContentRuntime.nodes:
		if key.begins_with("enc:%s:" % enc) and is_instance_valid(ContentRuntime.nodes[key]):
			n += 1
	return n


func go(rid: String, exit_id: String, scene: String, label: String) -> bool:
	var ok := await use_exit_node(rid, exit_id, scene)
	await wait_policy_idle()
	mark(label)
	return ok


func run() -> Dictionary:
	track_s2()
	var started := await start_goal_game()
	await play_opening()
	await wait_policy_idle()
	mark("opening")
	var sanctuary_exits: Dictionary = WorldRegistry.content_definitions.regions.reg_sanctuary.exits
	check("B00", "opening checkpoint commits the first authored response: sanctuary east gate, guide and ash wastes",
		{"steps": steps_applied(), "exits": sanctuary_exits.keys()},
		started and steps_applied() == EXPECTED_STEPS.slice(0, 1) and sanctuary_exits.has("exit_sanctuary_to_ash")
		and WorldRegistry.content_definitions.regions.has(ASH) and npc_node("npc_gen_keeper") != null)

	var guide := await talk("npc_gen_keeper")
	await choose("我该怎么做？")
	await close_dialogue()
	await wait_policy_idle()
	check("B01", "the guide NPC speaks the generated dialogue", guide, str(guide.get("text", "")).contains("灰烬"))

	# Orb 1: encounter loot in a generated region.
	var into_ash := await go("reg_sanctuary", "exit_sanctuary_to_ash", DYNAMIC, "enter_ash")
	await defeat_encounter("encounter_gen_ash_enc")
	await wait_policy_idle()
	var looted := await pick_loot("encounter_gen_ash_enc", "item_orb_fire")
	await wait_policy_idle()
	mark("fire_orb")
	check("B02", "fire orb: defeating the ash encounter drops it; picking it up is the acquisition",
		{"entered": into_ash, "defeated": encounter_defeated("encounter_gen_ash_enc"), "looted": looted,
		"log": ContentRuntime.goal.acquisition_log()},
		into_ash and looted and ContentRuntime.goal.collected() == ["item_orb_fire"]
		and ContentRuntime.goal.acquisition_log()[0].action_type == "item_pickup")
	check("B03", "the pickup checkpoint commits the second authored response (tide caves, quest)", steps_applied(),
		steps_applied() == EXPECTED_STEPS.slice(0, 2) and WorldRegistry.content_definitions.regions.has(TIDE)
		and WorldRegistry.content_definitions.regions.reg_sanctuary.exits.has("exit_sanctuary_to_tide"))

	# Orb 2: required quest reward.
	var back_home := await go(ASH, "exit_ash_to_sanctuary", SANCTUARY, "return_sanctuary")
	check("B04", "return path: ash -> sanctuary; sanctuary keeps both generated exits and the guide",
		{"back": back_home, "exits": WorldRegistry.content_definitions.regions.reg_sanctuary.exits.keys()},
		back_home and npc_node("npc_gen_keeper") != null
		and ContentRuntime.nodes.has("exit:reg_sanctuary:exit_sanctuary_to_ash")
		and ContentRuntime.nodes.has("exit:reg_sanctuary:exit_sanctuary_to_tide"))
	var into_tide := await go("reg_sanctuary", "exit_sanctuary_to_tide", DYNAMIC, "enter_tide")
	await talk("npc_gen_fisher")
	var accepted := await choose("接受任务")
	await close_dialogue()
	await wait_policy_idle()
	await defeat_encounter("encounter_gen_tide_enc")
	await wait_policy_idle()
	await talk("npc_gen_fisher")
	var turned := await choose("提交任务")
	await ticks(8)
	await close_dialogue()
	await wait_policy_idle()
	mark("water_orb")
	var log2: Array = ContentRuntime.goal.acquisition_log()
	check("B05", "water orb: reward of the required tide quest, after defeating the pool encounter",
		{"entered": into_tide, "accepted": accepted, "turned": turned,
		"quest": WorldRegistry.quest_runtime.get("quest_gen_tide_quest", {}), "log": log2},
		into_tide and accepted and turned and log2.size() == 2 and log2[1].item_id == "item_orb_water"
		and log2[1].action_type == "quest_completed"
		and WorldRegistry.quest_runtime.get("quest_gen_tide_quest", {}).get("state") == "completed")
	check("B06", "the quest_completed checkpoint commits the third authored response (wind highland)", steps_applied(),
		steps_applied() == EXPECTED_STEPS.slice(0, 3) and WorldRegistry.content_definitions.regions.has(WIND)
		and WorldRegistry.content_definitions.regions[TIDE].exits.has("exit_tide_to_wind"))

	# Orb 3: conditional dialogue choice.
	var into_wind := await go(TIDE, "exit_tide_to_wind", DYNAMIC, "enter_wind")
	var hermit := await talk("npc_gen_hermit")
	var listened := await choose("我愿意倾听风声。")
	await close_dialogue()
	await wait_policy_idle()
	mark("wind_orb")
	var log3: Array = ContentRuntime.goal.acquisition_log()
	check("B07", "wind orb: a dialogue choice conditioned on holding the water orb", {"entered": into_wind,
		"choices": hermit.get("responses", []), "listened": listened, "log": log3},
		into_wind and listened and log3.size() == 3 and log3[2].item_id == "item_orb_wind" and log3[2].action_type == "dialogue_choice")
	check("B08", "the dialogue checkpoint commits the fourth authored response (peak encounter, earth event)", steps_applied(),
		steps_applied() == EXPECTED_STEPS and WorldRegistry.content_definitions.encounters.has("encounter_gen_peak_enc")
		and WorldRegistry.content_definitions.world_events.has("world_event_gen_earth_awakening"))

	# Persistence across regions before the last orb.
	var to_tide := await go(WIND, "exit_wind_to_tide", DYNAMIC, "revisit_tide")
	var tide_state := {"region": WorldRegistry.current_region_id, "pool_defeated": encounter_defeated("encounter_gen_tide_enc"),
		"live_pool_enemies": live_enemies("encounter_gen_tide_enc"), "quest": WorldRegistry.quest_runtime.get("quest_gen_tide_quest", {}).get("state"),
		"fisher": npc_node("npc_gen_fisher") != null}
	var back_wind := await go(TIDE, "exit_tide_to_wind", DYNAMIC, "return_wind")
	check("B09", "revisiting the tide caves: defeated enemies stay defeated, completed quest stays completed, NPC persists",
		tide_state, to_tide and back_wind and tide_state.region == TIDE and tide_state.pool_defeated
		and tide_state.live_pool_enemies == 0 and tide_state.quest == "completed" and tide_state.fisher
		and WorldRegistry.current_region_id == WIND)
	var orbs_before_last: int = ContentRuntime.goal.collected().size()
	check("B10", "three orbs held, no victory yet", {"orbs": orbs_before_last, "achieved": ContentRuntime.goal.achieved()},
		orbs_before_last == 3 and not ContentRuntime.goal.achieved())

	# Orb 4: world event triggered by defeating the peak encounter -> engine victory.
	await defeat_encounter("encounter_gen_peak_enc")
	var on_victory := false
	for i in 1500:
		if scene_is(VICTORY):
			on_victory = true
			break
		await get_tree().process_frame
	await ticks(30)
	mark("victory")
	var vr: Dictionary = ContentRuntime.goal.victory_result
	var acq: Array = vr.get("acquisitions", [])
	check("B11", "earth orb: the authored world event fires on the real encounter defeat", acq.back() if not acq.is_empty() else {},
		acq.size() == 4 and acq[3].item_id == "item_orb_earth" and acq[3].action_type == "enemy_defeated"
		and WorldRegistry.world_flags.get("earth_awakened") == true)
	check("B12", "4/4 orbs: engine victory screen reached; one goal_completed commit", {"on_victory": on_victory, "result": vr},
		on_victory and ContentRuntime.goal.achieved()
		and WorldRegistry.observations.filter(func(o): return o.observation.action_type == "goal_completed").size() == 1)
	var mechanisms := {}
	for a in acq:
		mechanisms[a.action_type] = true
	var responses := policy().results.filter(func(r): return r.generation_source.get("decision", "") == "STEP")
	var idle := policy().results.filter(func(r): return r.generation_source.get("decision", "") in ["IDLE_NO_UPDATE", "REPLAY_PRECONDITION_MISMATCH"])
	check("B13", ">= 4 incremental authored responses, >= 3 generated regions, four distinct acquisition mechanisms",
		{"responses": responses.size(), "regions": vr.get("generated_regions"), "mechanisms": mechanisms.keys(),
		"content_updates": vr.get("content_updates"), "idle_checkpoints": idle.size()},
		responses.size() >= 4 and int(vr.get("generated_regions", 0)) >= 3 and mechanisms.size() == 4
		and int(vr.get("content_updates", 0)) >= 4)
	check("B14", "every authored response committed; no mismatch; idle checkpoints are legal no_update",
		{"rows": policy().results.map(func(r): return [r.code, r.generation_source.get("decision", ""), r.generation_source.get("step_id", "")])},
		responses.all(func(r): return r.ok) and not policy().results.any(func(r): return r.generation_source.get("decision", "") == "REPLAY_PRECONDITION_MISMATCH")
		and idle.all(func(r): return not r.ok))
	var graph := {}
	for rid in WorldRegistry.content_definitions.regions:
		graph[rid] = WorldRegistry.content_definitions.regions[rid].get("exits", {}).values().map(func(e): return e.target_region_id)
	check("B15", "region graph: sanctuary <-> ash, sanctuary <-> tide, tide <-> wind", graph,
		graph.reg_sanctuary.has(ASH) and graph.reg_sanctuary.has(TIDE) and graph[ASH].has("reg_sanctuary")
		and graph[TIDE].has("reg_sanctuary") and graph[TIDE].has(WIND) and graph[WIND].has(TIDE))
	save_final_state()
	artefacts["victory_result"] = vr
	artefacts["timeline"] = timeline
	artefacts["region_graph"] = graph
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["telemetry"] = telemetry_events()
	artefacts["final_snapshot_hash"] = WorldRegistry.last_committed.get("state_hash", "")
	return {"victory": vr}
