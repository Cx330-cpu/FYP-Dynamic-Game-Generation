extends "res://fyp_probe_imp702/orb_objective_probe.gd"

# Researcher status HUD (Scripts/UI/agent_status_hud.gd), run with --fyp-agent-hud=1 against the
# Gate C replay fixture: the opening is committed, the forged inventory write is rejected.
# The HUD must show the generating state, the proposed operations, the commit, and the
# rejection with its Validator reason, and must not change the world. In a windowed run it
# saves a screenshot after each result.


func hud() -> AgentStatusHud:
	return policy().get_node_or_null("AgentStatusHud") as AgentStatusHud


func shot(tag: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	await ticks(3)
	var img := get_viewport().get_texture().get_image()
	img.save_png(str(args.get("out", "user://")).path_join("agent_hud_%s.png" % tag))


func run() -> Dictionary:
	var started := await start_goal_game()
	check("AH00", "HUD exists only because --fyp-agent-hud=1 was given", hud() != null, started and hud() != null)
	if hud() == null:
		return {}
	var seen := {"generating": false}
	policy().generation_opened.connect(func(_r):
		await get_tree().process_frame
		seen.generating = seen.generating or hud().text().contains("正在生成世界更新"))
	await play_opening()
	await wait_policy_idle()
	await ticks(2)
	var t1 := hud().text()
	check("AH01", "opening: generating state shown, then the commit with its proposed operations",
		{"text": t1, "generating_seen": seen.generating},
		seen.generating and t1.contains("已通过校验并提交") and t1.contains("新建NPC " + TRIAL) and t1.contains("意图："))
	await shot("committed")

	var version := WorldRegistry.world_version
	await choose_trial("我宣布")
	await ticks(2)
	var t2 := hud().text()
	check("AH02", "forged write: rejection, Validator reason and the proposed operations are shown",
		{"text": t2, "result": last_result()},
		last_result().get("code", "") == "REJECTED_KEEP_S1" and t2.contains("被 Validator 拒绝") and t2.contains("拒绝原因：")
		and t2.contains("提议了") and t2.contains("历史："))
	check("AH03", "the HUD reads state only: the rejected update is not in the world",
		{"world_version": WorldRegistry.world_version, "before": version, "earth": inventory().get("item_orb_earth", 0)},
		int(inventory().get("item_orb_earth", 0)) == 0 and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1)
	await shot("rejected")
	return {}
