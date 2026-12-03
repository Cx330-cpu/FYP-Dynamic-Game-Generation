extends "res://fyp_probe_imp401/probe_base.gd"

# U-11 recheck: Godot-side canonical text and hash of the historical Task 3.10
# fixtures 16 and 17 (copied read-only into the disposable project). The recorded
# fixture-17 hash is reported next to the recomputation and is never used as an
# expected value.

const DATA := "res://fyp_probe_imp401/data/"


func run() -> Dictionary:
	var out := {}
	for fname in ["16_repaired_candidate_world.json", "17_expected_s2_world_snapshot.json"]:
		var text := FileAccess.get_file_as_string(DATA + fname)
		var entry := {"file": fname, "utf8_bytes": text.to_utf8_buffer().size(),
			"file_sha256": CanonicalHash.sha256_hex(FileAccess.get_file_as_bytes(DATA + fname))}
		var parsed := CanonicalHash.parse_json(text)
		if parsed.ok:
			var h := CanonicalHash.compute_world_state_hash(parsed.value)
			entry.preserving_reader = {"ok": h.ok, "recorded_state_hash": parsed.value.get("state_hash"),
				"recomputed_state_hash": h.hash, "canonical_text": h.text, "error": h.error,
				"world_version": parsed.value.get("world_version"), "state_stage": parsed.value.get("state_stage")}
		else:
			entry.preserving_reader = {"ok": false, "error": parsed.error}
		var builtin = JSON.parse_string(text)
		if typeof(builtin) == TYPE_DICTIONARY:
			var hb := CanonicalHash.compute_world_state_hash(builtin)
			entry.godot_builtin_json = {"ok": hb.ok, "recomputed_state_hash": hb.hash, "error": hb.error}
		else:
			entry.godot_builtin_json = {"ok": false, "error": "JSON.parse_string failed"}
		out[fname] = entry
	return {"fixtures": out}
