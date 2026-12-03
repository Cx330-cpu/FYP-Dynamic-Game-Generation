extends Node

# Run as the main scene in a disposable, imported copy. A second root child
# owns the assertions so the upstream SceneManager can replace its main scene.
const MENU = "res://Scenes/main_menu.tscn"
const PROLOGUE = "res://Scenes/Levels/prologue_start.tscn"
const FIRE = "res://Scenes/Levels/Level1-Fireorb.tscn"
const WATER = "res://Scenes/Levels/Level2-Waterorb.tscn"
const FINAL = "res://Scenes/Levels/LevelFinal.tscn"
const EPILOGUE = "res://Scenes/Levels/epilogue.tscn"
const CREDITS = "res://Scenes/credits.tscn"
const BALLOON = "res://Scenes/UI/Dialogue/balloon.tscn"

const GLOBAL_SRC = "Scripts/Helpers/Globals.gd"
const PLAYER_SRC = "Scripts/Entities/Characters/Player/player.gd"
const HEALTH_SRC = "Scripts/Entities/Hazards/health.gd"
const ENEMY_SRC = "Scripts/Entities/Characters/Enemy/enemy.gd"
const BOW_SRC = "Scripts/Entities/Weapons/bow_weapon.gd"
const BOMB_SRC = "Scripts/Entities/Characters/Player/bomb_drop.gd"
const CHEST_SRC = "Scripts/Entities/Interactables/treasure_chest.gd"
const EXIT_SRC = "Scripts/Entities/Interactables/level_exit.gd"
const BOSS_SRC = "Scripts/boss_fight_controller.gd"
const END_SRC = "Scripts/epilogue_controller.gd"
const DIALOGUE_SRC = "Scenes/UI/Dialogue/balloon.gd"

var persistent_worker := false
var titles: Array = []
var utterances: Array = []
var endings: Array = []


func _ready() -> void:
	if persistent_worker:
		run.call_deferred()
	else:
		install_worker.call_deferred()


func install_worker() -> void:
	var worker = Node.new()
	worker.set_script(get_script())
	worker.name = "FYPProbeObserver"
	worker.persistent_worker = true
	get_tree().root.add_child(worker)


func check(id: String, title: String, source: String, stimulus: String, expected: String, actual: Variant, success: bool) -> void:
	print("FYP_CASE " + JSON.stringify({
		"id": id, "name": title, "source": source, "input": stimulus, "expected": expected,
		"actual": str(actual), "status": "PASS" if success else "FAIL"
	}))


func ticks(count: int) -> void:
	for index in count:
		await get_tree().process_frame


func wait_scene(path: String) -> bool:
	for index in 480:
		var scene = get_tree().current_scene
		if scene != null and scene.scene_file_path == path and not SceneManager.is_transitioning:
			await ticks(2)
			return true
		await get_tree().process_frame
	return false


func scene_node(path: NodePath) -> Node:
	return get_tree().current_scene.get_node(path)


func place_player(at: Vector2) -> void:
	Globals.player.velocity = Vector2.ZERO
	Globals.player.knockback_velocity = Vector2.ZERO
	Globals.player.global_position = at


func action(action_name: String, pressed := true) -> void:
	var event := InputEventAction.new()
	event.action = action_name
	event.pressed = pressed
	get_viewport().push_input(event, true)


func tap(action_name: String) -> void:
	action(action_name)
	action(action_name, false)


func inventory_values() -> Array:
	var inv = Globals.inventory
	return [inv.keys, inv.coins, inv.sword, inv.bow, inv.bomb, inv.boss_key,
		inv.fire_orb, inv.water_orb, inv.wind_orb, inv.earth_orb]


func fresh_inventory() -> Array:
	return [0, 0, false, false, false, false, false, false, false, false]


func exit_to(path: String) -> bool:
	# Stage only the starting position. The engine delivers body_entered.
	var shape = scene_node("LevelExit/CollisionShape2D")
	place_player(shape.global_position)
	return await wait_scene(path)


func balloon_node() -> Node:
	for child in get_tree().current_scene.get_children():
		if child.scene_file_path == BALLOON:
			return child
	return null


func finish_balloon(balloon: Node, choice_index := 0) -> Array:
	# Exercise the shipped button/label callbacks. Automatic lines keep their
	# original timers. Collect the response text actually selected, if any.
	var selected: Array = []
	for index in 700:
		if not is_instance_valid(balloon) or balloon.is_queued_for_deletion():
			break
		if balloon.dialogue_label.is_typing:
			balloon.dialogue_label.skip_typing()
		elif balloon.responses_menu.visible and balloon.dialogue_line.responses.size() > choice_index:
			var response = balloon.dialogue_line.responses[choice_index]
			selected.append(response.text)
			balloon.responses_menu.response_selected.emit(response)
		elif balloon.is_waiting_for_input:
			var event := InputEventAction.new()
			event.action = "dialogue_next"
			event.pressed = true
			balloon._on_balloon_gui_input(event)
		await get_tree().process_frame
	await ticks(2)
	return selected


func finish_visible_balloons() -> void:
	for child in get_tree().current_scene.get_children():
		if child.scene_file_path == BALLOON and not child.is_queued_for_deletion():
			await finish_balloon(child)


# Expected text is read from the authored dialogue file of the project under
# test, so the assertions hold for whichever localisation that file carries.
# Returns {"lines": [...spoken text...], "responses": [...]} for one title.
func authored(path: String, title: String) -> Dictionary:
	var result := {"lines": [], "responses": []}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return result
	var inside := false
	for raw in file.get_as_text().split("\n"):
		var line: String = raw.strip_edges()
		if line.begins_with("~ "):
			inside = line.substr(2).strip_edges() == title
			continue
		if not inside or line == "" or line.begins_with("[") or line.begins_with("=>"):
			continue
		if line.begins_with("- "):
			result.responses.append(line.substr(2).strip_edges())
		elif raw.begins_with("\t"):
			continue
		elif line.find(": ") > 0:
			result.lines.append(line.substr(line.find(": ") + 2).strip_edges())
	return result


func run() -> void:
	await ticks(3)
	seed(7613)
	DialogueManager.passed_title.connect(func(title): titles.append(title))
	DialogueManager.got_dialogue.connect(func(line): utterances.append(line.text))
	DialogueManager.dialogue_ended.connect(func(resource): endings.append(resource.resource_path))
	check("initial_inventory", "Cold-process inventory", GLOBAL_SRC,
		"Read the freshly initialized Autoload before the first menu.", "Zero keys and coins; all eight flags false.",
		inventory_values(), inventory_values() == fresh_inventory())

	SceneManager.change_scene(MENU)
	if await wait_scene(MENU):
		scene_node(".").play.pressed.emit()
	var started: bool = await wait_scene(PROLOGUE)
	check("menu_start", "Play starts the prologue", "Scripts/main_menu.gd; addons/scene_manager/SceneManager.gd",
		"Emit the configured menu Play button's pressed signal.", PROLOGUE,
		get_tree().current_scene.scene_file_path, started)
	if started:
		await test_prologue()
		var reached_fire: bool = await exit_to(FIRE)
		check("exit_fire", "Prologue exit loads Fire", EXIT_SRC + "; " + PROLOGUE,
			"Place the player in the configured LevelExit shape.", FIRE, get_tree().current_scene.scene_file_path, reached_fire)
		if reached_fire:
			await test_fire()
			var fire_player_id := Globals.player.get_instance_id()
			var reached_water: bool = await exit_to(WATER)
			var fresh_actor: bool = reached_water and Globals.player.get_instance_id() != fire_player_id
			var persisted: bool = Globals.inventory.fire_orb and Globals.inventory.bow
			check("exit_water", "Fire exit preserves inventory and replaces the player", FIRE + "; Scripts/Helpers/player_spawn.gd",
				"Enter the Fire exit after obtaining bow and Fire orb.", "Water scene; distinct player actor; both flags preserved.",
				[get_tree().current_scene.scene_file_path, fresh_actor, persisted], reached_water and fresh_actor and persisted)
			if reached_water:
				await test_water()
				var reached_final: bool = await exit_to(FINAL)
				check("exit_final", "Water exit loads the final level", WATER + "; " + EXIT_SRC,
					"Place the player in the Water exit trigger.", FINAL, get_tree().current_scene.scene_file_path, reached_final)
				if reached_final:
					await test_final()
					await test_endings_and_restart()

	await test_limits()
	print("FYP_DONE")
	get_tree().quit(0)


func test_prologue() -> void:
	var p := Globals.player
	var marker = scene_node("PlayerSpawn/SpawnPoint")
	check("spawn_player", "Player scene and authored spawn", "Scripts/Helpers/player_spawn.gd; " + PROLOGUE,
		"Read the player published during prologue initialization.", "player.tscn under Prologue at its SpawnPoint.",
		[p.scene_file_path, p.global_position, marker.global_position],
		p.scene_file_path.ends_with("/player.tscn") and p.get_parent() == get_tree().current_scene and p.global_position.is_equal_approx(marker.global_position))
	var defaults = [p.health.health_data.health, p.speed, p.speed_reduced, p.acceleration, p.deceleration, p.turn_speed, str(p.state_machine.current_state.name)]
	check("player_defaults", "Player configuration and initial state", PLAYER_SRC + "; Resources/Entities/Characters/player_data_default.tres",
		"Read initialized actor state.", "[20, 250, 125, 900, 1000, 8, State_Idle]", defaults,
		defaults == [20, 250.0, 125.0, 900.0, 1000.0, 8.0, "State_Idle"])
	var origin := p.global_position
	Input.action_press("move_right")
	await ticks(12)
	var moved := p.global_position - origin
	check("move_input", "Held input moves the player", PLAYER_SRC + "; Scripts/Entities/Characters/Player/State Machine/States/state_walk.gd",
		"Hold move_right for 12 frames at 60 Hz.", "Positive horizontal displacement; no vertical drift; Walk state.",
		[moved, p.state_machine.current_state.name], moved.x > 0 and absf(moved.y) < 0.1 and p.state_machine.current_state is State_Walk)
	Globals.lock_controls()
	var locked_at := p.global_position
	await ticks(7)
	var held_still := p.global_position.is_equal_approx(locked_at)
	Input.action_release("move_right")
	Globals.unlock_controls()
	check("lock_controls", "Control lock suppresses held movement", PLAYER_SRC + "; " + GLOBAL_SRC,
		"Lock with move_right held, release and unlock.", "Stationary while locked; enabled after unlock.",
		[held_still, p.controls_enabled], held_still and p.controls_enabled)

	tap("attack")
	action("aim")
	action("aim", false)
	tap("bomb")
	check("weapon_gate", "Starting equipment gates all attacks", PLAYER_SRC + "; " + BOMB_SRC,
		"Send attack, aim/release and bomb without unlocks.", "Idle state, no sword/bow, no bomb actor.",
		[p.state_machine.current_state.name, p.combat_manager.has_sword, p.combat_manager.has_bow, count_bombs()],
		p.state_machine.current_state is State_Idle and not p.combat_manager.has_sword and not p.combat_manager.has_bow and count_bombs() == 0)

	var area = scene_node("DialogueAreaTrigger")
	place_player(area.get_node("CollisionShape2D").global_position)
	await ticks(6)
	var balloon = balloon_node()
	var first_text: String = balloon.dialogue_line.text if balloon else ""
	var prologue_lines: Array = authored("res://Dialogues/prologue.dialogue", "prologue").lines
	check("prologue_dialogue", "Player area starts authored voice dialogue", PROLOGUE + "; Scripts/prologue_start.gd; Dialogues/prologue.dialogue",
		"Move player into the prologue Area2D; observe imported resource and first line.", "One-shot area removed; title prologue; first line equals the first authored line of ~ prologue.",
		[is_instance_valid(area), titles, first_text], not is_instance_valid(area) and titles.has("prologue") and prologue_lines.size() > 0 and first_text == prologue_lines[0])
	if balloon:
		await finish_balloon(balloon)
	check("dialogue_end", "Dialogue completion removes balloon and emits end", DIALOGUE_SRC + "; addons/dialogue_manager/dialogue_manager.gd",
		"Skip typewriter and advance prologue lines using the balloon callback.", "Last authored line (Fire Realm) was shown; end identifies prologue resource; balloon removed.",
		[utterances.back() if utterances else "", endings, balloon_node() == null], prologue_lines.size() > 0 and utterances.has(prologue_lines.back()) and endings.has("res://Dialogues/prologue.dialogue") and balloon_node() == null)
	var door = scene_node("Door")
	var initially_closed: bool = not door.is_open
	scene_node("SwitchDoor").interaction_area.interact.emit()
	await ticks(2)
	check("switch_door", "Prologue switch unlocks its door", PROLOGUE + "; Scripts/Entities/Interactables/switch.gd",
		"Emit the authored SwitchDoor interaction; inspect door and collider.", "Closed before, open and nonblocking afterwards.",
		[initially_closed, door.is_open, door.collision.disabled], initially_closed and door.is_open and door.collision.disabled)
	var secret = scene_node("SecretCoins")
	scene_node("SwitchSecret").interaction_area.interact.emit()
	await ticks(620)
	var created := 0
	for m in secret.markers:
		for child in m.get_children():
			if child.scene_file_path == "res://Scenes/Entities/Objects/coin.tscn":
				created += 1
	check("secret_coins", "Secret switch spawns delayed coin actors", PROLOGUE + "; Scripts/Levels/secret_coins.gd",
		"Trigger secret switch and wait ten simulated seconds.", "Two coin scene instances on the two authored markers.",
		[secret.spawned, created], secret.spawned and created == 2)


func count_bombs() -> int:
	var n := 0
	for child in get_tree().root.get_children():
		if child is Bomb:
			n += 1
	return n


func test_fire() -> void:
	var p := Globals.player
	var hp_events: Array = []
	p.health.health_changed.connect(func(old, new_hp): hp_events.append([old, new_hp]))
	p.hurtbox.take_damage(3, p.global_position + Vector2.LEFT, 20)
	var knockback := p.knockback_velocity
	check("player_damage", "Hurtbox applies damage and knockback", PLAYER_SRC + "; Scripts/Entities/Hazards/hurtbox.gd",
		"Call the player's real HurtBox with damage 3, knockback 20 from the left.", "20 to 17 HP; rightward knockback; Health signal [20,17].",
		[p.health.health_data.health, knockback, hp_events], p.health.health_data.health == 17 and knockback.x > 0 and hp_events.has([20, 17]))
	place_player(Vector2(15000, 15000))
	var enemy: Enemy = load("res://Scenes/Entities/Characters/slime.tscn").instantiate()
	enemy.position = Vector2(16000, 15000)
	get_tree().current_scene.add_child(enemy)
	check("enemy_defaults", "Instantiated slime initializes independently", ENEMY_SRC + "; Scenes/Entities/Characters/slime.tscn",
		"Instantiate stock slime in empty space in Fire scene.", "20 HP, Idle state and reference to active player.",
		[enemy.health.health_data.health, enemy.state_machine.current_state.name, enemy.player == p],
		enemy.health.health_data.health == 20 and enemy.state_machine.current_state is EnemyState_Idle and enemy.player == p)
	var bare_idle: bool = enemy.animation.has_animation("idle")
	var bare_walk: bool = enemy.animation.has_animation("walk")
	var prefixed_idle: bool = enemy.animation.has_animation("Slime/idle")
	var prefixed_walk: bool = enemy.animation.has_animation("Slime/walk")
	check("enemy_animation", "Slime animation names match Enemy.update_animation", ENEMY_SRC + "; Scenes/Entities/Characters/slime.tscn",
		"After spawning the stock slime, ask AnimationPlayer for the bare names used by update_animation.",
		"idle and walk are directly playable. The scene stores them in the Slime library.",
		[bare_idle, bare_walk, prefixed_idle, prefixed_walk],
		bare_idle and bare_walk)
	var origin := enemy.global_position
	var saw_wander := false
	for index in 170:
		await get_tree().process_frame
		if enemy.state_machine.current_state is EnemyState_Wander:
			saw_wander = true
		if saw_wander and origin.distance_to(enemy.global_position) > 1:
			break
	check("enemy_wander", "Slime transitions from idle to wandering", ENEMY_SRC + "; Scripts/Entities/Characters/Enemy/State Machine/States/enemy_state_wander.gd",
		"Allow the enemy state machine and physics to run at 60 Hz.", "Observe Wander and displacement greater than one pixel.",
		[saw_wander, enemy.global_position - origin], saw_wander and origin.distance_to(enemy.global_position) > 1)
	var damage_log: Array = []
	var death_events: Array = []
	enemy.health.health_changed.connect(func(a, b): damage_log.append([a,b]))
	enemy.health.died.connect(func(): death_events.append(true))
	enemy.hurtbox.take_damage(7, enemy.global_position - Vector2.RIGHT, 2)
	enemy.hurtbox.take_damage(30, enemy.global_position - Vector2.RIGHT, 0)
	await ticks(3)
	check("enemy_damage_death", "Enemy HP, death signal and removal", ENEMY_SRC + "; " + HEALTH_SRC,
		"Apply seven and thirty damage through stock slime's HurtBox and observe Health signals.", "20→13→0; one death event; actor freed.",
		[damage_log, death_events.size(), is_instance_valid(enemy)], damage_log == [[20,13],[13,0]] and death_events.size() == 1 and not is_instance_valid(enemy))

	var spike = scene_node("SpikeSpin")
	var gate_switch = scene_node("Switch-DoorLeft")
	var left_door = scene_node("Door-Left")
	var switch_was_hidden: bool = not gate_switch.visible and not gate_switch.interaction_area.monitorable
	spike.health.apply_damage(spike.health.health_data.health)
	await ticks(2)
	var switch_available: bool = gate_switch.visible and gate_switch.interaction_area.monitorable
	gate_switch.interaction_area.interact.emit()
	await ticks(2)
	check("spike_switch", "Fire hazard death unlocks the left switch", FIRE + "; Scenes/Entities/Hazards/spike_spin.tscn",
		"Deplete SpikeSpin HP, then interact with the newly enabled switch.", "Previously hidden switch becomes interactable; linked door opens.",
		[switch_was_hidden, switch_available, left_door.is_open], switch_was_hidden and switch_available and left_door.is_open)

	var door = scene_node("Door")
	door.interaction_area.interact.emit()
	await ticks(2)
	var blocked: bool = not door.is_open and not door.collision.disabled and Globals.inventory.keys == 0
	var key = scene_node("Key")
	tap("primary")
	var still_present: bool = is_instance_valid(key) and not key.is_queued_for_deletion()
	p.rotation = 0
	place_player(key.global_position + Vector2.DOWN * 43)
	await ticks(6)
	var targeted: bool = p.interaction_finder.nearest_interaction == key.interaction
	tap("primary")
	await ticks(3)
	check("key_interaction", "Primary interacts only with a nearby key", "Scripts/Entities/Characters/Player/interaction_finder.gd; Scripts/Entities/Objects/key.gd",
		"Send primary out of range, then stage player facing key, await physics and send primary via viewport.",
		"Out of range key survives; near key selected, freed, keys=1.",
		[still_present, targeted, is_instance_valid(key), Globals.inventory.keys], still_present and targeted and not is_instance_valid(key) and Globals.inventory.keys == 1)
	door.interaction_area.interact.emit()
	await ticks(3)
	check("key_gate", "Key door denies empty inventory and consumes one key", "Scripts/Entities/Interactables/door.gd; " + FIRE,
		"Activate the same Fire door before and after collecting its key.", "Initially closed, then open, collider disabled, keys=0.",
		[blocked, door.is_open, door.collision.disabled, Globals.inventory.keys], blocked and door.is_open and door.collision.disabled and Globals.inventory.keys == 0)

	var coin = scene_node("Coins/Coin")
	var coins_before: int = Globals.inventory.coins
	place_player(coin.global_position)
	await ticks(5)
	check("coin_pickup", "Body overlap collects a coin", "Scripts/Entities/Objects/coin.gd; Scenes/Entities/Objects/coin.tscn",
		"Place the active player on a Fire level coin and let physics deliver body_entered.", "Coin removed; count increases by one.",
		[coins_before, Globals.inventory.coins, is_instance_valid(coin)], Globals.inventory.coins == coins_before + 1 and not is_instance_valid(coin))

	place_player(Vector2(15000,15000))
	var chest = scene_node("TreasureChest")
	var rewards: Array = []
	chest.chest_opened_type.connect(func(kind): rewards.append(kind))
	chest.interaction.interact.emit()
	chest.interaction.interact.emit()
	await ticks(4)
	check("bow_reward", "Fire chest grants the bow once", CHEST_SRC + "; Scripts/Entities/Characters/Player/combat_manager.gd",
		"Emit chest interaction twice before end of frame.", "One BOW signal (2), one equipped bow, chest removed.",
		[rewards, Globals.inventory.bow, p.combat_manager.has_bow, is_instance_valid(chest)],
		rewards == [TreasureChest.ChestType.BOW] and Globals.inventory.bow and is_instance_valid(p.combat_manager.bow) and not is_instance_valid(chest))
	var bow = p.combat_manager.bow
	action("aim")
	var first = bow.arrow
	var aiming: bool = p.state_machine.current_state is State_Bow and is_instance_valid(first)
	action("aim", false)
	await ticks(3)
	check("bow_early", "Releasing an uncharged bow discards the arrow", BOW_SRC,
		"Press aim and immediately release through viewport.", "Aiming created an arrow; arrow removed without launch; idle.",
		[aiming, is_instance_valid(first), p.state_machine.current_state.name], aiming and not is_instance_valid(first) and p.state_machine.current_state is State_Idle)
	action("aim")
	await ticks(65)
	var shot = bow.arrow
	var charged: bool = bow.can_shoot
	action("aim", false)
	var launched: bool = is_instance_valid(shot) and shot.get_parent() == get_tree().root
	var speed: float = shot.linear_velocity.length() if is_instance_valid(shot) else -1
	var damage: int = shot.hitbox.damage_amount if is_instance_valid(shot) else -1
	check("bow_shot", "Charged bow launches configured arrow", BOW_SRC + "; Scripts/Entities/Hazards/arrow.gd",
		"Hold aim through the original one-second timer, release, inspect projectile.", "Root-owned projectile at speed 500, damage 2.",
		[charged, launched, speed, damage], charged and launched and is_equal_approx(speed,500.0) and damage == 2)

	var orb = scene_node("Orb")
	orb.interaction.interact.emit()
	await ticks(2)
	check("fire_orb", "Fire orb collection sets its flag", FIRE + "; Scripts/Entities/Objects/orb.gd",
		"Emit the authored Fire orb interaction.", "Fire flag true; Water false; scene actor removed.",
		[Globals.inventory.fire_orb, Globals.inventory.water_orb, is_instance_valid(orb)], Globals.inventory.fire_orb and not Globals.inventory.water_orb and not is_instance_valid(orb))


func test_water() -> void:
	var boss = scene_node("LeftRoom/BOSS-SpikeSpin")
	var door = scene_node("LeftRoom/Boss-Door")
	var chest = scene_node("LeftRoom/Bombs-TreasureChest")
	# Emit the existing area signal so the player does not receive boss contact
	# damage during the following assertions on the distinct gate state.
	scene_node("LeftRoom/Boss-Trigger").body_entered.emit(Globals.player)
	await ticks(3)
	var gated: bool = not door.is_open and not chest.visible and not chest.interaction.monitorable
	check("water_boss_gate", "Water boss arena closes door and hides reward", WATER + "; Scripts/Entities/Interactables/door.gd",
		"Emit authored boss-trigger body_entered with the real Player.", "Door closed, bomb chest hidden and interaction disabled.",
		[door.is_open, chest.visible, chest.interaction.monitorable], gated)
	boss.health.apply_damage(boss.health.health_data.max_health)
	await ticks(4)
	var removed := 0
	for idx in range(10,14):
		if get_tree().current_scene.get_node_or_null("Coins/Coin%d" % idx) == null:
			removed += 1
	check("water_boss_reward", "Water boss death changes four linked outcomes", WATER + "; Scenes/Entities/Hazards/spike_spin.tscn",
		"Deplete authored Water boss Health; evaluate the connected scene objects and dialogue.",
		"Door opens, chest enabled, four named coins removed, got_bomb title begins.",
		[door.is_open, chest.visible, chest.interaction.monitorable, removed, titles.has("got_bomb")],
		door.is_open and chest.visible and chest.interaction.monitorable and removed == 4 and titles.has("got_bomb"))
	await finish_visible_balloons()
	var before: bool = Globals.inventory.bomb
	chest.interaction.interact.emit()
	await ticks(3)
	check("bomb_reward", "Collecting the boss chest grants bombs", CHEST_SRC + "; " + WATER,
		"Open the enabled bomb chest after the boss death dialogue.", "Bomb flag changes false to true; chest removed.",
		[before, Globals.inventory.bomb, is_instance_valid(chest)], not before and Globals.inventory.bomb and not is_instance_valid(chest))
	var p := Globals.player
	var wall = scene_node("TopPart/DestructableWall-SWITCH_DOOR-KEY")
	var dropper = p.get_node("BombDrop")
	p.rotation = 0
	# Isolate the interaction from the tile-map and other arrow dispensers.
	# Stage the unmodified wall and player in empty space at blast distance.
	wall.global_position = Vector2(15000,15000)
	place_player(wall.global_position + Vector2.DOWN * 85)
	await ticks(3)
	tap("bomb")
	tap("bomb")
	var locked: bool = not dropper.can_drop
	var bomb_count := count_bombs()
	var initial_wall_hp: int = wall.health.health_data.health
	place_player(Vector2(15250,15250))
	await ticks(325)
	check("bomb_cooldown", "Bomb input enforces timed reuse", BOMB_SRC + "; Scenes/Entities/Characters/player.tscn",
		"Press bomb twice in one frame; wait beyond the five-second fuse and drop cooldown.", "One bomb, cooldown locks then permits another drop, expired bomb freed.",
		[bomb_count, locked, dropper.can_drop, count_bombs()], bomb_count == 1 and locked and dropper.can_drop and count_bombs() == 0)
	check("bomb_wall", "Explosion breaks a destructible wall", "Scripts/Entities/Hazards/bomb.gd; Scripts/Entities/Interactables/destructable_wall.gd",
		"Place an authored 100 HP wall within blast radius, retreat and allow physics to resolve the explosion.",
		"100→0 HP; wall collider disabled and destroyed texture applied.",
		[initial_wall_hp, wall.health.health_data.health, wall.collision.disabled, wall.sprite.texture == wall.destroyed_texture],
		initial_wall_hp == 100 and wall.health.health_data.health == 0 and wall.collision.disabled and wall.sprite.texture == wall.destroyed_texture)
	var orb = scene_node("Orb")
	orb.interaction.interact.emit()
	await ticks(2)
	check("water_orb", "Water orb collection preserves Fire orb", WATER + "; Scripts/Entities/Objects/orb.gd",
		"Activate the Water orb interaction.", "Water and Fire flags true; Water orb actor removed.",
		[Globals.inventory.water_orb, Globals.inventory.fire_orb, is_instance_valid(orb)], Globals.inventory.water_orb and Globals.inventory.fire_orb and not is_instance_valid(orb))


func test_final() -> void:
	var p := Globals.player
	place_player(Vector2(15000, 15000))
	await ticks(3)
	var chest = scene_node("SWORD-TreasureChest")
	var before_sword: bool = Globals.inventory.sword
	chest.interaction.interact.emit()
	await ticks(6)
	var sword = p.combat_manager.sword
	check("sword_unlock", "Final chest grants the sword once", CHEST_SRC + "; " + PLAYER_SRC,
		"Emit the authored sword-chest interaction and wait for the deferred weapon node.",
		"Inventory sword becomes true; CombatManager holds a sword whose data damage is 5.",
		[before_sword, Globals.inventory.sword, is_instance_valid(sword), sword.damage if is_instance_valid(sword) else -1],
		not before_sword and Globals.inventory.sword and is_instance_valid(sword) and is_equal_approx(sword.damage, 5.0))

	var opened := false
	var window := false
	tap("attack")
	for index in 40:
		await get_tree().process_frame
		if p.state_machine.current_state is State_Attack and sword.hitbox.monitoring:
			opened = true
		if opened and not sword.hitbox.monitoring and p.state_machine.current_state is State_Idle:
			window = true
			break
	check("melee_window", "Attack animation opens then closes the sword hitbox", "Scripts/Entities/Characters/Player/State Machine/States/state_attack.gd; Scenes/Entities/Characters/player.tscn",
		"Press attack and sample the live sword hitbox for 40 frames at 60 Hz.",
		"State_Attack with monitoring true, then Idle with monitoring false.",
		[opened, window, p.state_machine.current_state.name, sword.hitbox.monitoring],
		opened and window and not sword.hitbox.monitoring)

	var boss: Enemy = scene_node("FinalBoss")
	var controller = scene_node("BossFightController")
	var hp_before: int = boss.health.health_data.health
	var was_invincible: bool = boss.hurtbox.invincible
	boss.hurtbox.take_damage(50, boss.global_position, 0)
	check("boss_invincible", "Final boss ignores damage until the laser", BOSS_SRC + "; Scripts/Entities/Hazards/hurtbox.gd",
		"Call the authored boss HurtBox for 50 damage while the controller's invincible flag is set.",
		"Starts invincible at 500 HP and remains 500.",
		[was_invincible, hp_before, boss.health.health_data.health, boss.hurtbox.invincible],
		was_invincible and hp_before == 500 and boss.health.health_data.health == 500 and boss.hurtbox.invincible)

	controller.laser.hit.emit(boss)
	await ticks(2)
	check("laser_boss", "Laser hit signal breaks invincibility and applies 490 damage", BOSS_SRC + "; Scripts/Entities/Objects/laser.gd",
		"Emit the existing Laser.hit signal with the FinalBoss node. Do not solve the mirror puzzle.",
		"Invincibility cleared, HP 500 to 10, title laser_done observed.",
		[boss.hurtbox.invincible, boss.health.health_data.health, titles.has("laser_done")],
		not boss.hurtbox.invincible and boss.health.health_data.health == 10 and titles.has("laser_done"))

	boss.health.apply_damage(10)
	await ticks(3)
	check("boss_death", "Remaining health emits death and the enemy-done line", BOSS_SRC + "; " + ENEMY_SRC,
		"Apply the remaining 10 HP through the boss Health node.",
		"Boss freed and title enemy_done observed.",
		[is_instance_valid(boss), titles.has("enemy_done")],
		not is_instance_valid(boss) and titles.has("enemy_done"))
	await finish_visible_balloons()


func test_endings_and_restart() -> void:
	var reached: bool = await exit_to(EPILOGUE)
	check("exit_epilogue", "Final exit loads the epilogue", EXIT_SRC + "; Scenes/Levels/LevelFinal.tscn",
		"Place the player in the final LevelExit.", EPILOGUE, get_tree().current_scene.scene_file_path, reached)
	if not reached:
		return
	var incomplete = await await_balloon(240)
	var no_orb: Dictionary = authored("res://Dialogues/epilogue.dialogue", "intro_no_orb")
	var united_line: String = str(authored("res://Dialogues/epilogue.dialogue", "intro").lines.front())
	var opening: String = str(no_orb.lines.front())
	var saw_opening: bool = utterances.has(opening)
	var united_yet: bool = utterances.has(united_line)
	check("incomplete_ending", "Missing orbs select the incomplete epilogue", END_SRC + "; Dialogues/epilogue.dialogue",
		"Enter the epilogue with only Fire and Water orbs and wait for the two-second timer.",
		"Title intro_no_orb and its first authored line; the united line is absent.",
		[titles.has("intro_no_orb"), saw_opening, united_yet, incomplete != null],
		incomplete != null and titles.has("intro_no_orb") and saw_opening and not united_yet)
	var selected: Array = []
	if incomplete:
		selected = await finish_balloon(incomplete, 0)
	check("dialogue_choice", "Incomplete epilogue accepts the first response", DIALOGUE_SRC + "; Dialogues/epilogue.dialogue",
		"Select response index 0 through the balloon's response_selected signal.",
		"Selected text is the authored first response.",
		selected, selected.size() > 0 and no_orb.responses.size() > 0 and selected[0] == no_orb.responses[0])
	var credits_reached: bool = await wait_scene(CREDITS)
	check("credits_transition", "Finished epilogue resource loads credits", END_SRC + "; Scripts/credits.gd",
		"Let the incomplete dialogue reach END.", CREDITS, get_tree().current_scene.scene_file_path, credits_reached)
	if credits_reached:
		scene_node("VBoxContainer/Back").pressed.emit()
		await wait_scene(MENU)

	Globals.inventory_set_orb(Globals.Inventory.ORB_TYPE.YELLOW_ORB)
	Globals.inventory_set_orb(Globals.Inventory.ORB_TYPE.GREEN_ORB)
	SceneManager.change_scene(EPILOGUE)
	var full_scene: bool = await wait_scene(EPILOGUE)
	var full_balloon: Node = null
	if full_scene:
		full_balloon = await await_balloon(240)
	var united: bool = utterances.has(united_line)
	check("full_ending", "All four orb flags select the complete epilogue", END_SRC + "; Scripts/Helpers/Globals.gd",
		"Set Wind and Earth through inventory_set_orb, then load the epilogue again.",
		"United line appears and all four flags are true.",
		[full_scene, united, Globals.inventory.fire_orb, Globals.inventory.water_orb, Globals.inventory.wind_orb, Globals.inventory.earth_orb],
		full_scene and united and Globals.inventory.fire_orb and Globals.inventory.water_orb and Globals.inventory.wind_orb and Globals.inventory.earth_orb)
	if full_balloon:
		await finish_balloon(full_balloon)
		await wait_scene(CREDITS)
		scene_node("VBoxContainer/Back").pressed.emit()
		await wait_scene(MENU)

	if get_tree().current_scene != null and get_tree().current_scene.scene_file_path == MENU:
		scene_node(".").play.pressed.emit()
	var prologue_again: bool = await wait_scene(PROLOGUE)
	var actor: Player = null
	if prologue_again:
		actor = Globals.player
	var actor_id := 0
	if actor:
		actor_id = actor.get_instance_id()
	if actor:
		actor.health.apply_damage(actor.health.health_data.health)
	var menu_after_death: bool = await wait_scene(MENU)
	check("player_death", "Lethal health returns to the main menu", PLAYER_SRC + "; " + HEALTH_SRC,
		"From a freshly spawned prologue player, apply damage equal to current health.",
		"Main menu is current and the killed actor is freed.",
		[prologue_again, menu_after_death, is_instance_valid(actor)],
		prologue_again and menu_after_death and not is_instance_valid(actor))

	if get_tree().current_scene != null and get_tree().current_scene.scene_file_path == MENU:
		scene_node(".").play.pressed.emit()
	var restarted: bool = await wait_scene(PROLOGUE)
	var again: Player = null
	if restarted:
		again = Globals.player
	var fresh_id: bool = again != null and again.get_instance_id() != actor_id
	var full_hp: bool = again != null and again.health.health_data.health == 20
	var kept: bool = Globals.inventory.sword and Globals.inventory.bow and Globals.inventory.bomb and Globals.inventory.fire_orb and Globals.inventory.water_orb and Globals.inventory.wind_orb and Globals.inventory.earth_orb
	check("restart_reset", "Restart replaces the player and keeps inventory", PLAYER_SRC + "; " + GLOBAL_SRC + "; Scripts/Helpers/player_spawn.gd",
		"Press Play after death and read the new actor plus Globals.inventory.",
		"A different player at 20 HP; weapon and orb flags from the previous run remain.",
		[restarted, fresh_id, full_hp, inventory_values()],
		restarted and fresh_id and full_hp and kept)


func test_limits() -> void:
	Globals.inventory_add_key(100)
	var capped_keys: int = Globals.inventory.keys
	Globals.inventory_use_key(100)
	var drained_keys: int = Globals.inventory.keys
	Globals.inventory_add_coins(500)
	var capped_coins: int = Globals.inventory.coins
	check("inventory_limits", "Key and coin setters clamp to authored maxima", GLOBAL_SRC,
		"Add 100 keys, spend 100 keys, add 500 coins through the Globals inventory API.",
		"Keys reach 8 then 0; coins reach 99.",
		[capped_keys, drained_keys, capped_coins],
		capped_keys == 8 and drained_keys == 0 and capped_coins == 99)

	var before := utterances.size()
	var resource = DialogueManager.create_resource_from_text("~ probe\nTester: Runtime line.\n=> END")
	var balloon = DialogueManager.show_dialogue_balloon(resource, "probe")
	var saw := false
	for index in 180:
		await get_tree().process_frame
		if utterances.size() > before and utterances.back() == "Runtime line.":
			saw = true
			break
	if balloon and is_instance_valid(balloon):
		await finish_balloon(balloon)
	check("runtime_dialogue", "Dialogue Manager can build and show text at runtime", "addons/dialogue_manager/dialogue_manager.gd",
		"create_resource_from_text then show_dialogue_balloon on title probe.",
		"got_dialogue reports the runtime line. This does not edit the five authored files.",
		[resource != null, saw, utterances.back() if utterances.size() else ""],
		resource != null and saw)


func await_balloon(limit: int) -> Node:
	for index in limit:
		var balloon = balloon_node()
		if balloon:
			await ticks(2)
			return balloon
		await get_tree().process_frame
	return null
