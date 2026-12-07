extends "res://fyp_probe_imp702/goal_probe_base.gd"

# Real Single-Agent adventure session, dry run (U-29). The backend runs FYP_G1_MODE=real with
# FYP_G1_SESSION_MODE=adventure and a 2-call session cap, but without FYP_LLM_REAL_CALLS=1 or
# an API key: the real ModelClient blocks before sending, so the whole chain (Godot policy,
# admission, per-call budget, audit, session ledger, 429 refusal, policy stop) runs with zero
# upstream calls. Run with --fyp-dev-hotkey=1.

func rows_since(n: int) -> Array:
	return policy().results.slice(n)


## A failed generation leaves the same S1 served; a new committed (non-trigger) action is needed
## before the next manual checkpoint.
func next_checkpoint() -> Array:
	var v := WorldRegistry.world_version
	await ticks(90)  # past the hurtbox invulnerability window
	Globals.player.hurtbox.take_damage(1, Globals.player.global_position + Vector2.LEFT, 0)
	await wait_policy_idle()
	if WorldRegistry.world_version == v:
		return [{"code": "NO_NEW_COMMIT"}]
	var n := policy().results.size()
	policy().request_manual()
	await wait_policy_idle()
	return rows_since(n)


func run() -> Dictionary:
	var cfg := policy().config()
	check("AD00", "goal profile, real backend mode, adventure session mode", cfg,
		policy().active() and cfg.session_mode == "adventure" and cfg.manual_hotkey == true)
	var started := await start_goal_game()
	var defs_s0: String = CanonicalHash.plain_json(WorldRegistry.content_definitions).text
	await play_opening()
	await wait_policy_idle()
	var first: Dictionary = policy().results[0] if not policy().results.is_empty() else {}
	check("AD01", "opening checkpoint is admitted; the unauthorised real client sends nothing and S1 stays", first,
		started and policy().results.size() == 1 and not first.get("ok", true) and first.code == "UPSTREAM_LLM_ERROR"
		and WorldRegistry.committed_stage() == WorldRegistry.STAGE_S1
		and CanonicalHash.plain_json(WorldRegistry.content_definitions).text == defs_s0)

	var second := await next_checkpoint()
	check("AD02", "a second checkpoint in the same session is admitted (multi-round, not one-shot)",
		second.map(func(r): return r.code), second.size() == 1 and second[0].code == "UPSTREAM_LLM_ERROR")

	var third := await next_checkpoint()
	var refused: Dictionary = third[0] if not third.is_empty() else {}
	check("AD03", "the third checkpoint exceeds the 2-call session cap: HTTP 429 SESSION_BUDGET_EXHAUSTED, policy stops",
		refused, third.size() == 1 and refused.code == "HTTP_429" and str(refused.get("detail", "")).contains("SESSION_BUDGET_EXHAUSTED")
		and policy().budget_exhausted and telemetry_events().any(func(e): return e.event == "generation_budget_exhausted"))

	var n_events := telemetry_events().size()
	var fourth := await next_checkpoint()
	var skipped := telemetry_events().slice(n_events).filter(func(e): return e.event == "checkpoint_skipped")
	check("AD04", "after exhaustion no request is sent; eligible checkpoints are logged as skipped", {"rows": fourth.size(),
		"skipped": skipped.map(func(e): return e.data)}, fourth.is_empty() and not skipped.is_empty())

	var moved := await move_and_sync({"x": 3, "y": 5})
	check("AD05", "play continues on the committed world (no hidden content, controls unlocked)", {"moved": moved.get("ok", false),
		"stage": WorldRegistry.committed_stage(), "orbs": ContentRuntime.goal.collected().size()},
		moved.get("ok", false) and CanonicalHash.plain_json(WorldRegistry.content_definitions).text == defs_s0
		and ContentRuntime.goal.collected().is_empty() and not ContentRuntime.goal.achieved())
	save_final_state()
	artefacts["policy_results"] = policy().results.duplicate(true)
	artefacts["telemetry"] = telemetry_events()
	return {"generations": policy().results.size(), "budget_exhausted": policy().budget_exhausted}
