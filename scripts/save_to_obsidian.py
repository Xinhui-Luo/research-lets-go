#!/usr/bin/env python3
"""Safely write Research, Let's Go! (科研-现在就出发) artifacts into an Obsidian vault.

Subcommands:
  save-bundle      Save all 3 interlinked paper files (_Brief.md, _Notes.md, _AdvisorQA.md)
                   into 01_AI_Papers/Notes/<Stem>/ (preserving user protected sections in
                   existing _Notes.md / _AdvisorQA.md) and update the Domain MOC table.
  append-sparring  Append an interactive advisor sparring recap to <Stem>_AdvisorQA.md.
  save-idea        Create a new note in 02_My_Ideas/{Sparks,Questions,Inbox}/
                   (never overwrites existing user idea files).
  save-concept     Create or append a concept card in 01_AI_Papers/Concepts/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
USER_MARKER = "<!-- USER-NOTES-START -->"
MOC_TABLE_MARKER = "<!-- PAPER-TABLE-END -->"

DEFAULT_FOLDERS = {
    "dashboard": "00_Dashboard",
    "ai_notes": "01_AI_Papers/Notes",
    "ai_domains": "01_AI_Papers/Domains",
    "ai_concepts": "01_AI_Papers/Concepts",
    "idea_inbox": "02_My_Ideas/Inbox",
    "idea_sparks": "02_My_Ideas/Sparks",
    "idea_questions": "02_My_Ideas/Questions",
    "templates": "99_Templates",
}


def load_config(vault_override: str | None) -> tuple[Path, dict[str, str]]:
    folders = dict(DEFAULT_FOLDERS)
    vault_str = vault_override or os.environ.get("RESEARCH_LETS_GO_VAULT")

    local_cfg = SKILL_ROOT / "obsidian.config.local.json"
    if local_cfg.exists():
        data = json.loads(local_cfg.read_text(encoding="utf-8"))
        if not vault_str:
            vault_str = data.get("vault_path")
        if isinstance(data.get("folders"), dict):
            folders.update(data["folders"])

    if not vault_str:
        raise SystemExit(
            "Error: Vault path not configured. Pass --vault <path>, "
            "set RESEARCH_LETS_GO_VAULT, or create obsidian.config.local.json."
        )
    return Path(vault_str).expanduser().resolve(), folders


def sanitize_slug(raw: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', "-", raw.strip())
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(".-")
    return (cleaned or "Untitled")[:max_len]


def strip_wikilink(value: str) -> str:
    text = value.strip().strip('"').strip("'")
    match = re.match(r"^\[\[([^\]|]+)(?:\|[^\]]+)?\]\]$", text)
    return match.group(1).strip() if match else text


def parse_simple_frontmatter(markdown: str) -> dict[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", markdown, flags=re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" ") and not line.startswith("-"):
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip().strip('"').strip("'")
    return fields


def validate_frontmatter(markdown: str, expected_role: str | None = None) -> list[str]:
    warnings: list[str] = []
    fm = parse_simple_frontmatter(markdown)
    if not fm:
        warnings.append("Missing YAML frontmatter block.")
        return warnings
    if expected_role and fm.get("doc_role") != expected_role:
        warnings.append(
            f"Expected doc_role={expected_role!r}, got {fm.get('doc_role')!r}"
        )
    if "year" in fm and not re.match(r"^\d{4}$|^0$", fm["year"]):
        warnings.append(f"Frontmatter 'year' should be a pure integer, got: {fm['year']!r}")
    if "rating" in fm and not re.match(r"^[1-5]$", fm["rating"]):
        warnings.append(f"Frontmatter 'rating' should be integer 1-5, got: {fm['rating']!r}")
    if "reading_priority" in fm and fm["reading_priority"] not in ("", "A", "B", "C"):
        warnings.append(
            f"Frontmatter 'reading_priority' must be '', 'A', 'B', or 'C', got: {fm['reading_priority']!r}"
        )
    if "date_read" in fm and not re.match(r"^\d{4}-\d{2}-\d{2}$", fm["date_read"]):
        warnings.append(f"Frontmatter 'date_read' should be YYYY-MM-DD, got: {fm['date_read']!r}")
    return warnings


def read_input_text(content_file: str | None) -> str:
    if content_file:
        return Path(content_file).expanduser().read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Error: Provide --content-file <path> or pipe content via stdin.")


def merge_preserving_user_notes(existing: str, incoming: str) -> str:
    if USER_MARKER not in existing:
        return incoming
    existing_user_block = existing.split(USER_MARKER, 1)[1]
    if USER_MARKER in incoming:
        incoming_ai_part = incoming.split(USER_MARKER, 1)[0].rstrip()
        return f"{incoming_ai_part}\n\n{USER_MARKER}{existing_user_block}"
    return f"{incoming.rstrip()}\n\n---\n\n{USER_MARKER}{existing_user_block}"


def write_preserving_user_notes(path: Path, content: str) -> bool:
    preserved = False
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if USER_MARKER in existing:
            content = merge_preserving_user_notes(existing, content)
            preserved = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return preserved


def update_domain_moc_bundle(
    vault_path: Path,
    folders: dict[str, str],
    domain_name: str,
    school: str,
    year: str,
    stem: str,
    summary: str,
    reviewer_decision: str,
    status: str,
) -> tuple[Path, str]:
    domains_dir = vault_path / folders["ai_domains"]
    domains_dir.mkdir(parents=True, exist_ok=True)
    safe_domain = sanitize_slug(domain_name)
    moc_path = domains_dir / f"{safe_domain}.md"

    safe_summary = summary.replace("|", "\\|").replace("\n", " ").strip() or "待补充定位"
    safe_verdict = reviewer_decision.replace("|", "\\|").replace("\n", " ").strip() or "-"
    links_cell = (
        f"[[{stem}_Brief|简介]] · [[{stem}_Notes|精读]] · [[{stem}_AdvisorQA|导师QA]]"
    )
    row = f"| {year or '-'} | {links_cell} | {safe_summary} | {safe_verdict} | {status or 'reading'} |"

    if not moc_path.exists():
        content = f"""---
title: "{domain_name} MOC"
type: "domain-moc"
school: "{school or 'interdisciplinary'}"
tags:
  - domain-moc
  - ai-reading
---

# {domain_name} · 领域知识地图（Domain MOC）

> [!info] 领域一句话定位
> 由「科研-现在就出发」自动建立的领域演进地图，随着你精读更多同方向论文逐步长成个人小综述。

## 核心论文演进表（科研-现在就出发 自动维护）

| 年份 | 论文三文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{row}
{MOC_TABLE_MARKER}

---

{USER_MARKER}
## 我对这个领域的阶段性理解（手写保护区）

- 目前观察到的核心痛点：
- 潜在可切入的研究空白（Research Gap）：
"""
        moc_path.write_text(content, encoding="utf-8")
        return moc_path, "created"

    existing = moc_path.read_text(encoding="utf-8")
    if f"[[{stem}_Brief" in existing or f"[[{stem}]]" in existing:
        return moc_path, "already_linked"

    if MOC_TABLE_MARKER in existing:
        updated = existing.replace(MOC_TABLE_MARKER, f"{row}\n{MOC_TABLE_MARKER}", 1)
    else:
        updated = f"{existing.rstrip()}\n\n{row}\n{MOC_TABLE_MARKER}\n"
    moc_path.write_text(updated, encoding="utf-8")
    return moc_path, "appended"


def cmd_save_bundle(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]

    brief_md = Path(args.brief_file).expanduser().read_text(encoding="utf-8")
    notes_md = Path(args.notes_file).expanduser().read_text(encoding="utf-8")
    qa_md = Path(args.qa_file).expanduser().read_text(encoding="utf-8")

    fm_brief = parse_simple_frontmatter(brief_md)
    fm_notes = parse_simple_frontmatter(notes_md)

    warnings = {
        "brief": validate_frontmatter(brief_md, expected_role="brief"),
        "notes": validate_frontmatter(notes_md, expected_role="notes"),
        "advisor_qa": validate_frontmatter(qa_md, expected_role="advisor-qa"),
    }

    if args.stem:
        stem = sanitize_slug(args.stem)
    elif fm_brief.get("paper_id"):
        stem = sanitize_slug(fm_brief["paper_id"])
    else:
        year = args.year or fm_brief.get("year") or "0000"
        short_title = fm_brief.get("short_title") or fm_brief.get("title") or "Paper"
        stem = sanitize_slug(f"{year}-{short_title}")

    paper_dir = notes_root / stem
    paper_dir.mkdir(parents=True, exist_ok=True)

    brief_path = paper_dir / f"{stem}_Brief.md"
    notes_path = paper_dir / f"{stem}_Notes.md"
    qa_path = paper_dir / f"{stem}_AdvisorQA.md"

    brief_preserved = write_preserving_user_notes(brief_path, brief_md)
    notes_preserved = write_preserving_user_notes(notes_path, notes_md)
    qa_preserved = write_preserving_user_notes(qa_path, qa_md)

    domain_raw = args.domain or fm_brief.get("domain") or fm_notes.get("domain")
    moc_info = None
    if domain_raw and not args.no_moc:
        domain_clean = strip_wikilink(domain_raw)
        if domain_clean:
            moc_path, moc_action = update_domain_moc_bundle(
                vault_path=vault_path,
                folders=folders,
                domain_name=domain_clean,
                school=fm_brief.get("school") or fm_notes.get("school", "interdisciplinary"),
                year=fm_brief.get("year") or args.year or "-",
                stem=stem,
                summary=args.moc_summary or fm_brief.get("short_title") or fm_brief.get("title", ""),
                reviewer_decision=fm_notes.get("reviewer_decision", ""),
                status=fm_brief.get("status", "reading"),
            )
            moc_info = {"path": str(moc_path), "action": moc_action}

    print(
        json.dumps(
            {
                "status": "ok",
                "stem": stem,
                "paper_dir": str(paper_dir),
                "files": {
                    "brief": str(brief_path),
                    "notes": str(notes_path),
                    "advisor_qa": str(qa_path),
                },
                "preserved_user_notes": {
                    "brief": brief_preserved,
                    "notes": notes_preserved,
                    "advisor_qa": qa_preserved,
                },
                "moc": moc_info,
                "warnings": {k: v for k, v in warnings.items() if v},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def resolve_qa_note_path(notes_root: Path, note_ref: str) -> Path:
    ref_path = Path(note_ref)
    if ref_path.is_absolute():
        return ref_path

    stem = ref_path.stem if ref_path.suffix == ".md" else note_ref
    clean_stem = re.sub(r"_(Brief|Notes|AdvisorQA)$", "", stem)

    candidates = [
        notes_root / clean_stem / f"{clean_stem}_AdvisorQA.md",
        notes_root / f"{stem}.md",
    ]
    for cand in candidates:
        if cand.exists():
            return cand
    return candidates[0]


def cmd_append_sparring(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    target = resolve_qa_note_path(notes_root, args.note)

    if not target.exists():
        raise SystemExit(f"Error: AdvisorQA note not found: {target}")

    recap = read_input_text(args.content_file).strip()
    today = dt.date.today().isoformat()
    block = f"\n\n### 模拟导师过招复盘（{today} · {args.persona}）\n\n{recap}\n"

    existing = target.read_text(encoding="utf-8")
    if USER_MARKER not in existing:
        existing = (
            f"{existing.rstrip()}\n\n---\n\n{USER_MARKER}\n"
            f"## 模拟导师实战复盘与个人记录（手写保护区）\n"
        )

    target.write_text(existing.rstrip() + block, encoding="utf-8")
    print(json.dumps({"status": "ok", "updated_note": str(target)}, ensure_ascii=False, indent=2))


def next_unique_path(directory: Path, base_stem: str) -> Path:
    candidate = directory / f"{base_stem}.md"
    if not candidate.exists():
        return candidate
    idx = 2
    while True:
        candidate = directory / f"{base_stem}-{idx}.md"
        if not candidate.exists():
            return candidate
        idx += 1


def cmd_save_idea(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    bucket_map = {
        "spark": folders["idea_sparks"],
        "question": folders["idea_questions"],
        "inbox": folders["idea_inbox"],
    }
    target_dir = vault_path / bucket_map[args.kind]
    target_dir.mkdir(parents=True, exist_ok=True)

    today = dt.date.today().isoformat()
    body = read_input_text(args.content_file).strip()
    stem = sanitize_slug(f"{today}-{args.slug or args.title}")
    target_path = next_unique_path(target_dir, stem)

    if body.startswith("---"):
        final_content = body + "\n"
    else:
        inspired_yaml = ""
        if args.inspired_by:
            items = "\n".join(f'  - "[[{strip_wikilink(p)}]]"' for p in args.inspired_by)
            inspired_yaml = f"inspired_by:\n{items}\n"
        domain_line = f'domain: "[[{strip_wikilink(args.domain)}]]"\n' if args.domain else ""
        status_default = "open" if args.kind == "question" else "seed"
        final_content = (
            f"---\n"
            f'title: "{args.title}"\n'
            f'idea_type: "{args.kind}"\n'
            f'status: "{status_default}"\n'
            f"{domain_line}"
            f"{inspired_yaml}"
            f"created: {today}\n"
            f"tags:\n"
            f"  - my-idea\n"
            f"  - {args.kind}\n"
            f"---\n\n"
            f"# {args.title}\n\n"
            f"{body}\n"
        )

    target_path.write_text(final_content, encoding="utf-8")
    print(json.dumps({"status": "ok", "idea_path": str(target_path)}, ensure_ascii=False, indent=2))


def cmd_save_concept(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    concepts_dir = vault_path / folders["ai_concepts"]
    concepts_dir.mkdir(parents=True, exist_ok=True)

    stem = sanitize_slug(args.name)
    target_path = concepts_dir / f"{stem}.md"
    body = read_input_text(args.content_file).strip()
    today = dt.date.today().isoformat()

    if target_path.exists():
        existing = target_path.read_text(encoding="utf-8")
        paper_ref = f"[[{strip_wikilink(args.from_paper)}]]" if args.from_paper else ""
        addition = f"\n\n### 补充语境（{today}{(' · ' + paper_ref) if paper_ref else ''}）\n\n{body}\n"
        target_path.write_text(existing.rstrip() + addition, encoding="utf-8")
        action = "appended"
    else:
        if body.startswith("---"):
            final_content = body + "\n"
        else:
            domain_line = f'domain: "[[{strip_wikilink(args.domain)}]]"\n' if args.domain else ""
            from_line = (
                f'seen_in:\n  - "[[{strip_wikilink(args.from_paper)}]]"\n' if args.from_paper else ""
            )
            final_content = (
                f"---\n"
                f'title: "{args.name}"\n'
                f'type: "concept"\n'
                f"{domain_line}"
                f"{from_line}"
                f"created: {today}\n"
                f"tags:\n"
                f"  - concept\n"
                f"  - ai-reading\n"
                f"---\n\n"
                f"# {args.name}\n\n"
                f"{body}\n"
            )
        target_path.write_text(final_content, encoding="utf-8")
        action = "created"

    print(
        json.dumps(
            {"status": "ok", "concept_path": str(target_path), "action": action},
            ensure_ascii=False,
            indent=2,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Write Research, Let's Go! notes safely to Obsidian.")
    parser.add_argument("--vault", help="Override Obsidian vault path.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bundle = sub.add_parser(
        "save-bundle",
        help="Save all 3 interlinked paper markdown files (_Brief, _Notes, _AdvisorQA) and update Domain MOC.",
    )
    p_bundle.add_argument("--brief-file", required=True, help="Path to Brief+Citations markdown.")
    p_bundle.add_argument("--notes-file", required=True, help="Path to Deep Notes+Peer Review markdown.")
    p_bundle.add_argument("--qa-file", required=True, help="Path to Advisor Q&A markdown.")
    p_bundle.add_argument("--stem", help="Paper stem (e.g. 2025-Smith-RobustMPC).")
    p_bundle.add_argument("--year", help="Publication year fallback.")
    p_bundle.add_argument("--domain", help="Domain name for MOC linking.")
    p_bundle.add_argument("--moc-summary", help="One-line positioning for Domain MOC table.")
    p_bundle.add_argument("--no-moc", action="store_true", help="Skip updating Domain MOC.")
    p_bundle.set_defaults(func=cmd_save_bundle)

    p_spar = sub.add_parser("append-sparring", help="Append advisor sparring recap to _AdvisorQA.md.")
    p_spar.add_argument("--note", required=True, help="Paper stem or absolute path to _AdvisorQA.md.")
    p_spar.add_argument("--persona", default="🦊 老狐狸·犀利追问型", help="Advisor persona used.")
    p_spar.add_argument("--content-file", help="Path to recap markdown (reads stdin if omitted).")
    p_spar.set_defaults(func=cmd_append_sparring)

    p_idea = sub.add_parser("save-idea", help="Save a user idea/question into 02_My_Ideas/.")
    p_idea.add_argument("--kind", choices=["spark", "question", "inbox"], default="spark")
    p_idea.add_argument("--title", required=True, help="Idea or question title.")
    p_idea.add_argument("--slug", help="Optional English slug for filename.")
    p_idea.add_argument("--domain", help="Optional related domain.")
    p_idea.add_argument("--inspired-by", nargs="*", help="Related paper note stems.")
    p_idea.add_argument("--content-file", help="Path to idea body (reads stdin if omitted).")
    p_idea.set_defaults(func=cmd_save_idea)

    p_concept = sub.add_parser("save-concept", help="Create or append a concept card.")
    p_concept.add_argument("--name", required=True, help="Concept name.")
    p_concept.add_argument("--domain", help="Related domain name.")
    p_concept.add_argument("--from-paper", help="Paper note stem where this concept appeared.")
    p_concept.add_argument("--content-file", help="Path to concept markdown (reads stdin if omitted).")
    p_concept.set_defaults(func=cmd_save_concept)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
