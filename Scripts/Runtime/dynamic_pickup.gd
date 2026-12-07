class_name DynamicPickup extends StaticBody2D

## Loot of a defeated generated encounter. Picking it up is a real player action:
## one registry transaction marks the reserved engine flag and grants the item via
## EffectExecutor (all-or-nothing; a full inventory leaves the pickup in place).

const TEXTURES := {
	"coin": "res://Art/Entities/Objects/coin/coin1.png", "key": "res://Art/Entities/Objects/key-white.png",
	"orb": "res://Art/Entities/Objects/orb_red.png", "weapon_basic_sword": "res://Art/Entities/Objects/weapon_sword.png",
	"weapon_bow": "res://Art/Entities/Objects/weapon_bow.png", "treasure_chest": "res://Art/Entities/Objects/chest.png",
	"bomb": "res://Art/Entities/Objects/crate_small.png",
}
## The four fixed objective orbs keep their own shipped sprites (IMP-702).
const ORB_TEXTURES := {
	"item_orb_fire": "res://Art/Entities/Objects/orb_red.png", "item_orb_water": "res://Art/Entities/Objects/orb_blue.png",
	"item_orb_wind": "res://Art/Entities/Objects/orb_yellow.png", "item_orb_earth": "res://Art/Entities/Objects/orb_green.png",
}
const DEFAULT_TEXTURE := "res://Art/Entities/Objects/chest.png"
const INTERACTION_SCENE := "res://Scenes/Entities/Interactables/interaction.tscn"

var item_id := ""
var encounter_id := ""
var flag_key := ""
var interaction: InteractionArea


static func create(enc_id: String, item: Dictionary, flag: String) -> DynamicPickup:
	var p := DynamicPickup.new()
	p.item_id = item.id
	p.encounter_id = enc_id
	p.flag_key = flag
	p.name = "Loot_%s_%s" % [enc_id, item.id]
	p.collision_layer = 128
	p.collision_mask = 0
	p.z_index = 2
	var sprite := Sprite2D.new()
	var tex: Texture2D = load(ORB_TEXTURES.get(item.id, TEXTURES.get(item.get("archetype_prefab", ""), DEFAULT_TEXTURE)))
	if item.get("archetype_prefab", "") == "key":
		var atlas := AtlasTexture.new()
		atlas.atlas = tex
		atlas.region = Rect2(0, 0, 32, 32)
		tex = atlas
	sprite.texture = tex
	sprite.scale = Vector2(1.5, 1.5) if tex.get_width() <= 32 else Vector2(0.8, 0.8)
	p.add_child(sprite)
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(20, 20)
	shape.shape = rect
	p.add_child(shape)
	p.interaction = (load(INTERACTION_SCENE) as PackedScene).instantiate()
	p.interaction.action_name = "拾取"
	var ishape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 30.0
	ishape.shape = circle
	p.interaction.add_child(ishape)
	p.add_child(p.interaction)
	return p


func _ready() -> void:
	interaction.interact.connect(pick)


func pick() -> void:
	var txn := WorldRegistry.begin_action("item_pickup", [item_id, encounter_id])
	if txn == 0:
		return
	WorldRegistry.world_flags[flag_key] = true
	var res := EffectExecutor.execute([{"op": "give_item", "item_id": item_id, "quantity": 1}],
		{"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn, "idempotency_key": flag_key})
	var item_name := str(WorldRegistry.content_definitions.items.get(item_id, {}).get("name", item_id))
	if not res.ok:
		WorldRegistry.world_flags.erase(flag_key)
		WorldRegistry.fail_action(txn, "玩家无法拾取%s（%s）" % [item_name, res.error])
		return
	WorldRegistry.add_refs(txn, [item_id])
	WorldRegistry.commit_action(txn, "玩家拾取了%s" % item_name)
	queue_free()
