extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Gate D: CheckpointPolicy (RD-016) against the mock scribe backend. Rules decide only
# when to generate: eligibility per committed observation, one generation per committed
# world_version, one in flight, coalescing while busy, deferral during dialogue and
# transitions, requeue on a stale world, no retry or hidden content on failure, and a
# JSONL session record. Run with --fyp-dev-hotkey=1 so request_manual() is enabled.

const SCRIBE := "npc_g1_scribe"


func events_since(n: int) -> Array:
	return telemetry_events().slice(n)


func codes(events: Array) -> Array:
	return events.filter(func(e): return e.event == "checkpoint_deferred").map(func(e): return e.data.code)


func obs(action: String, deltas: Dictionary = {}, region: String = "reg_sanctuary") -> Dictionary:
	return {"action_type": action, "committed_state_deltas": deltas, "region_id": region}


func d(from: Variant, to: Variant) -> Dictionary:
	return {"from": from, "to": to}


func run() -> Dictionary:
	var cfg := policy().config()
	check("CP00", "policy config: per-version dedup, concurrency 1, no cooldown; hotkey enabled only by flag", cfg,
		policy().active() and cfg.concurrency == 1 and cfg.cooldown == "none" and cfg.manual_hotkey == true)

	# Eligibility is a pure function of the committed observation.
	var inv := "runtime_state.player_state.inventory"
	var cases := {
		"player_damaged": [obs("player_damaged", {"runtime_state.player_state.hp": d(20, 19)}), []],
		"gold_only": [obs("dialogue_choice", {"runtime_state.player_state.gold": d(0, 5)}), []],
		"position_only": [obs("checkpoint_sync", {"runtime_state.player_state.position": d({"x": 1, "y": 1}, {"x": 2, "y": 1})}), []],
		"move_region_enter_visited": [obs("region_enter", {}, "reg_sanctuary"), []],
		"static_object": [obs("coin_pickup", {"runtime_state.world_flags.obj_sanctuary_secretcoins_coinmarker1_coin__collected": d(null, true),
			"runtime_state.player_state.gold": d(0, 1)}), []],
		"item_lost_only": [obs("dialogue_choice", {inv: d({"item_sword": 1, "item_x": 1}, {"item_sword": 1})}), []],
		"respawn": [obs("player_respawned", {"runtime_state.player_state.hp": d(0, 20)}), []],
		"goal_completed": [obs("goal_completed", {"runtime_state.world_flags.__goal__victory": d(null, "v9")}), []],
		"opening": [obs("opening_completed", {"runtime_state.world_flags.__goal__opening_done": d(null, true)}), ["opening_completed"]],
		"quest": [obs("quest_accepted", {"runtime_state.quest_runtime.quest_x.state": d("not_started", "in_progress")}), ["quest_state"]],
		"item_gained": [obs("item_pickup", {inv: d({"item_sword": 1}, {"item_sword": 1, "item_x": 1})}), ["item_gained"]],
		"npc_state": [obs("dialogue_choice", {"runtime_state.npc_runtime.npc_x.affinity_to_player": d(0, 5)}), ["npc_state"]],
		"enemy_defeated": [obs("enemy_defeated", {"runtime_state.encounter_runtime.enc_x.defeated": d(false, true)}), ["enemy_defeated"]],
		"world_event": [obs("enemy_defeated", {"runtime_state.world_flags.__evt__world_event_x": d(null, true)}), ["world_event"]],
		"exit_unlocked": [obs("dialogue_choice", {"runtime_state.world_flags.__exit__reg_x__exit_y": d(null, true)}), ["exit_unlocked"]],
		"orb": [obs("item_pickup", {inv: d({}, {"item_orb_fire": 1}), "runtime_state.world_flags.__goal__orb__item_orb_fire": d(null, "v3:obs_000002:item_pickup:x")}),
			["item_gained", "orb_acquired"]],
		"game_flag": [obs("dialogue_choice", {"runtime_state.world_flags.met_keeper": d(null, true)}), ["game_flag"]],
		"first_visit": [obs("region_transition", {}, "region_gen_unvisited"), ["first_region_visit"]],
	}
	var got := {}
	var mismatched: Array = []
	for k in cases:
		got[k] = policy().eligibility(cases[k][0])
		if got[k] != cases[k][1]:
			mismatched.append(k)
	check("CP01", "eligibility: damage, gold-only, movement, static objects, losses, respawn and victory are not triggers; "
		+ "story, quest, item, NPC, combat, event, exit, orb, flag and first-visit changes are", got, mismatched.is_empty())

	track_s2()
	var started := await start_goal_game()
	await play_opening()
	await wait_policy_idle()
	var first: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	check("CP02", "opening_completed opens exactly one generation; mock scribe commits S2", policy().results,
		started and policy().results.size() == 1 and first.reasons == ["opening_completed"] and first.ok
		and first.generation_source.get("label", "") == "MOCK_PLAYTEST_OUTPUT")

	# A real non-trigger action (player damage) commits but opens no generation.
	var n := policy().results.size()
	Globals.player.hurtbox.take_damage(1, Globals.player.global_position + Vector2.LEFT, 0)
	await wait_policy_idle()
	var dmg: Array = WorldRegistry.observations.filter(func(o): return o.observation.action_type == "player_damaged")
	check("CP03", "player damage is committed but is not a generation trigger", {"damage_commits": dmg.size(),
		"new_generations": policy().results.size() - n}, dmg.size() == 1 and policy().results.size() == n)

	# Two requests in the same frame coalesce into one generation; a third on the same S2 is skipped.
	n = policy().results.size()
	var t := telemetry_events().size()
	policy().request_manual()
	policy().request_manual()
	await wait_policy_idle()
	var after_two := policy().results.size() - n
	var row: Dictionary = policy().results[-1]
	var started_ev: Array = events_since(t).filter(func(e): return e.event == "generation_started")
	check("CP04", "two triggers on one version produce one generation carrying both triggers", {"generations": after_two,
		"triggers": started_ev[0].data.triggers if not started_ev.is_empty() else []},
		after_two == 1 and started_ev.size() == 1 and started_ev[0].data.triggers.size() == 2 and row.ok)
	var v := WorldRegistry.world_version
	policy().request_manual()
	await wait_policy_idle()
	check("CP05", "a committed S2 is never regenerated (dedup per version; pending kept for the next action)",
		{"version": v, "new_generations": policy().results.size() - n - 1, "pending": policy().pending_reasons.size()},
		policy().results.size() == n + 1 and WorldRegistry.world_version == v and policy().pending_reasons.size() == 1)
	policy().pending_reasons.clear()

	# Dialogue defers generation; the queued trigger is served after the balloon closes.
	await move_and_sync({"x": 3, "y": 4})
	await wait_policy_idle()
	n = policy().results.size()
	t = telemetry_events().size()
	await talk(SCRIBE)
	policy().request_manual()
	await ticks(90)
	var during := policy().results.size() - n
	await close_dialogue()
	await wait_policy_idle()
	var ev := events_since(t)
	check("CP06", "generation is deferred while a dialogue is open and served afterwards", {"during_dialogue": during,
		"after": policy().results.size() - n, "deferred": codes(ev)},
		during == 0 and policy().results.size() > n and codes(ev).has("DEFERRED_DIALOGUE")
		and policy().results.slice(n).any(func(r): return r.reasons.has("manual_debug")))

	# A commit while a generation is in flight makes it stale; its triggers are requeued.
	var moved := await move_and_sync({"x": 4, "y": 4})
	await wait_policy_idle()
	n = policy().results.size()
	t = telemetry_events().size()
	policy().request_manual()
	for i in 600:
		if not ContentRuntime.checkpoint.active.is_empty():
			break
		await get_tree().process_frame
	var in_flight := not ContentRuntime.checkpoint.active.is_empty()
	policy().request_manual()
	Globals.player.hurtbox.take_damage(1, Globals.player.global_position + Vector2.LEFT, 0)
	await wait_policy_idle()
	ev = events_since(t)
	var rows := policy().results.slice(n)
	check("CP07", "a commit during generation: STALE_WORLD_REJECTED, triggers requeued and served on the latest S1",
		{"moved": moved.get("ok", false), "in_flight": in_flight, "rows": rows.map(func(r): return [r.code, r.reasons, r.base_world_version]), "deferred": codes(ev)},
		in_flight and rows.size() == 2 and rows[0].code == "STALE_WORLD_REJECTED" and rows[1].ok
		and codes(ev).has("COALESCED") and codes(ev).has("REQUEUED_STALE_WORLD_REJECTED")
		and rows[1].base_world_version > rows[0].base_world_version and rows[1].reasons.count("manual_debug") == 2)

	# Backend failure: S1 stays authoritative; no retry, no fallback content.
	await move_and_sync({"x": 3, "y": 3})
	await wait_policy_idle()
	n = policy().results.size()
	var url := ContentRuntime.checkpoint.base_url
	var defs_before := CanonicalHash.sha256_hex(CanonicalHash.plain_json(WorldRegistry.content_definitions).text.to_utf8_buffer())
	var v_before := WorldRegistry.world_version
	ContentRuntime.checkpoint.base_url = "http://127.0.0.1:9"
	policy().request_manual()
	await wait_policy_idle()
	ContentRuntime.checkpoint.base_url = url
	var defs_after := CanonicalHash.sha256_hex(CanonicalHash.plain_json(WorldRegistry.content_definitions).text.to_utf8_buffer())
	var fail: Dictionary = policy().results[-1] if policy().results.size() > n else {}
	check("CP08", "a failed generation keeps S1: one failed row, no retry, no hidden content", {"rows": policy().results.size() - n,
		"code": fail.get("code"), "stage": WorldRegistry.committed_stage(), "defs_unchanged": defs_before == defs_after},
		policy().results.size() == n + 1 and not fail.get("ok", true) and WorldRegistry.world_version == v_before
		and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1 and defs_before == defs_after
		and policy().pending_reasons.is_empty())

	# Session telemetry is a JSONL file with the decisions recorded above.
	var path := policy().telemetry.path
	var lines: Array = []
	var f := FileAccess.open(path, FileAccess.READ)
	while f and not f.eof_reached():
		var line := f.get_line()
		if line != "":
			var parsed := CanonicalHash.parse_json(line)
			lines.append(parsed.value.get("event", "") if parsed.ok else "UNPARSEABLE")
	var needed := ["session_start", "checkpoint_eligible", "generation_started", "generation_finished",
		"checkpoint_deferred", "progression_status"]
	check("CP09", "session telemetry JSONL records eligibility, deferrals, generations and progression", {"path": path,
		"events": lines.size(), "missing": needed.filter(func(e): return not lines.has(e))},
		f != null and not lines.has("UNPARSEABLE") and needed.all(func(e): return lines.has(e)))
	var prog := policy().progression_status()
	check("CP10", "progression status is recorded as a heuristic, not an action", prog,
		prog.status in ["PROGRESSION_AVAILABLE", "NO_KNOWN_PROGRESSION"] and not ContentRuntime.goal.achieved())
	save_final_state()
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["telemetry"] = telemetry_events()
	artefacts["eligibility_cases"] = got
	return {"generations": policy().results.size()}
