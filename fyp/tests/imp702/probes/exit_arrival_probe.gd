extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Arrival on an exit cell (U-35), replaying the archived real opening response that created
# reg_whisper_paths: its target_spawn is the cell of the paired return exit, and the sanctuary
# exit's target_spawn is its own entry cell. Arriving on an exit must not use it; stepping off and
# walking back in must. Zero upstream calls (replay at the model-response boundary).

const WHISPER := "reg_whisper_paths"
const TO_WHISPER := "exit_to_whisper_paths"
const BACK := "exit_back_sanctuary"


func exit_node(rid: String, exit_id: String) -> Node2D:
	var n = ContentRuntime.nodes.get("exit:%s:%s" % [rid, exit_id])
	return n if is_instance_valid(n) else null


## Region after the arrival has settled (long enough for a bounce to have happened).
func settled_region() -> String:
	await ticks(45)
	await wait_policy_idle()
	return WorldRegistry.current_region_id


func step_off(n: Node2D) -> void:
	place_player(n.global_position + Vector2(0, -96))
	await ticks(4)


func run() -> Dictionary:
	var started := await start_goal_game()
	await play_opening()
	await wait_policy_idle()
	var first: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	var regions: Dictionary = WorldRegistry.content_definitions.regions
	var to_whisper: Dictionary = regions.get("reg_sanctuary", {}).get("exits", {}).get(TO_WHISPER, {})
	var back: Dictionary = regions.get(WHISPER, {}).get("exits", {}).get(BACK, {})
	check("EA00", "the archived real opening commits reg_whisper_paths; spawn cells coincide with the paired exits",
		{"code": first.get("code"), "label": first.get("generation_source", {}).get("label"), "to": to_whisper, "back": back},
		started and first.get("ok", false) and first.generation_source.get("label") == "ARCHIVED_MODEL_OUTPUT"
		and to_whisper.get("target_spawn") == back.get("entry_coords") and back.get("target_spawn") == to_whisper.get("entry_coords"))

	var entered := await use_exit_node("reg_sanctuary", TO_WHISPER, DYNAMIC)
	var after_enter := await settled_region()
	check("EA01", "entering the generated region: the player arrives on the return exit and stays in the region",
		{"entered": entered, "region": after_enter}, entered and after_enter == WHISPER and scene_is(DYNAMIC))

	var back_node := exit_node(WHISPER, BACK)
	await step_off(back_node)
	var still := await settled_region()
	var home := await use_exit_node(WHISPER, BACK, SANCTUARY)
	var after_home := await settled_region()
	check("EA02", "stepping off and walking back onto the return exit uses it; arrival on the sanctuary exit does not bounce",
		{"after_step_off": still, "home": home, "region": after_home},
		still == WHISPER and home and after_home == "reg_sanctuary" and scene_is(SANCTUARY))

	await step_off(exit_node("reg_sanctuary", TO_WHISPER))
	var again := await use_exit_node("reg_sanctuary", TO_WHISPER, DYNAMIC)
	var after_again := await settled_region()
	var visits := telemetry_events().filter(func(e): return e.event == "region_visit").map(func(e): return e.data.region_id)
	check("EA03", "the round trip repeats; every transition was a deliberate one (no bounce in the visit log)",
		{"again": again, "region": after_again, "visits": visits},
		again and after_again == WHISPER and visits == [WHISPER, "reg_sanctuary", WHISPER])
	save_final_state()
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["telemetry"] = telemetry_events()
	return {"visits": visits}
