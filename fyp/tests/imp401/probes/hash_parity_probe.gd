extends Node

# Cross-language hash parity. Expected values come only from the production
# Python service (canonical_hash_vectors.json and godot_boundary_vectors.json).
#   Layer A  native values built from the typed trees (no JSON number parsing)
#   Layer B1 Godot's built-in JSON.parse of the exchanged JSON text
#   Layer B2 CanonicalHash.parse_json (integer-preserving reader) of the same text
# Godot's re-serialisation of every B1/B2 value is exported so that Python can
# check the round trip independently.

const DATA := "res://fyp_probe_imp401/data/"

var out_dir := ""


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out_dir = arg.substr(6)
	run.call_deferred()


func run() -> void:
	var started := Time.get_ticks_msec()
	var original_text := FileAccess.get_file_as_string(DATA + "canonical_hash_vectors.json")
	var boundary_text := FileAccess.get_file_as_string(DATA + "godot_boundary_vectors.json")
	# The boundary container holds numbers only as strings, so the built-in parser is safe for it.
	var boundary: Dictionary = JSON.parse_string(boundary_text)
	var typed_originals := {}
	for entry in boundary.original_vectors_typed:
		typed_originals[entry.id] = entry.typed

	var parity: Array = []
	var roundtrip: Array = []
	var b1_doc = JSON.parse_string(original_text)
	var b2 := CanonicalHash.parse_json(original_text)
	var b2_doc = b2.value if b2.ok else null
	var index := 0
	for vec in b2_doc.vectors if b2_doc else []:
		var vid: String = vec.id
		var expected := {"canonical": vec.expected_canonical, "sha256": vec.expected_sha256}
		var native = from_typed(typed_originals.get(vid))
		parity.append(world_record(vid, "A_native", "typed tree of canonical_hash_vectors.json input", native, expected))
		var b1_input = b1_doc.vectors[index].input if b1_doc else null
		parity.append(world_record(vid, "B1_godot_json_parse", "canonical_hash_vectors.json via JSON.parse_string", b1_input, expected))
		parity.append(world_record(vid, "B2_preserving_reader", "canonical_hash_vectors.json via CanonicalHash.parse_json", vec.input, expected))
		roundtrip.append({"id": vid, "layer": "B1_godot_json_parse", "godot_json": CanonicalHash.plain_json(b1_input).text})
		roundtrip.append({"id": vid, "layer": "B2_preserving_reader", "godot_json": CanonicalHash.plain_json(vec.input).text})
		index += 1

	var boundary_results: Array = []
	for case in boundary.world_cases:
		var expected := {"canonical": case.expected_canonical, "sha256": case.expected_sha256}
		boundary_results.append(world_record(case.id, "A_native", "typed tree", from_typed(case.typed), expected))
		var p1 = JSON.parse_string(case.json_text)
		boundary_results.append(world_record(case.id, "B1_godot_json_parse", "json_text", p1, expected))
		var p2 := CanonicalHash.parse_json(case.json_text)
		boundary_results.append(world_record(case.id, "B2_preserving_reader", "json_text", p2.value if p2.ok else null, expected, p2.error))
	var repr_results: Array = []
	for case in boundary.value_cases:
		var expected: Dictionary = case.expected
		var unsupported: Array = case.get("godot_unsupported", [])
		if case.outside_int64:
			boundary_results.append(blocked(case.id, "A_native", "value outside Godot int64; native construction impossible", expected))
		elif "NUL_CHARACTER_UNSUPPORTED" in unsupported:
			# The container is read with JSON.parse_string, which drops U+0000; a Godot
			# String cannot hold it, so the typed value cannot be built natively.
			boundary_results.append(blocked(case.id, "A_native", "U+0000 cannot be held by a Godot String; native construction impossible", expected))
		else:
			var native = from_typed(case.typed)
			boundary_results.append(value_record(case.id, "A_native", "typed tree", native, expected, ""))
			if case.has("python_repr"):
				var actual := CanonicalHash.py_float_repr(native)
				repr_results.append({"id": case.id, "expected": case.python_repr, "actual": actual,
					"status": "PASS" if actual == case.python_repr else "FAIL"})
		var json := JSON.new()
		var err := json.parse(case.json_text)
		if err == OK:
			boundary_results.append(value_record(case.id, "B1_godot_json_parse", "json_text", json.data, expected, ""))
		else:
			boundary_results.append(value_record(case.id, "B1_godot_json_parse", "json_text", null, expected, "JSON.parse: " + json.get_error_message()))
		var p2 := CanonicalHash.parse_json(case.json_text)
		boundary_results.append(value_record(case.id, "B2_preserving_reader", "json_text", p2.value if p2.ok else null, expected, p2.error))

	var doc := {
		"provenance": "GODOT_RUNTIME_EXPORTED (hash service executed in Godot; inputs are SYNTHETIC_FIXTURE vectors)",
		"godot_version": Engine.get_version_info().string,
		"elapsed_ms": Time.get_ticks_msec() - started,
		"original_vectors": parity,
		"original_vectors_roundtrip_exports": roundtrip,
		"boundary_cases": boundary_results,
		"float_repr_cases": repr_results,
	}
	var text := CanonicalHash.plain_json(doc)
	if not text.ok:
		push_error("result serialisation failed: " + text.error)
	var f := FileAccess.open(out_dir.path_join("godot_hash_raw_results.json"), FileAccess.WRITE)
	f.store_string(text.text)
	f.close()
	print("FYP_HASH_DONE cases=%d boundary=%d" % [parity.size(), boundary_results.size()])
	get_tree().quit(0)


func from_typed(t) -> Variant:
	if t == null:
		return null
	match t.t:
		"null":
			return null
		"bool":
			return bool(t.v)
		"int":
			return str(t.v).to_int()
		"float":
			return CanonicalHash._from_bits(str(t.bits).to_int())
		"str":
			return str(t.v)
		"list":
			var out := []
			for item in t.v:
				out.append(from_typed(item))
			return out
		"dict":
			var d := {}
			for pair in t.v:
				d[str(pair[0])] = from_typed(pair[1])
			return d
	return null


func first_difference(a: String, b: String) -> String:
	var n := mini(a.length(), b.length())
	for i in n:
		if a.unicode_at(i) != b.unicode_at(i):
			return "first difference at char %d: expected ...%s... actual ...%s..." % [i, a.substr(maxi(0, i - 20), 50), b.substr(maxi(0, i - 20), 50)]
	return "length differs: expected %d chars, actual %d" % [a.length(), b.length()]


func world_record(vid: String, layer: String, source: String, value, expected: Dictionary, parse_error := "") -> Dictionary:
	if typeof(value) != TYPE_DICTIONARY:
		return {"id": vid, "layer": layer, "input_source": source, "expected_canonical": expected.canonical,
			"actual_canonical": null, "expected_hash": expected.sha256, "actual_hash": null,
			"status": "FAIL" if parse_error != "" else "ERROR",
			"explanation": ("Godot rejected the input: " + parse_error) if parse_error != "" else "input could not be constructed or parsed"}
	var r := CanonicalHash.compute_world_state_hash(value)
	var status := "PASS"
	var why := ""
	if not r.ok:
		status = "FAIL"
		why = "Godot canonicalisation error: " + r.error
	elif r.text != expected.canonical:
		status = "FAIL"
		why = first_difference(expected.canonical, r.text)
	elif r.hash != expected.sha256:
		status = "FAIL"
		why = "canonical text equal but digest differs (byte encoding)"
	return {"id": vid, "layer": layer, "input_source": source, "expected_canonical": expected.canonical,
		"actual_canonical": r.text if r.ok else null, "expected_hash": expected.sha256,
		"actual_hash": r.hash if r.ok else null, "canonical_utf8_bytes": r.bytes.size() if r.ok else 0,
		"status": status, "explanation": why}


func value_record(vid: String, layer: String, source: String, value, expected: Dictionary, parse_error: String) -> Dictionary:
	var exp_canon = expected.get("canonical")
	var exp_hash = expected.get("sha256")
	var exp_error = expected.get("error")
	var rec := {"id": vid, "layer": layer, "input_source": source, "expected_canonical": exp_canon,
		"expected_hash": exp_hash, "expected_error": exp_error}
	if parse_error != "":
		rec.actual_canonical = null
		rec.actual_hash = null
		rec.actual_error = parse_error
		rec.status = "PASS" if exp_error != null else "FAIL"
		rec.explanation = "both sides reject" if exp_error != null else "Godot rejects explicitly at parse time; Python accepts (no silent loss)"
		return rec
	var c := CanonicalHash.canonical_json(value)
	if not c.ok:
		rec.actual_canonical = null
		rec.actual_hash = null
		rec.actual_error = c.error
		rec.status = "PASS" if exp_error != null else "FAIL"
		rec.explanation = "both sides reject" if exp_error != null else "Godot rejects, Python accepts"
		return rec
	var digest := "sha256:" + CanonicalHash.sha256_hex(c.text.to_utf8_buffer())
	rec.actual_canonical = c.text
	rec.actual_hash = digest
	if exp_error != null:
		rec.status = "FAIL"
		rec.explanation = "Python rejects but Godot produced a canonical form"
	elif c.text != exp_canon:
		rec.status = "FAIL"
		rec.explanation = first_difference(exp_canon, c.text)
	elif digest != exp_hash:
		rec.status = "FAIL"
		rec.explanation = "canonical text equal but digest differs"
	else:
		rec.status = "PASS"
		rec.explanation = ""
	return rec


func blocked(vid: String, layer: String, why: String, expected: Dictionary) -> Dictionary:
	return {"id": vid, "layer": layer, "input_source": "typed tree", "expected_canonical": expected.get("canonical"),
		"expected_hash": expected.get("sha256"), "actual_canonical": null, "actual_hash": null,
		"status": "BLOCKED", "explanation": why}
