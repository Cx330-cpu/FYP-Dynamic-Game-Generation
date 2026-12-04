extends "res://fyp_probe_imp501/probe_base.gd"

# Gate A: executors, AtomicPatchApplier preflight/staging/CAS/rollback, S2 and
# no-op semantics against the real /v1/validate service.


func run() -> Dictionary:
	var started := await start_from_menu()
	check("A00", "prologue reached through the main menu", scene_is(PROLOGUE), started)
	var caps := WorldRegistry.engine_capabilities()
	artefacts["engine_capabilities"] = caps
	check("A01", "EngineCapabilities generated from runtime registries",
		{"npc": caps.valid_npc_prefabs, "effects": caps.allowed_effect_ops, "themes": caps.valid_tile_themes},
		caps.valid_npc_prefabs.has("npc_villager") and caps.allowed_effect_ops.size() == 8
		and caps.allowed_condition_predicates.size() == 9 and caps.allowed_patch_ops.size() == 5)
	var s1 := await move_and_sync({"x": 2, "y": 4})
	check("A02", "player action produces committed S1", {"stage": WorldRegistry.committed_stage(), "v": WorldRegistry.world_version, "commit": s1,
		"player": WorldRegistry._capture_runtime().get("player_state", {}).get("position")},
		s1.get("ok", false) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	artefacts["s1_snapshot"] = snapshot()

	await _executor_checks()
	await _noop_checks()
	await _rollback_checks()
	await _cas_checks()
	await _tamper_checks()
	await _success_checks()
	return {"probe": "applier_core"}


func _executor_checks() -> void:
	var state := {"content_definitions": WorldRegistry.content_definitions, "runtime_state": WorldRegistry._capture_runtime()}
	var cases := [
		[{"predicate": "in_region", "region_id": "reg_prologue"}, "SATISFIED"],
		[{"predicate": "in_region", "region_id": "reg_level1_fireorb"}, "NOT_SATISFIED"],
		[{"predicate": "player_gold_gte", "amount": 0}, "SATISFIED"],
		[{"predicate": "has_item", "item_id": "item_unknown", "quantity": 1}, "MISSING_OBJECT"],
		[{"predicate": "all_of", "conditions": [{"predicate": "in_region", "region_id": "reg_prologue"}, {"predicate": "flag_equals", "key": "nope", "value": null}]}, "SATISFIED"],
		[{"predicate": "any_of", "conditions": []}, "INVALID"],
		[{"predicate": "eval", "code": "OS.execute('rm')"}, "INVALID"],
		[{"predicate": "in_region", "region_id": "reg_prologue", "script": "res://x.gd"}, "INVALID"],
	]
	var got := []
	var ok := true
	for c in cases:
		var r: Dictionary = ConditionExecutor.evaluate(c[0], state)
		got.append(r.status)
		ok = ok and r.status == c[1]
	check("A10", "ConditionExecutor statuses (satisfied/not/missing/invalid/unsupported)", got, ok)

	# EffectExecutor: only inside an owned transaction; all-or-nothing; limits rejected.
	var outside := EffectExecutor.execute([{"op": "modify_gold", "delta": 1}], {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": -1, "idempotency_key": "x"})
	check("A11", "effects refused outside an open registry transaction", outside, not outside.ok)
	var probe_txn := WorldRegistry.begin_action("dialogue_choice", [])
	var foreign := EffectExecutor.execute([{"op": "modify_gold", "delta": 1}], {"source": "llm_bundle", "token": probe_txn, "idempotency_key": "y"})
	WorldRegistry.commit_action(probe_txn, "探针：未授权来源")
	check("A17", "effects from a non-gameplay source refused", foreign.get("error"), not foreign.ok and foreign.get("error") == "UNAUTHORIZED_EFFECT_SOURCE")
	var before_gold := int(Globals.inventory.coins)
	var txn := WorldRegistry.begin_action("dialogue_choice", [])
	var bad := EffectExecutor.execute([{"op": "modify_gold", "delta": 2}, {"op": "remove_item", "item_id": "item_key", "quantity": 5}],
		{"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:atomic"})
	var after_bad := int(Globals.inventory.coins)
	var over := EffectExecutor.execute([{"op": "modify_gold", "delta": 1000}], {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:limit"})
	var reserved := EffectExecutor.execute([{"op": "set_flag", "key": "__evt__x", "value": "fired"}], {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:res"})
	var unknown := EffectExecutor.execute([{"op": "call_method", "node": "Globals", "method": "queue_free"}], {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:unk"})
	var good := EffectExecutor.execute([{"op": "modify_gold", "delta": 2}, {"op": "set_flag", "key": "probe_flag", "value": 7}],
		{"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:good"})
	var dup := EffectExecutor.execute([{"op": "modify_gold", "delta": 2}], {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": "probe:good"})
	var gold_after := int(Globals.inventory.coins)
	WorldRegistry.commit_action(txn, "探针：效果执行器测试")
	check("A12", "failed effect list leaves no partial change", {"before": before_gold, "after": after_bad, "code": bad.get("error")}, not bad.ok and after_bad == before_gold)
	check("A13", "out-of-range gold rejected (not clamped)", over.get("error"), not over.ok and int(Globals.inventory.coins) <= 99)
	check("A14", "reserved __ flag write rejected", reserved.get("error"), not reserved.ok)
	check("A15", "unknown effect op rejected (no method calls)", unknown.get("error"), not unknown.ok)
	check("A16", "valid effects applied once; idempotency key reuse rejected",
		{"good": good, "dup": dup, "txn": txn, "gold": gold_after, "flag": WorldRegistry.world_flags.get("probe_flag")},
		good.ok and not dup.ok and gold_after == before_gold + 2 and WorldRegistry.world_flags.get("probe_flag") == 7)


func _noop_checks() -> void:
	var before := state_fingerprint()
	var r := await update("noop.json")
	check("A20", "explicit no-op bundle rejected, world_version unchanged",
		{"code": r.get("code"), "envelope": r.get("envelope_status"), "v": WorldRegistry.world_version},
		not r.get("ok", false) and state_fingerprint().state_hash == before.state_hash and WorldRegistry.world_version == before.world_version)
	# Effective no-op: an update writing the current value.
	var b := {"contract_version": "1.2.1", "schema_version": "1.2.1", "bundle_id": "bnd_imp501_effective_noop", "request_id": "req_noop2",
		"base_world_version": 1, "base_state_hash": "sha256:" + "0".repeat(64), "generation_intent": "MANUAL_TEST_BUNDLE: effective no-op",
		"operations": [], "runtime_adjustments": [{"adjustment_id": "adj_same", "path": "world_flags.probe_flag", "value": 7,
			"agent_id": "agent_quest_event", "task_id": "task_noop", "reason": "同值写入"}], "temp_id_map": {}}
	var r2: Dictionary = await ContentRuntime.checkpoint.run_update(b, PROVENANCE)
	check("A21", "effective no-op (same value) rejected, nothing committed",
		{"code": r2.get("code"), "envelope": r2.get("envelope_status"), "v": WorldRegistry.world_version},
		not r2.get("ok", false) and WorldRegistry.world_version == before.world_version)


func _rollback_checks() -> void:
	for fault in ["after_registry_swap", "after_node_attach"]:
		var before := state_fingerprint()
		AtomicPatchApplier.test_fault = fault
		var r := await update("core_minimal.json")
		AtomicPatchApplier.test_fault = ""
		var after := state_fingerprint()
		check("A3" + ("0" if fault == "after_registry_swap" else "1"), "fault %s rolls back registry and scene" % fault,
			{"code": r.get("code"), "errors": r.get("errors"), "input_errors": r.get("input_errors"), "conflicts": _conflicts(r), "rolled_back": r.get("rolled_back"), "restored_hash_matches": r.get("restored_hash_matches"),
			 "before": before, "after": after},
			r.get("code") == "PUBLISH_FAILED_ROLLED_BACK" and r.get("restored_hash_matches", false) and after == before
			and not is_instance_valid(npc_node("npc_gen_gatekeeper")) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)


func _conflicts(r: Dictionary) -> Array:
	var out := []
	var rep = r.get("report")
	if rep is Dictionary:
		for c in rep.get("conflicts", []):
			out.append("%s/%s/%s: %s" % [c.get("severity"), c.get("subtype"), c.get("detection_layer"), str(c.get("evidence")).left(300)])
	return out


func _envelope(bundle_file: String) -> Dictionary:
	var b := with_base(load_bundle(bundle_file))
	var http := await validate_only(b)
	if not http.get("ok", false):
		note("validate failed: " + str(http))
		return {}
	return http.value


func _cas_checks() -> void:
	# Race: the player acts between staging and commit.
	var env := await _envelope("core_minimal.json")
	var begin := ContentRuntime.applier.begin(env)
	var raced := await move_and_sync({"x": 3, "y": 2})
	var commit := ContentRuntime.applier.commit(begin.get("ticket", -1))
	check("A40", "player action between staging and commit -> STALE_WORLD_REJECTED",
		{"begin": begin.get("status"), "commit": commit.get("code"), "raced": raced.get("ok")},
		begin.get("ok", false) and raced.get("ok", false) and commit.get("code") == "STALE_WORLD_REJECTED"
		and not is_instance_valid(npc_node("npc_gen_gatekeeper")))
	# Live divergence without a commit (player moved, nothing recorded yet).
	env = await _envelope("core_minimal.json")
	begin = ContentRuntime.applier.begin(env)
	place_player(cell_pos({"x": 4, "y": 3}))
	await ticks(3)
	commit = ContentRuntime.applier.commit(begin.get("ticket", -1))
	check("A41", "uncommitted live change between staging and commit -> LIVE_STATE_DIVERGED",
		{"begin": begin.get("status"), "commit": commit.get("code")}, begin.get("ok", false) and commit.get("code") == "LIVE_STATE_DIVERGED")
	await move_and_sync({"x": 3, "y": 3})
	# Stale envelope at preflight.
	env = await _envelope("core_minimal.json")
	await move_and_sync({"x": 3, "y": 2})
	var stale := ContentRuntime.applier.begin(env)
	check("A42", "envelope for an older base -> STALE_WORLD_REJECTED at preflight", stale.get("code"),
		stale.get("code") == "STALE_WORLD_REJECTED" and stale.get("stage") == "preflight")
	# Explicit stale base declared by the bundle -> Python rejects it.
	var b := load_bundle("core_minimal.json")
	b.base_world_version = 1
	var r := await ContentRuntime.checkpoint.run_update(b, PROVENANCE, true)
	check("A43", "bundle with a stale declared base is rejected (Python CAS + Godot preflight)",
		{"code": r.get("code"), "envelope": r.get("envelope_status")}, not r.get("ok", false))


func _tamper_checks() -> void:
	var env := await _envelope("core_minimal.json")
	artefacts["valid_envelope_status"] = env.get("status")
	var cases := {
		"A50": ["bundle edited after validation", "BINDING_MISMATCH"],
		"A51": ["candidate_world edited (bundle intact)", "CANDIDATE_PARITY_MISMATCH"],
		"A52": ["capability digest from another engine", "CAPABILITY_DRIFT"],
		"A53": ["report forged as failed", "VALIDATION_NOT_PASSED"],
		"A54": ["status not CANDIDATE_STRUCTURALLY_VALID", "VALIDATION_NOT_PASSED"],
	}
	for id in cases:
		var spec: Array = [cases[id][0], null, cases[id][1]]
		var e: Dictionary = env.duplicate(true)
		match id:
			"A50": e.bundle.operations[1].patch.name = "篡改"
			"A51": e.candidate_world.content_definitions.npcs.npc_gen_gatekeeper.name = "篡改"
			"A52": e.capabilities_sha256 = "sha256:" + "1".repeat(64)
			"A53": e.validation_report.overall_valid = false
			"A54": e.status = "PATCH_CONFLICT"
		var before := state_fingerprint()
		var r := ContentRuntime.applier.begin(e)
		if r.get("ok", false):
			ContentRuntime.applier.cancel_all("probe")
		check(id, "tamper: %s -> %s" % [spec[0], spec[2]], r.get("code"), r.get("code") == spec[2] and state_fingerprint() == before)
	# Python rejects an unknown prefab; Godot never stages it.
	var bad := load_bundle("core_minimal.json")
	bad.operations[1].patch.archetype_prefab = "npc_dragon"
	var r2 := await ContentRuntime.checkpoint.run_update(bad, PROVENANCE)
	check("A55", "Python validator rejects an unsupported prefab; nothing staged",
		{"code": r2.get("code"), "envelope": r2.get("envelope_status"), "overall_valid": r2.get("report", {}).get("overall_valid"), "conflicts": _conflicts(r2)},
		not r2.get("ok", false) and r2.get("code") == "VALIDATION_NOT_PASSED" and r2.get("report", {}).get("overall_valid") == false
		and _conflicts(r2).any(func(s): return s.contains("npc_dragon")))


func _success_checks() -> void:
	var v0 := WorldRegistry.world_version
	var r := await update("core_minimal.json")
	artefacts["commit_result"] = r
	var snap := snapshot()
	artefacts["s2_snapshot"] = snap
	check("A60", "valid bundle commits atomically to S2",
		{"code": r.get("code"), "status": r.get("status"), "v": WorldRegistry.world_version, "stage": WorldRegistry.committed_stage()},
		r.get("ok", false) and WorldRegistry.world_version == v0 + 1 and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2)
	var hist: Array = snap.get("world_history", {}).get("recent_events", [])
	var last: Dictionary = hist[-1] if not hist.is_empty() else {}
	check("A61", "S2 hash recomputes and the content_update history event is appended",
		{"hash_ok": CanonicalHash.verify_world_state_hash(snap), "last_event": last.get("type")},
		CanonicalHash.verify_world_state_hash(snap) and last.get("type") == "content_update")
	check("A62", "generated NPC attached to the live scene", is_instance_valid(npc_node("npc_gen_gatekeeper")),
		is_instance_valid(npc_node("npc_gen_gatekeeper")) and npc_node("npc_gen_gatekeeper").is_inside_tree())
	var resend := load_bundle("core_minimal.json")
	resend.base_world_version = v0
	resend.base_state_hash = artefacts.s1_snapshot.state_hash
	var again: Dictionary = await ContentRuntime.checkpoint.run_update(resend, PROVENANCE, true)
	check("A63", "resending a committed bundle is rejected (stale base)", {"code": again.get("code"), "envelope": again.get("envelope_status")},
		not again.get("ok", false) and WorldRegistry.world_version == v0 + 1)
	var direct := ContentRuntime.checkpoint
	var notyet: Dictionary = await direct.run_update(load_bundle("noop.json"), PROVENANCE)
	check("A64", "S2 base needs a player action first (BASE_NOT_S1) when nothing moved",
		notyet.get("code"), notyet.get("code") == "BASE_NOT_S1" or WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	# Interact with the generated NPC and the authored choice effects.
	var line := await talk("npc_gen_gatekeeper")
	var shown: Array = line.get("responses", [])
	check("A65", "generated dialogue shown through Dialogue Manager", line,
		str(line.get("text", "")).begins_with("站住") and str(line.get("character", "")) == "看门人洛克" and shown.has("我能拿到令牌吗？"))
	await choose("我能拿到令牌吗？")
	await close_dialogue()
	check("A66", "choice effects committed in one player action (item + flag)",
		{"items": Globals.inventory.dynamic_items, "flag": WorldRegistry.world_flags.get("gate_token_given"), "stage": WorldRegistry.committed_stage()},
		int(Globals.inventory.dynamic_items.get("item_gen_gate_token", 0)) == 1 and WorldRegistry.world_flags.get("gate_token_given") == true
		and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	var line2 := await talk("npc_gen_gatekeeper")
	check("A67", "choice condition re-evaluated (token choice hidden after use)", line2.get("responses"), not line2.get("responses", []).has("我能拿到令牌吗？"))
	await close_dialogue()
	var ctx := WorldRegistry.export_world_context()
	artefacts["post_context"] = ctx.get("context", {})
	check("A68", "updated WorldContext exported after interaction", ctx.get("ok", false), ctx.get("ok", false))
