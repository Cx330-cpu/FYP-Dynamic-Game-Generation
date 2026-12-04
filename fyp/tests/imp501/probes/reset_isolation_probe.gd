extends "res://fyp_probe_imp501/probe_base.gd"

# Gate E: reset isolation. Run A commits a content update and plays a short
# dialogue; WorldRegistry.experiment_reset restores the catalog baseline; Run B
# starts from a fresh S1 with no residue of Run A (no NPCs, flags, gold or
# history from A). The same update then commits again independently.

const TOKEN := "item_gen_gate_token"
const GATE := "npc_gen_gatekeeper"


func run() -> Dictionary:
	check("R00", "prologue reached through the main menu", scene_is(PROLOGUE), await start_from_menu())
	await move_and_sync({"x": 2, "y": 4})
	artefacts["run_a_s1"] = snapshot()

	# --- Run A ----------------------------------------------------------------
	var ra := await update("core_minimal.json")
	check("R10", "Run A content update commits", {"code": ra.get("code"), "timings": ra.get("client_timings_ms")},
		ra.get("ok", false) and is_instance_valid(npc_node(GATE)))
	await talk(GATE)
	await choose("我能拿到令牌吗？")
	await finish_balloons()
	check("R11", "Run A player obtained the gate token", {"items": Globals.inventory.dynamic_items, "flag": WorldRegistry.world_flags.get("gate_token_given")},
		int(Globals.inventory.dynamic_items.get(TOKEN, 0)) == 1 and WorldRegistry.world_flags.get("gate_token_given") == true)
	var run_a_version := WorldRegistry.world_version
	var run_a_hash: String = WorldRegistry.last_committed.state_hash
	var run_a_events := WorldRegistry.history_events.size()
	artefacts["run_a_final"] = snapshot()
	artefacts["run_a_timings_ms"] = ra.get("client_timings_ms", {})

	# --- Reset ----------------------------------------------------------------
	WorldRegistry.experiment_reset()
	var catalog_flags: Dictionary = WorldRegistry.catalog.initial_world_flags()
	check("R20", "experiment_reset restores the catalog baseline (no Run A residue)",
		{"v": WorldRegistry.world_version, "nodes": ContentRuntime.nodes.keys(), "items": Globals.inventory.dynamic_items.duplicate(),
		 "flags_match_catalog": CanonicalHash.plain_json(WorldRegistry.world_flags).text == CanonicalHash.plain_json(catalog_flags).text,
		 "history": WorldRegistry.history_events.size(), "gate_token_flag": WorldRegistry.world_flags.get("gate_token_given"),
		 "has_gate_npc_def": WorldRegistry.content_definitions.npcs.has(GATE)},
		WorldRegistry.world_version == 0 and WorldRegistry.history_events.is_empty() and ContentRuntime.nodes.is_empty()
		and Globals.inventory.dynamic_items.is_empty()
		and CanonicalHash.plain_json(WorldRegistry.world_flags).text == CanonicalHash.plain_json(catalog_flags).text
		and WorldRegistry.world_flags.get("gate_token_given") == null
		and not WorldRegistry.content_definitions.npcs.has(GATE)
		and not is_instance_valid(npc_node(GATE)))

	check("R21", "Run B reaches the prologue after reset", scene_is(PROLOGUE), await start_from_menu())
	await move_and_sync({"x": 2, "y": 4})
	artefacts["run_b_s1"] = snapshot()
	check("R22", "Run B S1 has no residue of Run A",
		{"v": WorldRegistry.world_version, "token": Globals.inventory.dynamic_items.get(TOKEN),
		 "npc": is_instance_valid(npc_node(GATE)), "flag": WorldRegistry.world_flags.get("gate_token_given"),
		 "run_a_v": run_a_version, "run_a_events": run_a_events},
		WorldRegistry.world_version < run_a_version and WorldRegistry.history_events.size() < run_a_events
		and int(Globals.inventory.dynamic_items.get(TOKEN, 0)) == 0 and not is_instance_valid(npc_node(GATE))
		and WorldRegistry.world_flags.get("gate_token_given") == null)

	# --- Run B ----------------------------------------------------------------
	var rb := await update("core_minimal.json")
	check("R30", "Run B content update commits on the reset world", {"code": rb.get("code"), "timings": rb.get("client_timings_ms"),
		"v": WorldRegistry.world_version, "hash": WorldRegistry.last_committed.state_hash, "prev_hash": run_a_hash},
		rb.get("ok", false) and is_instance_valid(npc_node(GATE)) and WorldRegistry.last_committed.state_hash != run_a_hash)
	await talk(GATE)
	await choose("我能拿到令牌吗？")
	await finish_balloons()
	check("R31", "Run B independently obtains the gate token", {"items": Globals.inventory.dynamic_items, "flag": WorldRegistry.world_flags.get("gate_token_given")},
		int(Globals.inventory.dynamic_items.get(TOKEN, 0)) == 1 and WorldRegistry.world_flags.get("gate_token_given") == true)
	artefacts["run_b_final"] = snapshot()
	artefacts["run_b_timings_ms"] = rb.get("client_timings_ms", {})
	artefacts["client_timings_ms"] = {"run_a": artefacts.get("run_a_timings_ms", {}), "run_b": artefacts.get("run_b_timings_ms", {})}
	var ctx := WorldRegistry.export_world_context()
	check("R40", "WorldContext export after Run B", ctx.get("error", ""), ctx.get("ok", false))
	artefacts["final_context"] = ctx.get("context", {})
	return {}
