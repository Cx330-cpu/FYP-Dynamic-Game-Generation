class_name SessionTelemetry extends Node

## Append-only JSONL session log of the goal world (IMP-702 Game Environment
## Specification §9). Records engine facts only; it never changes world state.
## Default path user://imp702_sessions/<run_id>.jsonl; override the directory with
## --fyp-telemetry-dir=<abs path> or FYP_TELEMETRY_DIR.

const DEFAULT_DIR := "user://imp702_sessions"

var run_id := ""
var path := ""
var events: Array = []
var _file: FileAccess
var _t0 := 0


func open_session(id: String, header: Dictionary) -> void:
	events.clear()
	run_id = id
	_t0 = Time.get_ticks_msec()
	var dir := OS.get_environment("FYP_TELEMETRY_DIR")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--fyp-telemetry-dir="):
			dir = a.substr(20)
	if dir == "":
		dir = DEFAULT_DIR
	DirAccess.make_dir_recursive_absolute(dir)
	path = dir.path_join("%s.jsonl" % id)
	_file = FileAccess.open(path, FileAccess.WRITE)
	record("session_start", header)


func record(event: String, data: Dictionary = {}) -> void:
	var row := {"event": event, "t_ms": Time.get_ticks_msec() - _t0, "world_version": WorldRegistry.world_version,
		"generation": WorldRegistry.generation, "data": data}
	events.append(row)
	if _file:
		var line := CanonicalHash.plain_json(row)
		if line.ok:
			_file.store_line(line.text)
			_file.flush()


func count(event: String) -> int:
	return events.filter(func(e): return e.event == event).size()


func close_session(reason: String, data: Dictionary = {}) -> void:
	if _file == null:
		return
	var d := data.duplicate()
	d["reason"] = reason
	d["duration_s"] = (Time.get_ticks_msec() - _t0) / 1000.0
	record("session_end", d)
	_file.close()
	_file = null
