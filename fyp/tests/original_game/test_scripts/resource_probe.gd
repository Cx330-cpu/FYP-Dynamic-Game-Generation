extends Node

func record(id: String, name_text: String, source: String, action: String, expected: String, actual: String, ok: bool) -> void:
	print("FYP_CASE " + JSON.stringify({
		"id": id, "name": name_text, "source": source, "input": action,
		"expected": expected, "actual": actual, "status": "PASS" if ok else "FAIL"
	}))


func _ready() -> void:
	call_deferred("inspect_project")


func inspect_project() -> void:
	var missing: Array[String] = []
	for singleton_name in ["procam", "Globals", "DialogueManager", "SceneManager", "MusicPlayer"]:
		var singleton = get_tree().root.get_node_or_null(singleton_name)
		if singleton == null or not singleton.is_node_ready() or not singleton.get_script():
			missing.append(singleton_name)
	record("autoload", "Autoload nodes ready", "project.godot [autoload]", "Inspect root after startup", "Five scripted ready nodes", "Missing or unready: " + str(missing), missing.is_empty())

	var groups = JSON.parse_string(FileAccess.get_file_as_string("res://fyp_probe/resources.json"))
	for group in ["scripts", "content", "assets"]:
		var failed: Array[String] = []
		for path in groups[group]:
			var res := ResourceLoader.load(path)
			if res == null or (res is GDScript and not res.can_instantiate() and not res.is_tool()):
				failed.append(path)
		record(group, "Load " + group, "Tracked upstream resources (list in resource-manifest.json)", "ResourceLoader.load each listed path", "All requested paths load", "%d paths, failed: %s" % [groups[group].size(), failed], not groups[group].is_empty() and failed.is_empty())

	var menu_path = ProjectSettings.get_setting("application/run/main_scene")
	var menu = load(menu_path).instantiate()
	add_child(menu)
	var initially_hidden = not menu.help_panel.visible
	menu.help.pressed.emit()
	var connected = menu.play.pressed.is_connected(menu.start_game)
	var actual = "initially hidden=%s, now visible=%s, Play connected=%s" % [initially_hidden, menu.help_panel.visible, connected]
	record("menu", "Configured main menu ready", str(menu_path) + ", Scripts/main_menu.gd::_ready", "Instantiate configured PackedScene and emit Help button pressed", "Menu hides help at startup and toggles it on button press", actual, initially_hidden and menu.help_panel.visible and connected)
	print("FYP_DONE")
	get_tree().quit()
