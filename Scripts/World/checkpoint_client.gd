class_name CheckpointClient extends Node

## Godot side of one content-update checkpoint (05_godot_backend_protocol.md):
##   soft-lock the player -> make sure the committed state is a post-action S1 (a
##   "checkpoint_sync" action records the current position when the live runtime has
##   moved) -> export WorldContext -> POST /v1/validate -> AtomicPatchApplier
##   begin/commit (CAS against the live registry) -> unlock.
## The response is read with CanonicalHash.parse_json (int64-preserving); Godot's
## built-in JSON parser is not used on the exchange path. No API key is involved:
## /v1/validate is deterministic and calls no LLM.

const DEFAULT_URL := "http://127.0.0.1:8765"
const TIMEOUT_S := 30.0

var base_url := DEFAULT_URL
var last_request_bytes := 0
var last_response_bytes := 0
var last_envelope: Dictionary = {}


## bundle: ContentUpdateBundle without a trusted base. In IMP-501 every bundle is a
## MANUAL_TEST_BUNDLE; this client stands in for the generator and fills
## base_world_version / base_state_hash from the exported S1 unless keep_base is set.
func run_update(bundle: Dictionary, provenance: Dictionary, keep_base: bool = false) -> Dictionary:
	var t0 := Time.get_ticks_usec()
	var timings := {}
	var locked := _lock(true)
	var res := await _run(bundle, provenance, keep_base, timings)
	if locked:
		_lock(false)
	timings["total_ms"] = (Time.get_ticks_usec() - t0) / 1000.0
	res["client_timings_ms"] = timings
	return res


func _run(bundle: Dictionary, provenance: Dictionary, keep_base: bool, timings: Dictionary) -> Dictionary:
	if WorldRegistry.has_pending():
		return {"ok": false, "code": "TRANSACTION_IN_PROGRESS", "stage": "checkpoint"}
	if not ContentRuntime.applier.active_ticket().is_empty():
		return {"ok": false, "code": "APPLIER_BUSY", "stage": "checkpoint"}
	var t := Time.get_ticks_usec()
	if not WorldRegistry.live_matches_committed():
		var txn := WorldRegistry.begin_action("checkpoint_sync", [])
		WorldRegistry.commit_action(txn, "检查点：记录玩家当前状态")
	if WorldRegistry.committed_stage() != WorldRegistry.STAGE_S1:
		return {"ok": false, "code": "BASE_NOT_S1", "stage": "checkpoint",
			"errors": ["committed stage is %s; a player action must happen before the next update" % WorldRegistry.committed_stage()]}
	var ctx := WorldRegistry.export_world_context()
	if not ctx.ok:
		return {"ok": false, "code": ctx.error, "stage": "export"}
	var b := bundle.duplicate(true)
	if not keep_base:
		b["base_world_version"] = ctx.context.world_snapshot.world_version
		b["base_state_hash"] = ctx.context.world_snapshot.state_hash
	var body := CanonicalHash.plain_json({"world_context": ctx.context, "bundle": b, "provenance": provenance})
	timings["export_ms"] = (Time.get_ticks_usec() - t) / 1000.0
	if not body.ok:
		return {"ok": false, "code": "EXPORT_ENCODE_ERROR", "stage": "export", "errors": [body.error]}
	t = Time.get_ticks_usec()
	var http := await post_json("/v1/validate", body.text)
	timings["http_ms"] = (Time.get_ticks_usec() - t) / 1000.0
	if not http.ok:
		return {"ok": false, "code": http.code, "stage": "http", "errors": [http.get("detail", "")]}
	var envelope: Dictionary = http.value
	last_envelope = envelope
	t = Time.get_ticks_usec()
	var begin := ContentRuntime.applier.begin(envelope)
	if not begin.ok:
		begin["envelope_status"] = envelope.get("status")
		begin["report"] = envelope.get("validation_report")
		begin["python_stages"] = envelope.get("stages")
		begin["input_errors"] = envelope.get("input_errors")
		return begin
	var commit := ContentRuntime.applier.commit(begin.ticket)
	timings["apply_ms"] = (Time.get_ticks_usec() - t) / 1000.0
	commit["envelope_status"] = envelope.get("status")
	commit["report_id"] = envelope.get("validation_report", {}).get("report_id", "")
	return commit


## POST with a timeout; the body is parsed with the int64-preserving reader.
func post_json(path: String, text: String) -> Dictionary:
	return await exchange(path, text, HTTPClient.METHOD_POST, TIMEOUT_S)


func exchange(path: String, text: String, method: int, timeout: float) -> Dictionary:
	var req := HTTPRequest.new()
	req.timeout = timeout
	req.use_threads = false
	add_child(req)
	last_request_bytes = text.to_utf8_buffer().size()
	var err := req.request(base_url + path, PackedStringArray(["Content-Type: application/json"]), method, text)
	if err != OK:
		req.queue_free()
		return {"ok": false, "code": "HTTP_REQUEST_FAILED", "detail": error_string(err)}
	var out: Array = await req.request_completed
	req.queue_free()
	var result: int = out[0]
	var status: int = out[1]
	var raw: PackedByteArray = out[3]
	last_response_bytes = raw.size()
	if result != HTTPRequest.RESULT_SUCCESS:
		return {"ok": false, "code": "HTTP_TRANSPORT_ERROR", "detail": "result %d" % result}
	var parsed := CanonicalHash.parse_json(raw.get_string_from_utf8())
	if not parsed.ok:
		return {"ok": false, "code": "HTTP_RESPONSE_NOT_JSON", "detail": str(parsed.error)}
	if status not in [200, 202]:
		return {"ok": false, "code": "HTTP_%d" % status, "detail": str(parsed.value)}
	return {"ok": true, "value": parsed.value, "status": status}


func _lock(on: bool) -> bool:
	var p = Globals.player
	if not is_instance_valid(p) or not p.is_inside_tree():
		return false
	if on:
		p.lock_controls()
	else:
		p.unlock_controls()
	return true
