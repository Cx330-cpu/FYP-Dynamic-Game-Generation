#!/usr/bin/env python3
"""
Render fyp/docs/development_issue_register.md from the authoritative JSON register.

    python backend/scripts/render_issue_register.py           # write the Markdown view
    python backend/scripts/render_issue_register.py --check   # fail if the Markdown view is stale
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import _bootstrap

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
REGISTER_JSON = REPO_ROOT / "fyp" / "docs" / "development_issue_register.json"
REGISTER_MD = REGISTER_JSON.with_suffix(".md")
PROGRESS_KEYS = (("IMP-601", "imp601_progress"), ("IMP-401", "imp401_progress"), ("IMP-602", "imp602_progress"),
                 ("IMP-501", "imp501_progress"), ("IMP-701", "imp701_progress"), ("IMP-702", "imp702_progress"))
ISSUE_EXTRA_FIELDS = (("researcher_decision", "研究人员决定"), ("prompt_v2_real_result", "提示 v2 真实复核结果"), ("impact", "影响范围"), ("follow_up", "后续任务"),
                      ("blocks_imp501", "是否阻塞 IMP-501"))


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(register: dict) -> str:
    lines = [
        "# 开发问题清单（Development Issue Register）",
        "",
        "> 本文件由 `backend/scripts/render_issue_register.py` 根据 `development_issue_register.json` 自动生成，请勿手工编辑。",
        "> 权威数据源为 JSON 文件。",
        "",
        f"- 更新任务：{register['updated_by_task']}",
        f"- 更新日期：{register['updated_at']}",
        f"- 仓库基线：`{register['repository_baseline']['branch']}` @ `{register['repository_baseline']['commit']}`",
        f"- 状态词汇：{', '.join(register['status_vocabulary'])}",
        "",
        register["notes"],
        "",
        "## U 系列问题",
        "",
        "| ID | 优先级 | 问题 | 主任务 | 状态 | 当前进展 |",
        "|---|---|---|---|---|---|",
    ]
    for issue in register["u_issues"]:
        progress = "; ".join(f"{task}: {issue[key]}" for task, key in PROGRESS_KEYS if issue.get(key))
        lines.append(
            f"| {issue['id']} | {_cell(issue['priority'])} | {_cell(issue['problem'])} | {_cell(issue['main_task'])} "
            f"| {issue['status']} | {_cell(progress)} |"
        )
    for issue in register["u_issues"]:
        if not any(k in issue for k in ("detail", "evidence", "remaining")):
            continue
        lines += ["", f"### {issue['id']}: {issue['problem']}", "", f"- 来源：{issue['source']}"]
        if "detail" in issue:
            lines.append(f"- 说明：{issue['detail']}")
        evidence = issue.get("evidence")
        if isinstance(evidence, dict):
            lines.append("- 证据：")
            for key, value in evidence.items():
                if isinstance(value, list):
                    lines.append(f"  - `{key}`:")
                    lines += [f"    - `{v}`" for v in value]
                else:
                    lines.append(f"  - `{key}`: `{value}`")
        elif evidence:
            lines.append("- 证据：")
            lines += [f"  - `{e}`" for e in evidence]
        if "remaining" in issue:
            lines.append(f"- 剩余：{issue['remaining']}")
        for key, label in ISSUE_EXTRA_FIELDS:
            if key in issue:
                lines.append(f"- {label}：{issue[key]}")
    if register.get("open_decisions"):
        lines += ["", "## 未决研究决策", ""]
        for dec in register["open_decisions"]:
            lines += [f"### {dec['id']}: {dec['topic']}", "", f"- 状态：{dec['status']}", f"- 决定：{dec['decision']}"]
            if dec.get("evidence"):
                lines.append("- 证据：")
                lines += [f"  - `{e}`" for e in dec["evidence"]]
            lines.append("")
        lines.pop()
    lines += [
        "",
        "## 与 IMP-601 / IMP-401 关联的 MI 条目",
        "",
        "| MI | 设计基线状态 | 生产实现状态 | 证据 |",
        "|---|---|---|---|",
    ]
    for mi in register["master_issues_linked_to_imp601"]:
        lines.append(f"| {mi['id']} | {_cell(mi['design_status'])} | {_cell(mi['production_status'])} | {_cell(mi['evidence'])} |")
    if register.get("master_issues_linked_to_imp602"):
        lines += [
            "",
            "## 与 IMP-602 关联的 MI 条目",
            "",
            "| MI | 设计基线状态 | 生产实现状态 | 证据 |",
            "|---|---|---|---|",
        ]
        for mi in register["master_issues_linked_to_imp602"]:
            lines.append(f"| {mi['id']} | {_cell(mi['design_status'])} | {_cell(mi['production_status'])} | {_cell(mi['evidence'])} |")
    if register.get("master_issues_linked_to_imp501"):
        lines += [
            "",
            "## 与 IMP-501 关联的 MI 条目",
            "",
            "| MI | 设计基线状态 | 生产实现状态 | 证据 |",
            "|---|---|---|---|",
        ]
        for mi in register["master_issues_linked_to_imp501"]:
            lines.append(f"| {mi['id']} | {_cell(mi['design_status'])} | {_cell(mi['production_status'])} | {_cell(mi['evidence'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="verify the Markdown view instead of writing it")
    args = parser.parse_args(argv)
    text = render(json.loads(REGISTER_JSON.read_text(encoding="utf-8")))
    if args.check:
        current = REGISTER_MD.read_text(encoding="utf-8") if REGISTER_MD.exists() else None
        if current != text:
            print(f"STALE: {REGISTER_MD.relative_to(REPO_ROOT)} differs from the rendering of {REGISTER_JSON.name}")
            return 1
        print(f"OK: {REGISTER_MD.relative_to(REPO_ROOT)} matches {REGISTER_JSON.name}")
        return 0
    REGISTER_MD.write_text(text, encoding="utf-8")
    print(f"wrote {REGISTER_MD.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
