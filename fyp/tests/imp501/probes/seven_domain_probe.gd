extends "res://fyp_probe_imp501/probe_base.gd"

# Gate E: the full two-cycle (three content updates) seven-domain chain.
# Cycle 1 (slice_v1): items, npcs, dialogues, quests.
# Cycle 2 (slice_v2): regions, encounters, world_events, plus updates to cycle-1 entities.
# Cycle 3 (slice_v3): incremental epilogue that keeps the live runtime.
# The player accepts the threat quest, enters the generated region, clears the
# encounter (world events fire), turns the quest in, returns, and talks through
# the epilogue. Every committed fact persists; client_timings_ms are recorded.

const GLADE := "region_gen_glade"
const ENC := "encounter_gen_glade_enc"
const THREAT := "quest_gen_threat_quest"
const HERB := "quest_gen_herb_quest"


func run() -> Dictionary:
	check("S00", "prologue reached through the main menu", scene_is(PROLOGUE), await start_from_menu())
	await move_and_sync({"x": 2, "y": 4})
	artefacts["s1_snapshot"] = snapshot()
	artefacts["s1_context"] = WorldRegistry.export_world_context().get("context", {})

	# --- Cycle 1 --------------------------------------------------------------
	var t0 := Time.get_ticks_msec()
	var r1 := await update("slice_v1.json")
	var cycle1_ms := Time.get_ticks_msec() - t0
	check("S01", "cycle 1 commits (items/npcs/dialogues/quests)", {"code": r1.get("code"), "timings": r1.get("client_timings_ms"), "ms": cycle1_ms},
		r1.get("ok", false) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2)
	artefacts["cycle1_timings_ms"] = r1.get("client_timings_ms", {})
	await talk("npc_gen_warden")
	await choose("接受任务")
	await close_dialogue()
	await talk("npc_gen_herbalist")
	await choose("守林人需要一株月光草。")
	await finish_balloons()
	await talk("npc_gen_warden")
	await choose("提交任务")
	await finish_balloons()
	check("S02", "herb quest completed with charm reward before cycle 2", {"quest": WorldRegistry.quest_runtime.get(HERB),
		"charm": Globals.inventory.dynamic_items.get("item_gen_charm")},
		WorldRegistry.quest_runtime.get(HERB, {}).get("state") == "completed" and int(Globals.inventory.dynamic_items.get("item_gen_charm", 0)) == 1)

	# --- Cycle 2 --------------------------------------------------------------
	t0 = Time.get_ticks_msec()
	var r2 := await update("slice_v2_seven_domains.json")
	var cycle2_ms := Time.get_ticks_msec() - t0
	check("S10", "cycle 2 commits all seven domains", {"code": r2.get("code"), "timings": r2.get("client_timings_ms"), "ms": cycle2_ms,
		"domains": r2.get("changes"), "conflicts": conflicts(r2)},
		r2.get("ok", false) and WorldRegistry.content_definitions.regions.has(GLADE)
		and WorldRegistry.content_definitions.encounters.has(ENC)
		and WorldRegistry.content_definitions.world_events.has("world_event_gen_glade_cleared")
		and WorldRegistry.content_definitions.quests.has(THREAT))
	artefacts["cycle2_timings_ms"] = r2.get("client_timings_ms", {})
	artefacts["s2_after_cycle2"] = snapshot()
	# Accept the threat quest from the updated warden dialogue.
	var line := await talk("npc_gen_warden")
	check("S11", "updated warden dialogue offers the threat quest", {"text": line.get("label_text"), "responses": line.get("responses")},
		str(line.get("label_text", "")).begins_with("谢谢你的月光草") and line.get("responses", []).has("接受任务：林间的威胁"))
	await choose("接受任务")
	await close_dialogue()
	check("S12", "threat quest accepted (prerequisite herb completed)", WorldRegistry.quest_runtime.get(THREAT),
		WorldRegistry.quest_runtime.get(THREAT, {}).get("state") == "in_progress")

	# Enter the glade, defeat the encounter, pick up loot, talk to the hunter.
	var exit_node = ContentRuntime.nodes.get("exit:reg_prologue:exit_sanctuary_to_glade")
	place_player(exit_node.global_position)
	check("S20", "player enters the generated region", WorldRegistry.current_region_id,
		await wait_scene(DYNAMIC) and WorldRegistry.current_region_id == GLADE)
	await _clear_encounter()
	check("S21", "encounter defeated; glade_cleared event fires in the same commit",
		{"er": WorldRegistry.encounter_runtime.get(ENC), "flag": WorldRegistry.world_flags.get("glade_safe"),
		 "evt": WorldRegistry.world_flags.get("__evt__world_event_gen_glade_cleared"),
		 "hunter_pending": WorldRegistry.world_flags.get("__evt__world_event_gen_hunter_return"),
		 "quest": WorldRegistry.quest_runtime.get(THREAT)},
		WorldRegistry.encounter_runtime.get(ENC, {}).get("defeated") == true
		and WorldRegistry.world_flags.get("glade_safe") == true
		and WorldRegistry.world_flags.get("__evt__world_event_gen_glade_cleared") == "fired"
		and str(WorldRegistry.world_flags.get("__evt__world_event_gen_hunter_return", "")).begins_with("pending:")
		and WorldRegistry.quest_runtime.get(THREAT, {}).get("completed_objectives", []).has("clear"))
	var gold_before_delay := int(Globals.inventory.coins)
	var loot = ContentRuntime.nodes.get("loot:%s:item_gen_moss" % ENC)
	if is_instance_valid(loot):
		place_player(loot.global_position + Vector2(0, 20))
		await ticks(3)
		loot.interaction.interact.emit()
		await ticks(5)
	check("S22", "moss loot collected once", Globals.inventory.dynamic_items.get("item_gen_moss"),
		int(Globals.inventory.dynamic_items.get("item_gen_moss", 0)) == 1)
	# The loot commit is the next world_version after defeat, so the delay-1 event is due.
	check("S23", "hunter_return delayed event fires on the next committed action after scheduling",
		{"evt": WorldRegistry.world_flags.get("__evt__world_event_gen_hunter_return"), "gold": Globals.inventory.coins, "before": gold_before_delay},
		WorldRegistry.world_flags.get("__evt__world_event_gen_hunter_return") == "fired"
		and int(Globals.inventory.coins) == gold_before_delay + 1)
	await talk("npc_gen_hunter")
	await choose("把月光草给你疗伤吧。")
	await finish_balloons()

	# Return and turn in the threat quest.
	place_player(ContentRuntime.nodes.get("exit:%s:exit_glade_to_sanctuary" % GLADE).global_position)
	check("S30", "return to the prologue", WorldRegistry.current_region_id,
		await wait_scene(PROLOGUE) and WorldRegistry.current_region_id == "reg_prologue")
	await finish_balloons()
	var gold_before_turnin := int(Globals.inventory.coins)
	line = await talk("npc_gen_warden")
	check("S31", "turn-in choice offered after the objective is done", line.get("responses"),
		line.get("responses", []).has("提交任务：林间的威胁"))
	await choose("提交任务")
	await finish_balloons()
	check("S32", "threat quest completed with gold reward in one transaction",
		{"quest": WorldRegistry.quest_runtime.get(THREAT), "gold": Globals.inventory.coins, "before": gold_before_turnin},
		WorldRegistry.quest_runtime.get(THREAT, {}).get("state") == "completed"
		and int(Globals.inventory.coins) == gold_before_turnin + 5)
	var gold_before_c3 := int(Globals.inventory.coins)
	var threat_before: Dictionary = WorldRegistry.quest_runtime.get(THREAT, {}).duplicate(true)
	var herb_before: Dictionary = WorldRegistry.quest_runtime.get(HERB, {}).duplicate(true)

	# --- Cycle 3 (epilogue, no runtime reset) --------------------------------
	t0 = Time.get_ticks_msec()
	var r3 := await update("slice_v3_epilogue.json")
	var cycle3_ms := Time.get_ticks_msec() - t0
	check("S40", "cycle 3 commits without resetting the live runtime",
		{"code": r3.get("code"), "timings": r3.get("client_timings_ms"), "ms": cycle3_ms,
		 "epilogue": WorldRegistry.world_flags.get("epilogue_ready"), "gold": Globals.inventory.coins,
		 "threat": WorldRegistry.quest_runtime.get(THREAT), "herb": WorldRegistry.quest_runtime.get(HERB),
		 "ops": r3.get("changes"), "conflicts": conflicts(r3)},
		r3.get("ok", false) and WorldRegistry.world_flags.get("epilogue_ready") == true
		and int(Globals.inventory.coins) == gold_before_c3
		and WorldRegistry.quest_runtime.get(THREAT, {}) == threat_before
		and WorldRegistry.quest_runtime.get(HERB, {}) == herb_before
		and r3.get("changes", {}).get("dialogues", {}).get("created", []).has("dialogue_gen_farewell"))
	artefacts["cycle3_timings_ms"] = r3.get("client_timings_ms", {})
	await move_and_sync({"x": 3, "y": 3})
	var r3b := await update("slice_v3_remove.json")
	check("S40b", "deactivated threat dialogue is removed (allowed_patch_ops.remove)",
		{"code": r3b.get("code"), "conflicts": conflicts(r3b), "has": WorldRegistry.content_definitions.dialogues.has("dialogue_gen_warden_talk")},
		r3b.get("ok", false) and not WorldRegistry.content_definitions.dialogues.has("dialogue_gen_warden_talk"))
	line = await talk("npc_gen_warden")
	check("S41", "epilogue farewell dialogue is what the player sees", {"text": line.get("label_text"), "responses": line.get("responses")},
		str(line.get("label_text", "")).begins_with("空地又安静了") and line.get("responses", []).has("收下木牌"))
	await choose("收下木牌")
	await finish_balloons()
	check("S42", "souvenir + remaining prefabs granted; heal/unlock/trigger applied; valley_quiet fires",
		{"souvenir": Globals.inventory.dynamic_items.get("item_gen_souvenir"),
		 "arrow": Globals.inventory.dynamic_items.get("item_gen_arrow"),
		 "spark": Globals.inventory.dynamic_items.get("item_gen_spark"),
		 "flag": WorldRegistry.world_flags.get("valley_quiet"),
		 "evt": WorldRegistry.world_flags.get("__evt__world_event_gen_quiet"),
		 "unlock": WorldRegistry.world_flags.get(EffectExecutor.exit_unlock_flag("reg_prologue", "exit_sanctuary_to_glade")),
		 "camp": WorldRegistry.encounter_runtime.get("encounter_gen_camp_enc")},
		int(Globals.inventory.dynamic_items.get("item_gen_souvenir", 0)) == 1
		and int(Globals.inventory.dynamic_items.get("item_gen_arrow", 0)) == 1
		and int(Globals.inventory.dynamic_items.get("item_gen_spark", 0)) == 1
		and WorldRegistry.world_flags.get("valley_quiet") == true
		and WorldRegistry.world_flags.get("__evt__world_event_gen_quiet") == "fired"
		and WorldRegistry.world_flags.get(EffectExecutor.exit_unlock_flag("reg_prologue", "exit_sanctuary_to_glade")) == true
		and WorldRegistry.encounter_runtime.get("encounter_gen_camp_enc", {}).get("engaged") == true)

	# Persistence: re-enter the glade; defeated glade_enc stays gone; camp_enc may spawn from trigger.
	place_player(ContentRuntime.nodes.get("exit:reg_prologue:exit_sanctuary_to_glade").global_position)
	var reentered := await wait_scene(DYNAMIC)
	check("S50", "glade re-entry keeps the defeated state and updated description",
		{"ok": reentered, "glade_enemies": _enemies().size(), "desc": WorldRegistry.content_definitions.regions[GLADE].description,
		 "moss_desc": WorldRegistry.content_definitions.items.item_gen_moss.description},
		reentered and WorldRegistry.current_region_id == GLADE and _enemies().is_empty()
		and str(WorldRegistry.content_definitions.regions[GLADE].description).begins_with("尖刺怪已被清除")
		and str(WorldRegistry.content_definitions.items.item_gen_moss.description).begins_with("幽光苔藓，取自"))

	var ctx := WorldRegistry.export_world_context("quest_milestone")
	check("S60", "final WorldContext export after the two-cycle chain", ctx.get("error", ""), ctx.get("ok", false))
	artefacts["final_snapshot"] = snapshot()
	artefacts["final_context"] = ctx.get("context", {})
	artefacts["client_timings_ms"] = {
		"cycle1": artefacts.get("cycle1_timings_ms", {}),
		"cycle2": artefacts.get("cycle2_timings_ms", {}),
		"cycle3": artefacts.get("cycle3_timings_ms", {}),
		"wall_ms": {"cycle1": cycle1_ms, "cycle2": cycle2_ms, "cycle3": cycle3_ms},
	}
	artefacts["seven_domains_touched"] = {
		"regions": WorldRegistry.content_definitions.regions.keys(),
		"npcs": WorldRegistry.content_definitions.npcs.keys(),
		"items": WorldRegistry.content_definitions.items.keys(),
		"dialogues": WorldRegistry.content_definitions.dialogues.keys(),
		"quests": WorldRegistry.content_definitions.quests.keys(),
		"encounters": WorldRegistry.content_definitions.encounters.keys(),
		"world_events": WorldRegistry.content_definitions.world_events.keys(),
	}
	return {}


func _clear_encounter() -> void:
	var enemies := _enemies()
	for e in enemies:
		place_player(e.global_position + Vector2(-40, 0))
		await ticks(2)
		e.hurtbox.take_damage(1, e.global_position + Vector2.LEFT, 0)
		await ticks(6)
	for e in enemies:
		if is_instance_valid(e):
			e.hurtbox.take_damage(1, e.global_position + Vector2.LEFT, 0)
			await ticks(30)
	await ticks(30)


func _enemies() -> Array:
	var out := []
	for key in ContentRuntime.nodes:
		var n = ContentRuntime.nodes[key]
		if key.begins_with("enc:%s:" % ENC) and is_instance_valid(n) and n.is_inside_tree() and not n.is_queued_for_deletion() \
				and n.health.health_data.health > 0:
			out.append(n)
	return out
