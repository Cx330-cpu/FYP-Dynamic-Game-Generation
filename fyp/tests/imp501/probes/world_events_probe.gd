extends "res://fyp_probe_imp501/probe_base.gd"

# Gate D: world events evaluated at real player checkpoints. Immediate firing, delay
# counted in committed world versions, same-commit cascade, atomic failure, cancellation
# by a later content update, the per-checkpoint depth budget with deferral to the next
# checkpoint, fire-once, incremental updates that keep the live runtime, and the
# reserved-flag rules enforced by both the Python validator and Godot.

const EV := "world_event_gen_"
const HERALD := "npc_gen_herald"


func flag(ev: String) -> Variant:
	return WorldRegistry.world_flags.get(ContentRuntime.EVENT_FLAG + EV + ev)


func log_for(ev: String) -> Array:
	return ContentRuntime.event_log.filter(func(e): return e.event == EV + ev)


func run() -> Dictionary:
	check("E00", "prologue reached through the main menu", scene_is(PROLOGUE), await start_from_menu())
	await move_and_sync({"x": 2, "y": 4})
	var r := await update("events_suite.json")
	check("E01", "event suite validated by Python and committed by Godot", {"code": r.get("code"), "conflicts": conflicts(r)},
		r.get("ok", false) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2)
	check("E02", "no event is evaluated by the content update itself", ContentRuntime.event_log, ContentRuntime.event_log.is_empty())
	var herald := npc_node(HERALD)
	var herald_id := herald.get_instance_id() if is_instance_valid(herald) else 0
	var gold0: int = int(Globals.inventory.coins)

	# Checkpoint 1: lighting the beacon (a committed dialogue choice).
	await talk(HERALD)
	await choose("点燃烽火")
	await close_dialogue()
	var v1 := WorldRegistry.world_version
	var hist: Dictionary = WorldRegistry.history_events[-1]
	check("E10", "immediate event fires in the same commit as its cause", {"flag": flag("now"), "gold": int(Globals.inventory.coins), "gold0": gold0, "event": hist},
		flag("now") == "fired" and int(Globals.inventory.coins) == gold0 + 1 and hist.type == "dialogue_choice"
		and hist.immutable_entity_refs.has(EV + "now") and WorldRegistry.world_flags.get("beacon_lit") == true)
	check("E11", "failing event is atomic: no partial gold, recorded as failed", {"flag": flag("fail"), "gold": int(Globals.inventory.coins), "log": log_for("fail")},
		str(flag("fail")) == "failed:INSUFFICIENT_ITEMS" and int(Globals.inventory.coins) == gold0 + 1 and not Globals.inventory.dynamic_items.has(EV.replace("world_event", "item") + "relic"))
	check("E12", "delayed events are scheduled against committed world versions", {"later": flag("later"), "cancel": flag("cancel"), "v": v1},
		flag("later") == "pending:%d" % (v1 + 2) and flag("cancel") == "pending:%d" % (v1 + 5) and WorldRegistry.world_flags.get("reinforcements") == null)

	# Checkpoint 2: not yet due.
	await move_and_sync({"x": 3, "y": 4})
	check("E20", "delayed event does not fire before it is due", {"later": flag("later"), "v": WorldRegistry.world_version},
		WorldRegistry.world_version == v1 + 1 and flag("later") == "pending:%d" % (v1 + 2))
	# Checkpoint 3: due -> fires, and its consequence cascades in the same commit.
	await move_and_sync({"x": 2, "y": 4})
	var aff := int(WorldRegistry.npc_runtime.get(HERALD, {}).get("affinity_to_player", 0))
	check("E21", "delayed event fires when due; cascade fires at depth 1 of the same checkpoint",
		{"later": flag("later"), "after_later": flag("after_later"), "affinity": aff, "log": log_for("after_later"), "v": WorldRegistry.world_version},
		WorldRegistry.world_version == v1 + 2 and flag("later") == "fired" and WorldRegistry.world_flags.get("reinforcements") == true
		and flag("after_later") == "fired" and aff == 5 and log_for("after_later").size() == 1 and log_for("after_later")[0].depth == 1)
	artefacts["after_delay_snapshot"] = snapshot()

	# Content update deactivates the pending bounty; the live runtime is kept.
	var flags_before: Dictionary = WorldRegistry.world_flags.duplicate(true)
	r = await update("events_cancel.json")
	herald = npc_node(HERALD)
	check("E30", "incremental update commits without resetting the runtime", {"result": r, "conflicts": conflicts(r),
		"same_node": is_instance_valid(herald) and herald.get_instance_id() == herald_id},
		r.get("ok", false) and is_instance_valid(herald) and herald.get_instance_id() == herald_id
		and CanonicalHash.plain_json(WorldRegistry.world_flags).text == CanonicalHash.plain_json(flags_before).text)
	var gold_before_cancel: int = int(Globals.inventory.coins)
	await move_and_sync({"x": 3, "y": 4})
	check("E31", "deactivated pending event is cancelled at the next checkpoint and never pays out",
		{"cancel": flag("cancel"), "gold": int(Globals.inventory.coins), "log": log_for("cancel")},
		flag("cancel") == "cancelled" and int(Globals.inventory.coins) == gold_before_cancel and log_for("cancel").any(func(e): return e.result == "cancelled"))

	# Checkpoint: horn -> five-step chain exceeds the depth budget.
	var diag_n := WorldRegistry.diagnostics.size()
	await talk(HERALD)
	await choose("吹响号角")
	await close_dialogue()
	var budget := WorldRegistry.diagnostics.slice(diag_n).filter(func(d): return d.code == "EVENT_BUDGET_EXCEEDED")
	check("E40", "chain fires one event per depth up to MAX_EVENT_DEPTH, the rest is deferred",
		{"c4": WorldRegistry.world_flags.get("c4"), "c5": WorldRegistry.world_flags.get("c5"), "chain_a": flag("chain_a"), "diag": budget},
		WorldRegistry.world_flags.get("c4") == true and WorldRegistry.world_flags.get("c5") == null and flag("chain_a") == null
		and flag("chain_b") == "fired" and budget.size() == 1 and str(budget[0].detail).contains(EV + "chain_a"))
	await move_and_sync({"x": 2, "y": 4})
	check("E41", "deferred event fires at the next checkpoint", {"c5": WorldRegistry.world_flags.get("c5"), "chain_a": flag("chain_a")},
		WorldRegistry.world_flags.get("c5") == true and flag("chain_a") == "fired")

	# Fire-once: more checkpoints never re-fire anything.
	var fired_n := ContentRuntime.event_log.filter(func(e): return e.result == "fired").size()
	var gold_now: int = int(Globals.inventory.coins)
	await move_and_sync({"x": 3, "y": 4})
	await move_and_sync({"x": 2, "y": 4})
	check("E50", "every event fires at most once", {"fired": ContentRuntime.event_log.filter(func(e): return e.result == "fired").size(), "before": fired_n, "gold": int(Globals.inventory.coins)},
		ContentRuntime.event_log.filter(func(e): return e.result == "fired").size() == fired_n and int(Globals.inventory.coins) == gold_now
		and int(WorldRegistry.npc_runtime.get(HERALD, {}).get("affinity_to_player", 0)) == 5)

	await _reserved_checks()
	var ctx := WorldRegistry.export_world_context("world_event_triggered")
	check("E70", "WorldContext export after the event cycle", ctx.get("error", ""), ctx.get("ok", false))
	artefacts["final_snapshot"] = snapshot()
	artefacts["final_context"] = ctx.get("context", {})
	artefacts["event_log"] = ContentRuntime.event_log.duplicate(true)
	return {}


func _reserved_checks() -> void:
	var before := state_fingerprint()
	var r := await update("noop.json", false, func(b):
		b.runtime_adjustments = [{"adjustment_id": "adj_forge", "path": "world_flags.__evt__" + EV + "forged", "value": "fired",
			"agent_id": "agent_quest_event", "task_id": "task_imp501_events", "reason": "伪造事件已发生"}])
	check("E60", "Python rejects a runtime adjustment that forges an engine event flag", {"code": r.get("code"), "conflicts": conflicts(r)},
		not r.get("ok", false) and conflicts(r).any(func(s): return s.contains("ENGINE_RESERVED_FLAG_WRITE")) and state_fingerprint() == before)
	r = await update("noop.json", false, func(b):
		b.operations = [{"op_id": "op_evt_forge", "op": "create", "domain": "world_events", "target_id": "$tmp_forge",
			"patch": {"title": "伪造", "status": "active", "description": "试图把宝箱标记为已打开。", "trigger_condition": null,
				"effects": [{"op": "set_flag", "key": "obj_chest_1__opened", "value": true}], "delay_turns": 0},
			"agent_id": "agent_quest_event", "task_id": "task_imp501_events", "reason": "伪造交互"}])
	check("E61", "Python rejects a set_flag effect on an object-interaction flag", {"code": r.get("code"), "conflicts": conflicts(r)},
		not r.get("ok", false) and conflicts(r).any(func(s): return s.contains("ENGINE_RESERVED_FLAG_EFFECT")) and state_fingerprint() == before)
	# Defence in depth: Godot's own adjustment gate refuses the same writes even if a
	# validator were bypassed.
	var s1 := snapshot()
	var errs: Array = ContentRuntime.applier._check_adjustments({"runtime_adjustments": [
		{"adjustment_id": "a1", "path": "world_flags.__evt__x"}, {"adjustment_id": "a2", "path": "world_flags.obj_coin_1__collected"},
		{"adjustment_id": "a3", "path": "world_flags.ok_flag"}]}, s1, s1)
	check("E62", "Godot adjustment gate refuses reserved and object-interaction flags", errs,
		errs.size() == 2 and str(errs).contains("a1") and str(errs).contains("a2") and not str(errs).contains("a3"))
	check("E63", "Godot EffectExecutor refuses the same keys", [EffectExecutor.protected_flag_reason("__loot__x"),
		EffectExecutor.protected_flag_reason("obj_door__unlocked"), EffectExecutor.protected_flag_reason("glade_safe")],
		EffectExecutor.protected_flag_reason("__loot__x").begins_with("INVALID_EFFECT") and EffectExecutor.protected_flag_reason("obj_door__unlocked").begins_with("PROTECTED_FLAG")
		and EffectExecutor.protected_flag_reason("glade_safe") == "")
