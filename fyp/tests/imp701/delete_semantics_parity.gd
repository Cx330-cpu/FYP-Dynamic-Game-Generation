extends SceneTree

## Runs the shared delete-sentinel cases through the production Godot PatchSemantics
## and writes the results for comparison with the Python reference.
func _init() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	var cases: Array = JSON.parse_string(FileAccess.get_file_as_string(args.cases))
	var semantics = load("res://Scripts/World/patch_semantics.gd")
	var out := []
	for c in cases:
		if c.kind == "merge":
			out.append({"id": c.id, "result": semantics.recursive_merge(c.base, c.patch)})
		else:
			var runtime: Dictionary = c.base.duplicate(true)
			var err: String = semantics._apply_adjustment(runtime, {"path": c.path, "value": c.value})
			out.append({"id": c.id, "result": runtime, "error": err})
	var f := FileAccess.open(args.out, FileAccess.WRITE)
	f.store_string(JSON.stringify(out, "", true))
	f.close()
	quit(0)
