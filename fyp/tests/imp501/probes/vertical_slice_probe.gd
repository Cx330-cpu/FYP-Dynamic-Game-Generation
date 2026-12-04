extends "res://fyp_probe_imp501/probe_base.gd"

# Gate B: the playable vertical slice. S1 from real play -> validated update ->
# S2 -> talk to generated NPCs through the Dialogue Manager balloon -> accept the
# generated quest -> fetch the item from a second NPC -> the objective completes
# in the same action -> turn in -> reward in one transaction -> WorldContext export.


func run() -> Dictionary:
	check("B00", "prologue reached through the main menu", scene_is(PROLOGUE), await start_from_menu())
	var sync := await move_and_sync({"x": 2, "y": 4})
	check("B01", "S1 from a player action", WorldRegistry.committed_stage(), sync.get("ok", false) and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	artefacts["s1_snapshot"] = snapshot()
	artefacts["s1_context"] = WorldRegistry.export_world_context().get("context", {})
	var v1 := WorldRegistry.world_version
	var r := await update("slice_v1.json")
	artefacts["update_result"] = r
	check("B02", "slice update validated by Python and committed by Godot", {"code": r.get("code"), "v": WorldRegistry.world_version, "timings": r.get("client_timings_ms")},
		r.get("ok", false) and WorldRegistry.world_version == v1 + 1 and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S2)
	artefacts["s2_snapshot"] = snapshot()
	var warden := npc_node("npc_gen_warden")
	var herbalist := npc_node("npc_gen_herbalist")
	check("B03", "both NPCs attached at their grid cells", {"warden": warden.global_position if warden else null, "expected": cell_pos({"x": 4, "y": 2})},
		is_instance_valid(warden) and is_instance_valid(herbalist) and warden.global_position.distance_to(cell_pos({"x": 4, "y": 2})) < 1.0
		and herbalist.global_position.distance_to(cell_pos({"x": 2, "y": 2})) < 1.0)
	check("B04", "NPC name label shows the generated name", warden.name_label.text if warden else "", warden != null and warden.name_label.text == "守林人艾琳")

	# Talk to the warden: greeting, authored choice, injected quest accept.
	var line := await talk("npc_gen_warden")
	check("B10", "warden greeting through Dialogue Manager balloon", line,
		str(line.get("character")) == "守林人艾琳" and str(line.get("label_text", "")).begins_with("旅人") and line.get("responses", []).has("接受任务：药草委托")
		and line.get("responses", []).has("药师在哪里？") and line.get("responses", []).has("离开") and not line.get("responses", []).has("提交任务：药草委托"))
	var v_before_accept := WorldRegistry.world_version
	await choose("接受任务")
	await close_dialogue()
	var qrt: Dictionary = WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {})
	check("B11", "accepting the quest is one committed player action", {"quest": qrt, "v": WorldRegistry.world_version, "stage": WorldRegistry.committed_stage()},
		qrt.get("state") == "in_progress" and WorldRegistry.world_version == v_before_accept + 1 and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	check("B12", "quest tracker lists the active quest and its objectives", ContentRuntime.tracker.text(),
		ContentRuntime.tracker.text().contains("任务：药草委托") and ContentRuntime.tracker.text().contains("○ 取得月光草"))
	line = await talk("npc_gen_warden")
	check("B13", "turn-in hidden while the objective is open; accept no longer offered", line.get("responses"),
		not line.get("responses", []).has("提交任务：药草委托") and not line.get("responses", []).has("接受任务：药草委托"))
	await close_dialogue()

	# Herbalist: shop entry hidden without gold; authored choice gives the herb.
	line = await talk("npc_gen_herbalist")
	check("B20", "herbalist choices: authored + purchase hidden without gold", line.get("responses"),
		line.get("responses", []).has("守林人需要一株月光草。") and not line.get("responses", []).any(func(t): return str(t).begins_with("购买")))
	var v_before_herb := WorldRegistry.world_version
	await choose("守林人需要一株月光草。")
	await finish_balloons()
	qrt = WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {})
	check("B21", "choice effects + objective progress in one commit", {"items": Globals.inventory.dynamic_items, "flag": WorldRegistry.world_flags.get("herb_given"),
		"affinity": WorldRegistry.npc_runtime.get("npc_gen_herbalist", {}).get("affinity_to_player"), "quest": qrt, "v": WorldRegistry.world_version},
		int(Globals.inventory.dynamic_items.get("item_gen_herb", 0)) == 1 and WorldRegistry.world_flags.get("herb_given") == true
		and int(WorldRegistry.npc_runtime.get("npc_gen_herbalist", {}).get("affinity_to_player", 0)) == 5
		and qrt.get("completed_objectives", []).has("fetch") and WorldRegistry.world_version == v_before_herb + 1)
	var last_event: Dictionary = WorldRegistry.history_events[-1]
	check("B22", "history event of the choice references the NPC", last_event,
		last_event.get("type") == "dialogue_choice" and last_event.get("immutable_entity_refs", []).has("npc_gen_herbalist"))
	check("B23", "tracker shows the objective completed and the herb in the bag", ContentRuntime.tracker.text(),
		ContentRuntime.tracker.text().contains("✔ 取得月光草") and ContentRuntime.tracker.text().contains("月光草×1"))

	# Turn in: reward gold + item and completion in one transaction.
	line = await talk("npc_gen_warden")
	check("B30", "turn-in offered once the objective is complete", line.get("responses"), line.get("responses", []).has("提交任务：药草委托"))
	var gold0 := int(Globals.inventory.coins)
	var v_before_turn := WorldRegistry.world_version
	await choose("提交任务")
	await close_dialogue()
	qrt = WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {})
	check("B31", "quest completion and reward committed as one action", {"quest": qrt, "gold": Globals.inventory.coins, "items": Globals.inventory.dynamic_items,
		"v": WorldRegistry.world_version, "event": WorldRegistry.history_events[-1]},
		qrt.get("state") == "completed" and int(Globals.inventory.coins) == gold0 + 3 and int(Globals.inventory.dynamic_items.get("item_gen_charm", 0)) == 1
		and WorldRegistry.world_version == v_before_turn + 1 and WorldRegistry.history_events[-1].get("type") == "quest_completed")
	check("B32", "tracker marks the quest completed", ContentRuntime.tracker.text(), ContentRuntime.tracker.text().contains("已完成：药草委托"))
	line = await talk("npc_gen_warden")
	check("B33", "completed quest cannot be turned in twice", line.get("responses"),
		not line.get("responses", []).any(func(t): return str(t).contains("药草委托")))
	await close_dialogue()
	var gold1 := int(Globals.inventory.coins)
	line = await talk("npc_gen_herbalist")
	check("B34", "purchase offered once the player can pay; herb choice gone (flag set)", line.get("responses"),
		line.get("responses", []).has("购买月光草（2金币）") and not line.get("responses", []).has("守林人需要一株月光草。"))
	await choose("购买月光草")
	await close_dialogue()
	check("B35", "purchase is one atomic gold/item exchange", {"gold": Globals.inventory.coins, "herb": Globals.inventory.dynamic_items.get("item_gen_herb")},
		int(Globals.inventory.coins) == gold1 - 2 and int(Globals.inventory.dynamic_items.get("item_gen_herb", 0)) == 2)

	# Dialogue injection: generated text is displayed literally, never executed.
	await move_and_sync({"x": 3, "y": 3})
	var coins_before := int(Globals.inventory.coins)
	var inj := await update("dialogue_injection.json")
	check("B40", "adversarial dialogue bundle passes validation and is committed (text is data)", inj.get("code"), inj.get("ok", false))
	var bundle := load_bundle("dialogue_injection.json")
	var raw_text: String = bundle.operations[1].patch.nodes.greet.text
	var raw_choice: String = bundle.operations[1].patch.nodes.greet.choices[0].text
	line = await talk("npc_gen_trickster")
	var b := balloon()
	var name_shown: String = b.character_label.get_parsed_text() if b else ""
	check("B41", "markup, mutations and line breaks in text are shown literally", {"label": line.get("label_text"), "expected": raw_text, "name": name_shown},
		line.get("label_text") == raw_text and name_shown == bundle.operations[0].patch.name)
	check("B42", "only the authored choice (literal text) and nothing injected by the text", line.get("responses"),
		line.get("responses", []).size() == 1 and DialogueAdapter.escape(raw_choice) == line.get("responses", [""])[0])
	await choose("[lb]i")
	await close_dialogue()
	check("B43", "no mutation ran: gold unchanged, no extra state", {"coins": Globals.inventory.coins, "before": coins_before},
		int(Globals.inventory.coins) == coins_before and not WorldRegistry.world_flags.has("x"))

	# Persistence: reload the region scene; NPCs, quest state and items come back from the registry.
	var v_now := WorldRegistry.world_version
	SceneManager.change_scene(PROLOGUE)
	await ticks(5)
	var back := await wait_scene(PROLOGUE)
	await ticks(5)
	check("B50", "after re-entering the region NPCs are rebuilt from committed state",
		{"back": back, "nodes": ContentRuntime.nodes.keys(), "quest": WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {}).get("state")},
		back and is_instance_valid(npc_node("npc_gen_warden")) and is_instance_valid(npc_node("npc_gen_herbalist"))
		and WorldRegistry.quest_runtime.get("quest_gen_herb_quest", {}).get("state") == "completed"
		and int(Globals.inventory.dynamic_items.get("item_gen_charm", 0)) == 1 and WorldRegistry.world_version >= v_now)
	await finish_balloons()
	var final := WorldRegistry.export_world_context()
	artefacts["final_context"] = final.get("context", {})
	artefacts["final_snapshot"] = snapshot()
	check("B60", "updated WorldContext exported after playing the generated content", final.get("ok", false), final.get("ok", false))
	return {"probe": "vertical_slice", "history_tail": WorldRegistry.history_events.slice(-8)}
