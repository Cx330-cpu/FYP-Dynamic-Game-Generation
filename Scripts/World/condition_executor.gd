class_name ConditionExecutor extends RefCounted

## Declarative condition evaluation over the live authoritative state (v1.2.1
## ConditionPrimitive). Pure: never modifies state, never calls methods named by
## content, never defaults an unknown predicate or a missing object to true.
##
## `state` is WorldRegistry.live_state(): {"content_definitions", "runtime_state"}
## captured from the running game (Globals inventory, player node, registry runtime).
## Semantics follow backend/app/services/functional_validation.py (_Model.holds).

const SATISFIED := "SATISFIED"
const NOT_SATISFIED := "NOT_SATISFIED"
const INVALID := "INVALID"
const MISSING_OBJECT := "MISSING_OBJECT"
const UNSUPPORTED := "UNSUPPORTED"
const INDETERMINATE := "INDETERMINATE"

const MAX_DEPTH := 16
const PREDICATES := ["has_item", "in_region", "flag_equals", "encounter_defeated", "player_gold_gte",
	"npc_affinity_gte", "npc_alive", "all_of", "any_of"]
const ALLOWED_KEYS := ["predicate", "item_id", "quantity", "region_id", "key", "value", "encounter_id", "amount",
	"npc_id", "min_affinity", "conditions"]


## Returns {"status": one of the constants, "detail": String}.
static func evaluate(cond: Variant, state: Dictionary, depth: int = 0) -> Dictionary:
	if depth > MAX_DEPTH:
		return _r(INDETERMINATE, "condition nesting deeper than %d" % MAX_DEPTH)
	if not cond is Dictionary:
		return _r(INVALID, "condition is not an object")
	for k in cond:
		if not ALLOWED_KEYS.has(k):
			return _r(INVALID, "unknown condition field '%s'" % k)
	var p = cond.get("predicate")
	if typeof(p) != TYPE_STRING:
		return _r(INVALID, "predicate missing")
	if not PREDICATES.has(p):
		return _r(UNSUPPORTED, "predicate '%s' is not implemented by the engine" % p)
	var defs: Dictionary = state.get("content_definitions", {})
	var rt: Dictionary = state.get("runtime_state", {})
	var ps: Dictionary = rt.get("player_state", {})
	WorldRegistry.note_capability("allowed_condition_predicates", p)
	match p:
		"has_item":
			var item = cond.get("item_id")
			if typeof(item) != TYPE_STRING:
				return _r(INVALID, "has_item needs item_id")
			if not defs.get("items", {}).has(item):
				return _r(MISSING_OBJECT, "item '%s' does not exist" % item)
			var qty = cond.get("quantity", 1)
			if qty == null:
				qty = 1
			if typeof(qty) != TYPE_INT or qty < 1:
				return _r(INVALID, "quantity must be an integer >= 1")
			return _b(int(ps.get("inventory", {}).get(item, 0)) >= qty, "%s x%d" % [item, qty])
		"in_region":
			var region = cond.get("region_id")
			if typeof(region) != TYPE_STRING:
				return _r(INVALID, "in_region needs region_id")
			if not defs.get("regions", {}).has(region):
				return _r(MISSING_OBJECT, "region '%s' does not exist" % region)
			return _b(ps.get("current_region_id", "") == region, region)
		"flag_equals":
			var key = cond.get("key")
			if typeof(key) != TYPE_STRING or key == "":
				return _r(INVALID, "flag_equals needs key")
			var flags: Dictionary = rt.get("world_flags", {})
			return _b(json_equal(flags.get(key), cond.get("value")), key)
		"encounter_defeated":
			var enc = cond.get("encounter_id")
			if typeof(enc) != TYPE_STRING:
				return _r(INVALID, "encounter_defeated needs encounter_id")
			if not defs.get("encounters", {}).has(enc):
				return _r(MISSING_OBJECT, "encounter '%s' does not exist" % enc)
			return _b(rt.get("encounter_runtime", {}).get(enc, {}).get("defeated", false) == true, enc)
		"player_gold_gte":
			var amount = cond.get("amount")
			if typeof(amount) != TYPE_INT or amount < 0:
				return _r(INVALID, "player_gold_gte needs integer amount >= 0")
			return _b(int(ps.get("gold", 0)) >= amount, "gold >= %d" % amount)
		"npc_affinity_gte":
			var npc = cond.get("npc_id")
			var min_aff = cond.get("min_affinity")
			if typeof(npc) != TYPE_STRING or typeof(min_aff) != TYPE_INT:
				return _r(INVALID, "npc_affinity_gte needs npc_id and integer min_affinity")
			if not defs.get("npcs", {}).has(npc):
				return _r(MISSING_OBJECT, "npc '%s' does not exist" % npc)
			return _b(int(rt.get("npc_runtime", {}).get(npc, {}).get("affinity_to_player", 0)) >= min_aff, npc)
		"npc_alive":
			var npc = cond.get("npc_id")
			if typeof(npc) != TYPE_STRING:
				return _r(INVALID, "npc_alive needs npc_id")
			if not defs.get("npcs", {}).has(npc):
				return _r(MISSING_OBJECT, "npc '%s' does not exist" % npc)
			var alive: bool = defs.npcs[npc].get("status", "active") == "active" \
				and rt.get("npc_runtime", {}).get(npc, {}).get("alive", true) == true
			return _b(alive, npc)
		"all_of", "any_of":
			var subs = cond.get("conditions")
			if not subs is Array or subs.is_empty():
				return _r(INVALID, "%s needs a non-empty conditions list" % p)
			var any_true := false
			var all_true := true
			for c in subs:
				var r := evaluate(c, state, depth + 1)
				if r.status != SATISFIED and r.status != NOT_SATISFIED:
					return r
				if r.status == SATISFIED:
					any_true = true
				else:
					all_true = false
			return _b(all_true if p == "all_of" else any_true, p)
	return _r(UNSUPPORTED, str(p))


## Structural check without reading state: every predicate implemented, fields valid.
static func check(cond: Variant, depth: int = 0) -> Dictionary:
	if depth > MAX_DEPTH or not cond is Dictionary:
		return _r(INVALID, "malformed condition")
	var p = cond.get("predicate")
	if typeof(p) != TYPE_STRING or not PREDICATES.has(p):
		return _r(UNSUPPORTED, "predicate '%s' is not implemented by the engine" % str(p))
	for k in cond:
		if not ALLOWED_KEYS.has(k):
			return _r(INVALID, "unknown condition field '%s'" % k)
	if p in ["all_of", "any_of"]:
		if not cond.get("conditions") is Array or cond.conditions.is_empty():
			return _r(INVALID, "%s needs conditions" % p)
		for c in cond.conditions:
			var r := check(c, depth + 1)
			if r.status != SATISFIED:
				return r
	return _r(SATISFIED, "")


## Python json equality for flag values: bool is not a number here (type-aware),
## int and float compare numerically, containers compare element-wise.
static func json_equal(a: Variant, b: Variant) -> bool:
	var ta := typeof(a)
	var tb := typeof(b)
	var num := [TYPE_INT, TYPE_FLOAT]
	if num.has(ta) and num.has(tb):
		return float(a) == float(b)
	if ta != tb:
		return false
	if a is Dictionary:
		if a.size() != b.size():
			return false
		for k in a:
			if not b.has(k) or not json_equal(a[k], b[k]):
				return false
		return true
	if a is Array:
		if a.size() != b.size():
			return false
		for i in a.size():
			if not json_equal(a[i], b[i]):
				return false
		return true
	return a == b


static func _r(status: String, detail: String) -> Dictionary:
	return {"status": status, "detail": detail}


static func _b(ok: bool, detail: String) -> Dictionary:
	return _r(SATISFIED if ok else NOT_SATISFIED, detail)
