extends CanvasLayer

@export_category("Health")
@export var gui_health_container: Control
@export var gui_heart_scene: PackedScene

@export_category("Interaction")
@export var interaction_container: Control
@export var interaction_label: Label
@export var interaction_button_sprite: Sprite2D

@export_category("Inventory")
@export var keys_label: Label
@export var coins_label: Label

@export var sword_gui: Control
@export var bow_gui: Control
@export var bomb_gui: Control

@export var red_orb_gui: Control
@export var blue_orb_gui: Control
@export var yellow_orb_gui: Control
@export var green_orb_gui: Control

var num_hearts: int
var hearts: Array[GUIHeart] = []

const HEALTH_PER_HEART := 4

## Goal world only: all four orb slots stay visible (missing orbs dimmed) under a
## committed-progress label, so the terminal objective is always on screen.
var orb_progress_label: Label

const MISSING_ORB_MODULATE := Color(0.2, 0.2, 0.2, 0.55)

func _ready() -> void:
	Globals.player_changed.connect(player_instantiated)
	Globals.inventory_changed.connect(update_inventory)
	if WorldRegistry.uses_goal_objective():
		orb_progress_label = Label.new()
		orb_progress_label.name = "OrbProgress"
		orb_progress_label.add_theme_font_override("font", keys_label.get_theme_font("font"))
		orb_progress_label.add_theme_font_size_override("font_size", 18)
		orb_progress_label.position = Vector2(42, 128)
		red_orb_gui.get_parent().get_parent().get_parent().add_child(orb_progress_label)
		ContentRuntime.goal.progress_changed.connect(_on_orb_progress)
		_on_orb_progress(ContentRuntime.goal.collected().size())

func _on_orb_progress(count: int) -> void:
	if orb_progress_label:
		orb_progress_label.text = "宝珠 %d/4" % count

func _show_orb(gui: Control, owned: bool) -> void:
	if orb_progress_label:
		gui.show()
		gui.modulate = Color.WHITE if owned else MISSING_ORB_MODULATE
	else:
		gui.visible = owned

func player_instantiated(player: Player) -> void:
	num_hearts = player.health.health_data.max_health / HEALTH_PER_HEART
	for c in gui_health_container.get_children():
		gui_health_container.remove_child(c)

	for k in num_hearts:
		var heartControl = gui_heart_scene.instantiate() as GUIHeart
		gui_health_container.add_child(heartControl)
		hearts.push_back(heartControl)

	player.health.health_changed.connect(update_hearts)
	player.interaction_finder.possible_interaction.connect(update_interaction)
	update_inventory(Globals.inventory)

func update_hearts(old: int, new: int) -> void:
	var hearts_to_enable = floor(new / HEALTH_PER_HEART)
	var excess = new % HEALTH_PER_HEART

	for k in hearts.size():
		if k < hearts_to_enable:
			hearts[k].set_heart(GUIHeart.HeartState.FULL)
		elif k == hearts_to_enable:
			match excess:
				3: hearts[k].set_heart(GUIHeart.HeartState.THREE_QUARTERS)
				2: hearts[k].set_heart(GUIHeart.HeartState.HALF)
				1: hearts[k].set_heart(GUIHeart.HeartState.QUARTER)
				0: hearts[k].set_heart(GUIHeart.HeartState.EMPTY)
		else:
			hearts[k].set_heart(GUIHeart.HeartState.EMPTY)

func update_interaction(interaction: InteractionArea) -> void:
	if interaction:
		interaction_container.show()
		interaction_label.text = interaction.action_name
	else:
		interaction_container.hide()
		interaction_label.text = ""

func update_inventory(inventory: Globals.Inventory) -> void:
	keys_label.text = str(inventory.keys)
	coins_label.text = str(inventory.coins)

	if inventory.has_sword():
		sword_gui.show()
	else:
		sword_gui.hide()

	if inventory.has_bow():
		bow_gui.show()
	else:
		bow_gui.hide()

	if inventory.has_bomb():
		bomb_gui.show()
	else:
		bomb_gui.hide()

	_show_orb(red_orb_gui, inventory.fire_orb)
	_show_orb(blue_orb_gui, inventory.water_orb)
	_show_orb(yellow_orb_gui, inventory.wind_orb)
	_show_orb(green_orb_gui, inventory.earth_orb)
