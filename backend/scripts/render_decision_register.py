"""Render fyp/docs/research_decision_register.md from the authoritative JSON register.

    python backend/scripts/render_decision_register.py          # write the Markdown view
    python backend/scripts/render_decision_register.py --check  # exit 1 if the view is stale
"""
from __future__ import annotations

import argparse
import json
import sys

import _bootstrap

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
REGISTER_JSON = REPO_ROOT / "fyp" / "docs" / "research_decision_register.json"
REGISTER_MD = REGISTER_JSON.with_suffix(".md")
FIELDS = (("date", "日期"), ("previous_decision", "原决策"), ("current_decision", "当前决策"), ("rationale", "原因"),
          ("impacted_components", "影响组件"), ("impacted_documents", "影响文档"), ("decision_status", "决策状态"),
          ("implementation_status", "实现状态"), ("implementation_note", "实现说明"), ("evidence", "证据"),
          ("supersedes", "取代"), ("requires_further_review", "需要进一步审核"))
OPTIONAL = {"implementation_note"}


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(register: dict) -> str:
    lines = [
        "# 研究决策登记表（Research Decision Register）",
        "",
        "> 本文件由 `backend/scripts/render_decision_register.py` 根据 `research_decision_register.json` 自动生成，请勿手工编辑。",
        "> 权威数据源为 JSON 文件。",
        "",
        f"- 更新任务：{register['updated_by_task']}",
        f"- 更新日期：{register['updated_at']}",
        f"- 编号规则：{register['id_scheme']}",
        "",
        register["notes"],
        "",
        "## 总览",
        "",
        "| ID | 标签 | 标题 | 决策状态 | 实现状态 | 需要进一步审核 |",
        "|---|---|---|---|---|---|",
    ]
    for d in register["decisions"]:
        lines.append(f"| {d['id']} | {_cell(d['label'])} | {_cell(d['title'])} | {d['decision_status']} "
                     f"| {d['implementation_status']} | {_cell(d['requires_further_review'])} |")
    for d in register["decisions"]:
        lines += ["", f"## {d['id']}: {d['title']}", ""]
        for key, label in FIELDS:
            if key in OPTIONAL and key not in d:
                continue
            value = d.get(key)
            if isinstance(value, list):
                if not value:
                    lines.append(f"- {label}：无")
                    continue
                lines.append(f"- {label}：")
                lines += [f"  - `{v}`" for v in value]
            else:
                lines.append(f"- {label}：{value}")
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
