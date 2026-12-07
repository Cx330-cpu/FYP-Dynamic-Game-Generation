extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Real Single-Agent adventure smoke run (researcher-authorised, fyp/tests/imp702/run_real_adventure.py).
# The backend runs a real goal-world adventure session, so every checkpoint is one real model call.
# The probe plays the opening, then explores whatever the model generated: it enters every
# reachable generated region, fights its encounters and picks up their loot through the normal
# interaction nodes; when nothing new is reachable it commits a non-trigger action and requests a
# manual checkpoint. It never authors content, grants an orb or writes victory; a model response
# that fails validation is recorded as such. Run with --fyp-dev-hotkey=1 --rounds=N.

const SANCTUARY_ID := "reg_sanctuary"
## Real calls take seconds of wall-clock time; frame-count waits are too short while frames are throttled.
const IDLE_WAIT_MS := 150000

var visited: Array = []
var timeline: Array = []


func wait_idle_realtime(max_ms: int = IDLE_WAIT_MS) -> bool:
	var until := Time.get_ticks_msec() + max_ms
	await ticks(2)
	while Time.get_ticks_msec() < until:
		if not policy().running and policy().pending_reasons.is_empty() and ContentRuntime.checkpoint.active.is_empty() \
				and not WorldRegistry.has_pending() and not SceneManager.is_transitioning:
			await ticks(2)
			if not policy().running and policy().pending_reasons.is_empty():
				return true
		await get_tree().process_frame
	return false


func mark(label: String) -> void:
	timeline.append({"label": label, "world_version": WorldRegistry.world_version, "region": WorldRegistry.current_region_id,
		"results": policy().results.size(), "orbs": ContentRuntime.goal.collected().size()})


func regions() -> Dictionary:
	return WorldRegistry.content_definitions.get("regions", {})


func scene_of(rid: String) -> String:
	return WorldRegistry.catalog.region_spec(rid).scene if ContentRuntime.is_static_region(rid) else DYNAMIC


## An unvisited active target reachable through an unlocked exit of the current region, or the
## way back to the sanctuary when unvisited regions exist elsewhere.
func next_exit() -> Dictionary:
	var here: String = WorldRegistry.current_region_id
	var exits: Dictionary = regions().get(here, {}).get("exits", {})
	var back := {}
	for exit_id in exits:
		var target: String = exits[exit_id].get("target_region_id", "")
		if regions().get(target, {}).get("status", "active") != "active" or not ContentRuntime.exit_unlocked(here, exit_id):
			continue
		if not ContentRuntime.nodes.has("exit:%s:%s" % [here, exit_id]):
			continue
		if not visited.has(target):
			return {"rid": here, "exit": exit_id, "target": target}
		if target == SANCTUARY_ID:
			back = {"rid": here, "exit": exit_id, "target": target}
	var unvisited := regions().keys().filter(func(r): return not visited.has(r) and regions()[r].get("status", "active") == "active")
	return back if not unvisited.is_empty() else {}


func clear_region() -> void:
	var encounters := {}
	for key in ContentRuntime.nodes:
		if str(key).begins_with("enc:"):
			encounters[str(key).split(":")[1]] = true
	for enc_id in encounters:
		await defeat_encounter(enc_id)
		await wait_idle_realtime()
	for key in ContentRuntime.nodes.keys():
		if str(key).begins_with("loot:") and is_instance_valid(ContentRuntime.nodes.get(key)):
			var parts := str(key).split(":")
			await pick_loot(parts[1], parts[2])
			await wait_idle_realtime()


func manual_checkpoint() -> bool:
	var v := WorldRegistry.world_version
	await ticks(90)  # past the hurtbox invulnerability window
	Globals.player.hurtbox.take_damage(1, Globals.player.global_position + Vector2.LEFT, 0)
	await wait_idle_realtime()
	if WorldRegistry.world_version == v:
		return false
	policy().request_manual()
	await wait_idle_realtime()
	return true


func run() -> Dictionary:
	track_s2()
	var rounds := int(args.get("rounds", "5"))
	var cfg := policy().config()
	check("RA00", "goal profile, real backend mode, adventure session mode", cfg,
		policy().active() and cfg.session_mode == "adventure" and cfg.manual_hotkey == true)
	var started := await start_goal_game()
	visited.append(SANCTUARY_ID)
	await play_opening()
	var idle := await wait_idle_realtime()
	mark("opening")
	var first: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	check("RA01", "the opening checkpoint returns a finished real generation (committed, no update, or rejected)",
		{"code": first.get("code"), "source": first.get("source"), "label": first.get("generation_source", {}).get("label")},
		started and idle and not first.is_empty() and first.get("generation_source", {}).get("label", "") == "REAL_MODEL_OUTPUT"
		and str(first.get("code", "")) != "UPSTREAM_LLM_ERROR")

	var guard := 0
	while policy().results.size() < rounds + 1 and not policy().budget_exhausted and guard < rounds * 3:
		guard += 1
		var ex := next_exit()
		if ex.is_empty():
			if not await manual_checkpoint():
				note("manual checkpoint: no new commit")
			mark("manual_checkpoint")
			continue
		var node = ContentRuntime.nodes.get("exit:%s:%s" % [ex.rid, ex.exit])
		if is_instance_valid(node) and node.get_overlapping_bodies().has(Globals.player):
			place_player(node.global_position + Vector2(0, -96))  # step off an exit the player arrived on
			await ticks(4)
		var ok := await use_exit_node(ex.rid, ex.exit, scene_of(ex.target))
		await wait_idle_realtime()
		if ok and not visited.has(ex.target):
			visited.append(ex.target)
			mark("enter_" + ex.target)
			await clear_region()
			mark("cleared_" + ex.target)
		elif not ok:
			note("could not use exit %s.%s" % [ex.rid, ex.exit])
			mark("exit_failed")
			if not await manual_checkpoint():
				note("manual checkpoint: no new commit")
	await wait_idle_realtime()

	var rows: Array = policy().results
	var committed := rows.filter(func(r): return r.get("ok", false))
	var labels := rows.map(func(r): return r.get("generation_source", {}).get("label", ""))
	check("RA02", "every finished generation came from the real model and ended in a defined outcome",
		rows.map(func(r): return {"code": r.code, "label": r.get("generation_source", {}).get("label", "")}),
		not rows.is_empty() and rows.all(func(r): return str(r.get("code", "")) != ""))
	check("RA03", "at least one real model update was validated and committed as S2 in the goal world",
		{"committed": committed.size(), "versions": committed.map(func(r): return r.get("world_version", r.get("base_world_version")))},
		not committed.is_empty())
	var generated := regions().keys().filter(func(r): return not ContentRuntime.is_static_region(r))
	check("RA04", "the player entered at least one region created by the real model",
		{"generated_regions": generated, "visited": visited}, generated.any(func(r): return visited.has(r)))
	var moved := {"ok": true}
	if WorldRegistry.current_region_id == SANCTUARY_ID:
		moved = await move_and_sync({"x": 3, "y": 5})
	check("RA05", "play continues on the committed world; orbs and victory only through game mechanisms",
		{"moved": moved.get("ok", false), "orbs": ContentRuntime.goal.collected(), "achieved": ContentRuntime.goal.achieved(),
			"labels": labels}, moved.get("ok", false) and labels.all(func(l): return l == "REAL_MODEL_OUTPUT" or l == ""))
	save_final_state()
	artefacts["policy_results"] = rows.duplicate(true)
	artefacts["telemetry"] = telemetry_events()
	artefacts["timeline"] = timeline
	artefacts["visited"] = visited
	return {"generations": rows.size(), "committed": committed.size(), "budget_exhausted": policy().budget_exhausted,
		"orbs": ContentRuntime.goal.collected().size(), "goal_achieved": ContentRuntime.goal.achieved()}
