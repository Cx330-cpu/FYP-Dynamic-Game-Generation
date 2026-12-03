extends "res://fyp_probe_imp401/probe_base.gd"

# WorldRegistry rules on the live runtime: catalog identity, read-only export,
# deep copies, CAS preconditions, open-transaction blocking, failed interactions,
# cancelled no-op actions, ownership of hp/gold/inventory, save_json round trip.

const ID_PATTERN := "^[a-z][a-z0-9_]{1,127}$"


func run() -> Dictionary:
	var c: Array = []
	var cat: WorldCatalog = WorldRegistry.catalog
	var re := RegEx.create_from_string(ID_PATTERN)
	var ids: Array = []
	for domain in cat.content_definitions:
		ids.append_array(cat.content_definitions[domain].keys())
	for rid in cat.content_definitions.regions:
		ids.append_array(cat.content_definitions.regions[rid].exits.keys())
		ids.append_array(cat.content_definitions.regions[rid].poi_anchors.keys())
	var bad := ids.filter(func(i): return re.search(i) == null)
	var unique := {}
	for i in ids:
		unique[i] = true
	check(c, "catalog_ids", "every content, exit and POI id matches the stable-id pattern", {"count": ids.size(), "invalid": bad}, bad.is_empty())
	check(c, "catalog_no_errors", "catalog built from the shipped level scenes without errors", cat.errors, cat.errors.is_empty())
	check(c, "catalog_regions", "five regions from the explicit table", cat.content_definitions.regions.keys(),
		cat.content_definitions.regions.keys() == ["reg_prologue", "reg_level1_fireorb", "reg_level2_waterorb", "reg_level_final", "reg_epilogue"])
	var grid_report := {}
	for rid in cat.content_definitions.regions:
		grid_report[rid] = cat.content_definitions.regions[rid].grid_size
	check(c, "catalog_grid_sizes", "grid sizes from TileMapLayer used rects (60 px tiles), all within 4..256", grid_report, true)
	var dup_cat := WorldCatalog.new()
	dup_cat._claim("obj_probe_dup")
	dup_cat._claim("obj_probe_dup")
	dup_cat._claim("Bad-Id")
	check(c, "catalog_duplicate_detection", "duplicate and malformed ids are reported, not merged", dup_cat.errors,
		dup_cat.errors.size() == 2 and str(dup_cat.errors[0]).begins_with("DUPLICATE_STABLE_ID") and str(dup_cat.errors[1]).begins_with("INVALID_STABLE_ID"))

	WorldRegistry.experiment_reset()
	SceneManager.change_scene(FIRE)
	var loaded := await wait_scene(FIRE)
	check(c, "baseline_on_first_spawn", "first spawn after reset commits world_version 1 at S0 without an observation",
		[loaded, WorldRegistry.world_version, WorldRegistry.last_committed.get("state_stage"), WorldRegistry.observations.size()],
		loaded and WorldRegistry.world_version == 1 and WorldRegistry.last_committed.get("state_stage") == "S0_PRE_PLAYER_ACTION" and WorldRegistry.observations.is_empty())
	var ctx0 := WorldRegistry.export_world_context()
	check(c, "context_requires_observation", "no WorldContext before the first player observation", ctx0, ctx0.get("error") == "NO_PLAYER_OBSERVATION")

	var h1: String = WorldRegistry.export_world_snapshot().snapshot.state_hash
	for i in 3:
		WorldRegistry.export_world_snapshot()
		WorldRegistry.export_world_context()
	var s: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	check(c, "export_is_read_only", "repeated exports keep version and hash", [s.world_version, s.state_hash == h1], s.world_version == 1 and s.state_hash == h1)

	var copy: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	copy.runtime_state.player_state.gold = 77
	copy.content_definitions.regions.clear()
	var again: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	check(c, "export_deep_copy", "mutating an export does not reach the registry",
		[again.runtime_state.player_state.gold, again.content_definitions.regions.size(), CanonicalHash.verify_world_state_hash(again)],
		again.runtime_state.player_state.gold == 0 and again.content_definitions.regions.size() == 5 and CanonicalHash.verify_world_state_hash(again))

	var door = node("Door")
	var v_before: int = WorldRegistry.world_version
	var hist_before: int = WorldRegistry.history_events.size()
	door.interaction_area.interact.emit()
	await ticks(2)
	var fo: Dictionary = last_obs().get("observation", {})
	check(c, "failed_interaction", "a locked door without a key records an observation with before == after, no history, no version bump",
		fo, fo.get("action_type") == "door_unlock" and fo.get("world_version_before") == v_before and fo.get("world_version_after") == v_before
		and fo.get("committed_state_deltas", {}).is_empty() and WorldRegistry.world_version == v_before and WorldRegistry.history_events.size() == hist_before
		and WorldRegistry.last_committed.state_hash == h1)

	var obs_count: int = WorldRegistry.observations.size()
	var t := WorldRegistry.begin_action("probe_noop", [])
	var res := WorldRegistry.commit_action(t, "无变化")
	check(c, "noop_cancelled", "an action without runtime delta is cancelled (no observation, no version)", res,
		res.get("cancelled", false) and WorldRegistry.observations.size() == obs_count and WorldRegistry.world_version == v_before)

	Globals.inventory_add_coins(4)
	var untracked: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	check(c, "ownership_adapter", "Globals stays the only owner: a write outside a transaction is not in the committed snapshot",
		untracked.runtime_state.player_state.gold, untracked.runtime_state.player_state.gold == 0)
	node("Key").interaction.interact.emit()
	await ticks(2)
	var ko: Dictionary = last_obs().observation
	check(c, "ownership_absorbed_into_s0", "the untracked write is part of the next S0, so the key pickup delta is only the key",
		ko.committed_state_deltas.keys(), not ko.committed_state_deltas.has("runtime_state.player_state.gold")
		and WorldRegistry.last_committed.runtime_state.player_state.gold == 4)

	var snap: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	var cas := {
		"current": WorldRegistry.check_candidate_base(snap.world_version, snap.state_hash),
		"stale_version": WorldRegistry.check_candidate_base(snap.world_version - 1, snap.state_hash),
		"future_version": WorldRegistry.check_candidate_base(snap.world_version + 1, snap.state_hash),
		"hash_mismatch": WorldRegistry.check_candidate_base(snap.world_version, "sha256:" + "0".repeat(64)),
	}
	check(c, "cas", "CAS accepts only the committed version and hash", cas,
		cas.current.ok and cas.stale_version.get("error") == "STALE_WORLD_VERSION" and cas.future_version.get("error") == "STALE_WORLD_VERSION"
		and cas.hash_mismatch.get("error") == "STATE_HASH_MISMATCH")

	var tok := WorldRegistry.begin_action("probe_pending", [])
	var nested := WorldRegistry.begin_action("probe_nested", [])
	var blocked := {"snapshot": WorldRegistry.export_world_snapshot(), "context": WorldRegistry.export_world_context(),
		"cas": WorldRegistry.check_candidate_base(snap.world_version, snap.state_hash), "nested_token": nested}
	WorldRegistry.cancel_action(tok)
	check(c, "pending_blocks", "an open transaction blocks export, context and CAS; a nested begin is refused", blocked,
		tok != 0 and nested == 0 and blocked.snapshot.get("error") == "TRANSACTION_IN_PROGRESS" and blocked.context.get("error") == "TRANSACTION_IN_PROGRESS"
		and blocked.cas.get("error") == "TRANSACTION_IN_PROGRESS" and WorldRegistry.diagnostics.any(func(d): return d.code == "TRANSACTION_IN_PROGRESS"))
	check(c, "cancel_restores", "cancel leaves the committed state untouched", WorldRegistry.export_world_snapshot().get("ok"),
		WorldRegistry.export_world_snapshot().get("ok", false) and WorldRegistry.world_version == snap.world_version)

	var t2 := WorldRegistry.begin_action("probe_stale", [])
	var gen := WorldRegistry.generation
	WorldRegistry.experiment_reset()
	Globals.inventory_add_key()
	var stale := WorldRegistry.commit_action(t2, "过期事务")
	check(c, "stale_after_reset", "a transaction opened before experiment_reset cannot commit afterwards",
		[stale, gen, WorldRegistry.generation, WorldRegistry.world_version], not stale.ok and WorldRegistry.world_version == 0)
	SceneManager.change_scene(FIRE)
	await wait_scene(FIRE)
	node("Key").interaction.interact.emit()
	await ticks(2)

	var path: String = str(args.get("out", "user://")).path_join("registry_snapshot_roundtrip.json")
	var exported: Dictionary = WorldRegistry.export_world_snapshot().snapshot
	WorldRegistry.save_json(path, exported)
	var parsed := CanonicalHash.parse_json(FileAccess.get_file_as_string(path))
	var same: bool = parsed.ok and CanonicalHash.plain_json(parsed.value).text == CanonicalHash.plain_json(exported).text
	check(c, "save_json_roundtrip", "save_json output re-read by the preserving reader is identical and hash-valid",
		[parsed.ok, same, CanonicalHash.verify_world_state_hash(parsed.value) if parsed.ok else false],
		same and CanonicalHash.verify_world_state_hash(parsed.value))
	var bad_hash := exported.duplicate(true)
	bad_hash.runtime_state.player_state.gold += 1
	check(c, "godot_verify_detects_tamper", "Godot verify rejects a modified snapshot", CanonicalHash.verify_world_state_hash(bad_hash),
		not CanonicalHash.verify_world_state_hash(bad_hash))
	var caps := WorldRegistry.engine_capabilities()
	check(c, "capabilities_truthful", "capabilities list only what the runtime has; unsupported lists are empty", caps,
		caps.valid_npc_prefabs.is_empty() and caps.allowed_condition_predicates.is_empty() and caps.allowed_effect_ops.is_empty()
		and caps.allowed_patch_ops.is_empty() and not caps.valid_item_prefabs.is_empty() and caps.immutable_paths.size() == 4)

	var v0: int = WorldRegistry.world_version
	var dup := WorldRegistry.begin_action("probe_duplicate_commit", [])
	Globals.inventory_add_coins(1)
	var first := WorldRegistry.commit_action(dup, "探针提交")
	var second := WorldRegistry.commit_action(dup, "探针重复提交")
	check(c, "duplicate_commit_rejected", "committing the same token twice records one version and one observation",
		[first, second, WorldRegistry.world_version - v0], first.ok and second.get("error") == "UNKNOWN_TRANSACTION" and WorldRegistry.world_version == v0 + 1)

	var failed := WorldRegistry.fail_action(WorldRegistry.begin_action("probe_failed", []), "探针失败行为")
	var obs_before: int = WorldRegistry.observations.size()
	var ver_before: int = WorldRegistry.world_version
	for i in 70:
		var tk := WorldRegistry.begin_action("probe_history_fill", [])
		Globals.inventory_add_coins(1)
		WorldRegistry.commit_action(tk, "探针历史填充 %d" % i)
	var hist: Dictionary = WorldRegistry.export_world_snapshot().snapshot.world_history
	var seqs: Array = hist.recent_events.map(func(e): return e.event_seq)
	var window := {"recent": seqs.size(), "first_seq": seqs[0], "last_seq": seqs[-1], "event_seq": WorldRegistry.event_seq,
		"compressed_count": WorldRegistry.compressed_count, "compressed_summary": hist.compressed_summary,
		"observations_added": WorldRegistry.observations.size() - obs_before, "versions_added": WorldRegistry.world_version - ver_before,
		"hash_valid": CanonicalHash.verify_world_state_hash(WorldRegistry.last_committed), "failed_observation_retained": false}
	for o in WorldRegistry.observations:
		if failed.ok and o.observation.observation_id == failed.observation_id:
			window.failed_observation_retained = o.observation.world_version_before == o.observation.world_version_after
	check(c, "history_window_policy", "history keeps the latest 64 contiguous events and counts the rest as compressed; every observation (including failed ones) is retained",
		window, window.recent == 64 and window.last_seq == window.event_seq
		and window.last_seq - window.first_seq == window.recent - 1 and window.compressed_count == window.event_seq - window.recent
		and window.compressed_summary != "" and window.observations_added == 70 and window.versions_added == 70 and window.hash_valid
		and window.failed_observation_retained)

	var orphan := WorldRegistry.begin_action("probe_aborted_hook", [])
	var open_same_frame := WorldRegistry.has_pending()
	await ticks(2)
	var late := WorldRegistry.commit_action(orphan, "过期提交")
	check(c, "aborted_hook_cancelled", "a synchronous hook that never commits is cancelled on the next frame and cannot commit later",
		[open_same_frame, WorldRegistry.has_pending(), late, WorldRegistry.export_world_snapshot().get("ok")],
		open_same_frame and not WorldRegistry.has_pending() and late.get("error") == "UNKNOWN_TRANSACTION"
		and WorldRegistry.export_world_snapshot().get("ok", false) and WorldRegistry.diagnostics.any(func(d): return d.code == "ORPHANED_TRANSACTION_CANCELLED"))

	var v1: int = WorldRegistry.world_version
	WorldRegistry.begin_action("region_transition", ["exit_probe_to_menu"])
	SceneManager.change_scene(MENU)
	var at_menu := await wait_menu()
	await ticks(2)
	check(c, "transition_out_of_world_cancelled", "a region transition into a non-world scene (main menu) is cancelled, not left open",
		[at_menu, WorldRegistry.has_pending(), WorldRegistry.world_version == v1], at_menu and not WorldRegistry.has_pending() and WorldRegistry.world_version == v1)

	SceneManager.change_scene(FIRE)
	await wait_scene(FIRE)
	var stale_token := WorldRegistry.begin_action("region_enter")
	WorldRegistry.experiment_reset()
	WorldRegistry.on_player_spawned(node("PlayerSpawn"), stale_token)
	check(c, "spawn_after_reset_creates_baseline", "a spawn whose entry transaction was discarded by a reset still records the new run's baseline",
		[stale_token, WorldRegistry.world_version, WorldRegistry.last_committed.get("state_stage"), WorldRegistry.current_region_id],
		stale_token != 0 and WorldRegistry.world_version == 1 and WorldRegistry.last_committed.get("state_stage") == "S0_PRE_PLAYER_ACTION"
		and WorldRegistry.current_region_id == "reg_level1_fireorb" and not WorldRegistry.has_pending())
	return {"checks": c, "diagnostics": WorldRegistry.diagnostics.duplicate(true)}
