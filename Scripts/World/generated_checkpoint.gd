class_name GeneratedCheckpoint extends CheckpointClient

## The request owns a particular observation within this engine run and reset generation.
## The caller coordinates the input lock. The applier checks the live state before publishing.
signal generation_finished(result: Dictionary)
signal generation_started(request_id: String)

var run_id := Crypto.new().generate_random_bytes(12).hex_encode()
var active: Dictionary = {}
var last_result: Dictionary = {}
## Backend audit label of the last finished job (REAL_MODEL_OUTPUT, MOCK_PLAYTEST_OUTPUT,
## or a replay source label); descriptive only, never used to accept a response.
var last_generation_source: Dictionary = {}
var _request_sequence := 0


func _ready() -> void:
	WorldRegistry.committed.connect(_on_commit)
	WorldRegistry.experiment_reset_done.connect(func(_generation): invalidate("RESET"))
	WorldRegistry.content_published.connect(_on_commit)


func _on_commit(version: int) -> void:
	if not active.is_empty() and version != active.version:
		invalidate("STALE_WORLD_REJECTED")


func invalidate(reason: String) -> void:
	if active.is_empty():
		return
	var job := active
	active = {}
	job.invalidated = reason
	_cancel_remote(job)
	job.result = _finish(job, {"ok": false, "code": reason})


func _cancel_remote(job: Dictionary) -> void:
	if is_inside_tree():
		await exchange(job.cancel_url, "", HTTPClient.METHOD_POST, 5.0)


func _finish(job: Dictionary, result: Dictionary) -> Dictionary:
	result.generation_source = job.get("source", {})
	result.model_usage = job.get("usage", {})
	result.attempt = job.attempt
	result.observation_id = job.observation_id
	last_generation_source = result.generation_source
	result.request_id = job.id
	result.run_id = run_id
	result.generation = job.generation
	result.base_world_version = job.version
	result.base_state_hash = job.hash
	result.client_ms = Time.get_ticks_msec() - job.start
	last_result = result
	generation_finished.emit(result)
	return result


func generate(purpose: String = "", attempt: int = 0) -> Dictionary:
	if not active.is_empty():
		return {"ok": false, "code": "CHECKPOINT_BUSY"}
	if WorldRegistry.committed_stage() != WorldRegistry.STAGE_S1 or WorldRegistry.has_pending():
		return {"ok": false, "code": "BASE_NOT_S1"}
	var exported_context := WorldRegistry.export_world_context()
	if not exported_context.ok:
		return {"ok": false, "code": exported_context.error}
	var context: Dictionary = exported_context.context
	var id := "%s_g%d_%s" % [run_id, WorldRegistry.generation, context.request_id]
	if purpose != "":
		_request_sequence += 1
		id += "_a%d_r%d" % [attempt, _request_sequence]
	context.request_id = id
	var body := CanonicalHash.plain_json(context)
	if not body.ok:
		return {"ok": false, "code": "EXPORT_ENCODE_ERROR"}
	var path := "/v1/world/update/" + id
	var receipt := "?receipt=" + CanonicalHash.sha256_hex(body.text.to_utf8_buffer())
	var job := {"id": id, "generation": WorldRegistry.generation, "version": WorldRegistry.world_version,
		"hash": context.world_snapshot.state_hash, "start": Time.get_ticks_msec(), "invalidated": "",
		"poll_url": path + receipt, "cancel_url": path + "/cancel" + receipt,
		"purpose": purpose, "attempt": attempt, "observation_id": context.player_observation.observation_id}
	active = job
	generation_started.emit(id)
	var response := await exchange("/v1/world/update", body.text, HTTPClient.METHOD_POST, 5.0)
	if job.invalidated != "":
		# POST may have reached the server after our first cancellation.
		if response.ok:
			_cancel_remote(job)
		return job.result
	var result := await _poll(job, response)
	if job.invalidated != "":
		return job.result
	active = {}
	var proposal = result.get("proposal")
	if result.has("envelope"):
		var env: Dictionary = result.envelope
		last_envelope = env
		result = ContentRuntime.applier.apply(env, purpose)
		result.proposal = proposal
		if result.ok:
			var exported := WorldRegistry.export_world_snapshot()
			result.s2_hash_verified = exported.ok and exported.snapshot.state_hash == result.state_hash and CanonicalHash.verify_world_state_hash(exported.snapshot)
			result.source = env.provenance.label
			if not result.s2_hash_verified:
				result.ok = false
				result.code = "S2_HASH_MISMATCH"
	elif result.get("cancel", false):
		_cancel_remote(job)
	return _finish(job, result)


func _poll(job: Dictionary, response: Dictionary) -> Dictionary:
	var retries := 0
	var deadline: int = job.start + 65000
	while job.invalidated == "":
		if Time.get_ticks_msec() >= deadline:
			return {"ok": false, "code": "CHECKPOINT_TIMEOUT", "cancel": true}
		if not response.ok:
			return {"ok": false, "code": response.code, "detail": response.get("detail", ""), "cancel": true}
		var value = response.value
		if not value is Dictionary or value.get("request_id") != job.id or value.get("poll_url") != job.poll_url:
			return {"ok": false, "code": "RESPONSE_BINDING_MISMATCH", "cancel": true}
		if value.get("status") != "running":
			var env = value.get("envelope")
			job.source = value.get("generation_source") if value.get("generation_source") is Dictionary else {}
			job.usage = value.get("model_usage", {})
			# Display only (status HUD); acceptance below depends on the envelope alone.
			var proposal = value.get("proposal_summary") if value.get("proposal_summary") is Dictionary else {}
			if value.get("status") != "completed" or value.get("termination_status") != "VALIDATED_UPDATE":
				return {"ok": false, "code": value.get("termination_status"), "report": value.get("validation_report"),
					"proposal": proposal}
			if not env is Dictionary or env.get("endpoint") != "/v1/world/update" or not env.get("overall_valid") \
					or env.get("provenance", {}).get("label") not in ["MOCK_MODEL_CALL", "REAL_MODEL_CALL"] \
					or env.provenance.get("request_id") != job.id or env.get("bundle", {}).get("request_id") != job.id \
					or env.get("base_world_version") != job.version or env.get("base_state_hash") != job.hash \
					or job.generation != WorldRegistry.generation:
				return {"ok": false, "code": "RESPONSE_BINDING_MISMATCH"}
			var expected_architecture := "G4" if OS.get_environment("FYP_GENERATION_ARCHITECTURE") == "G4" else "G1"
			if expected_architecture == "G4" and env.provenance.get("architecture") != expected_architecture:
				return {"ok": false, "code": "GENERATION_SOURCE_MISMATCH"}
			if ContentRuntime.adventure_start.real_session() and (env.provenance.label != "REAL_MODEL_CALL" \
					or job.source.get("label") != "REAL_MODEL_OUTPUT" or env.provenance.get("architecture") != expected_architecture):
				return {"ok": false, "code": "GENERATION_SOURCE_MISMATCH"}
			return {"envelope": env, "proposal": proposal}
		deadline = job.start + int((float(value.total_update_timeout_sec) + 5.0) * 1000)
		while true:
			await get_tree().create_timer(0.12, true, false, true).timeout
			if job.invalidated != "":
				return {"ok": false, "code": job.invalidated}
			var remaining := (deadline - Time.get_ticks_msec()) / 1000.0
			if remaining <= 0:
				return {"ok": false, "code": "CHECKPOINT_TIMEOUT", "cancel": true}
			response = await exchange(job.poll_url, "", HTTPClient.METHOD_GET, minf(5.0, remaining))
			if response.ok or response.code not in ["HTTP_TRANSPORT_ERROR", "HTTP_REQUEST_FAILED"] or retries >= 2:
				break
			retries += 1
	return {"ok": false, "code": job.invalidated}
