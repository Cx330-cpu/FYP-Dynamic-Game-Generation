"""IMP-702 Gate G documentation conflict search (task brief section 25.12). Read-only.

    python3 fyp/tests/imp702/conflict_search.py   # writes fyp/results/phase7/imp702/documentation-sync/conflict_search_raw.json

Every pattern is searched in current (maintained) documents and in frozen / historical documents. Hits are
written verbatim; the classification of each hit is recorded separately in conflict_search.json.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "fyp/results/phase7/imp702/documentation-sync/conflict_search_raw.json"

CURRENT = ["README.md", "backend/README.md", "fyp/docs/implementation_roadmap_current.md",
           "fyp/docs/research_decision_register.md", "fyp/docs/development_issue_register.md",
           "fyp/docs/phase7/addenda", "fyp/docs/phase7/IMP-702_Implementation_Report.md",
           "fyp/docs/phase7/IMP-702_Game_Environment_Specification.md", "fyp/docs/phase7/IMP-702_Architecture_Delta.md",
           "fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md", "fyp/docs/phase7/IMP-702_Acceptance_Matrix.md",
           "fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md", "fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md",
           "fyp/docs/phase7/IMP-702_Research_Design_Change_Summary.md",
           "fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md", "fyp/docs/phase7/IMP-702_Gate_A_Audit.md",
           "fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md",
           "fyp/docs/phase7/IMP-702_Prompt_1.3_Proposal.md",
           "fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md"]
HISTORICAL = ["docs", "fyp/docs/phase1", "fyp/docs/phase2", "fyp/docs/phase4", "fyp/docs/phase5", "fyp/docs/phase6",
              "fyp/docs/phase7/IMP-701_Implementation_Report.md", "fyp/docs/FYP_Complete_Handoff.md"]

PATTERNS = {
    "formal_game_contains_all_original_levels": r"(原游戏|原始)?全部关卡|all (of the )?(original )?levels|完整原游戏世界",
    "fixed_dungeons_still_exist": r"固定地牢|后续固定关卡|fixed dungeon|linear dungeon|线性地牢",
    "orbs_have_fixed_order": r"(宝珠|orb).{0,20}(固定顺序|fixed order|按顺序)|(固定|fixed).{0,6}(收集)?顺序",
    "herb_quest_is_the_only_main_line": r"药草.{0,20}(唯一|主线)|herb.{0,30}(main ?line|only quest)",
    "imp801_started": r"IMP-801.{0,30}(已开始|已经开始|进行中|started|in progress|implemented|已实现)",
    "imp701_full_pass": r"IMP-701.{0,40}(完整 ?PASS|full PASS|\bPASS\b)",
    "human_candidate_as_real_llm_success": r"(人工|human).{0,40}(真实 ?LLM ?成功|real (LLM|model) success)|counts_as_llm_success\"?: ?true",
    "unknown_as_definitely_unplayable": r"UNKNOWN.{0,30}(确定不可玩|不可玩|unplayable|infeasible)",
    "human_control_as_formal_baseline": r"Human (Output )?Control.{0,40}(正式.{0,6}基线|formal baseline|model baseline|性能基线)",
    "formal_model_selected": r"正式(实验)?模型.{0,10}(已|已经)?(选定|确定)|formal (experiment )?model.{0,20}(chosen|selected)",
    "participant_study_completed": r"(真人|参与者|participant).{0,20}(实验|研究|study).{0,10}(已完成|已经完成|completed|done)",
    "unimplemented_mechanisms_claimed": r"(Multi-Agent|多智能体|G4|Manager|修复机制|repair).{0,20}(已实现|已完成|is implemented|has been implemented)",
}


def files(entries):
    for e in entries:
        p = ROOT / e
        if p.is_file():
            yield p
        elif p.is_dir():
            yield from sorted(q for q in p.rglob("*.md") if q.is_file())


def search(entries):
    hits = {k: [] for k in PATTERNS}
    for path in files(entries):
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for key, pat in PATTERNS.items():
                for m in re.finditer(pat, line, re.IGNORECASE):
                    lo = max(0, m.start() - 80)
                    hits[key].append({"file": path.relative_to(ROOT).as_posix(), "line": n,
                                      "context": line[lo:m.end() + 80]})
    return hits


LEGACY_NAMES = r"火焰之境|水流之境|终焉之地|Level1-Fireorb|Level2-Waterorb|LevelFinal|epilogue\.tscn|reg_level1_fireorb"

# Reviewed reading of the hits (Gate G). A changed hit count is flagged so the review is repeated.
REVIEW = {
    "formal_game_contains_all_original_levels": (5, "current hits only state the superseded design ('原决策'/'原设计' column or "
                                                    "'supersedes' header)"),
    "fixed_dungeons_still_exist": (4, "decision-register previous_decision field, a negation ('No fixed dungeon templates'), "
                                      "the addendum's original-design column and AC-02's negated wording"),
    "orbs_have_fixed_order": (0, "historical hits refer to fixed agent/pipeline order (literature, G2 ablation), not orb order"),
    "herb_quest_is_the_only_main_line": (2, "the A1/A2 single-checkpoint diagnostic route ('唯一检查点', legacy profile) in "
                                            "the playtest guide and in the exact R5-corrected steps of the report"),
    "imp801_started": (1, "the Supervisor material's negation 'IMP-801 was not started'"),
    "imp701_full_pass": (5, "IMP-701 runner regression results (Gate G, feedback-round and real-flow reruns), AC-40 and an unrelated "
                            "'must pass'; historical hits say IMP-701 is not rewritten to a full PASS"),
    "human_candidate_as_real_llm_success": (1, "the Supervisor material's list of claims that must not be made"),
    "unknown_as_definitely_unplayable": (3, "all hits state that UNKNOWN does not mean unplayable"),
    "human_control_as_formal_baseline": (1, "AC-38's negated wording"),
    "formal_model_selected": (2, "all hits state that the formal model is not selected (DEC-U10 open)"),
    "participant_study_completed": (0, "no hit"),
    "unimplemented_mechanisms_claimed": (1, "a negated limitation in the Human Output Control report"),
}


def main():
    out = {"patterns": PATTERNS, "current_scope": CURRENT, "historical_scope": HISTORICAL,
           "current": search(CURRENT), "historical": search(HISTORICAL)}
    out["counts"] = {scope: {k: len(v) for k, v in out[scope].items()} for scope in ("current", "historical")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    legacy = {}
    for scope, entries in (("current", CURRENT), ("frozen_task_docs", ["docs"])):
        legacy[scope] = sorted({p.relative_to(ROOT).as_posix() for p in files(entries)
                                if re.search(LEGACY_NAMES, p.read_text(encoding="utf-8", errors="replace"))})
    stale = [k for k, (n, _) in REVIEW.items() if out["counts"]["current"][k] != n]
    summary = {"artefact": "conflict_search.json", "raw": OUT.name, "method": "regex search of the task brief section "
               "25.12 phrases plus a search for legacy level names", "counts": out["counts"],
               "classification": {k: {"current_hits": out["counts"]["current"][k],
                                      "historical_hits": out["counts"]["historical"][k],
                                      "reviewed_current_hits": n, "conflicts_in_current_documents": 0 if k not in stale else None,
                                      "reading": why} for k, (n, why) in REVIEW.items()},
               "legacy_level_names": {"pattern": LEGACY_NAMES, "files": legacy,
                                      "reading": "current documents name the legacy levels only to describe isolation or the "
                                                 "legacy profile; frozen docs/** do not name them"},
               "needs_review": stale,
               "conflicts_found_in_current_documents": 0 if not stale else None,
               "limitation": "A regex search covers the listed phrases; it cannot prove the absence of every paraphrase."}
    (OUT.parent / "conflict_search.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["counts"], ensure_ascii=False), "needs_review:", stale)


if __name__ == "__main__":
    main()
