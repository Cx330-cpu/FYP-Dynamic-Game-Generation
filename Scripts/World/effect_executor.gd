class_name EffectExecutor extends RefCounted

## Declarative gameplay effects (v1.2.1 EffectPrimitive), executed only as the result
## of a real player interaction or a state-triggered world event, inside an open
## WorldRegistry transaction. A candidate content update can never invoke this.
##
## Execution is all-or-nothing: every effect is validated and applied in order to a
## working copy of the live state; only when the whole sequence succeeds is the copy
## published (WorldRegistry.publish_effect_working_copy). Effects name no methods,
## scripts, resource paths or files; only the primitives below exist.

const AUTHORIZED_GAMEPLAY := "AUTHORIZED_GAMEPLAY"
const OPS := ["set_flag", "give_item", "remove_item", "modify_gold", "modify_npc_affinity", "trigger_encounter",
	"unlock_exit", "heal_player"]
const ALLOWED_KEYS := ["op", "key", "value", "item_id", "quantity", "delta", "npc_id", "encounter_id", "region_id",
	"exit_id", "amount"]
## Items stored as counters / flags in the shipped Globals.Inventory.
const COUNTED_ITEMS := {"item_key": 8}
const FLAG_ITEMS := ["item_sword", "item_bow", "item_bomb", "item_boss_key", "item_orb_fire", "item_orb_water",
	"item_orb_wind", "item_orb_earth"]
## Globals.Inventory has no way to take an orb back (its setter only grants).
const NON_REMOVABLE_ITEMS := ["item_orb_fire", "item_orb_water", "item_orb_wind", "item_orb_earth"]
const MAX_GOLD := 99
const RESERVED_FLAG_PREFIX := "__"
const OBJECT_FLAG_SUFFIXES := ["__collected", "__opened", "__unlocked"]


## Executes `effects` for the open transaction `token`.
## ctx: {"source": AUTHORIZED_GAMEPLAY, "token": int, "idempotency_key": String}
## Returns {"ok", "error", "index", "applied": [op...]}.
static func execute(effects: Array, ctx: Dictionary) -> Dictionary:
	if ctx.get("source", "") != AUTHORIZED_GAMEPLAY:
		return _fail("UNAUTHORIZED_EFFECT_SOURCE", -1, "effects only run for authorized gameplay")
	if not WorldRegistry.owns_pending(int(ctx.get("token", 0))):
		return _fail("NO_OPEN_TRANSACTION", -1, "effects must run inside the caller's open transaction")
	var key: String = ctx.get("idempotency_key", "")
	if key != "" and WorldRegistry.effect_key_used(key):
		return _fail("DUPLICATE_EFFECT_EVENT", -1, "already applied: " + key)
	var w := WorldRegistry.effect_working_copy()
	var state := WorldRegistry.live_state()
	var applied: Array = []
	for i in effects.size():
		var err := apply_one(effects[i], w, state)
		if err != "":
			return _fail(err.get_slice("|", 0), i, err.get_slice("|", 1))
		applied.append(effects[i].op)
	WorldRegistry.publish_effect_working_copy(w, key)
	for e in effects:
		WorldRegistry.note_capability("allowed_effect_ops", e.op)
		if e.op == "give_item":
			WorldRegistry.note_capability("valid_item_prefabs", state.content_definitions.get("items", {}).get(e.item_id, {}).get("archetype_prefab"))
	return {"ok": true, "error": "", "index": -1, "applied": applied}


## Validates without executing (used at staging for content that carries effects).
static func check(effect: Variant) -> String:
	if not effect is Dictionary:
		return "INVALID_EFFECT|effect is not an object"
	for k in effect:
		if not ALLOWED_KEYS.has(k):
			return "INVALID_EFFECT|unknown effect field '%s'" % k
	if not OPS.has(effect.get("op")):
		return "UNSUPPORTED_EFFECT_OP|'%s' is not implemented by the engine" % str(effect.get("op"))
	var need := {"set_flag": ["key"], "give_item": ["item_id"], "remove_item": ["item_id"], "modify_gold": ["delta"],
		"modify_npc_affinity": ["npc_id", "delta"], "trigger_encounter": ["encounter_id"],
		"unlock_exit": ["region_id", "exit_id"], "heal_player": ["amount"]}
	for f in need[effect.op]:
		if effect.get(f) == null:
			return "INVALID_EFFECT|%s needs %s" % [effect.op, f]
	return ""


## "" when generated content may write flag `k`; otherwise "CODE|detail". Mirrors
## protected_flag_key in the Python Shared Validator.
static func protected_flag_reason(k: Variant) -> String:
	if typeof(k) != TYPE_STRING or k == "" or k.begins_with(RESERVED_FLAG_PREFIX):
		return "INVALID_EFFECT|flag key '%s' is empty or reserved for engine facts" % str(k)
	if k.begins_with("obj_"):
		for s in OBJECT_FLAG_SUFFIXES:
			if k.ends_with(s):
				return "PROTECTED_FLAG|'%s' records a real object interaction" % k
	return ""


## Applies one effect to the working copy; returns "" or "CODE|detail".
static func apply_one(e: Variant, w: Dictionary, state: Dictionary) -> String:
	var err := check(e)
	if err != "":
		return err
	var defs: Dictionary = state.content_definitions
	match e.op:
		"set_flag":
			var why := protected_flag_reason(e.key)
			if why != "":
				return why
			w.flags[e.key] = PatchSemantics._copy(e.get("value"))
		"give_item", "remove_item":
			var item = e.item_id
			var qty = e.get("quantity", 1)
			if qty == null:
				qty = 1
			if typeof(item) != TYPE_STRING or typeof(qty) != TYPE_INT or qty < 1:
				return "INVALID_EFFECT|item_id/quantity"
			var def = defs.get("items", {}).get(item)
			if def == null:
				return "MISSING_OBJECT|item '%s' does not exist" % item
			var have := int(w.inventory.get(item, 0))
			if e.op == "give_item":
				if def.get("status", "active") != "active":
					return "UNAVAILABLE_OBJECT|item '%s' is %s" % [item, def.status]
				var total: int = have + qty
				if COUNTED_ITEMS.has(item) and total > COUNTED_ITEMS[item]:
					return "INVENTORY_LIMIT|%s would exceed %d" % [item, COUNTED_ITEMS[item]]
				if (FLAG_ITEMS.has(item) or def.get("stackable", true) == false) and total > 1:
					return "INVENTORY_LIMIT|%s is not stackable" % item
				w.inventory[item] = total
			else:
				if NON_REMOVABLE_ITEMS.has(item):
					return "UNSUPPORTED_REMOVAL|%s cannot be taken back by the engine" % item
				if have < qty:
					return "INSUFFICIENT_ITEMS|%s: have %d, need %d" % [item, have, qty]
				if have == qty:
					w.inventory.erase(item)
				else:
					w.inventory[item] = have - qty
		"modify_gold":
			var delta = e.delta
			if typeof(delta) != TYPE_INT:
				return "INVALID_EFFECT|delta must be an integer"
			var gold: int = int(w.gold) + delta
			if gold < 0:
				return "INSUFFICIENT_GOLD|have %d, need %d" % [w.gold, -delta]
			if gold > MAX_GOLD:
				return "GOLD_LIMIT|%d would exceed %d" % [gold, MAX_GOLD]
			w.gold = gold
		"modify_npc_affinity":
			var npc = e.npc_id
			var delta = e.delta
			if typeof(npc) != TYPE_STRING or typeof(delta) != TYPE_INT:
				return "INVALID_EFFECT|npc_id/delta"
			var def = defs.get("npcs", {}).get(npc)
			if def == null:
				return "MISSING_OBJECT|npc '%s' does not exist" % npc
			if def.get("status", "active") != "active":
				return "UNAVAILABLE_OBJECT|npc '%s' is %s" % [npc, def.status]
			if not w.npc_runtime.has(npc):
				w.npc_runtime[npc] = WorldRegistry.default_npc_runtime(npc)
			var rec: Dictionary = w.npc_runtime[npc]
			if rec.get("alive", true) != true:
				return "UNAVAILABLE_OBJECT|npc '%s' is dead" % npc
			rec["affinity_to_player"] = clampi(int(rec.get("affinity_to_player", 0)) + delta, -100, 100)
		"trigger_encounter":
			var enc = e.encounter_id
			var def = defs.get("encounters", {}).get(enc) if typeof(enc) == TYPE_STRING else null
			if def == null:
				return "MISSING_OBJECT|encounter '%s' does not exist" % str(enc)
			if def.get("status", "active") != "active":
				return "UNAVAILABLE_OBJECT|encounter '%s' is %s" % [enc, def.status]
			var rec: Dictionary = w.encounter_runtime.get(enc, {"defeated": false, "engaged": false}).duplicate()
			if rec.get("defeated", false):
				return "ENCOUNTER_ALREADY_DEFEATED|%s" % enc
			rec["engaged"] = true
			w.encounter_runtime[enc] = rec
			if not w.spawn_encounters.has(enc):
				w.spawn_encounters.append(enc)
		"unlock_exit":
			var region = defs.get("regions", {}).get(e.region_id) if typeof(e.region_id) == TYPE_STRING else null
			if region == null:
				return "MISSING_OBJECT|region '%s' does not exist" % str(e.region_id)
			if not region.get("exits", {}).has(e.exit_id):
				return "MISSING_OBJECT|exit '%s' does not exist in %s" % [str(e.exit_id), e.region_id]
			w.flags[exit_unlock_flag(e.region_id, e.exit_id)] = true
		"heal_player":
			var amount = e.amount
			if typeof(amount) != TYPE_INT or amount < 1:
				return "INVALID_EFFECT|amount must be an integer >= 1"
			if not w.player_present:
				return "INDETERMINATE|no live player to heal"
			w.heal += amount
	return ""


static func exit_unlock_flag(region_id: String, exit_id: String) -> String:
	return "__exit__%s__%s" % [region_id, exit_id]


static func _fail(code: String, index: int, detail: String) -> Dictionary:
	return {"ok": false, "error": code, "index": index, "detail": detail, "applied": []}
