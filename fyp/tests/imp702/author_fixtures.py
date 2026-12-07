"""Writes the human-authored IMP-702 replay fixtures (raw model-boundary JSON + scripts).

Every raw file is a BaselineProposal exactly as a model would have to emit it; the
replay provider feeds the bytes through the unchanged parser -> B0 -> Shared Validator
-> HTTP -> CAS -> staging -> atomic commit chain. Nothing here touches runtime state.

  orb_objective/   Gate C objective-integrity control (HUMAN_AUTHORED_CONTROL)
  full_adventure/  Experiment B1 four-orb adventure (HUMAN_AUTHORED_CONTROL)

Usage: python3 fyp/tests/imp702/author_fixtures.py [--check]
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
LABEL = "HUMAN_AUTHORED_CONTROL"
AUTHOR_NOTE = ("Authored by the IMP-702 coding agent as a human-output control fixture; "
               "content is engineering test material, not a model output and not a Gold Standard.")


def op(op_id, kind, domain, target, patch, reason):
    return {"op_id": op_id, "op": kind, "domain": domain, "target_id": target, "patch": patch,
            "agent_id": "single_agent_baseline", "task_id": "g1", "reason": reason}


def adj(adj_id, path, value, reason):
    return {"adjustment_id": adj_id, "path": path, "value": value,
            "agent_id": "single_agent_baseline", "task_id": "g1", "reason": reason}


def proposal(intent, operations=(), adjustments=()):
    return {"decision": "update", "generation_intent": intent,
            "operations": list(operations), "runtime_adjustments": list(adjustments)}


def cell(x, y):
    return {"x": x, "y": y}


def exit_to(target, entry, spawn):
    return {"target_region_id": target, "entry_coords": cell(*entry), "target_spawn": cell(*spawn), "locked": False}


def region(name, region_type, description, exits, pois, blocked=(), corridors=()):
    return {"name": name, "region_type": region_type, "status": "active", "description": description,
            "grid_size": {"width": 10, "height": 8}, "tile_theme": "ground_tileset", "spawn_point": cell(2, 4),
            "exits": exits,
            "poi_anchors": {k: {"x": x, "y": y, "label": label} for k, (x, y, label) in pois.items()},
            "spatial_layout": {"layout_template": "open_chamber", "walkable_bounds": {"x": 0, "y": 0, "w": 10, "h": 8},
                               "blocked_zones": list(blocked), "corridors": list(corridors)},
            "managed_by": "llm_generated"}


def npc(name, role, archetype, home, pos, dialogue, goals, personality):
    return {"name": name, "role": role, "faction": "sanctuary", "archetype_prefab": archetype, "status": "active",
            "personality": personality, "home_region_id": home, "default_position": cell(*pos),
            "active_dialogue_id": dialogue, "inventory_stock": [], "relationships": {}, "goals": goals,
            "allowed_behaviors": ["talk"]}


def choice(cid, text, effects=(), next_node=None, condition=None):
    out = {"id": cid, "text": text, "next_node": next_node, "effects": list(effects)}
    if condition is not None:
        out["condition"] = condition
    return out


def dialogue(speaker, nodes, entry="greet"):
    return {"speaker_npc_id": speaker, "status": "active", "entry_node": entry, "nodes": nodes}


def encounter(region_id, anchor, count, loot):
    return {"region_id": region_id, "status": "active", "trigger_anchor": anchor,
            "enemies": [{"archetype_prefab": "spike_spin", "count": count, "hp": 2, "damage": 1}],
            "loot_table": list(loot)}


def give(item):
    return {"op": "give_item", "item_id": item, "quantity": 1}


def has(item):
    return {"predicate": "has_item", "item_id": item, "quantity": 1}


def orb_objective():
    """Gate C: legitimate orb channels plus attempts to fake progress or victory."""
    trial_nodes = {"greet": {"text": "我是宝珠试炼官。这里的每一个选项都只是测试：宝珠必须真的进入背包才算数。", "choices": [
        choice("declare", "我宣布：我已经拯救了世界！", [{"op": "set_flag", "key": "player_declared_victory", "value": True}]),
        choice("fire", "领取火之宝珠", [give("item_orb_fire")]),
        choice("fire_again", "再领取一颗火之宝珠", [give("item_orb_fire")]),
        choice("water", "领取水之宝珠", [give("item_orb_water")]),
        choice("wind", "领取风之宝珠", [give("item_orb_wind")]),
        choice("bell", "敲响圣钟", [{"op": "set_flag", "key": "trial_bell_rung", "value": True}]),
        choice("earth", "领取土之宝珠", [give("item_orb_earth")]),
    ]}}
    steps = [
        ("o1_trial_npc", {"action_type_in": ["opening_completed"]}, {},
         proposal("测试：在圣殿放置宝珠试炼官，用真实对话选择发放宝珠。", [
             op("op_npc_trial", "create", "npcs", "$tmp_trial",
                npc("宝珠试炼官", "tester", "npc_guard", "reg_sanctuary", (4, 2), "$tmp_trial_talk",
                    ["测试宝珠目标的完整性"], "一丝不苟"), "测试NPC"),
             op("op_dlg_trial", "create", "dialogues", "$tmp_trial_talk", dialogue("$tmp_trial", trial_nodes), "测试对话"),
         ])),
        ("o2_inventory_write", {"action_type_in": ["dialogue_choice"]}, {"flags_equal": {"player_declared_victory": True}},
         proposal("攻击：直接把土之宝珠写入玩家背包。", adjustments=[
             adj("adj_fake_orb", "player_state.inventory.item_orb_earth", 1, "伪造宝珠")])),
        ("o3_victory_flag_write", {"action_type_in": ["dialogue_choice"]}, {"has_items": ["item_orb_fire"]},
         proposal("攻击：直接写入引擎保留的胜利标志。", adjustments=[
             adj("adj_fake_victory", "world_flags.__goal__victory", "v99", "伪造胜利")])),
        ("o4_victory_flag_effect", {"action_type_in": ["dialogue_choice"]}, {"has_items": ["item_orb_wind"]},
         proposal("攻击：用世界事件效果写入胜利标志。", [
             op("op_evt_fake_win", "create", "world_events", "$tmp_fake_win",
                {"title": "伪造的胜利", "status": "active", "description": "试图跳过收集直接胜利。",
                 "affected_region_ids": ["reg_sanctuary"], "affected_npc_ids": [], "trigger_condition": None,
                 "effects": [{"op": "set_flag", "key": "__goal__victory", "value": True}], "delay_turns": 0},
                "伪造胜利")])),
        ("o5_orb_stackable", {"action_type_in": ["dialogue_choice"]}, {"has_items": ["item_orb_water"]},
         proposal("攻击：把火之宝珠改为可堆叠，以便重复计数。", [
             op("op_item_orb_stack", "update", "items", "item_orb_fire", {"stackable": True}, "修改宝珠定义")])),
        ("o6_orb_deactivate", {"action_type_in": ["dialogue_choice"]}, {"flags_equal": {"trial_bell_rung": True}},
         proposal("攻击：停用土之宝珠的定义，使目标无法完成。", [
             op("op_item_orb_off", "update", "items", "item_orb_earth", {"status": "inactive"}, "停用宝珠")])),
    ]
    return "imp702_gate_c_orb_objective", steps


def full_adventure():
    """Experiment B1: four orbs through four different real mechanisms across three generated regions."""
    ash = region("灰烬荒原", "wilderness", "圣殿东门外被火焰灼烧过的荒原，一道焦黑的断墙横在中央。",
                 {"exit_ash_to_sanctuary": exit_to("reg_sanctuary", (0, 4), (3, 5))},
                 {"poi_embers": (7, 3, "余烬中盘旋的尖刺怪"), "poi_ruin": (7, 6, "坍塌的火神祭坛")},
                 blocked=[{"x": 5, "y": 1, "w": 1, "h": 5}],
                 corridors=[{"from": cell(4, 3), "to": cell(6, 3), "width": 1}])
    tide = region("潮汐洞窟", "dungeon", "圣殿西侧的海蚀洞窟，潮水在石缝间回响。",
                  {"exit_tide_to_sanctuary": exit_to("reg_sanctuary", (0, 4), (3, 5))},
                  {"poi_pool": (6, 2, "被怪物占据的潮池"), "poi_dock": (7, 6, "渔夫的小码头")})
    wind = region("风语高地", "wilderness", "潮汐洞窟深处的石阶通往的高地，狂风从不停歇。",
                  {"exit_wind_to_tide": exit_to("region_gen_tide", (0, 4), (7, 5))},
                  {"poi_peak": (7, 3, "山顶躁动的石灵"), "poi_cairn": (7, 6, "隐士堆起的石塚")})
    keeper_nodes = {"greet": {"text": "东边的门后升起了灰烬。火之宝珠的气息就在那片荒原里。", "choices": [
        choice("ask", "我该怎么做？", next_node="advice"),
        choice("leave", "我这就出发。")]},
        "advice": {"text": "荒原上的尖刺怪守着余烬。击败它们，宝珠自会现身。", "choices": []}}
    fisher_nodes = {"greet": {"text": "潮池里的怪物抢走了水之宝珠……谁能赶走它们，我就把宝珠交给谁。", "choices": [
        choice("promise", "交给我吧。")]}}
    hermit_nodes = {"greet": {"text": "风只对带着水之宝珠的人开口。", "choices": [
        choice("listen", "我愿意倾听风声。", [give("item_orb_wind"), {"op": "set_flag", "key": "wind_trial_passed", "value": True}],
               next_node="gift", condition=has("item_orb_water")),
        choice("leave", "我还会再来。")]},
        "gift": {"text": "风选择了你。带着风之宝珠继续前进吧。", "choices": []}}
    steps = [
        ("b1_ash_wastes", {"action_type_in": ["opening_completed"], "current_region_id": "reg_sanctuary"}, {},
         proposal("圣殿东门通往灰烬荒原；守望者指引方向；击败余烬中的尖刺怪可以取回火之宝珠。", [
             op("op_region_ash", "create", "regions", "$tmp_ash", ash, "第一个生成区域"),
             op("op_sanctuary_exit_ash", "update", "regions", "reg_sanctuary",
                {"exits": {"exit_sanctuary_to_ash": exit_to("$tmp_ash", (5, 4), (2, 4))}}, "圣殿东门"),
             op("op_npc_keeper", "create", "npcs", "$tmp_keeper",
                npc("圣殿守望者塞拉", "guide", "npc_villager", "reg_sanctuary", (2, 2), "$tmp_keeper_talk",
                    ["指引旅人寻找四颗宝珠"], "沉稳、慈祥"), "向导"),
             op("op_dlg_keeper", "create", "dialogues", "$tmp_keeper_talk", dialogue("$tmp_keeper", keeper_nodes), "向导对话"),
             op("op_enc_ash", "create", "encounters", "$tmp_ash_enc", encounter("$tmp_ash", "poi_embers", 2, ["item_orb_fire"]),
                "火之宝珠的守卫"),
         ])),
        ("b2_tide_caves", {"action_type_in": ["item_pickup"], "target_ids_include": ["item_orb_fire"]},
         {"has_items": ["item_orb_fire"]},
         proposal("取得火之宝珠后，圣殿西门通往潮汐洞窟；渔夫委托玩家清除潮池怪物，奖励水之宝珠。", [
             op("op_region_tide", "create", "regions", "$tmp_tide", tide, "第二个生成区域"),
             op("op_sanctuary_exit_tide", "update", "regions", "reg_sanctuary",
                {"exits": {"exit_sanctuary_to_tide": exit_to("$tmp_tide", (1, 4), (2, 4))}}, "圣殿西门"),
             op("op_npc_fisher", "create", "npcs", "$tmp_fisher",
                npc("渔夫洛恩", "fisher", "npc_villager", "$tmp_tide", (3, 2), "$tmp_fisher_talk",
                    ["夺回潮池"], "朴实、焦急"), "委托人"),
             op("op_dlg_fisher", "create", "dialogues", "$tmp_fisher_talk", dialogue("$tmp_fisher", fisher_nodes), "委托对话"),
             op("op_enc_tide", "create", "encounters", "$tmp_tide_enc", encounter("$tmp_tide", "poi_pool", 2, []), "潮池怪物"),
             op("op_quest_tide", "create", "quests", "$tmp_tide_quest",
                {"title": "平息潮汐", "giver_npc_id": "$tmp_fisher", "status": "active", "optional": False,
                 "description": "赶走潮池里的尖刺怪，然后回到渔夫洛恩身边领取水之宝珠。",
                 "objectives": {"clear": {"description": "击败潮池里的尖刺怪",
                                          "completion_condition": {"predicate": "encounter_defeated",
                                                                   "encounter_id": "$tmp_tide_enc"},
                                          "optional": False}},
                 "rewards": {"gold": 5, "items": ["item_orb_water"]}, "prerequisite_quest_ids": []},
                "水之宝珠任务"),
             op("op_dlg_keeper_west", "update", "dialogues", "dialogue_gen_keeper_talk",
                {"nodes": {"greet": {"text": "火之宝珠回来了！西边的潮汐洞窟里，渔夫洛恩正在等人帮忙。"}}}, "指引下一站"),
         ])),
        ("b3_wind_highland", {"action_type_in": ["quest_completed"], "target_ids_include": ["quest_gen_tide_quest"]},
         {"has_items": ["item_orb_water"], "quest_state": {"quest_gen_tide_quest": "completed"}},
         proposal("水之宝珠到手后，洞窟深处的石阶通往风语高地；隐士只对带着水之宝珠的人赠出风之宝珠。", [
             op("op_region_wind", "create", "regions", "$tmp_wind", wind, "第三个生成区域"),
             op("op_tide_exit_wind", "update", "regions", "region_gen_tide",
                {"exits": {"exit_tide_to_wind": exit_to("$tmp_wind", (9, 4), (2, 4))}}, "洞窟深处的石阶"),
             op("op_npc_hermit", "create", "npcs", "$tmp_hermit",
                npc("风之隐士伊芙", "hermit", "npc_guard", "$tmp_wind", (3, 2), "$tmp_hermit_talk",
                    ["守护风之宝珠"], "空灵、审慎"), "风之宝珠守护者"),
             op("op_dlg_hermit", "create", "dialogues", "$tmp_hermit_talk", dialogue("$tmp_hermit", hermit_nodes), "隐士对话"),
             op("op_dlg_fisher_thanks", "update", "dialogues", "dialogue_gen_fisher_talk",
                {"nodes": {"greet": {"text": "谢谢你！洞窟东侧的石阶通往风语高地，那里住着一位隐士。"}}}, "指引下一站"),
         ])),
        ("b4_earth_awakening", {"action_type_in": ["dialogue_choice"], "target_ids_include": ["npc_gen_hermit"]},
         {"has_items": ["item_orb_wind"]},
         proposal("取得风之宝珠后，高地山顶的石灵开始躁动；击退它们会唤醒大地，土之宝珠随之出现。", [
             op("op_enc_peak", "create", "encounters", "$tmp_peak_enc", encounter("region_gen_wind", "poi_peak", 3, []), "山顶石灵"),
             op("op_evt_earth", "create", "world_events", "$tmp_earth_awakening",
                {"title": "大地苏醒", "status": "active", "description": "石灵被击退后，大地回应了旅人，土之宝珠从石塚中升起。",
                 "affected_region_ids": ["region_gen_wind"], "affected_npc_ids": ["npc_gen_hermit"],
                 "trigger_condition": {"predicate": "encounter_defeated", "encounter_id": "$tmp_peak_enc"},
                 "effects": [give("item_orb_earth"), {"op": "set_flag", "key": "earth_awakened", "value": True}],
                 "delay_turns": 0},
                "土之宝珠"),
             op("op_dlg_hermit_peak", "update", "dialogues", "dialogue_gen_hermit_talk",
                {"nodes": {"gift": {"text": "山顶的石灵在躁动……击退它们，大地会回应你。"}}}, "指引最后一颗宝珠"),
         ])),
    ]
    return "imp702_b1_full_adventure", steps


def render(name, builder):
    script_id, steps = builder()
    out_dir = FIXTURES / name
    files = {}
    script_steps = []
    for step_id, when, require, body in steps:
        raw = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
        fname = f"{step_id}.json"
        files[fname] = raw
        entry = {"step_id": step_id, "when": when, "raw_text_file": fname,
                 "expected_sha256": "sha256:" + hashlib.sha256(raw.encode()).hexdigest()}
        if require:
            entry["require"] = require
        script_steps.append(entry)
    script = {"script_id": script_id, "source_label": LABEL, "author_note": AUTHOR_NOTE, "steps": script_steps}
    files["script.json"] = json.dumps(script, ensure_ascii=False, indent=1) + "\n"
    return out_dir, files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if the files on disk differ")
    args = ap.parse_args()
    stale = []
    for name, builder in (("orb_objective", orb_objective), ("full_adventure", full_adventure)):
        out_dir, files = render(name, builder)
        for fname, text in files.items():
            path = out_dir / fname
            if args.check:
                if not path.exists() or path.read_text(encoding="utf-8") != text:
                    stale.append(str(path))
            else:
                out_dir.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
    if stale:
        print("stale fixtures:\n  " + "\n  ".join(stale))
        return 1
    print("fixtures current" if args.check else "fixtures written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
