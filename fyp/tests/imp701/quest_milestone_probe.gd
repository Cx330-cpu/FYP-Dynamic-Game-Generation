extends "res://fyp_probe_imp501/probe_base.gd"

## IMP-701 quest-milestone probe (reusing IMP-501 slice_v1).
## Verifies both offline mock readiness and adaptive 7-domain interaction in real mode
## without assuming any specific generated NPC, quest, region or patch answer.

var client: GeneratedCheckpoint
var completions: Array = []


func _find_demo_worker() -> Node:
	return get_tree().root.get_node_or_null("IMP701QuestDemoWorker")


func _prologue_free_cells() -> Array:
	var free_cells: Array = []
	for y in 7:
		for x in 7:
			var c := {"x": x, "y": y}
			if ContentRuntime._cell_free("reg_prologue", c, WorldRegistry.content_definitions):
				free_cells.append(c)
	return free_cells


func run() -> Dictionary:
	var variant: String = args.get("name", "quest_mock")
	client = ContentRuntime.checkpoint
	client.generation_finished.connect(func(result): completions.append(result.duplicate(true)))
	var demo = load("res://Scenes/Debug/imp701_quest_demo.tscn").instantiate()
	get_tree().root.add_child(demo)
	for i in 800:
		if scene_is(MENU):
			break
		await ticks(1)
	if not check("menu", "quest-milestone playable entry loads the menu", scene_is(MENU), scene_is(MENU)):
		return {}
	level().play.pressed.emit()
	if not check("play", "Play enters the prologue", PROLOGUE, await wait_scene(PROLOGUE)):
		return {}
	var trigger := level().get_node_or_null("DialogueAreaTrigger/CollisionShape2D") as Node2D
	if trigger:
		place_player(trigger.global_position)
		for i in 120:
			if balloon():
				break
			await ticks(1)
	await finish_balloons()
	var worker := _find_demo_worker()
	for i in 600:
		worker = _find_demo_worker()
		if worker != null and (worker.seeded or worker.seed_failed):
			break
		await ticks(1)
	var seed_ok: bool = worker != null and worker.seeded and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2
	if not check("seed_slice_v1", "slice_v1 seeded via deterministic /v1/validate (0 LLM calls)",
			worker.seed_result if worker else {}, seed_ok and is_instance_valid(npc_node("npc_gen_warden")) and is_instance_valid(npc_node("npc_gen_herbalist"))):
		return {}
	artefacts["prologue_free_cells"] = _prologue_free_cells()
	artefacts["seeded_s2_snapshot"] = snapshot()
	var live_now := WorldRegistry.live_state()
	var unset_null := ConditionExecutor.evaluate({"predicate": "flag_equals", "key": "unset_probe_flag", "value": null}, live_now)
	var unset_false := ConditionExecutor.evaluate({"predicate": "flag_equals", "key": "unset_probe_flag", "value": false}, live_now)
	var explicit_state := {"content_definitions": live_now.content_definitions, "runtime_state": {"world_flags": {"explicit_false_flag": false}}}
	var explicit_false := ConditionExecutor.evaluate({"predicate": "flag_equals", "key": "explicit_false_flag", "value": false}, explicit_state)
	var explicit_null := ConditionExecutor.evaluate({"predicate": "flag_equals", "key": "explicit_false_flag", "value": null}, explicit_state)
	check("flag_null_vs_false_semantics", "ConditionExecutor distinguishes unset null flags from explicit false flags",
		{"unset_eq_null": unset_null, "unset_eq_false": unset_false, "false_eq_false": explicit_false, "false_eq_null": explicit_null},
		unset_null.status == ConditionExecutor.SATISFIED and unset_false.status == ConditionExecutor.NOT_SATISFIED
		and explicit_false.status == ConditionExecutor.SATISFIED and explicit_null.status == ConditionExecutor.NOT_SATISFIED)

	# Step 1: accept quest from Warden Ailin (must NOT trigger /v1/world/update).
	var line := await talk("npc_gen_warden")
	if not check("warden_offer", "warden offers 药草委托 through Dialogue Manager balloon", line,
			line.get("responses", []).has("接受任务：药草委托")):
		return {}
	await choose("接受任务")
	await close_dialogue()
	await ticks(5)
	var qrt: Dictionary = WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {})
	if not check("quest_accept", "accepting quest commits S1 without firing G1 checkpoint early",
			{"quest": qrt, "active": client.active}, qrt.get("state") == "in_progress" and client.active.is_empty()):
		return {}

	# Step 2: obtain moonlight herb from Herbalist Mira (must NOT trigger /v1/world/update).
	line = await talk("npc_gen_herbalist")
	if not check("herbalist_offer", "herbalist offers moonlight herb dialogue choice", line,
			line.get("responses", []).has("守林人需要一株月光草。")):
		return {}
	await choose("守林人需要一株月光草。")
	await finish_balloons()
	await ticks(5)
	qrt = WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {})
	if not check("fetch_herb", "dialogue choice grants herb, affinity +5 and objective completion without firing G1 early",
			{"items": Globals.inventory.dynamic_items, "quest": qrt, "active": client.active},
			int(Globals.inventory.dynamic_items.get("item_gen_herb", 0)) == 1
			and qrt.get("completed_objectives", []).has("fetch") and client.active.is_empty()):
		return {}

	# Step 3: turn in quest to Warden Ailin -> commits quest_completed (quest_milestone) and triggers G1!
	line = await talk("npc_gen_warden")
	if not check("turn_in_offer", "warden offers quest turn-in once objective is complete", line,
			line.get("responses", []).has("提交任务：药草委托")):
		return {}
	var v_before_turn := WorldRegistry.world_version
	await choose("提交任务")
	await close_dialogue()
	var turn_rec: Dictionary = WorldRegistry.observations.back() if not WorldRegistry.observations.is_empty() else {}
	var obs: Dictionary = turn_rec.get("observation", {})
	var s0: Dictionary = turn_rec.get("s0", {})
	var s1 := snapshot()
	artefacts["turn_in_s0"] = s0
	artefacts["turn_in_observation"] = obs
	artefacts["s1_snapshot"] = s1
	artefacts["s1_context"] = WorldRegistry.export_world_context().get("context", {})
	if not check("s0_s1_obs", "quest turn-in produces S0, quest_completed observation, rewards and quest_milestone S1",
			{"v_before": v_before_turn, "v_after": s1.world_version, "obs": obs, "cp": artefacts["s1_context"].get("checkpoint_type")},
			s0.get("state_stage") == WorldRegistry.STAGE_S0 and int(s0.get("world_version", 0)) == v_before_turn
			and obs.get("action_type") == "quest_completed"
			and artefacts["s1_context"].get("checkpoint_type") == "quest_milestone"
			and s1.get("state_stage") == WorldRegistry.STAGE_S1 and int(s1.get("world_version", 0)) == v_before_turn + 1
			and int(Globals.inventory.coins) == 3 and int(Globals.inventory.dynamic_items.get("item_gen_charm", 0)) == 1):
		return {}

	for i in 120:
		if not client.active.is_empty() or not completions.is_empty():
			break
		await ticks(1)
	if not check("automatic", "quest_completed automatically started G1 /v1/world/update checkpoint",
			{"active": client.active, "completions": completions.size()},
			not client.active.is_empty() or not completions.is_empty()):
		return {}
	if not client.active.is_empty():
		check("duplicate", "concurrent checkpoint suppressed while in flight", "CHECKPOINT_BUSY",
			(await client.generate()).get("code") == "CHECKPOINT_BUSY")
	if not await wait_completions(1):
		return {}
	var r: Dictionary = completions[0]
	artefacts["first_result"] = r
	if not check("s2", "Godot published and re-exported S2 after G1 update", r,
			r.get("ok", false) and r.get("s2_hash_verified", false) and WorldRegistry.world_version == int(s1.world_version) + 1):
		return {"variant": variant}
	var s2 := snapshot()
	artefacts["s2_snapshot"] = s2
	s2_pairs.append({"label": "quest_milestone_g1", "candidate": client.last_envelope.get("candidate_world"), "s2": s2})
	var replay := ContentRuntime.applier.apply(client.last_envelope)
	check("replay", "identical success envelope cannot commit or attach twice", replay,
		not replay.get("ok", false) and snapshot() == s2 and WorldRegistry.content_updates.size() == 2)

	var interaction := await _exercise_generated_content(r, s1)
	artefacts["interaction_evidence"] = interaction
	artefacts["demo_interactions"] = worker.interactions.duplicate(true) if worker else []
	check("generated_interaction", "player interacted with actual G1-generated/updated content in engine",
		interaction, bool(interaction.get("exercised", false)))
	await ticks(10)
	if worker and worker.single_checkpoint_only:
		check("single_checkpoint_guard", "post-S2 player interaction committed locally without triggering a second G1 request",
			{"completions": completions.size(), "active": client.active, "v": WorldRegistry.world_version},
			completions.size() == 1 and client.active.is_empty() and WorldRegistry.world_version > int(s2.world_version))
	artefacts["final_context"] = WorldRegistry.export_world_context().get("context", {})
	return {"variant": variant, "completions": completions}


func _exercise_generated_content(r: Dictionary, s1: Dictionary) -> Dictionary:
	var ch: Dictionary = r.get("changes", {})
	var defs: Dictionary = WorldRegistry.content_definitions
	var steps: Array = []
	var v_start := WorldRegistry.world_version

	# 1. Talk to any created/updated NPC, NPC with created/updated dialogue, or giver of a created quest in current region.
	var quest_givers := {}
	for qid in ch.get("quests", {}).get("created", []):
		var g := str(defs.get("quests", {}).get(qid, {}).get("giver_npc_id", ""))
		if g != "":
			quest_givers[g] = qid
	var candidate_npcs: Array = []
	for id in defs.get("npcs", {}):
		var npc: Dictionary = defs.npcs[id]
		var dlg_id := str(npc.get("active_dialogue_id", ""))
		if id in ch.get("npcs", {}).get("created", []) + ch.get("npcs", {}).get("updated", []) \
				or dlg_id in ch.get("dialogues", {}).get("created", []) + ch.get("dialogues", {}).get("updated", []) \
				or quest_givers.has(id):
			if is_instance_valid(npc_node(id)):
				candidate_npcs.append(id)
	candidate_npcs.sort()
	for npc_id in candidate_npcs:
		var line := await talk(npc_id)
		if line.is_empty():
			continue
		var picked := ""
		var responses: Array = line.get("responses", [])
		for resp in responses:
			if str(resp).begins_with("接受任务："):
				picked = str(resp)
				break
		if picked == "":
			for resp in responses:
				var t := str(resp)
				if t != "离开" and t != "告辞" and not t.begins_with("购买"):
					picked = t
					break
		if picked != "":
			await choose(picked)
		await close_dialogue()
		steps.append({"kind": "npc_dialogue", "npc_id": npc_id, "line": line, "picked_choice": picked,
			"world_version_after": WorldRegistry.world_version})
		break

	# 2. Traverse any newly added unlocked exit from the current region into a generated region.
	var cur_reg := WorldRegistry.current_region_id
	var s1_exits: Dictionary = s1.get("content_definitions", {}).get("regions", {}).get(cur_reg, {}).get("exits", {})
	var cur_exits: Dictionary = defs.get("regions", {}).get(cur_reg, {}).get("exits", {})
	for ex_id in cur_exits:
		if s1_exits.has(ex_id):
			continue
		var ex_node = ContentRuntime.nodes.get("exit:%s:%s" % [cur_reg, ex_id])
		if is_instance_valid(ex_node) and ContentRuntime.exit_unlocked(cur_reg, ex_id):
			place_player(ex_node.global_position)
			var entered := await wait_scene(DYNAMIC)
			steps.append({"kind": "region_transition", "exit_id": ex_id, "entered": entered,
				"current_region_id": WorldRegistry.current_region_id, "world_version_after": WorldRegistry.world_version})
			if entered:
				await _exercise_in_dynamic_region(ch, steps)
			break

	return {
		"exercised": not steps.is_empty() and (WorldRegistry.world_version > v_start or steps[0].get("line", {}).get("label_text", "") != ""),
		"steps": steps,
		"world_version_before": v_start,
		"world_version_after": WorldRegistry.world_version,
	}


func _exercise_in_dynamic_region(ch: Dictionary, steps: Array) -> void:
	# Engage & defeat any newly created encounter in the dynamic region, else talk to a local NPC.
	for enc_id in ch.get("encounters", {}).get("created", []):
		var enemies: Array = []
		for key in ContentRuntime.nodes:
			var n = ContentRuntime.nodes[key]
			if key.begins_with("enc:%s:" % enc_id) and is_instance_valid(n) and n.is_inside_tree() \
					and n.health and n.health.health_data.health > 0:
				enemies.append(n)
		if not enemies.is_empty():
			for e in enemies:
				place_player(e.global_position + Vector2(-40, 0))
				await ticks(2)
				for hit in 20:
					if not is_instance_valid(e) or e.is_queued_for_deletion() or e.health.health_data.health <= 0:
						break
					e.hurtbox.take_damage(5, e.global_position + Vector2.LEFT, 0)
					await ticks(6)
			await ticks(20)
			steps.append({"kind": "encounter_combat", "encounter_id": enc_id,
				"defeated": WorldRegistry.encounter_runtime.get(enc_id, {}).get("defeated", false),
				"world_version_after": WorldRegistry.world_version})
			return
	for npc_id in WorldRegistry.content_definitions.get("npcs", {}):
		if is_instance_valid(npc_node(npc_id)):
			var line := await talk(npc_id)
			if not line.is_empty():
				await close_dialogue()
				steps.append({"kind": "dynamic_region_npc", "npc_id": npc_id, "line": line,
					"world_version_after": WorldRegistry.world_version})
				return


func wait_completions(count: int) -> bool:
	var end := Time.get_ticks_msec() + 70000
	while completions.size() < count and Time.get_ticks_msec() < end:
		await ticks(1)
	return check("finished_%d" % count, "checkpoint signalled its terminal result", completions.size(), completions.size() >= count)
