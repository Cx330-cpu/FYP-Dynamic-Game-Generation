class_name AtomicPatchApplier extends RefCounted

## Applies a validated ContentUpdateBundle to the running game atomically
## (05_godot_backend_protocol.md §6: Preflight, Staging, Reference Resolution,
## Runtime Compatibility Check, Commit, Failure Recovery).
##
## Input is the /v1/validate envelope produced by the Python Shared Validator. Godot
## never trusts it blindly: it re-checks the bindings (bundle digest, capability
## digest, report base hash), re-projects the bundle onto its own S1 with
## PatchSemantics and requires the identical candidate (plain JSON and canonical
## hash), resolves every reference, and stages runtime objects off-tree before
## anything live changes. commit() repeats the compare-and-set against the live
## registry in the same call stack as the publish; there is no await between the
## final check and the swap. Any failure leaves S1 and the scene untouched; a fault
## after the swap restores the saved registry state and the previous nodes.

const SUPPORTED_PATCH_OPS := ["create", "update", "deactivate", "remove", "noop"]
const STAGES := ["preflight", "staging", "reference_resolution", "runtime_compatibility", "commit", "failure_recovery"]
const RESERVED_FLAG_PREFIX := "__"
## Runtime adjustment roots the runtime can realise (EngineCapabilities has no field
## for this; recorded as a capability-representation gap in the issue register).
const ADJUSTABLE_RUNTIME_ROOTS := ["npc_runtime", "world_flags", "faction_affinity"]

## Test-only fault injection for rollback probes: "after_registry_swap" or
## "after_node_attach". It can only make a commit fail, never make one succeed.
static var test_fault := ""

var _registry: Node
var _runtime: Node
var _ticket_seq := 0
var _active: Dictionary = {}
var log: Array = []


func _init(registry: Node, runtime: Node) -> void:
	_registry = registry
	_runtime = runtime


func cancel_all(reason: String) -> void:
	if not _active.is_empty():
		_recover(_active, "TICKET_CANCELLED", reason)
	_active = {}


func active_ticket() -> Dictionary:
	return _active


## Preflight + staging + reference resolution + runtime compatibility.
## Returns {"ok", "ticket", "status", "code", "stage", "errors"}.
func begin(envelope: Dictionary, purpose: String = "") -> Dictionary:
	var t0 := Time.get_ticks_usec()
	if not _active.is_empty():
		return _reject({}, "preflight", "APPLIER_BUSY", ["another update is staged (ticket %d)" % _active.id])
	_ticket_seq += 1
	var ticket := {"id": _ticket_seq, "generation": _registry.generation, "envelope": envelope, "staged": {},
		"timings_ms": {}, "stage_log": [], "bundle_id": str(envelope.get("bundle", {}).get("bundle_id", ""))}
	# 1. Preflight: envelope verdict, bindings, early CAS.
	var pre := _preflight(envelope)
	_time(ticket, "preflight", t0)
	if not pre.ok:
		# A pure no-op is rejected before staging; the op is still a supported patch
		# op that the runtime recognised and refused to commit.
		if str(envelope.get("status", "")) in ["NO_UPDATE_DECLARED", "NO_EFFECTIVE_CHANGE"]:
			for op in envelope.get("bundle", {}).get("operations", []):
				_registry.note_capability("allowed_patch_ops", op.get("op"))
		return _reject(ticket, "preflight", pre.code, pre.errors)
	ticket.s1 = pre.s1
	ticket.bundle = envelope.bundle
	# 2. Staging: isolated projection on a deep copy of S1, compared with Python.
	t0 = Time.get_ticks_usec()
	var proj := PatchSemantics.project(pre.s1, envelope.bundle, pre.s1_caps.get("immutable_paths", []))
	if proj.status == "NO_UPDATE_DECLARED" or proj.status == "NO_EFFECTIVE_CHANGE":
		for op in envelope.get("bundle", {}).get("operations", []):
			_registry.note_capability("allowed_patch_ops", op.get("op"))
		_time(ticket, "staging", t0)
		return _reject(ticket, "staging", proj.status, ["the candidate equals S1; nothing is committed and world_version is unchanged"])
	if not proj.ok:
		_time(ticket, "staging", t0)
		return _reject(ticket, "staging", "GODOT_PROJECTION_REJECTED", _codes(proj.errors))
	var cand: Dictionary = proj.candidate
	var mismatch := _compare_candidates(cand, envelope)
	_time(ticket, "staging", t0)
	if mismatch != "":
		return _reject(ticket, "staging", "CANDIDATE_PARITY_MISMATCH", [mismatch])
	var adj_err := _check_adjustments(proj.resolved_bundle, pre.s1, cand)
	if not adj_err.is_empty():
		return _reject(ticket, "staging", "RUNTIME_ADJUSTMENT_NOT_SUPPORTED", adj_err)
	ticket.candidate = cand
	ticket.resolved_bundle = proj.resolved_bundle
	ticket.temp_id_map = proj.temp_id_map
	ticket.changes = changed_entities(pre.s1, cand)
	# 3. Reference resolution against the candidate (S1 defects are baseline).
	t0 = Time.get_ticks_usec()
	var ref_errors := subtract(reference_errors(cand), reference_errors(pre.s1))
	_time(ticket, "reference_resolution", t0)
	if not ref_errors.is_empty():
		return _reject(ticket, "reference_resolution", "REFERENCE_UNRESOLVED", ref_errors)
	# 4. Runtime compatibility: executors, prefabs, layouts, dialogue compilation,
	# all built off-tree (never attached here).
	t0 = Time.get_ticks_usec()
	var compat: Dictionary = _runtime.stage_candidate(cand, pre.s1, ticket.changes) if _runtime else {"ok": false, "errors": ["no ContentRuntime"]}
	_time(ticket, "runtime_compatibility", t0)
	if not compat.ok:
		if _runtime:
			_runtime.discard_staged(compat.get("staged", {}))
		return _reject(ticket, "runtime_compatibility", "RUNTIME_INCOMPATIBLE", compat.errors)
	ticket.staged = compat.staged
	ticket.purpose = purpose
	if purpose == "opening":
		var path := OpeningPath.verify(envelope.get("opening_paths", []), cand, ticket.staged, _runtime)
		if path.is_empty():
			return _reject(ticket, "runtime_compatibility", "OPENING_PATH_NOT_EXECUTABLE",
				["No validated opening path is executable from the actual spawn"])
		ticket.opening_path = path
	_active = ticket
	ticket.stage_log.append("staged")
	return {"ok": true, "ticket": ticket.id, "status": "STAGED", "code": "", "stage": "runtime_compatibility", "errors": [],
		"timings_ms": ticket.timings_ms}


## Final CAS and synchronous publish. Returns {"ok", "status", "code", "stage",
## "errors", "world_version", "state_hash", "timings_ms"}.
func commit(ticket_id: int) -> Dictionary:
	var t0 := Time.get_ticks_usec()
	if _active.is_empty() or _active.id != ticket_id:
		return _reject({}, "commit", "TICKET_INVALID", ["ticket %d is not the staged update" % ticket_id])
	var ticket := _active
	var cas := _final_cas(ticket)
	if cas != "":
		_active = {}
		return _reject(ticket, "commit", cas.get_slice("|", 0), [cas.get_slice("|", 1)])
	# --- no await, no signal emission from here until the S2 freeze -----------
	var backup := _backup_registry()
	var summary := "内容更新 %s 已提交（%d 项操作）" % [ticket.bundle_id, ticket.bundle.get("operations", []).size()]
	var record := {"bundle_id": ticket.bundle_id, "report_id": ticket.envelope.validation_report.get("report_id", ""),
		"base_world_version": ticket.s1.world_version, "base_state_hash": ticket.s1.state_hash,
		"candidate_state_hash": ticket.candidate.state_hash, "temp_id_map": ticket.temp_id_map,
		"provenance": ticket.envelope.get("provenance", {}), "changes": ticket.changes,
		"opening_path": ticket.get("opening_path", {})}
	var pub: Dictionary = _registry.publish_candidate(ticket.candidate, summary, record)
	var fault := ""
	if not pub.ok:
		fault = "registry publish refused: " + str(pub.get("error"))
	elif test_fault == "after_registry_swap":
		fault = "injected fault after registry swap"
	if fault == "":
		var verify := _verify_s2(ticket)
		if verify != "":
			fault = verify
	var attach := {}
	if fault == "":
		attach = _runtime.attach_staged(ticket.staged, ticket.changes)
		if not attach.get("ok", false):
			fault = "node attach failed: " + str(attach.get("errors", []))
		elif test_fault == "after_node_attach":
			fault = "injected fault after node attach"
	if fault != "":
		_restore_registry(backup)
		if attach.get("ok", false):
			_runtime.detach_attached(attach)
		_active = {}
		var res := _reject(ticket, "commit", "PUBLISH_FAILED_ROLLED_BACK", [fault])
		res.rolled_back = true
		res.restored_hash_matches = _registry.last_committed.state_hash == ticket.s1.state_hash
		return res
	_runtime.finalize_attach(attach)
	_active = {}
	for op in ticket.resolved_bundle.get("operations", []):
		_registry.note_capability("allowed_patch_ops", op.get("op"))
	_time(ticket, "commit", t0)
	ticket.stage_log.append("committed")
	var out := {"ok": true, "status": "COMMITTED", "code": "", "stage": "commit", "errors": [],
		"world_version": pub.world_version, "state_hash": pub.state_hash, "timings_ms": ticket.timings_ms,
		"bundle_id": ticket.bundle_id, "temp_id_map": ticket.temp_id_map, "changes": ticket.changes,
		"opening_path": ticket.get("opening_path", {})}
	log.append(out.duplicate(true))
	_registry.content_published.emit(pub.world_version)
	return out


## begin + commit in one call (no await between them).
func apply(envelope: Dictionary, purpose: String = "") -> Dictionary:
	var b := begin(envelope, purpose)
	if not b.ok:
		return b
	return commit(b.ticket)


# --- preflight ------------------------------------------------------------------

func _preflight(env: Dictionary) -> Dictionary:
	var errors: Array = []
	for k in ["status", "validation_report", "bundle", "candidate_world", "candidate_state_hash", "base_world_version",
			"base_state_hash", "bundle_sha256", "capabilities_sha256"]:
		if not env.has(k):
			errors.append("envelope missing '%s'" % k)
	if not errors.is_empty():
		return {"ok": false, "code": "ENVELOPE_INVALID", "errors": errors}
	if env.status != "CANDIDATE_STRUCTURALLY_VALID":
		return {"ok": false, "code": "VALIDATION_NOT_PASSED", "errors": ["patch status %s" % env.status]}
	var report: Dictionary = env.validation_report
	if report.get("overall_valid") != true or report.get("deterministic_valid") != true:
		return {"ok": false, "code": "VALIDATION_NOT_PASSED", "errors": ["validation report %s is not overall_valid" % report.get("report_id", "?")]}
	if not _registry.pending.is_empty():
		return {"ok": false, "code": "TRANSACTION_IN_PROGRESS", "errors": ["a player action is being committed"]}
	var snap: Dictionary = _registry.last_committed
	if snap.is_empty():
		return {"ok": false, "code": "NO_COMMITTED_STATE", "errors": []}
	var bundle: Dictionary = env.bundle
	if _digest(bundle) != env.bundle_sha256:
		return {"ok": false, "code": "BINDING_MISMATCH", "errors": ["bundle digest differs from the validated bundle"]}
	var caps: Dictionary = _registry.engine_capabilities()
	if _digest(caps) != env.capabilities_sha256:
		return {"ok": false, "code": "CAPABILITY_DRIFT", "errors": ["EngineCapabilities changed since validation"]}
	if int(bundle.get("base_world_version", -1)) != int(env.base_world_version) or str(bundle.get("base_state_hash", "")) != env.base_state_hash \
			or report.get("world_state_hash") != env.base_state_hash or int(report.get("world_version", -1)) != int(env.base_world_version):
		return {"ok": false, "code": "BINDING_MISMATCH", "errors": ["report/bundle/envelope bases disagree"]}
	if int(env.base_world_version) != _registry.world_version or env.base_state_hash != snap.state_hash:
		return {"ok": false, "code": "STALE_WORLD_REJECTED", "errors": ["base v%d %s, current v%d %s" % [int(env.base_world_version),
			env.base_state_hash, _registry.world_version, snap.state_hash]]}
	if snap.state_stage != _registry.STAGE_S1:
		return {"ok": false, "code": "BASE_NOT_S1", "errors": ["committed stage is %s; an update needs a post-action S1" % snap.state_stage]}
	return {"ok": true, "s1": snap.duplicate(true), "s1_caps": caps}


func _digest(value: Variant) -> String:
	var c := CanonicalHash.canonical_json(value)
	return "sha256:" + CanonicalHash.sha256_hex(c.text.to_utf8_buffer()) if c.ok else "unhashable"


func _compare_candidates(cand: Dictionary, env: Dictionary) -> String:
	if cand.state_hash != env.candidate_state_hash:
		return "Godot candidate hash %s != Python %s" % [cand.state_hash, env.candidate_state_hash]
	var a := CanonicalHash.plain_json(cand)
	var b := CanonicalHash.plain_json(env.candidate_world)
	if not a.ok or not b.ok or a.text != b.text:
		return "Godot and Python candidate worlds differ field by field"
	return ""


## Godot realises only the runtime adjustments listed in ADJUSTABLE_RUNTIME_ROOTS,
## never touches reserved engine flags, never overwrites an existing flag.
func _check_adjustments(bundle: Dictionary, s1: Dictionary, cand: Dictionary) -> Array:
	var errors: Array = []
	for adj in bundle.get("runtime_adjustments", []):
		var segs := PatchSemantics._runtime_segments(adj.path)
		if not ADJUSTABLE_RUNTIME_ROOTS.has(segs[0]) or segs.size() < 2:
			errors.append("%s: %s is not realisable by the runtime" % [adj.adjustment_id, adj.path])
		elif segs[0] == "world_flags" and EffectExecutor.protected_flag_reason(segs[1]) != "":
			errors.append("%s: %s is a reserved or protected engine flag" % [adj.adjustment_id, adj.path])
	var f1: Dictionary = s1.runtime_state.get("world_flags", {})
	var f2: Dictionary = cand.runtime_state.get("world_flags", {})
	for k in f2:
		if str(k).begins_with(RESERVED_FLAG_PREFIX) and (not f1.has(k) or not ConditionExecutor.json_equal(f1[k], f2[k])):
			errors.append("reserved flag %s written by the candidate" % k)
	for k in f1:
		if str(k).begins_with(RESERVED_FLAG_PREFIX) and not f2.has(k):
			errors.append("reserved flag %s deleted by the candidate" % k)
	return errors


# --- references -------------------------------------------------------------------

## {domain: {"created": [...], "updated": [...], "removed": [...]}, "runtime": [...paths]}
static func changed_entities(s1: Dictionary, cand: Dictionary) -> Dictionary:
	var out := {}
	var d1: Dictionary = s1.get("content_definitions", {})
	var d2: Dictionary = cand.get("content_definitions", {})
	for dom in PatchSemantics.DOMAINS:
		var a: Dictionary = d1.get(dom, {})
		var b: Dictionary = d2.get(dom, {})
		var rec := {"created": [], "updated": [], "removed": []}
		for id in b:
			if not a.has(id):
				rec.created.append(id)
			elif CanonicalHash.plain_json(a[id]).text != CanonicalHash.plain_json(b[id]).text:
				rec.updated.append(id)
		for id in a:
			if not b.has(id):
				rec.removed.append(id)
		for k in rec:
			rec[k].sort()
		out[dom] = rec
	var runtime: Array = []
	for root in PatchSemantics.RUNTIME_ROOTS:
		var ra = s1.runtime_state.get(root, {})
		var rb = cand.runtime_state.get(root, {})
		if CanonicalHash.plain_json(ra).text != CanonicalHash.plain_json(rb).text:
			runtime.append(root)
	out["runtime"] = runtime
	return out


static func subtract(a: Array, b: Array) -> Array:
	var out: Array = []
	for x in a:
		if not b.has(x):
			out.append(x)
	return out


## Every ID-bearing field (PatchSemantics.domain_id_fields) must name an existing
## entity of its domain; quest trigger anchors must be POIs of their region.
static func reference_errors(world: Dictionary) -> Array:
	var defs: Dictionary = world.get("content_definitions", {})
	var errors: Array = []
	for dom in PatchSemantics.DOMAINS:
		var entities: Dictionary = defs.get(dom, {})
		for id in entities:
			var collect := func(value: String, domain: String) -> String:
				if value != id and not defs.get(domain, {}).has(value):
					errors.append("%s.%s -> missing %s '%s'" % [dom, id, domain, value])
				return value
			PatchSemantics._walk(entities[id], PatchSemantics.domain_id_fields(dom), collect)
	for enc_id in defs.get("encounters", {}):
		var enc: Dictionary = defs.encounters[enc_id]
		var region: Dictionary = defs.get("regions", {}).get(enc.get("region_id", ""), {})
		if not region.is_empty() and not region.get("poi_anchors", {}).has(enc.get("trigger_anchor", "")):
			errors.append("encounters.%s -> trigger_anchor '%s' is not a POI of %s" % [enc_id, enc.get("trigger_anchor", ""), enc.region_id])
	var rt: Dictionary = world.get("runtime_state", {})
	for pair in [["npc_runtime", "npcs"], ["quest_runtime", "quests"], ["encounter_runtime", "encounters"]]:
		for id in rt.get(pair[0], {}):
			if not defs.get(pair[1], {}).has(id):
				errors.append("runtime_state.%s.%s -> missing %s" % [pair[0], id, pair[1]])
	for id in rt.get("npc_runtime", {}):
		var r = rt.npc_runtime[id].get("region_id", "")
		if not defs.get("regions", {}).has(r):
			errors.append("runtime_state.npc_runtime.%s.region_id -> missing region '%s'" % [id, r])
	errors.sort()
	return errors


# --- commit ---------------------------------------------------------------------

func _final_cas(ticket: Dictionary) -> String:
	if ticket.generation != _registry.generation:
		return "STALE_GENERATION|experiment_reset happened after staging"
	if not _registry.pending.is_empty():
		return "TRANSACTION_IN_PROGRESS|a player action is open"
	var snap: Dictionary = _registry.last_committed
	if _registry.world_version != int(ticket.s1.world_version) or snap.get("state_hash", "") != ticket.s1.state_hash:
		return "STALE_WORLD_REJECTED|world moved to v%d %s after staging" % [_registry.world_version, snap.get("state_hash", "")]
	if snap.get("state_stage", "") != _registry.STAGE_S1:
		return "BASE_NOT_S1|committed stage is %s" % snap.get("state_stage", "")
	if not _registry.live_matches_committed(ticket.purpose == "followup"):
		return "LIVE_STATE_DIVERGED|the live runtime differs from the committed S1 (uncommitted gameplay change)"
	return ""


func _verify_s2(ticket: Dictionary) -> String:
	var s2: Dictionary = _registry.last_committed
	if s2.state_stage != _registry.STAGE_S2 or int(s2.world_version) != int(ticket.s1.world_version) + 1:
		return "S2 stage/version wrong"
	if not CanonicalHash.verify_world_state_hash(s2):
		return "S2 hash does not verify"
	for key in ["content_definitions", "runtime_state"]:
		if CanonicalHash.plain_json(s2[key]).text != CanonicalHash.plain_json(ticket.candidate[key]).text:
			return "S2 %s differs from the validated candidate" % key
	var h1: Array = ticket.candidate.world_history.recent_events
	var h2: Array = s2.world_history.recent_events
	var expected := h1.size() + 1 if h1.size() < _registry.MAX_RECENT_EVENTS else h1.size()
	if h2.size() != expected or h2[-1].type != "content_update":
		return "S2 history is not the candidate history plus one content_update event"
	return ""


func _backup_registry() -> Dictionary:
	var r := _registry
	return {"content_definitions": r.content_definitions.duplicate(true), "world_flags": r.world_flags.duplicate(true),
		"npc_runtime": r.npc_runtime.duplicate(true), "quest_runtime": r.quest_runtime.duplicate(true),
		"encounter_runtime": r.encounter_runtime.duplicate(true), "faction_affinity": r.faction_affinity.duplicate(true),
		"world_version": r.world_version, "event_seq": r.event_seq, "history_events": r.history_events.duplicate(true),
		"compressed_count": r.compressed_count, "last_committed": r.last_committed.duplicate(true),
		"last_committed_player": r.last_committed_player.duplicate(true), "content_updates": r.content_updates.duplicate(true)}


func _restore_registry(b: Dictionary) -> void:
	for k in b:
		_registry.set(k, b[k])


# --- failure recovery -----------------------------------------------------------

func _recover(ticket: Dictionary, code: String, detail: String) -> void:
	if ticket.has("staged") and not ticket.staged.is_empty() and _runtime:
		_runtime.discard_staged(ticket.staged)
		ticket.staged = {}
	log.append({"ok": false, "bundle_id": ticket.get("bundle_id", ""), "code": code, "detail": detail})


func _reject(ticket: Dictionary, stage: String, code: String, errors: Array) -> Dictionary:
	if not ticket.is_empty():
		_recover(ticket, code, "; ".join(PackedStringArray(errors.map(func(e): return str(e)))))
	return {"ok": false, "status": "REJECTED", "code": code, "stage": stage, "errors": errors,
		"timings_ms": ticket.get("timings_ms", {}), "world_version": _registry.world_version,
		"state_hash": _registry.last_committed.get("state_hash", "")}


func _time(ticket: Dictionary, stage: String, t0: int) -> void:
	ticket.timings_ms[stage] = (Time.get_ticks_usec() - t0) / 1000.0


static func _codes(errors: Array) -> Array:
	return errors.map(func(e): return "%s: %s" % [e.get("code", "?"), e.get("message", "")])
