extends Node

## Opening of the goal world (IMP-702): the sanctuary voice states the four-orb objective
## without locations, holders or order. Its end is recorded once as opening_completed;
## on later visits (respawn, return through a generated exit) it does not replay.

const OPENING := "res://Dialogues/sanctuary_opening.dialogue"
const TITLE := "opening"

@export var dialogue_trigger_area: Area2D

var _resource: Resource


func _ready() -> void:
	if ContentRuntime.goal.opening_done():
		if dialogue_trigger_area:
			dialogue_trigger_area.queue_free()
		return
	_resource = load(OPENING)
	if dialogue_trigger_area and not ContentRuntime.adventure_start.pending:
		dialogue_trigger_area.body_entered.connect(_on_body_entered)


func _on_body_entered(body: Node2D) -> void:
	if not body is Player:
		return
	play_opening()


func play_opening() -> void:
	if is_instance_valid(dialogue_trigger_area):
		dialogue_trigger_area.queue_free()
	DialogueManager.dialogue_ended.connect(_on_dialogue_ended)
	DialogueManager.show_dialogue_balloon(_resource, TITLE)


func _on_dialogue_ended(resource: Resource) -> void:
	if resource != _resource:
		return
	DialogueManager.dialogue_ended.disconnect(_on_dialogue_ended)
	ContentRuntime.goal.complete_opening()
