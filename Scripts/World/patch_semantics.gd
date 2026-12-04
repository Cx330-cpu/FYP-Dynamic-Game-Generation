class_name PatchSemantics extends RefCounted

## Godot port of the production patch semantics (backend/app/services/patch_semantics.py,
## temp_ids.py and the projection part of patch_processor.py, Unified Contract v1.2.1).
##
## - dict + dict: recursive key-by-key merge; lists: whole-array replacement;
##   null kept as an explicit null; "__DELETE__" removes the key; scalars replaced.
## - `$tmp_*` resolution is two-phase and contract-aware: only fields that the
##   contracts declare as entity IDs are rewritten, never narrative text.
## - project() never mutates its inputs and never returns a partial candidate.
##
## Python remains the reference implementation; IMP-501 compares both candidates
## field by field (plain JSON) and by canonical hash.

const DELETE_SENTINEL := "__DELETE__"
const TEMP_PREFIX := "$tmp_"
const PATCH_OPS := ["create", "update", "deactivate", "remove", "noop"]
const DOMAINS := ["regions", "npcs", "items", "dialogues", "quests", "encounters", "world_events"]
const RUNTIME_ROOTS := ["player_state", "world_flags", "npc_runtime", "quest_runtime", "encounter_runtime", "faction_affinity"]
const SYSTEM_PROTECTED_PATHS := [
	"runtime_state.player_state.hp", "runtime_state.player_state.gold", "runtime_state.player_state.inventory",
]
const TEMP_ID_RE := "^\\$tmp_[a-z][a-z0-9_]{1,60}$"
const STABLE_ID_RE := "^[a-z][a-z0-9_]{1,127}$"

static var _temp_re := RegEx.create_from_string(TEMP_ID_RE)
static var _stable_re := RegEx.create_from_string(STABLE_ID_RE)


# --- merge -------------------------------------------------------------------------

static func recursive_merge(base: Variant, patch: Variant) -> Variant:
	if base is Dictionary and patch is Dictionary:
		var result: Dictionary = base.duplicate(true)
		for k in patch:
			var v = patch[k]
			if typeof(v) == TYPE_STRING and v == DELETE_SENTINEL:
				result.erase(k)
			elif result.has(k) and result[k] is Dictionary and v is Dictionary:
				result[k] = recursive_merge(result[k], v)
			else:
				result[k] = _copy(v)
		return result
	return _copy(patch)


static func _copy(v: Variant) -> Variant:
	if v is Dictionary or v is Array:
		return v.duplicate(true)
	return v


static func paths_overlap(a: String, b: String) -> bool:
	return a == b or a.begins_with(b + ".") or b.begins_with(a + ".")


static func flatten_dot_paths(obj: Variant, prefix: String = "") -> Dictionary:
	var out := {}
	if obj is Dictionary:
		if obj.is_empty() and prefix != "":
			out[prefix] = {}
		for k in obj:
			var p: String = (prefix + "." + str(k)) if prefix != "" else str(k)
			var v = obj[k]
			if v is Dictionary and not v.is_empty():
				out.merge(flatten_dot_paths(v, p))
			else:
				out[p] = v
	else:
		out[prefix] = obj
	return out


# --- contract map of ID-bearing fields (mirrors temp_ids.py DOMAIN_ID_FIELDS) -------

static func _id(domain: String) -> Dictionary: return {"kind": "id", "domain": domain}
static func _list(item: Variant) -> Dictionary: return {"kind": "list", "item": item}
static func _dict_of(value: Variant) -> Dictionary: return {"kind": "dict_of", "value": value}
static func _id_keyed(domain: String, value: Variant = null) -> Dictionary: return {"kind": "id_keyed", "domain": domain, "value": value}
static func _fields(map: Dictionary) -> Dictionary: return {"kind": "fields", "map": map}


static func _condition_spec() -> Dictionary:
	var spec := _fields({"item_id": _id("items"), "region_id": _id("regions"), "encounter_id": _id("encounters"), "npc_id": _id("npcs")})
	spec.map["conditions"] = _list(spec)
	return spec


static func _effect_spec() -> Dictionary:
	return _fields({"item_id": _id("items"), "npc_id": _id("npcs"), "encounter_id": _id("encounters"), "region_id": _id("regions")})


static func domain_id_fields(domain: String) -> Dictionary:
	var cond := _condition_spec()
	var eff := _effect_spec()
	match domain:
		"regions":
			return _fields({"id": _id("regions"), "exits": _dict_of(_fields({"target_region_id": _id("regions"), "lock_item_id": _id("items"), "unlock_condition": cond}))})
		"npcs":
			return _fields({"id": _id("npcs"), "home_region_id": _id("regions"), "active_dialogue_id": _id("dialogues"),
				"inventory_stock": _list(_id("items")), "relationships": _id_keyed("npcs")})
		"items":
			return _fields({"id": _id("items"), "effects": _list(eff)})
		"dialogues":
			return _fields({"id": _id("dialogues"), "speaker_npc_id": _id("npcs"),
				"nodes": _dict_of(_fields({"choices": _list(_fields({"condition": cond, "effects": _list(eff)}))}))})
		"quests":
			return _fields({"id": _id("quests"), "giver_npc_id": _id("npcs"), "objectives": _dict_of(_fields({"completion_condition": cond})),
				"rewards": _fields({"items": _list(_id("items"))}), "prerequisite_quest_ids": _list(_id("quests")), "failure_condition": cond})
		"encounters":
			return _fields({"id": _id("encounters"), "region_id": _id("regions"), "leader_npc_id": _id("npcs"), "loot_table": _list(_id("items"))})
		"world_events":
			return _fields({"id": _id("world_events"), "affected_region_ids": _list(_id("regions")), "affected_npc_ids": _list(_id("npcs")),
				"trigger_condition": cond, "effects": _list(eff)})
	return {}


static func runtime_id_fields() -> Dictionary:
	return _fields({
		"player_state": _fields({"current_region_id": _id("regions"), "equipped_weapon_id": _id("items"), "inventory": _id_keyed("items")}),
		"npc_runtime": _id_keyed("npcs", _fields({"region_id": _id("regions")})),
		"quest_runtime": _id_keyed("quests"),
		"encounter_runtime": _id_keyed("encounters"),
	})


static func _walk(value: Variant, spec: Variant, resolve: Callable) -> Variant:
	if spec == null:
		return _copy(value)
	match spec.kind:
		"id":
			return resolve.call(value, spec.domain) if typeof(value) == TYPE_STRING else _copy(value)
		"list":
			if not value is Array:
				return _copy(value)
			var out := []
			for v in value:
				out.append(_walk(v, spec.item, resolve))
			return out
		"dict_of":
			if not value is Dictionary:
				return _copy(value)
			var out := {}
			for k in value:
				out[k] = _walk(value[k], spec.value, resolve)
			return out
		"id_keyed":
			if not value is Dictionary:
				return _copy(value)
			var out := {}
			for k in value:
				out[resolve.call(str(k), spec.domain)] = _walk(value[k], spec.value, resolve)
			return out
		"fields":
			if not value is Dictionary:
				return _copy(value)
			var out := {}
			for k in value:
				out[k] = _walk(value[k], spec.map.get(k), resolve)
			return out
	return _copy(value)


static func _resolve_runtime_path(segments: Array, resolve: Callable) -> Array:
	var out := []
	var spec: Variant = runtime_id_fields()
	for seg in segments:
		if spec == null:
			out.append(seg)
			continue
		match spec.kind:
			"id_keyed":
				out.append(resolve.call(seg, spec.domain))
				spec = spec.value
			"dict_of":
				out.append(seg)
				spec = spec.value
			"fields":
				out.append(seg)
				spec = spec.map.get(seg)
			_:
				out.append(seg)
				spec = null
	return [out, spec]


static func generate_stable_id(domain: String, temp_id: String) -> String:
	return domain.substr(0, domain.length() - 1) + "_gen_" + temp_id.substr(TEMP_PREFIX.length())


## Two-phase `$tmp_*` resolution of a bundle Dictionary (temp_ids.resolve_temp_ids).
## existing: domain -> Array of IDs present in S1.
## Returns {"ok", "bundle" (resolved copy), "temp_id_map", "errors": [{code, message}]}.
static func resolve_temp_ids(bundle: Dictionary, existing: Dictionary) -> Dictionary:
	var errors: Array = []
	var temp_map := {}
	var declared: Dictionary = bundle.get("temp_id_map", {})
	for tid in declared:
		var stable = declared[tid]
		if _temp_re.search(str(tid)) == null:
			errors.append({"code": "INVALID_TEMP_ID", "message": "temp_id_map key '%s'" % tid})
			continue
		if typeof(stable) != TYPE_STRING or _stable_re.search(stable) == null:
			errors.append({"code": "INVALID_TEMP_ID_MAPPING", "message": "temp_id_map['%s'] -> '%s'" % [tid, stable]})
			continue
		temp_map[tid] = stable
	var created_by := {}
	var temp_domain := {}
	var permanent_creates := {}
	var registrations: Array = []
	for op in bundle.get("operations", []):
		var tid: String = op.target_id
		if tid.begins_with(TEMP_PREFIX):
			if _temp_re.search(tid) == null:
				errors.append({"code": "INVALID_TEMP_ID", "message": "target_id '%s'" % tid})
				continue
			if op.op != "create":
				continue
			if created_by.has(tid):
				errors.append({"code": "DUPLICATE_TEMP_ID", "message": "%s created twice" % tid})
				continue
			created_by[tid] = op.op_id
			temp_domain[tid] = op.domain
			var stable: String = temp_map.get(tid, generate_stable_id(op.domain, tid))
			temp_map[tid] = stable
			registrations.append({"temp_id": tid, "stable_id": stable, "domain": op.domain, "op_id": op.op_id})
		elif op.op == "create":
			permanent_creates[tid] = op.domain
	for tid in declared:
		if temp_map.has(tid) and not created_by.has(tid):
			errors.append({"code": "TEMP_ID_MAPPING_WITHOUT_CREATE", "message": tid})
			temp_map.erase(tid)
	var owner := {}
	for dom in existing:
		for sid in existing[dom]:
			owner[sid] = dom
	var stable_owner := {}
	for reg in registrations:
		if stable_owner.has(reg.stable_id):
			errors.append({"code": "DUPLICATE_STABLE_ID", "message": "%s -> %s" % [reg.temp_id, reg.stable_id]})
		else:
			stable_owner[reg.stable_id] = reg
		if owner.has(reg.stable_id):
			errors.append({"code": "TEMP_ID_COLLIDES_WITH_EXISTING", "message": "%s -> %s (%s)" % [reg.temp_id, reg.stable_id, owner[reg.stable_id]]})
		if permanent_creates.has(reg.stable_id):
			errors.append({"code": "DUPLICATE_STABLE_ID", "message": "%s collides with a permanent create" % reg.stable_id})
	var unresolved := {}
	var mismatched := {}
	var resolve := func(value: String, expected: String) -> String:
		if not value.begins_with(TEMP_PREFIX):
			return value
		if temp_map.has(value):
			if temp_domain.get(value, expected) != expected:
				mismatched[value + "|" + expected] = true
			return temp_map[value]
		unresolved[value] = true
		return value
	var resolved: Dictionary = bundle.duplicate(true)
	var ops: Array = []
	for op in resolved.get("operations", []):
		var o: Dictionary = op.duplicate(true)
		o.target_id = resolve.call(o.target_id, o.domain)
		o.patch = _walk(o.get("patch", {}), domain_id_fields(o.domain), resolve)
		ops.append(o)
	resolved.operations = ops
	var adjs: Array = []
	for adj in resolved.get("runtime_adjustments", []):
		var a: Dictionary = adj.duplicate(true)
		var path: String = a.path
		var has_prefix := path.begins_with("runtime_state.")
		var rel := path.substr(14) if has_prefix else path
		var r := _resolve_runtime_path(Array(rel.split(".")), resolve)
		a.path = ("runtime_state." if has_prefix else "") + ".".join(PackedStringArray(r[0]))
		a.value = _walk(a.value, r[1], resolve)
		adjs.append(a)
	resolved.runtime_adjustments = adjs
	for v in unresolved:
		errors.append({"code": "UNRESOLVED_TEMP_ID", "message": v})
	for v in mismatched:
		errors.append({"code": "TEMP_ID_DOMAIN_MISMATCH", "message": v})
	var sorted_map := {}
	var keys := temp_map.keys()
	keys.sort()
	for k in keys:
		sorted_map[k] = temp_map[k]
	resolved.temp_id_map = sorted_map
	return {"ok": errors.is_empty(), "bundle": resolved if errors.is_empty() else {}, "temp_id_map": sorted_map, "errors": errors}


# --- projection ----------------------------------------------------------------------

static func is_effective_noop(bundle: Dictionary) -> bool:
	for op in bundle.get("operations", []):
		if op.get("op") != "noop":
			return false
	return bundle.get("runtime_adjustments", []).is_empty()


## Projects a bundle onto a deep copy of S1 (patch_processor.process_bundle order:
## structure -> temp IDs -> runtime paths -> protected paths -> apply ops -> apply
## adjustments). The candidate gets state_stage CANDIDATE_UNCOMMITTED and its hash.
## Returns {"ok", "status", "candidate", "resolved_bundle", "temp_id_map", "errors"}.
static func project(s1: Dictionary, bundle: Dictionary, protected_paths: Array) -> Dictionary:
	if is_effective_noop(bundle):
		return {"ok": false, "status": "NO_UPDATE_DECLARED", "errors": []}
	var errors := _check_structure(bundle)
	if not errors.is_empty():
		return {"ok": false, "status": "REJECTED_PATCH_ERROR", "errors": errors}
	var existing := {}
	for dom in s1.get("content_definitions", {}):
		existing[dom] = s1.content_definitions[dom].keys()
	var res := resolve_temp_ids(bundle, existing)
	if not res.ok:
		return {"ok": false, "status": "REJECTED_PATCH_ERROR", "errors": res.errors}
	var resolved: Dictionary = res.bundle
	for adj in resolved.runtime_adjustments:
		var segs := _runtime_segments(adj.path)
		if segs.has(""):
			errors.append({"code": "INVALID_RUNTIME_PATH", "message": adj.path})
		elif not RUNTIME_ROOTS.has(segs[0]):
			errors.append({"code": "INVALID_RUNTIME_PATH", "message": adj.path})
		elif typeof(adj.value) == TYPE_STRING and adj.value == DELETE_SENTINEL and segs.size() == 1:
			errors.append({"code": "INVALID_RUNTIME_PATH", "message": "cannot delete root " + adj.path})
	if not errors.is_empty():
		return {"ok": false, "status": "REJECTED_PATCH_ERROR", "errors": errors}
	var protected := SYSTEM_PROTECTED_PATHS.duplicate()
	for p in protected_paths:
		if not protected.has(p):
			protected.append(p)
	for w in _collect_writes(resolved):
		for p in protected:
			if paths_overlap(w.path, p):
				errors.append({"code": "PROTECTED_PATH_WRITE", "message": "%s writes %s (protected %s)" % [w.writer, w.path, p]})
				break
	if not errors.is_empty():
		return {"ok": false, "status": "REJECTED_PATCH_ERROR", "errors": errors}
	var cand: Dictionary = s1.duplicate(true)
	var defs: Dictionary = cand.content_definitions
	for op in resolved.operations:
		var err := _apply_operation(defs, op)
		if err != "":
			errors.append({"code": err, "message": "%s on %s.%s" % [op.op, op.domain, op.target_id], "op_id": op.op_id})
	for adj in resolved.runtime_adjustments:
		var err := _apply_adjustment(cand.runtime_state, adj)
		if err != "":
			errors.append({"code": err, "message": adj.path, "adjustment_id": adj.adjustment_id})
	if not errors.is_empty():
		return {"ok": false, "status": "REJECTED_PATCH_ERROR", "errors": errors}
	cand.state_stage = "CANDIDATE_UNCOMMITTED"
	var h := CanonicalHash.compute_world_state_hash(cand)
	if not h.ok:
		return {"ok": false, "status": "REJECTED_CANDIDATE_INVALID", "errors": [{"code": "CANDIDATE_NOT_CANONICALIZABLE", "message": h.error}]}
	cand.state_hash = h.hash
	var status := "CANDIDATE_STRUCTURALLY_VALID"
	if _basis_equal(s1, cand):
		status = "NO_EFFECTIVE_CHANGE"
	return {"ok": status == "CANDIDATE_STRUCTURALLY_VALID", "status": status, "candidate": cand, "resolved_bundle": resolved,
		"temp_id_map": res.temp_id_map, "errors": []}


static func _basis_equal(a: Dictionary, b: Dictionary) -> bool:
	for key in ["content_definitions", "runtime_state", "world_history"]:
		var ta := CanonicalHash.plain_json(a.get(key, {}))
		var tb := CanonicalHash.plain_json(b.get(key, {}))
		if not ta.ok or not tb.ok or ta.text != tb.text:
			return false
	return true


static func _check_structure(bundle: Dictionary) -> Array:
	var errors: Array = []
	var writers := {}
	var creates := {}
	for op in bundle.get("operations", []):
		if not PATCH_OPS.has(op.get("op")) or not DOMAINS.has(op.get("domain")):
			errors.append({"code": "INVALID_OPERATION", "message": str(op.get("op_id"))})
			continue
		if writers.has(op.op_id):
			errors.append({"code": "DUPLICATE_OPERATION_ID", "message": op.op_id})
		writers[op.op_id] = true
		var patch: Dictionary = op.get("patch", {})
		if op.op in ["create", "update", "deactivate"] and patch.has("id") and patch.id != op.target_id:
			errors.append({"code": "PATCH_ID_MISMATCH", "message": op.op_id})
		if op.op in ["create", "update"] and patch.is_empty():
			errors.append({"code": "EMPTY_PATCH", "message": op.op_id})
		if op.op == "create":
			var key: String = op.domain + "." + op.target_id
			if creates.has(key):
				errors.append({"code": "DUPLICATE_CREATE", "message": key})
			creates[key] = true
	for adj in bundle.get("runtime_adjustments", []):
		if writers.has(adj.adjustment_id):
			errors.append({"code": "DUPLICATE_OPERATION_ID", "message": adj.adjustment_id})
		writers[adj.adjustment_id] = true
	return errors


static func _runtime_segments(path: String) -> Array:
	var rel := path.substr(14) if path.begins_with("runtime_state.") else path
	return Array(rel.split("."))


static func _collect_writes(bundle: Dictionary) -> Array:
	var writes: Array = []
	for op in bundle.operations:
		var scope := "content_definitions.%s.%s" % [op.domain, op.target_id]
		if op.op == "noop":
			continue
		if op.op == "remove":
			writes.append({"path": scope, "writer": op.op_id})
			continue
		var patch: Dictionary = op.get("patch", {}).duplicate(true)
		if op.op == "deactivate":
			patch["status"] = "inactive"
		var flat := flatten_dot_paths(patch)
		for sub in flat:
			writes.append({"path": scope + "." + sub, "writer": op.op_id})
	for adj in bundle.runtime_adjustments:
		writes.append({"path": "runtime_state." + ".".join(PackedStringArray(_runtime_segments(adj.path))), "writer": adj.adjustment_id})
	return writes


static func _apply_operation(defs: Dictionary, op: Dictionary) -> String:
	if not defs.has(op.domain):
		defs[op.domain] = {}
	var domain_map: Dictionary = defs[op.domain]
	var tid: String = op.target_id
	match op.op:
		"noop":
			return ""
		"create":
			if domain_map.has(tid):
				return "CREATE_ALREADY_EXISTS"
			var entity: Dictionary = op.patch.duplicate(true)
			if not entity.has("id"):
				entity["id"] = tid
			domain_map[tid] = entity
			return ""
	if not domain_map.has(tid):
		return str(op.op).to_upper() + "_TARGET_MISSING"
	match op.op:
		"update":
			domain_map[tid] = recursive_merge(domain_map[tid], op.patch)
		"deactivate":
			var patch: Dictionary = op.get("patch", {}).duplicate(true)
			patch["status"] = "inactive"
			domain_map[tid] = recursive_merge(domain_map[tid], patch)
		"remove":
			domain_map.erase(tid)
	return ""


static func _apply_adjustment(runtime: Dictionary, adj: Dictionary) -> String:
	var segs := _runtime_segments(adj.path)
	var cur: Variant = runtime
	for i in segs.size() - 1:
		if not cur is Dictionary:
			return "RUNTIME_PATH_NOT_TRAVERSABLE"
		if not cur.has(segs[i]):
			return "RUNTIME_PATH_PARENT_MISSING"
		cur = cur[segs[i]]
	if not cur is Dictionary:
		return "RUNTIME_PATH_NOT_TRAVERSABLE"
	if typeof(adj.value) == TYPE_STRING and adj.value == DELETE_SENTINEL:
		cur.erase(segs[-1])
	else:
		cur[segs[-1]] = _copy(adj.value)
	return ""
