class_name DialogueAdapter extends RefCounted

## Turns a v1.2.1 Dialogue entity into a Dialogue Manager resource without ever
## placing generated text in Dialogue Manager source.
##
## Dialogue Manager 2.44 interprets `{{...}}` replacements, `[[a|b]]` random groups,
## inline `[do ...]` / `[set ...]` mutations and `[if ...]` conditionals inside line
## text, and it restores `\[` escapes before evaluating conditionals. The compiled
## source therefore contains only engine-owned tokens:
##     ~ fyp_n0
##     {{fyp_name()}}: {{fyp_text(0)}}
##     - {{fyp_text(1)}} [if fyp_ok(1)] => fyp_c1
##     ~ fyp_c1
##     do fyp_pick(1)
##     => fyp_n2
## and the bridge returns text with `[` / `]` replaced by BBCode `[lb]` / `[rb]` in one
## pass, which Dialogue Manager shows literally and never parses as markup.

const END := "END"
const DMConstants = preload("res://addons/dialogue_manager/constants.gd")


## Text for a Dialogue Manager line: BBCode brackets plus a doubled backslash before a
## bracket, because DialogueManagerParser.extract_markers consumes "\[" and "\]".
static func escape(text: String) -> String:
	var out := PackedStringArray()
	for i in text.length():
		var ch := text[i]
		if ch == "\\" and i + 1 < text.length() and (text[i + 1] == "[" or text[i + 1] == "]"):
			out.append("\\\\")
		elif ch == "[":
			out.append("[lb]")
		elif ch == "]":
			out.append("[rb]")
		else:
			out.append(ch)
	return "".join(out)


## Text for a plain RichTextLabel (no Dialogue Manager processing).
static func escape_bbcode(text: String) -> String:
	var out := PackedStringArray()
	for i in text.length():
		var ch := text[i]
		if ch == "[":
			out.append("[lb]")
		elif ch == "]":
			out.append("[rb]")
		else:
			out.append(ch)
	return "".join(out)


## Builds source and tables. `injected` are engine choices for the entry node:
## [{"text", "kind", "data"}]. Returns {"ok", "errors", "source", "texts", "choices", "entry_title"}.
static func build(dialogue: Dictionary, injected: Array = []) -> Dictionary:
	var errors: Array = []
	var nodes: Dictionary = dialogue.get("nodes", {})
	var entry: String = dialogue.get("entry_node", "")
	if not nodes.has(entry):
		return {"ok": false, "errors": ["entry_node '%s' is not a node" % entry]}
	var ids := nodes.keys()
	ids.sort()
	ids.erase(entry)
	ids.push_front(entry)
	var title := {}
	for i in ids.size():
		title[ids[i]] = "fyp_n%d" % i
	var texts: Array = []
	var choices: Array = []
	var lines := PackedStringArray()
	for nid in ids:
		var node = nodes[nid]
		if not node is Dictionary or typeof(node.get("text")) != TYPE_STRING:
			errors.append("node %s has no text" % nid)
			continue
		lines.append("~ " + title[nid])
		texts.append(node.text)
		lines.append("{{fyp_name()}}: {{fyp_text(%d)}}" % (texts.size() - 1))
		var node_choices: Array = []
		for c in node.get("choices", []):
			var next = c.get("next_node")
			if next != null and next != END and not nodes.has(next):
				errors.append("choice %s.%s -> unknown node '%s'" % [nid, c.get("id", "?"), next])
				continue
			node_choices.append({"kind": "authored", "node_id": nid, "choice": c, "text": c.get("text", ""),
				"next": END if next == null or next == END else title[next]})
		if nid == entry:
			for inj in injected:
				node_choices.append({"kind": inj.kind, "node_id": nid, "data": inj.get("data", {}), "text": inj.text, "next": END})
		for ch in node_choices:
			texts.append(str(ch.text))
			ch["text_index"] = texts.size() - 1
			choices.append(ch)
			var ci := choices.size() - 1
			lines.append("- {{fyp_text(%d)}} [if fyp_ok(%d)] => fyp_c%d" % [ch.text_index, ci, ci])
		if node_choices.is_empty():
			lines.append("=> END")
	for ci in choices.size():
		lines.append("~ fyp_c%d" % ci)
		lines.append("do fyp_pick(%d)" % ci)
		lines.append("=> " + choices[ci].next)
	return {"ok": errors.is_empty(), "errors": errors, "source": "\n".join(lines) + "\n", "texts": texts,
		"choices": choices, "entry_title": title[entry]}


## Parses engine-generated source; never asserts (create_resource_from_text does).
static func compile(source: String) -> Dictionary:
	var parser := DialogueManagerParser.new()
	parser.parse(source, "")
	var results: DialogueManagerParseResult = parser.get_data()
	var errors: Array = parser.get_errors()
	parser.free()
	if not errors.is_empty():
		return {"ok": false, "errors": errors.map(func(e): return "line %d: %s" % [e.line_number + 1,
			DMConstants.get_error_message(e.error)])}
	var resource := DialogueResource.new()
	resource.using_states = results.using_states
	resource.titles = results.titles
	resource.first_title = results.first_title
	resource.character_names = results.character_names
	resource.lines = results.lines
	resource.raw_text = source
	return {"ok": true, "resource": resource, "errors": []}


## Object handed to Dialogue Manager through extra_game_states. Only these four
## methods are reachable from the compiled source.
class Bridge extends RefCounted:
	var speaker := ""
	var texts: Array = []
	var allowed: Callable
	var picked: Callable

	func fyp_name() -> String:
		return DialogueAdapter.escape_bbcode(speaker)

	func fyp_text(i: int) -> String:
		return DialogueAdapter.escape(str(texts[i])) if i >= 0 and i < texts.size() else ""

	func fyp_ok(i: int) -> bool:
		return allowed.call(i)

	func fyp_pick(i: int) -> void:
		picked.call(i)
