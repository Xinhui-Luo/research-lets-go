#!/usr/bin/env python3
"""Standalone, cross-platform offline regression suite for Research, Let's Go! (科研-现在就出发).

Runs identically on Windows, macOS, and Linux with Python 3.9+ stdlib only (zero network access).

Usage:
  python tests/run_regression.py                  # Run all 14 self-contained test groups
  python tests/run_regression.py --list           # List all group IDs and descriptions
  python tests/run_regression.py --group 05 11    # Run specific groups by prefix/ID
  python tests/run_regression.py --filter pdf     # Run groups whose name matches substring
"""

from __future__ import annotations

import argparse
import datetime as dt
import inspect
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.parse
from typing import Any, Callable

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

PY = sys.executable


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def run_json_cmd(args: list[str], *, expect_ok: bool = True) -> Any:
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = subprocess.run(
        args,
        cwd=str(REPO_ROOT),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env,
    )
    if expect_ok:
        assert proc.returncode == 0, (
            f"Expected success (rc=0), got rc={proc.returncode}\n"
            f"CMD: {args}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        return json.loads(proc.stdout)
    assert proc.returncode != 0, f"Expected failure (rc!=0), but succeeded!\nCMD: {args}\nSTDOUT:\n{proc.stdout}"
    return proc.stderr


def run_ok(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = subprocess.run(
        args,
        cwd=str(REPO_ROOT),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env,
    )
    assert proc.returncode == 0, (
        f"Command failed (rc={proc.returncode}): {args}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    return proc


def init_test_vault(tmp_path: pathlib.Path, name: str = "TestVault") -> pathlib.Path:
    vault = tmp_path / name
    run_ok([PY, "scripts/init_obsidian_vault.py", "--vault", str(vault)])
    assert (vault / "00_Dashboard/Paper_Dashboard.base").exists()
    assert (vault / "00_Dashboard/Ideas_Dashboard.base").exists()
    return vault


# ---------------------------------------------------------------------------
# Group 00: Static Integrity, SSOT Parity, Multi-Agent Configs & Privacy Lint
# ---------------------------------------------------------------------------

def test_00_static_integrity() -> None:
    # 1. Syntax-compile all Python scripts & tests in-memory (read-only safe; no __pycache__ writes)
    for py_file in sorted(SCRIPTS_DIR.glob("*.py")) + sorted((REPO_ROOT / "tests").glob("*.py")):
        compile(py_file.read_text(encoding="utf-8"), str(py_file), "exec")

    # 2. SKILL.md frontmatter & SSOT markers
    skill_text = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", skill_text, flags=re.DOTALL)
    assert m, "SKILL.md missing YAML frontmatter"
    fm = m.group(1)
    assert "name: research-lets-go" in fm, "SKILL.md name must be research-lets-go"
    assert "description:" in fm, "SKILL.md missing description"
    assert "<" not in fm and "\\->" not in fm, "SKILL.md frontmatter must stay clean of angle brackets/escaped arrows"
    assert "<!-- SHARED-CORE-START -->" in skill_text and "<!-- SHARED-CORE-END -->" in skill_text

    # 3. No hardcoded personal paths leaked into tracked repo files
    skip = {
        "obsidian.config.local.json",
        "CONTRIBUTING.md",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/workflows/ci.yml",
        "tests/run_regression.py",
    }
    leaks: list[str] = []
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel in skip:
            continue
        if p.suffix in {".md", ".py", ".sh", ".ps1", ".json", ".yml", ".yaml", ".base"}:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"/Users/[A-Za-z0-9._-]+|C:\\Users\\[A-Za-z0-9._-]+", txt):
                leaks.append(rel)
    assert not leaks, f"Found hardcoded personal paths in: {leaks}"

    # 4. Multi-platform agent configs
    oa_yaml = (REPO_ROOT / "agents/openai.yaml").read_text(encoding="utf-8")
    assert "$research-lets-go" in oa_yaml and "display_name:" in oa_yaml
    for sub_dir, label in [
        ("adapters/claude-code/agents", "Claude Code"),
        ("adapters/kimi/agents", "Kimi"),
        ("adapters/zcode/agents", "ZCode"),
    ]:
        agents = sorted(p.name for p in (REPO_ROOT / sub_dir).glob("rlg-*.md"))
        assert len(agents) == 4, f"Expected 4 {label} subagents, got {agents}"
    assert (REPO_ROOT / "references/subagent-orchestration.md").exists()
    assert (REPO_ROOT / "references/deepseek-domestic-tuning.md").exists()
    dsh_patch = (REPO_ROOT / "adapters/deepseek-harness/cordis.patch.example.yml").read_text(encoding="utf-8")
    assert "@deepseek-ai/dsh-tool-subagent" in dsh_patch and "@deepseek-ai/dsh-skill-filesystem" in dsh_patch
    assert (REPO_ROOT / "adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md").exists()

    # 5. Local & ChatGPT/Domestic SSOT parity
    ssot = run_json_cmd([PY, "scripts/build_chatgpt_pack.py", "--check"])
    assert ssot["status"] == "ok", ssot


# ---------------------------------------------------------------------------
# Group 01: Strict Pre-Write YAML Gate, Atomic Bundle & Abstract-Only Guardrail
# ---------------------------------------------------------------------------

def test_01_yaml_and_atomic_bundle() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        invalid_cases = [
            ("unclosed_quote", "---\ntitle: \"Unclosed\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-11-30\n---\n# Body\n"),
            ("unquoted_colon", "---\ntitle: SpaceMind: Unquoted Colon\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-11-30\n---\n# Body\n"),
            ("tab_indent", "---\ntitle: \"Tab\"\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-11-30\ntags:\n\t- paper\n---\n# Body\n"),
            ("string_year", "---\ntitle: \"StrYear\"\ndoc_role: \"brief\"\nyear: \"2026\"\ndate_read: 2026-11-30\n---\n# Body\n"),
            ("dup_key", "---\ntitle: \"Dup\"\ntitle: \"Dup2\"\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-11-30\n---\n# Body\n"),
            ("bad_date", "---\ntitle: \"BadDate\"\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-02-30\n---\n# Body\n"),
            ("abstract_with_verdict", "---\ntitle: \"Abs\"\ndoc_role: \"notes\"\ninput_scope: \"abstract-only\"\nreviewer_decision: \"Borderline (Major Revision)\"\nyear: 2026\ndate_read: 2026-11-30\n---\n# Body\n"),
        ]
        for name, content in invalid_cases:
            f = tmp_path / f"bad_{name}.md"
            f.write_text(content, encoding="utf-8")
            role = "notes" if "notes" in content else "brief"
            run_json_cmd(
                [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-doc", "--role", role, "--file", str(f), "--stem", f"2026-Bad-{name}"],
                expect_ok=False,
            )
            assert not (vault / "01_AI_Papers/Notes" / f"2026-Bad-{name}").exists(), f"Invalid YAML {name} wrote files!"

        # Atomic save-bundle: if Notes is invalid, Brief must NOT be written
        valid_brief = tmp_path / "valid_b.md"
        valid_brief.write_text(
            "---\ntitle: \"Atomic\"\nshort_title: \"Atomic\"\npaper_id: \"2026-Atomic\"\n"
            "doc_role: \"brief\"\narxiv_id: \"2601.00001\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Demo]]\"\nreading_priority: \"\"\n"
            "status: \"skimmed\"\nrating: 4\ndate_read: 2026-11-30\n---\n# Brief\n",
            encoding="utf-8",
        )
        valid_qa = tmp_path / "valid_q.md"
        valid_qa.write_text(
            "---\ntitle: \"Atomic QA\"\nshort_title: \"Atomic\"\npaper_id: \"2026-Atomic\"\n"
            "doc_role: \"advisor-qa\"\narxiv_id: \"2601.00001\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Demo]]\"\nstatus: \"prep\"\ndate_read: 2026-11-30\n---\n# QA\n",
            encoding="utf-8",
        )
        run_json_cmd(
            [
                PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-bundle",
                "--brief-file", str(valid_brief),
                "--notes-file", str(tmp_path / "bad_unclosed_quote.md"),
                "--qa-file", str(valid_qa),
                "--stem", "2026-Atomic",
            ],
            expect_ok=False,
        )
        assert not (vault / "01_AI_Papers/Notes/2026-Atomic").exists(), "Non-atomic partial write occurred!"

        # Abstract-only with deferred verdict is accepted
        abs_notes = tmp_path / "abs_notes.md"
        abs_notes.write_text(
            "---\ntitle: \"Abstract Only Paper\"\nshort_title: \"AbsOnly\"\npaper_id: \"2026-AbsOnly\"\n"
            "doc_role: \"notes\"\ndoi: \"10.1145/9999999\"\ninput_scope: \"abstract-only\"\n"
            "reviewer_decision: \"Deferred (Abstract-Only)\"\nyear: 2026\n"
            "domain: \"[[Demo]]\"\nstatus: \"skimmed\"\ndate_read: 2026-11-30\n---\n# Notes\n",
            encoding="utf-8",
        )
        res_abs = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(abs_notes), "--stem", "2026-AbsOnly",
        ])
        assert res_abs["status"] == "ok"

        # Empty YAML scalar fields written by Obsidian Properties UI (`doi:`, `arxiv_id:`, `rating:`, `reading_priority:`)
        # plus Windows UTF-8 BOM must parse and validate cleanly without misclassifying empty scalars as `[]`.
        import save_to_obsidian as sto

        empty_scalar_md = (
            "\ufeff---\n"
            "title: \"Obsidian Properties Empty Scalars\"\n"
            "short_title: \"EmptyProps\"\n"
            "paper_id: \"2026-EmptyProps\"\n"
            "doc_role: \"brief\"\n"
            "year: 2026\n"
            "date_read: 2026-12-01\n"
            "doi:\n"
            "arxiv_id:\n"
            "rating:\n"
            "reading_priority:\n"
            "status:\n"
            "pdf_file:\n"
            "zotero_uri:\n"
            "input_scope:\n"
            "authors:\n"
            "tags:\n"
            "  - paper\n"
            "  - empty-props\n"
            "---\n# Empty Props\n"
        )
        fm_empty = sto.parse_frontmatter_strict(empty_scalar_md)
        assert fm_empty["doi"] is None and fm_empty["arxiv_id"] is None
        assert fm_empty["rating"] is None and fm_empty["reading_priority"] is None
        assert fm_empty["authors"] is None and fm_empty["tags"] == ["paper", "empty-props"], fm_empty
        _, errs_empty = sto.validate_paper_frontmatter(empty_scalar_md, expected_role="brief")
        assert not errs_empty, errs_empty

        bom_brief = tmp_path / "bom_empty_props.md"
        bom_brief.write_bytes(empty_scalar_md.encode("utf-8"))
        res_bom = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(bom_brief), "--stem", "2026-EmptyProps",
        ])
        assert res_bom["status"] == "ok", res_bom

        # YAML backslash-before-quote escaping (LaTeX titles like `$\alpha$-Control "Quoted"` must produce valid YAML)
        latex_title = r'$\alpha$-Control "Quoted" \beta'
        quoted_yaml = sto._yaml_quote(latex_title)
        parsed_latex = sto.parse_frontmatter_strict(
            f"---\ntitle: {quoted_yaml}\ndoc_role: \"brief\"\nyear: 2026\ndate_read: 2026-12-01\n---\n# Body\n"
        )
        assert parsed_latex["title"] == latex_title, parsed_latex

        # sanitize_slug & sanitize_human_filename: trim trailing dot/space AFTER [:max_len] & guard Windows reserved names
        slug_cut = sto.sanitize_slug("a" * 79 + ".trailing-part", max_len=80)
        assert len(slug_cut) <= 80 and not slug_cut.endswith((".", " ", "-")), slug_cut
        human_cut = sto.sanitize_human_filename("2026-12-07 " + "x" * 84 + " .tail", max_len=96)
        assert len(human_cut) <= 96 and not human_cut.endswith((".", " ")), human_cut
        for reserved in ("CON", "prn", "AUX", "nul.txt", "COM1", "LPT9"):
            s_res = sto.sanitize_slug(reserved)
            h_res = sto.sanitize_human_filename(reserved)
            assert s_res.split(".", 1)[0].upper() not in sto.WINDOWS_RESERVED_NAMES, (reserved, s_res)
            assert h_res.split(".", 1)[0].upper() not in sto.WINDOWS_RESERVED_NAMES, (reserved, h_res)


# ---------------------------------------------------------------------------
# Group 02: DOI/arXiv Identity Disambiguation, OpenAlex arXiv DOI & Bundle Pairwise Check
# ---------------------------------------------------------------------------

def test_02_identity_disambiguation() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        a_brief = tmp_path / "a_brief.md"
        a_brief.write_text(
            "---\ntitle: \"Paper Alpha\"\nshort_title: \"Agent\"\npaper_id: \"2026-Wu-Agent\"\n"
            "doc_role: \"brief\"\narxiv_id: \"2601.11111v1\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Agents]]\"\nreading_priority: \"\"\n"
            "status: \"skimmed\"\nrating: 4\ndate_read: 2026-11-30\n"
            "notes_link: \"[[2026-Wu-Agent_Notes]]\"\nqa_link: \"[[2026-Wu-Agent_AdvisorQA]]\"\n---\n# Alpha Brief\n",
            encoding="utf-8",
        )
        r_a1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(a_brief),
            "--stem", "2026-Wu-Agent", "--domain", "Agents", "--moc-summary", "Alpha summary",
        ])
        moc_path = pathlib.Path(r_a1["moc"]["path"])
        assert "[[2026-Wu-Agent_Brief\\|简介]]" in moc_path.read_text(encoding="utf-8")
        assert "[[2026-Wu-Agent_Notes\\|精读]]" not in moc_path.read_text(encoding="utf-8")

        a_notes = tmp_path / "a_notes.md"
        a_notes.write_text(
            "---\ntitle: \"Paper Alpha — 精读与审稿审核\"\nshort_title: \"Agent\"\npaper_id: \"2026-Wu-Agent\"\n"
            "doc_role: \"notes\"\narxiv_id: \"2601.11111v2\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Weak Accept (Minor Revision)\"\nyear: 2026\n"
            "domain: \"[[Agents]]\"\nstatus: \"deep-read\"\nrating: 4\ndate_read: 2026-11-30\n"
            "brief_link: \"[[2026-Wu-Agent_Brief]]\"\n---\n# Alpha Notes\n\n<!-- USER-NOTES-START -->\n## My Notes\n",
            encoding="utf-8",
        )
        r_a2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(a_notes),
            "--stem", "2026-Wu-Agent", "--domain", "Agents",
        ])
        assert r_a2["stem"] == "2026-Wu-Agent" and r_a2["disambiguated_from"] is None
        assert r_a2["moc"]["action"] == "updated"
        moc_after_notes = moc_path.read_text(encoding="utf-8")
        assert "[[2026-Wu-Agent_Brief\\|简介]] · [[2026-Wu-Agent_Notes\\|精读]]" in moc_after_notes
        assert "| Alpha summary | Weak Accept (Minor Revision) |" in moc_after_notes, moc_after_notes

        alpha_notes_path = pathlib.Path(r_a2["file"])
        alpha_notes_path.write_text(
            alpha_notes_path.read_text(encoding="utf-8") + "\n- KEEP_ALPHA_HUMAN_NOTE\n",
            encoding="utf-8",
        )

        # OpenAlex 10.48550/arXiv.2601.11111 matches arxiv_id 2601.11111v1 without collision
        # Also verifies saving _AdvisorQA (empty reviewer_decision, no --moc-summary) preserves
        # both "Weak Accept (Minor Revision)" and "Alpha summary" (never corrupting into "精读]]")!
        oa_arxiv_qa = tmp_path / "oa_arxiv_qa.md"
        oa_arxiv_qa.write_text(
            "---\ntitle: \"Paper Alpha — 导师核心质询与组会答辩\"\nshort_title: \"Agent\"\npaper_id: \"2026-Wu-Agent\"\n"
            "doc_role: \"advisor-qa\"\ndoi: \"10.48550/arXiv.2601.11111\"\narxiv_id: \"\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Agents]]\"\nstatus: \"prep\"\ndate_read: 2026-12-01\n---\n# QA\n",
            encoding="utf-8",
        )
        r_oa_ax = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "advisor-qa", "--file", str(oa_arxiv_qa),
            "--stem", "2026-Wu-Agent", "--domain", "Agents",
        ])
        assert r_oa_ax["stem"] == "2026-Wu-Agent" and r_oa_ax["disambiguated_from"] is None, r_oa_ax
        moc_after_qa = moc_path.read_text(encoding="utf-8")
        assert (
            "| 2026 | [[2026-Wu-Agent_Brief\\|简介]] · [[2026-Wu-Agent_Notes\\|精读]] · "
            "[[2026-Wu-Agent_AdvisorQA\\|导师QA]] | Alpha summary | Weak Accept (Minor Revision) | deep-read |"
        ) in moc_after_qa, moc_after_qa

        # Verify _split_markdown_table_row handles both escaped `\|` and legacy unescaped `|` inside `[[...]]`
        import save_to_obsidian as sto

        legacy_row = "| 2026 | [[Stem_Brief|简介]] · [[Stem_Notes|精读]] | Foo \\| Bar | Weak Accept | deep-read |"
        assert sto._split_markdown_table_row(legacy_row) == [
            "2026",
            "[[Stem_Brief|简介]] · [[Stem_Notes|精读]]",
            "Foo \\| Bar",
            "Weak Accept",
            "deep-read",
        ]
        escaped_row = "| 2026 | [[Stem_Brief\\|简介]] · [[Stem_Notes\\|精读]] | Foo \\| Bar | Weak Accept | deep-read |"
        assert sto._split_markdown_table_row(escaped_row) == [
            "2026",
            "[[Stem_Brief\\|简介]] · [[Stem_Notes\\|精读]]",
            "Foo \\| Bar",
            "Weak Accept",
            "deep-read",
        ]

        # Same stem, DIFFERENT arXiv ID -> disambiguated without leaking Alpha's user notes
        b_notes = tmp_path / "b_notes.md"
        b_notes.write_text(
            "---\ntitle: \"Paper Beta — 精读与审稿审核\"\nshort_title: \"Agent\"\npaper_id: \"2026-Wu-Agent\"\n"
            "doc_role: \"notes\"\narxiv_id: \"2602.22222\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Borderline (Major Revision)\"\nyear: 2026\n"
            "domain: \"[[Agents]]\"\nstatus: \"deep-read\"\nrating: 4\ndate_read: 2026-11-30\n"
            "brief_link: \"[[2026-Wu-Agent_Brief]]\"\n---\n# Beta Notes\n\n<!-- USER-NOTES-START -->\n## My Notes\n",
            encoding="utf-8",
        )
        r_b = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(b_notes),
            "--stem", "2026-Wu-Agent", "--domain", "Agents", "--moc-summary", "Beta summary",
        ])
        assert r_b["disambiguated_from"] == "2026-Wu-Agent"
        assert r_b["stem"] == "2026-Wu-Agent-arxiv-2602.22222", r_b
        assert r_b["preserved_user_notes"] is False
        beta_text = pathlib.Path(r_b["file"]).read_text(encoding="utf-8")
        assert "KEEP_ALPHA_HUMAN_NOTE" not in beta_text
        assert 'paper_id: "2026-Wu-Agent-arxiv-2602.22222"' in beta_text
        assert "[[2026-Wu-Agent-arxiv-2602.22222_Brief]]" in beta_text
        assert "KEEP_ALPHA_HUMAN_NOTE" in alpha_notes_path.read_text(encoding="utf-8")

        # Re-saving Paper Alpha preserves Alpha's human notes
        r_a3 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(a_notes),
            "--stem", "2026-Wu-Agent", "--domain", "Agents",
        ])
        assert r_a3["stem"] == "2026-Wu-Agent" and r_a3["preserved_user_notes"] is True
        assert "KEEP_ALPHA_HUMAN_NOTE" in alpha_notes_path.read_text(encoding="utf-8")

        # Same stem, DIFFERENT DOI -> disambiguated cleanly
        c_brief = tmp_path / "c_brief.md"
        c_brief.write_text(
            "---\ntitle: \"Paper Gamma\"\nshort_title: \"Agent\"\npaper_id: \"2026-Wu-Agent\"\n"
            "doc_role: \"brief\"\ndoi: \"10.1109/TRO.2026.777777\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Agents]]\"\nstatus: \"skimmed\"\ndate_read: 2026-11-30\n---\n# Gamma\n",
            encoding="utf-8",
        )
        r_c = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(c_brief),
            "--stem", "2026-Wu-Agent", "--domain", "Agents",
        ])
        assert r_c["disambiguated_from"] == "2026-Wu-Agent" and r_c["stem"].startswith("2026-Wu-Agent-doi-"), r_c

        # Stage 4 list-domain accurately inventories all 3 disambiguated papers
        list_res = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "list-domain", "--domain", "Agents"])
        assert list_res["paper_count"] == 3, list_res
        stems = {p["stem"] for p in list_res["papers"]}
        assert "2026-Wu-Agent" in stems and "2026-Wu-Agent-arxiv-2602.22222" in stems
        assert any(s.startswith("2026-Wu-Agent-doi-") for s in stems)

        # Pairwise save-bundle identity mismatch -> rejected before writing
        mismatch_notes = tmp_path / "mismatch_notes.md"
        mismatch_notes.write_text(
            "---\ntitle: \"Different Paper\"\npaper_id: \"2026-Diff\"\ndoc_role: \"notes\"\n"
            "arxiv_id: \"2609.99999\"\ninput_scope: \"full-text\"\nyear: 2026\ndomain: \"[[Agents]]\"\n"
            "status: \"deep-read\"\ndate_read: 2026-12-01\n---\n# Diff\n",
            encoding="utf-8",
        )
        err_bundle_id = run_json_cmd(
            [
                PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
                "save-bundle",
                "--brief-file", str(a_brief),
                "--notes-file", str(mismatch_notes),
                "--qa-file", str(oa_arxiv_qa),
                "--stem", "2026-MixedBundle",
            ],
            expect_ok=False,
        )
        assert "Pre-write bundle identity validation failed" in err_bundle_id, err_bundle_id
        assert not (vault / "01_AI_Papers/Notes/2026-MixedBundle").exists()

        # Persist CLI --doi and --arxiv-id back into written YAML when draft fields are empty
        empty_id_brief = tmp_path / "empty_id_brief.md"
        empty_id_brief.write_text(
            "---\ntitle: \"CLI Persisted Identity Paper\"\nshort_title: \"CliId\"\npaper_id: \"2026-CliId\"\n"
            "doc_role: \"brief\"\ndoi: \"\"\narxiv_id: \"\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Agents]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n# CliId\n",
            encoding="utf-8",
        )
        r_cli_id = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(empty_id_brief),
            "--stem", "2026-CliId", "--doi", "10.1109/TAC.2026.909090", "--arxiv-id", "2608.01234v1",
        ])
        cli_id_fm = sto.parse_frontmatter_strict(pathlib.Path(r_cli_id["file"]).read_text(encoding="utf-8"))
        assert cli_id_fm["doi"] == "10.1109/tac.2026.909090" and cli_id_fm["arxiv_id"] == "2608.01234v1", cli_id_fm

        # Same CLI --doi / --arxiv-id persistence on save-bundle when drafts leave them empty
        b_e = tmp_path / "b_empty_id.md"
        n_e = tmp_path / "n_empty_id.md"
        q_e = tmp_path / "q_empty_id.md"
        for fpath, role_v in ((b_e, "brief"), (n_e, "notes"), (q_e, "advisor-qa")):
            fpath.write_text(
                f"---\ntitle: \"Bundle CLI Identity\"\nshort_title: \"BunId\"\npaper_id: \"2026-BunId\"\n"
                f"doc_role: \"{role_v}\"\ndoi: \"\"\narxiv_id: \"\"\ninput_scope: \"full-text\"\n"
                f"year: 2026\ndomain: \"[[Agents]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n# {role_v}\n",
                encoding="utf-8",
            )
        r_bun_id = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-bundle", "--brief-file", str(b_e), "--notes-file", str(n_e), "--qa-file", str(q_e),
            "--stem", "2026-BunId", "--doi", "10.1109/TRO.2026.121212", "--arxiv-id", "2609.54321",
        ])
        for role_k, f_out in r_bun_id["files"].items():
            fm_out = sto.parse_frontmatter_strict(pathlib.Path(f_out).read_text(encoding="utf-8"))
            assert fm_out["doi"] == "10.1109/tro.2026.121212" and fm_out["arxiv_id"] == "2609.54321", (role_k, fm_out)

        # Path traversal guard on resolve_qa_note_path / append-sparring
        recap_f = tmp_path / "recap.md"
        recap_f.write_text("Sparring recap.\n", encoding="utf-8")
        outside_md = tmp_path / "outside_secret.md"
        outside_md.write_text("DO_NOT_TOUCH\n", encoding="utf-8")
        err_trav1 = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "append-sparring", "--note", str(outside_md), "--content-file", str(recap_f)],
            expect_ok=False,
        )
        assert "Path traversal blocked" in err_trav1 and outside_md.read_text(encoding="utf-8") == "DO_NOT_TOUCH\n", err_trav1
        err_trav2 = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "append-sparring", "--note", "../../../outside_secret.md", "--content-file", str(recap_f)],
            expect_ok=False,
        )
        assert "Path traversal blocked" in err_trav2, err_trav2


# ---------------------------------------------------------------------------
# Group 03: Ideas Non-Overwrite & Zero-to-One Baseline Spec / Data Paradigm
# ---------------------------------------------------------------------------

def test_03_ideas_and_baseline_spec() -> None:
    import search_papers as sp_mod

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        bad_idea = tmp_path / "bad_idea.md"
        bad_idea.write_text("---\ntitle: Bad: Idea\n---\nBody\n", encoding="utf-8")
        run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-idea", "--kind", "spark", "--title", "Bad", "--content-file", str(bad_idea)],
            expect_ok=False,
        )

        good_idea = tmp_path / "idea.md"
        good_idea.write_text("My research spark.\n", encoding="utf-8")
        i1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-idea", "--kind", "spark", "--title", "Test Spark", "--slug", "test-spark", "--content-file", str(good_idea),
        ])
        i2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-idea", "--kind", "spark", "--title", "Test Spark", "--slug", "test-spark", "--content-file", str(good_idea),
        ])
        assert i1["idea_path"] != i2["idea_path"], "save-idea overwrote existing file!"

        # Idea with LaTeX backslash & quotes in --title serializes to valid YAML
        latex_idea = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-idea", "--kind", "spark", "--title", r'$\alpha$-Control "Safe" Idea', "--slug", "alpha-idea",
            "--content-file", str(good_idea),
        ])
        import save_to_obsidian as sto
        latex_idea_fm = sto.parse_frontmatter_strict(pathlib.Path(latex_idea["idea_path"]).read_text(encoding="utf-8"))
        assert latex_idea_fm["title"] == r'$\alpha$-Control "Safe" Idea', latex_idea_fm

        # Baseline spec template, dashboard view & search_papers baseline-hunt helpers
        assert (vault / "99_Templates/Baseline_Spec_Template.md").exists()
        ideas_base_txt = (vault / "00_Dashboard/Ideas_Dashboard.base").read_text(encoding="utf-8")
        assert "L0 Baseline Specs" in ideas_base_txt and 'idea_type == "baseline-spec"' in ideas_base_txt

        hints = sp_mod.extract_resource_hints(
            "Code and benchmark data are available at https://github.com/org/toy-sim and https://zenodo.org/record/12345."
        )
        assert hints == ["https://github.com/org/toy-sim", "https://zenodo.org/record/12345"], hints
        assert sp_mod.classify_baseline_role({"title": "CWRU Bearing Benchmark Dataset", "work_type": "article"}) == "dataset_or_benchmark"
        assert sp_mod.classify_baseline_role({"title": "A Tutorial on Model Predictive Control", "work_type": "article"}) == "tutorial_or_survey"
        assert sp_mod.classify_baseline_role({"title": "Clohessy-Wiltshire Relative Equations", "work_type": "article"}) == "foundational_root"

        assert sp_mod.infer_data_paradigm_hint(
            "legged spacecraft robot foothold planning dynamics", [], [{"title": "Spacecraft Motion Planning", "topics": ["Aerospace Control"]}]
        )["recommended_paradigm"].startswith("Type-B")
        assert sp_mod.infer_data_paradigm_hint(
            "bearing fault diagnosis classification", [{"title": "CWRU Dataset", "work_type": "dataset", "citation_count": 500}], []
        )["recommended_paradigm"].startswith("Type-A")
        assert sp_mod.infer_data_paradigm_hint(
            "nonlinear kalman state estimation system identification", [], []
        )["recommended_paradigm"].startswith("Type-C")

        bad_bspec = tmp_path / "bad_bspec.md"
        bad_bspec.write_text("先写个简单的 Python demo 看看效果就行。\n", encoding="utf-8")
        err_bspec = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-idea", "--kind", "baseline-spec", "--title", "Bad Spec", "--content-file", str(bad_bspec)],
            expect_ok=False,
        )
        assert "Pre-write style/structure validation failed" in err_bspec, err_bspec

        good_bspec = tmp_path / "good_bspec.md"
        good_bspec.write_text(
            "## 1. 复杂度逆向剥离表\n"
            "| 原论文模块 | 层级 | L0 处理方式 | 退化替代假设 |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| 离散可行落足区图搜索 | 核心内核 | 保留 | 二维平面网格 |\n"
            "| 六足十八自由度全动力学 | 附加耦合 | 暂挂 | 退化为二维刚体圆盘 |\n\n"
            "## 2. 数据范式与标准算例参数（Type-B）\n"
            "本课题属于 `Type-B`（标准机理参数＋典型几何工况），不存在静态外部 `.csv` 数据集。设定二维平面单跨禁入缝隙宽度 0.25 m，躯干单步最大跨距半径 0.40 m，起点 (0,0) 至终点 (1.2,0) m。\n\n"
            "## 3. 底层仿真跑通验收判据\n"
            "1. 平凡退化验收：零缝隙宽度下 A* 搜索输出直线最短路径；\n"
            "2. 几何约束验收：跨缝步长严格小于可达半径且无落点落入禁入缝隙区间；\n"
            "3. 基石趋势验收：离散分辨率加密一倍时路径代价单调收敛。\n",
            encoding="utf-8",
        )
        ok_bspec = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-idea", "--kind", "baseline-spec", "--slug", "L0-Planar-Foothold",
            "--title", "L0底层仿真规格-平面离散落足区路径搜索", "--domain", "Agents",
            "--content-file", str(good_bspec),
        ])
        assert ok_bspec["status"] == "ok" and ok_bspec["kind"] == "baseline-spec"
        bspec_txt = pathlib.Path(ok_bspec["idea_path"]).read_text(encoding="utf-8")
        assert 'idea_type: "baseline-spec"' in bspec_txt and 'data_paradigm: "Type-B"' in bspec_txt
        assert "<!-- USER-NOTES-START -->" in bspec_txt


# ---------------------------------------------------------------------------
# Group 04: Stage 1 Dedup, Query Compiler, Meta-Noise Stripping & Export Queries
# ---------------------------------------------------------------------------

def test_04_search_dedup_and_export() -> None:
    import search_papers as sp

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        agent1 = tmp_path / "agent1.json"
        agent1.write_text(
            json.dumps({
                "papers": [
                    {
                        "title": "Robust Dual-Loop On-Orbit Control", "authors": ["Jane Doe", "Bob Smith"], "year": 2025,
                        "venue": "arXiv", "doi": "10.1109/TRO.2025.123456", "arxiv_id": "2501.01234v1",
                        "url": "https://arxiv.org/abs/2501.01234", "abstract": "Preprint abstract with full context.",
                        "citation_count": None, "is_preprint": True, "primary_source": "arxiv",
                        "verified_by": ["arxiv"], "best_rank": 1, "angles": ["mainstream"],
                    },
                    {
                        "title": "SpaceMind: Vision-Language Agent", "authors": ["Alice Wu"], "year": 2026,
                        "venue": "arXiv", "doi": "", "arxiv_id": "2604.14399v1",
                        "url": "https://arxiv.org/abs/2604.14399", "abstract": "",
                        "citation_count": None, "is_preprint": True, "primary_source": "arxiv",
                        "verified_by": ["arxiv"], "best_rank": 2, "angles": ["mainstream"],
                    },
                    {
                        "title": "Control Barrier Functions for Safe On-Orbit Autonomous Servicing", "authors": ["Wei Chen", "Bo Li"],
                        "year": 2024, "venue": "Journal of Guidance", "doi": "", "arxiv_id": "",
                        "url": "https://example.org/p5", "abstract": "", "citation_count": 150,
                        "is_preprint": False, "primary_source": "openalex", "verified_by": ["openalex"],
                        "best_rank": 3, "angles": ["mainstream"],
                    },
                ]
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        agent2 = tmp_path / "agent2.json"
        agent2.write_text(
            json.dumps({
                "papers": [
                    {
                        "title": "Robust Dual-Loop On-Orbit Control", "authors": ["Jane Doe", "Bob Smith"], "year": 2025,
                        "venue": "IEEE Transactions on Robotics", "doi": "https://doi.org/10.1109/TRO.2025.123456",
                        "arxiv_id": "", "url": "https://doi.org/10.1109/tro.2025.123456", "abstract": "",
                        "citation_count": 42, "is_preprint": False, "primary_source": "crossref",
                        "verified_by": ["crossref"], "best_rank": 2, "angles": ["critic"],
                    },
                    {
                        "title": "SpaceMind: Vision-Language Agent", "authors": ["Alice Wu"], "year": 2026,
                        "venue": "arXiv", "doi": "", "arxiv_id": "arXiv:2604.14399v2",
                        "url": "https://arxiv.org/abs/2604.14399", "abstract": "Updated v2 abstract.",
                        "citation_count": 2, "is_preprint": True, "primary_source": "arxiv",
                        "verified_by": ["arxiv"], "best_rank": 1, "angles": ["critic"],
                    },
                    {
                        "title": "Control Barrier Functions for Safe On-Orbit Autonomous Servicing!", "authors": ["Chen, Wei"],
                        "year": 2024, "venue": "Journal of Guidance", "doi": "", "arxiv_id": "",
                        "url": "https://example.org/p6", "abstract": "", "citation_count": 160,
                        "is_preprint": False, "primary_source": "openalex", "verified_by": ["openalex"],
                        "best_rank": 4, "angles": ["cross-domain"],
                    },
                    {
                        "title": "Thermal Design of CubeSat Solar Arrays", "authors": ["Wei Chen"], "year": 2026,
                        "venue": "arXiv", "doi": "", "arxiv_id": "2603.99999",
                        "url": "https://arxiv.org/abs/2603.99999", "abstract": "Thermal model.",
                        "citation_count": 3, "is_preprint": True, "primary_source": "arxiv",
                        "verified_by": ["arxiv"], "best_rank": 5, "angles": ["cross-domain"],
                    },
                ]
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        merged_out = tmp_path / "merged.json"
        dedup_res = run_json_cmd([
            PY, "scripts/search_papers.py", "dedup", str(agent1), str(agent2), "--sort", "balanced", "--out", str(merged_out),
        ])
        assert dedup_res["raw_count"] == 7 and dedup_res["deduped_count"] == 4, dedup_res
        by_title = {p["title"]: p for p in dedup_res["papers"]}
        pub = by_title["Robust Dual-Loop On-Orbit Control"]
        assert pub["venue"] == "IEEE Transactions on Robotics" and pub["is_preprint"] is False
        assert pub["doi"] == "10.1109/tro.2025.123456" and pub["arxiv_id"] == "2501.01234v1"
        assert pub["abstract"] == "Preprint abstract with full context." and pub["citation_count"] == 42
        assert set(pub["angles"]) == {"mainstream", "critic"} and set(pub["verified_by"]) == {"arxiv", "crossref"}

        sm = by_title["SpaceMind: Vision-Language Agent"]
        assert sm["arxiv_base"] == "2604.14399" and sm["evidence_level"] == "L2 (abstract)"
        assert run_json_cmd([PY, "scripts/search_papers.py", "dedup", str(agent1), str(agent2), "--sort", "citations"])["papers"][0]["citation_count"] == 160
        assert run_json_cmd([PY, "scripts/search_papers.py", "dedup", str(agent1), str(agent2), "--sort", "recent"])["papers"][0]["year"] == 2026
        min_src = run_json_cmd([PY, "scripts/search_papers.py", "dedup", str(agent1), str(agent2), "--min-sources", "2"])
        assert min_src["returned_count"] == 1 and min_src["papers"][0]["doi"] == "10.1109/tro.2025.123456"

        cleaned_q, markers = sp.strip_meta_noise("中科院一区 JCR Q1 顶刊 satellite laser link")
        assert cleaned_q == "satellite laser link" and len(markers) >= 3
        blocks = sp.parse_concept_blocks(["on-orbit servicing|satellite rendezvous", "vision-language|embodied agent"])
        assert sp.compile_query_for_source("", blocks, "openalex") == '("on-orbit servicing" OR "satellite rendezvous") AND ("vision-language" OR "embodied agent")'
        assert sp.compile_query_for_source("", blocks, "arxiv") == '(all:"on-orbit servicing" OR all:"satellite rendezvous") AND (all:"vision-language" OR all:"embodied agent")'
        assert sp.compile_arxiv_raw_query('vision agent "on-orbit servicing"') == 'all:vision AND all:agent AND all:"on-orbit servicing"'

        exp_res = run_json_cmd([
            PY, "scripts/search_papers.py", "export-queries",
            "--blocks", "inter-satellite optical|laser link", "attitude maneuver|disturbance",
            "--zh-blocks", "星间激光|星间光通信", "姿轨控|干扰抑制",
            "--from-year", "2021", "--to-year", "2026",
        ])
        pq = exp_res["paste_ready_queries"]
        assert 'TS=(("inter-satellite optical" OR "laser link") AND ("attitude maneuver" OR "disturbance")) AND PY=(2021-2026)' == pq["web_of_science"]
        assert "SU %= ('星间激光' + '星间光通信') * ('姿轨控' + '干扰抑制')" in pq["cnki_professional"]

        # dedup accepts `locate --out` ("matches") AND auto-creates missing parent directories on `--out`
        locate_json = tmp_path / "locate_out.json"
        locate_json.write_text(
            json.dumps({
                "status": "ok",
                "mode": "known_item_locate",
                "matches": [
                    {
                        "title": "Located Paper Alpha", "authors": ["Lin Chen"], "year": 2025,
                        "venue": "IEEE TAC", "doi": "10.1109/tac.2025.000001", "arxiv_id": "",
                        "url": "https://doi.org/10.1109/tac.2025.000001", "abstract": "Located abstract.",
                        "citation_count": 12, "is_preprint": False, "primary_source": "crossref",
                        "verified_by": ["crossref"], "best_rank": 1,
                    }
                ],
            }),
            encoding="utf-8",
        )
        nested_out = tmp_path / "nested" / "deep" / "dedup_matches.json"
        dedup_matches = run_json_cmd([
            PY, "scripts/search_papers.py", "dedup", str(locate_json), "--out", str(nested_out),
        ])
        assert nested_out.exists() and dedup_matches["deduped_count"] == 1, dedup_matches

        # export-queries: dynamic current year when only --from-year is set, and --to-year without --from-year
        cur_yr = dt.date.today().year
        exp_from_only = run_json_cmd([
            PY, "scripts/search_papers.py", "export-queries",
            "--blocks", "control barrier function|CBF", "--zh-blocks", "控制障碍函数|安全滤波",
            "--from-year", "2022",
        ])
        assert f"AND PY=(2022-{cur_yr})" in exp_from_only["paste_ready_queries"]["web_of_science"]
        assert f"AND YE BETWEEN ('2022', '{cur_yr}')" in exp_from_only["paste_ready_queries"]["cnki_professional"]

        exp_to_only = run_json_cmd([
            PY, "scripts/search_papers.py", "export-queries",
            "--blocks", "control barrier function|CBF", "--zh-blocks", "控制障碍函数|安全滤波",
            "--to-year", "2024",
        ])
        assert "AND PY=(1900-2024)" in exp_to_only["paste_ready_queries"]["web_of_science"]
        assert "AND YE BETWEEN ('1900', '2024')" in exp_to_only["paste_ready_queries"]["cnki_professional"]


# ---------------------------------------------------------------------------
# Group 05: v1.6 Search Precision (`locate`, title_and_abstract, block_coverage, --exclude)
# ---------------------------------------------------------------------------

def test_05_search_precision() -> None:
    import search_papers as sp_mod

    blocks_2 = sp_mod.parse_concept_blocks(["control barrier function|CBF", "spacecraft|on-orbit servicing"])
    oa_flt = sp_mod.compile_openalex_search_filters(
        None, blocks_2, exclude_terms=["medical", "cerebral blood flow"], field_scope="title_and_abstract"
    )
    assert len(oa_flt) == 2, oa_flt
    assert oa_flt[0] == 'title_and_abstract.search:("control barrier function" OR CBF)', oa_flt
    assert 'NOT (medical OR "cerebral blood flow")' in oa_flt[1], oa_flt
    ax_excl_q = sp_mod.compile_query_for_source(None, blocks_2, "arxiv", exclude_terms=["medical|clinical"])
    assert "ANDNOT (all:medical OR all:clinical)" in ax_excl_q, ax_excl_q

    assert sp_mod._term_matches_text("on-orbit", "autonomous on-orbit servicing", sp_mod._stemmed_token_set("autonomous on-orbit servicing")) is True
    assert sp_mod._term_matches_text("on-orbit", "low earth orbit determination", sp_mod._stemmed_token_set("low earth orbit determination")) is False

    noisy_pool = [
        {
            "title": "Cerebral Blood Flow (CBF) Monitoring in Clinical Stroke Patients",
            "authors": ["Med One"], "year": 2025, "venue": "Stroke Journal", "doi": "10.1000/med.1",
            "abstract": "Clinical medical study of CBF on-orbit hospital.", "citation_count": 900,
            "verified_by": ["crossref"], "best_rank": 1,
        },
        {
            "title": "Control Barrier Functions: Theory and Applications for Ground Vehicles",
            "authors": ["Auto One"], "year": 2019, "venue": "ECC", "doi": "10.1000/ctrl.1",
            "abstract": "General control barrier function quadratic program for highway driving.", "citation_count": 3500,
            "verified_by": ["openalex", "crossref"], "best_rank": 1,
        },
        {
            "title": "Guaranteed Safe Spacecraft Docking With Control Barrier Functions",
            "authors": ["Aero Lead"], "year": 2024, "venue": "JGCD", "doi": "10.1000/aero.1",
            "abstract": "Safe autonomous spacecraft docking using control barrier functions.", "citation_count": 60,
            "verified_by": ["openalex"], "best_rank": 3,
        },
    ]
    gated_recs, gate_meta = sp_mod.filter_and_annotate_search_records(
        noisy_pool, blocks=blocks_2, clean_q="", exclude_terms=["medical", "clinical"], strict_blocks=False
    )
    assert gate_meta["excluded_count"] == 1 and gate_meta["filtered_low_relevance_count"] == 1, gate_meta
    ranked_prec = sp_mod.rank_records(gated_recs, sort="balanced")
    assert len(ranked_prec) == 1 and ranked_prec[0]["doi"] == "10.1000/aero.1", ranked_prec
    assert ranked_prec[0]["block_coverage"] == 1.0 and ranked_prec[0]["title_hit_ratio"] == 1.0

    assert sp_mod.acronym_matches_title(
        "MADHP",
        "Morphology-aware decoupled hierarchical planning for multi-legged space robots navigation on discontinuous spacecraft surfaces",
    ) is True
    loc_target = {
        "title": "Morphology-aware decoupled hierarchical planning for multi-legged space robots navigation on discontinuous spacecraft surfaces",
        "authors": ["Shilin Zhang", "Binbin Zhang"], "first_author_surname": "zhang", "year": 2026,
        "venue": "Aerospace Science and Technology", "doi": "10.1016/j.ast.2026.112933",
        "abstract": "This paper proposes MADHP for multi-legged space robots.", "citation_count": 5,
    }
    loc_wrong = {
        "title": "Hierarchical planning for multi-UAV formation",
        "authors": ["Other Author"], "first_author_surname": "author", "year": 2023,
        "venue": "Other", "doi": "10.1000/wrong.1", "abstract": "UAV planning.", "citation_count": 50,
    }
    sc_t = sp_mod.score_locate_candidate(loc_target, "MADHP multi-legged spacecraft", author_hint="Zhang", year_hint=2026)
    sc_w = sp_mod.score_locate_candidate(loc_wrong, "MADHP multi-legged spacecraft", author_hint="Zhang", year_hint=2026)
    assert sc_t["match_confidence"] == "HIGH" and sc_t["locate_score"] > sc_w["locate_score"] + 0.5, (sc_t, sc_w)

    exp_q = run_json_cmd([
        PY, "scripts/search_papers.py", "export-queries",
        "--blocks", "control barrier function|CBF", "spacecraft|satellite",
        "--exclude", "medical|clinical",
        "--zh-blocks", "控制障碍函数|安全滤波", "航天器|卫星",
        "--zh-exclude", "医学|临床",
    ])
    assert 'NOT ("medical" OR "clinical")' in exp_q["paste_ready_queries"]["web_of_science"]
    assert 'AND NOT TITLE-ABS-KEY("medical" OR "clinical")' in exp_q["paste_ready_queries"]["scopus"]
    assert "- ('医学' + '临床')" in exp_q["paste_ready_queries"]["cnki_professional"]

    # Verify search_openalex omits global `search=` whenever extra_filters already carries
    # a field-scoped work search filter (`title_and_abstract.search:` or `title.search:`),
    # while still sending `search=` when no scoped search filter is present.
    captured_urls: list[str] = []
    orig_http_get_bytes = sp_mod.http_get_bytes

    def _fake_http_get_bytes(url: str, timeout: int = 20, mailto: str | None = None) -> bytes:
        captured_urls.append(url)
        return b'{"results": []}'

    sp_mod.http_get_bytes = _fake_http_get_bytes
    try:
        sp_mod.search_openalex("control barrier function", extra_filters=oa_flt)
        q1 = urllib.parse.parse_qs(urllib.parse.urlparse(captured_urls[-1]).query)
        assert "search" not in q1, f"Global search= should be omitted with title_and_abstract.search: {q1}"
        assert "title_and_abstract.search:" in q1["filter"][0], q1

        sp_mod.search_openalex(
            "MADHP spacecraft",
            extra_filters=["title.search:MADHP", "raw_author_name.search:Zhang"],
        )
        q2 = urllib.parse.parse_qs(urllib.parse.urlparse(captured_urls[-1]).query)
        assert "search" not in q2, f"Global search= should be omitted with title.search: {q2}"
        assert "title.search:MADHP" in q2["filter"][0], q2

        sp_mod.search_openalex("control barrier function", extra_filters=None)
        q3 = urllib.parse.parse_qs(urllib.parse.urlparse(captured_urls[-1]).query)
        assert q3.get("search") == ["control barrier function"], q3

        sp_mod.search_openalex(
            "control barrier function",
            extra_filters=["raw_author_name.search:Zhang"],
        )
        q4 = urllib.parse.parse_qs(urllib.parse.urlparse(captured_urls[-1]).query)
        assert q4.get("search") == ["control barrier function"], q4

        # Combining BOTH --query AND --blocks preserves --query across engines, OpenAlex filters & relevance gating
        comb_oa = sp_mod.compile_query_for_source("rendezvous", blocks_2, "openalex")
        comb_ax = sp_mod.compile_query_for_source("rendezvous", blocks_2, "arxiv")
        comb_cr = sp_mod.compile_query_for_source("rendezvous", blocks_2, "crossref")
        comb_flt = sp_mod.compile_openalex_search_filters("rendezvous", blocks_2)
        assert "rendezvous" in comb_oa and "CBF" in comb_oa, comb_oa
        assert "all:rendezvous" in comb_ax and "all:CBF" in comb_ax, comb_ax
        assert "rendezvous" in comb_cr and "CBF" in comb_cr, comb_cr
        assert len(comb_flt) == 3 and comb_flt[0] == "title_and_abstract.search:rendezvous", comb_flt
        comb_kept, _ = sp_mod.filter_and_annotate_search_records(
            [noisy_pool[2]], blocks=blocks_2, clean_q="rendezvous", strict_blocks=True
        )
        assert len(comb_kept) == 0, "Strict combined query+blocks must reject paper missing --query term"

        # Forward args.mailto in cmd_verify and oa_core_filters on baseline-hunt type:dataset
        captured_urls.clear()
        orig_sleep = sp_mod.time.sleep
        sp_mod.time.sleep = lambda _s: None
        try:
            import io
            import contextlib

            ver_args = argparse.Namespace(
                doi=None, arxiv_id=None, title="Guaranteed Safe Spacecraft Docking",
                first_author="Aero", mailto="researcher@example.edu", timeout=5,
            )
            with contextlib.redirect_stdout(io.StringIO()):
                sp_mod.cmd_verify(ver_args)
            oa_cr_urls = [u for u in captured_urls if "openalex.org" in u or "crossref.org" in u]
            assert len(oa_cr_urls) == 2 and all("mailto=researcher%40example.edu" in u for u in oa_cr_urls), oa_cr_urls

            captured_urls.clear()
            bh_args = argparse.Namespace(
                from_paper=None, topic="spacecraft docking", blocks=None, exclude=None,
                sources="openalex", limit=5, mailto="researcher@example.edu", timeout=5, out=None,
            )
            with contextlib.redirect_stdout(io.StringIO()):
                sp_mod.cmd_baseline_hunt(bh_args)
            dataset_urls = [u for u in captured_urls if "type%3Adataset" in u or "type:dataset" in u]
            assert len(dataset_urls) == 1, captured_urls
            ds_q = urllib.parse.parse_qs(urllib.parse.urlparse(dataset_urls[0]).query)
            assert "title_and_abstract.search:" in ds_q["filter"][0] and "search" not in ds_q, ds_q
        finally:
            sp_mod.time.sleep = orig_sleep
    finally:
        sp_mod.http_get_bytes = orig_http_get_bytes


# ---------------------------------------------------------------------------
# Group 06: Candidate Queue Anti-Hallucination Gate & Human-Note Protection
# ---------------------------------------------------------------------------

def test_06_candidates_and_moc() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        bad_cands = tmp_path / "bad_cands.json"
        bad_cands.write_text(json.dumps({"papers": [{"title": "Hallucinated Paper Without ID", "year": 2026}]}), encoding="utf-8")
        run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-candidates", "--domain", "UnverifiedDomain", "--input-json", str(bad_cands)],
            expect_ok=False,
        )
        assert not (vault / "01_AI_Papers/Domains/UnverifiedDomain.md").exists()

        good_cands = tmp_path / "good_cands.json"
        good_cands.write_text(
            json.dumps({
                "papers": [
                    {"title": "Paper One", "year": 2025, "doi": "10.1109/tro.2025.123456", "url": "https://doi.org/10.1109/tro.2025.123456", "abstract": "Abs 1"},
                    {"title": "Paper Two", "year": 2026, "arxiv_id": "2604.14399", "url": "https://arxiv.org/abs/2604.14399", "abstract": "Abs 2"},
                ]
            }),
            encoding="utf-8",
        )
        cand_r1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-candidates", "--domain", "Agents", "--input-json", str(good_cands),
        ])
        assert cand_r1["added_count"] == 2 and cand_r1["skipped_duplicates"] == 0, cand_r1
        moc_path = pathlib.Path(cand_r1["moc_path"])
        moc_path.write_text(moc_path.read_text(encoding="utf-8") + "\n- KEEP_DOMAIN_HUMAN_NOTE\n", encoding="utf-8")

        cand_r2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-candidates", "--domain", "Agents", "--input-json", str(good_cands),
        ])
        assert cand_r2["added_count"] == 0 and cand_r2["skipped_duplicates"] == 2, cand_r2
        moc_txt = moc_path.read_text(encoding="utf-8")
        assert "KEEP_DOMAIN_HUMAN_NOTE" in moc_txt and "`doi:10.1109/tro.2025.123456`" in moc_txt and "`arXiv:2604.14399`" in moc_txt


# ---------------------------------------------------------------------------
# Group 07: Research Memory, Daily Logs, Weekly Review & Read-Only Vault Lint
# ---------------------------------------------------------------------------

def test_07_daily_steward_and_memory() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        for rel in [
            "00_Dashboard/Research_Memory.md", "00_Dashboard/WorkLog_Dashboard.base",
            "01_AI_Papers/README_论文阅读库指南.md", "02_My_Ideas/README_我的想法库指南.md",
            "03_Daily_Logs/README_每日工作与周复盘指南.md", "99_Templates/README_模板使用指南.md",
        ]:
            assert (vault / rel).exists(), f"Missing starter file {rel}"

        mem_s0 = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "memory", "--action", "show"])
        assert mem_s0["exists"] is True and mem_s0["is_active"] is False

        mem_file = vault / "00_Dashboard/Research_Memory.md"
        mem_file.write_text(mem_file.read_text(encoding="utf-8") + "\n- KEEP_MEMORY_USER_NOTE\n", encoding="utf-8")
        new_mem = tmp_path / "new_mem.md"
        new_mem.write_text("## 1. 当前研究主线\n- 星间激光保链协同控制\n", encoding="utf-8")
        mem_up = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "memory", "--action", "update", "--content-file", str(new_mem),
        ])
        assert mem_up["preserved_user_notes"] is True and "KEEP_MEMORY_USER_NOTE" in mem_file.read_text(encoding="utf-8")
        run_ok([PY, "scripts/init_obsidian_vault.py", "--vault", str(vault), "--force"])
        assert "星间激光保链协同控制" in mem_file.read_text(encoding="utf-8"), "--force overwrote Research_Memory.md!"
        assert run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "memory", "--action", "show"])["is_active"] is True

        today_iso = dt.date.today().isoformat()
        daily_body = tmp_path / "daily.md"
        daily_body.write_text(
            "## 1. 主线与当前状态\n- **已完成**单星双终端运动学建模；含故意断链 [[GhostMissingPaper]] 用于体检测试。\n",
            encoding="utf-8",
        )
        d1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "多终端耦合建模与基线验证", "--date", today_iso,
            "--domain", "Agents", "--content-file", str(daily_body),
        ])
        d1_path = pathlib.Path(d1["daily_log_path"])
        assert d1_path.name == f"{today_iso} 多终端耦合建模与基线验证.md"
        d1_path.write_text(d1_path.read_text(encoding="utf-8") + "\n- KEEP_DAILY_HUMAN_NOTE\n", encoding="utf-8")

        d2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "多终端耦合建模与基线验证", "--date", today_iso, "--content-file", str(daily_body),
        ])
        assert pathlib.Path(d2["daily_log_path"]).name == f"{today_iso} 多终端耦合建模与基线验证-2.md"

        d1_up = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "多终端耦合建模与基线验证", "--date", today_iso, "--overwrite", "--content-file", str(daily_body),
        ])
        assert d1_up["daily_log_path"] == str(d1_path) and d1_up["preserved_user_notes"] is True
        assert "KEEP_DAILY_HUMAN_NOTE" in d1_path.read_text(encoding="utf-8")

        wk_body = tmp_path / "weekly.md"
        wk_body.write_text("## 本周核心推进\n1. 完成双终端运动学基线与文献排雷。\n", encoding="utf-8")
        wk_res = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-weekly", "--week", "2026-W49", "--title", "周复盘与周报草稿", "--content-file", str(wk_body),
        ])
        assert pathlib.Path(wk_res["weekly_path"]).name == "2026-W49 周复盘与周报草稿.md" and wk_res["chat_announcement_required"] is True

        st_res = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status", "--days", "7"])
        assert st_res["research_memory"]["is_active"] is True and len(st_res["recent_logs"]) >= 3
        broken_targets = {b["missing_target"] for b in st_res["health_lint"]["broken_wikilinks"]}
        assert "GhostMissingPaper" in broken_targets and st_res["health_lint"]["yaml_warning_count"] == 0

        # Batch 2 vault-status fixes:
        # (a) Explicit older date/date_read must NOT fall back to today's mtime
        old_log = vault / "03_Daily_Logs/2024-01-10 旧日志不应进7天窗.md"
        old_log.write_text(
            "---\ntitle: \"2024-01-10 旧日志不应进7天窗\"\nlog_type: \"daily\"\ndate: 2024-01-10\ntags:\n  - daily-log\n---\n# Old\n",
            encoding="utf-8",
        )
        old_brief_dir = vault / "01_AI_Papers/Notes/2024-Old-Paper"
        old_brief_dir.mkdir(parents=True, exist_ok=True)
        # (b) Brief-only paper body sibling nav links & attachment embeds/links must NOT be flagged as broken
        (vault / "01_AI_Papers/Notes/2024-Old-Paper/plot.png").write_bytes(b"\x89PNG\r\n")
        (vault / "01_AI_Papers/Notes/2024-Old-Paper/data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        (old_brief_dir / "2024-Old-Paper_Brief.md").write_text(
            "---\ntitle: \"Old Paper\"\npaper_id: \"2024-Old-Paper\"\ndoc_role: \"brief\"\n"
            "year: 2024\ndate_read: 2024-01-15\n---\n"
            "> [[2024-Old-Paper_Notes|深度精读]] | [[2024-Old-Paper_AdvisorQA|导师提问]]\n"
            "![[plot.png]] [[data.csv]] ![[external_only_fig.png]] ![[external_doc.pdf#page=2]]\n",
            encoding="utf-8",
        )
        # (c) Folder named `99_Templates_Extra` must STILL be scanned (is_relative_to vs startswith)
        extra_tpl = vault / "99_Templates_Extra"
        extra_tpl.mkdir(parents=True, exist_ok=True)
        (extra_tpl / "note.md").write_text("Check [[BrokenInExtraDir]].\n", encoding="utf-8")

        st_res2 = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status", "--days", "7"])
        assert all(x["name"] != old_log.stem for x in st_res2["recent_logs"]), st_res2["recent_logs"]
        assert all(x["stem"] != "2024-Old-Paper" for x in st_res2["recent_papers"]), st_res2["recent_papers"]
        broken2 = {b["missing_target"] for b in st_res2["health_lint"]["broken_wikilinks"]}
        assert "2024-Old-Paper_Notes" not in broken2 and "2024-Old-Paper_AdvisorQA" not in broken2, broken2
        assert "plot.png" not in broken2 and "data.csv" not in broken2, broken2
        assert "external_only_fig.png" not in broken2 and "external_doc.pdf" not in broken2, broken2
        assert "BrokenInExtraDir" in broken2, broken2


# ---------------------------------------------------------------------------
# Group 08: Cross-Disciplinary Memory & Obsidian Hover Concept Cards
# ---------------------------------------------------------------------------

def test_08_cross_disciplinary_concepts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)
        new_mem = tmp_path / "mem.md"
        new_mem.write_text("## 1. 当前研究主线\n- 具身控制\n", encoding="utf-8")

        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "memory", "--action", "update",
            "--prior-background", "机械设计与传统自动控制", "--target-field", "具身视觉语言大模型",
            "--content-file", str(new_mem),
        ])
        mem_show = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "memory", "--action", "show"])
        assert mem_show["cross_disciplinary_active"] is True and mem_show["prior_background"] == "机械设计与传统自动控制"

        concept_body = tmp_path / "concept_mcp.md"
        concept_body.write_text(
            "> [!tip] 核心机制速览（输入 → 输出）\n> - 输入结构化工具调用请求，输出外部传感器或执行器返回结果。\n\n"
            "> [!example] 跨学科同构映射与适用边界\n> - 结构上对应工业控制中的标准设备接口（CANopen / ROS Service），但采用异步 JSON 通信而非毫秒级硬实时报文。\n",
            encoding="utf-8",
        )
        cc1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-concept", "--slug", "Model-Context-Protocol",
            "--name", "模型上下文协议 (Model Context Protocol, MCP)",
            "--aliases", "MCP", "模型上下文协议",
            "--prior-background", "机械设计与传统自动控制",
            "--domain", "Agents", "--from-paper", "2026-Wu-Agent_Notes",
            "--content-file", str(concept_body),
        ])
        assert cc1["action"] == "created"
        c_path = pathlib.Path(cc1["concept_path"])
        c_path.write_text(c_path.read_text(encoding="utf-8") + "\n- KEEP_CONCEPT_USER_NOTE\n", encoding="utf-8")

        cc_dup = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-concept", "--slug", "Model-Context-Protocol",
            "--name", "模型上下文协议 (Model Context Protocol, MCP)",
            "--from-paper", "2026-Wu-Agent_Notes", "--content-file", str(concept_body),
        ])
        assert cc_dup["action"] == "already_linked"

        concept_add = tmp_path / "concept_mcp_add.md"
        concept_add.write_text("- 在 Beta 论文中用于连接仿真器与物理气浮台。\n", encoding="utf-8")
        cc2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-concept", "--slug", "Model-Context-Protocol",
            "--name", "模型上下文协议 (Model Context Protocol, MCP)",
            "--from-paper", "2026-Wu-Agent-Beta_Notes", "--content-file", str(concept_add),
        ])
        assert cc2["action"] == "appended"
        c_txt = c_path.read_text(encoding="utf-8")
        assert '  - "[[2026-Wu-Agent-Beta_Notes]]"' in c_txt
        assert c_txt.index("在 Beta 论文中用于连接仿真器") < c_txt.index("KEEP_CONCEPT_USER_NOTE")

        alias_log = tmp_path / "alias_log.md"
        alias_log.write_text("今天搞懂了 [[MCP]] 和 [[模型上下文协议]]：\n\n| 词条 |\n| :--- |\n| [[MCP\\|MCP 协议]] |\n", encoding="utf-8")
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "跨专业术语悬停测试", "--date", dt.date.today().isoformat(),
            "--content-file", str(alias_log),
        ])
        st_res = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status", "--days", "7"])
        broken = {b["missing_target"] for b in st_res["health_lint"]["broken_wikilinks"]}
        assert "MCP" not in broken and "模型上下文协议" not in broken, broken

        # _append_seen_in_frontmatter handles inline list `seen_in: ["[[PaperA]]"]` without duplicating `seen_in:`
        import save_to_obsidian as sto

        inline_concept = (
            "---\ntitle: \"Inline SeenIn\"\ntype: \"concept\"\n"
            "seen_in: [\"[[PaperA]]\"]\ncreated: 2026-12-01\n---\n# Inline\n"
        )
        patched_inline = sto._append_seen_in_frontmatter(inline_concept, "PaperB")
        fm_inline = sto.parse_frontmatter_strict(patched_inline)
        assert fm_inline["seen_in"] == ["[[PaperA]]", "[[PaperB]]"], (patched_inline, fm_inline)


# ---------------------------------------------------------------------------
# Group 09: Cross-Model Style & Slot-Contract Linter Gate
# ---------------------------------------------------------------------------

def test_09_style_and_slot_linter() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)
        today_iso = dt.date.today().isoformat()

        fluff = tmp_path / "fluff.md"
        fluff.write_text("今天以大模型为抓手赋能星间链路控制。\n", encoding="utf-8")
        err_fluff = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-daily", "--theme", "套话测试", "--date", today_iso, "--content-file", str(fluff)],
            expect_ok=False,
        )
        assert "Pre-write style/structure validation failed" in err_fluff and ("抓手" in err_fluff or "赋能" in err_fluff)

        quoted = tmp_path / "quoted.md"
        quoted.write_text(
            "核查了中文综述《数字孪生赋能智能制造》中的对照基准，作者原话称“以数据闭环为抓手赋能产线控制”。\n"
            "> 原文摘录：该方案实现了颠覆性突破。\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "引文豁免测试", "--date", today_iso, "--content-file", str(quoted),
        ])["status"] == "ok"

        slang = tmp_path / "slang.md"
        slang.write_text("## 🚀 实验记录\n去掉传感器后 0/2 全挂。\n", encoding="utf-8")
        err_slang = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-daily", "--theme", "口语图标测试", "--date", today_iso, "--content-file", str(slang)],
            expect_ok=False,
        )
        assert "decorative emoji" in err_slang and "全挂" in err_slang

        # Technical compounds '安全挂载'/'完全挂起'/'操作死区'/'工作死区' must NOT false-trigger slang gate
        tech_safe = tmp_path / "tech_safe.md"
        tech_safe.write_text(
            "实验验证了机械臂安全挂载流程与任务完全挂起恢复机制，并测量了执行器操作死区与伺服工作死区边界。\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "技术复合词防误报测试", "--date", today_iso, "--content-file", str(tech_safe),
        ])["status"] == "ok"

        # English apostrophes (`author's ... model's`) must NOT mask banned prose between them
        apostrophe_bypass = tmp_path / "apostrophe_bypass.md"
        apostrophe_bypass.write_text(
            "The author's framework 赋能 the model's downstream generalization.\n",
            encoding="utf-8",
        )
        err_apos = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-daily", "--theme", "撇号防绕过测试", "--date", today_iso, "--content-file", str(apostrophe_bypass)],
            expect_ok=False,
        )
        assert "赋能" in err_apos, err_apos

        role_heading = tmp_path / "role_heading.md"
        role_heading.write_text(
            "## 前置知识核查（🥫 午餐肉 ＋ 🦊 小狐狸）\n"
            "已完成该节离散时间状态方程与前置符号定义核对，确认无隐含假设缺口。\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-daily", "--theme", "角色图标放行测试", "--date", today_iso, "--content-file", str(role_heading),
        ])["status"] == "ok"

        bad_concept = tmp_path / "bad_concept.md"
        bad_concept.write_text("普通段落定义，缺少置顶悬停框。\n", encoding="utf-8")
        err_cc = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-concept", "--slug", "Bad-Concept", "--name", "错误概念卡", "--content-file", str(bad_concept)],
            expect_ok=False,
        )
        assert "Concept Card slot-contract check failed" in err_cc and not (vault / "01_AI_Papers/Concepts/Bad-Concept.md").exists()

        shrunk_brief = tmp_path / "shrunk_brief.md"
        shrunk_brief.write_text(
            "---\ntitle: \"Shrunk\"\npaper_id: \"2026-Shrunk\"\ndoc_role: \"brief\"\n"
            "arxiv_id: \"2605.12345\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Agents]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n"
            "# Shrunk\n- 背景简写\n- 方法简写\n```bibtex\n@misc{s2026, title={Shrunk}}\n```\n",
            encoding="utf-8",
        )
        err_sb = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-doc", "--role", "brief", "--file", str(shrunk_brief), "--stem", "2026-Shrunk"],
            expect_ok=False,
        )
        assert ("anti-shrinkage" in err_sb or "slot-contract" in err_sb) and not (vault / "01_AI_Papers/Notes/2026-Shrunk").exists()

        good_brief = tmp_path / "good_brief.md"
        good_brief.write_text(
            "---\ntitle: \"Rigorous Safe Control\"\nshort_title: \"SafeCtrl\"\npaper_id: \"2026-Li-SafeCtrl\"\n"
            "doc_role: \"brief\"\narxiv_id: \"2605.54321\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Agents]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n"
            "# SafeCtrl：论文简介与规范引用\n\n## 2. 核心内容概览\n\n"
            "传统近距在轨自主操作依赖精确先验目标模型，在推力幅值受限与外环感知存在秒级通信时延的条件下，常规名义轨迹跟踪控制难以同时保证非合作目标逼近效率与安全避撞边界 `[Sec 1]`。\n\n"
            "作者提出双层异步控制架构，外环以低频视觉模块更新阶段航点，内环基于含输入延迟补偿的高阶控制障碍函数实时求解凸二次规划，在 200 组蒙特卡洛闭环仿真中实现了零越界安全保持，同时指出了目标快速翻滚工况下可行域收缩的适用边界 `[Sec 3, Tab 2]`。\n\n"
            "> [🦊 老狐狸 · 学术定位与研读建议]\n"
            "> 本文属于方法机制改进研究（Novel Method），将输入时延显式纳入受限推力安全滤波不变集推导，建议重点核查其最大允许时延上界公式。\n\n"
            "## 3. 规范引用\n\n```bibtex\n@misc{li2026safectrl,\n  title={Rigorous Safe Control},\n  author={Li, Wei},\n  year={2026}\n}\n```\n\n"
            "---\n\n<!-- USER-NOTES-START -->\n## 个人手写区\n- 我自己随手记老本行或者全挂都不会被脚本拦截！\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-doc", "--role", "brief", "--file", str(good_brief), "--stem", "2026-Li-SafeCtrl",
        ])["status"] == "ok"

        partial_notes = tmp_path / "partial_notes.md"
        partial_notes.write_text(
            "---\ntitle: \"Partial Read Paper\"\nshort_title: \"PartRead\"\npaper_id: \"2026-PartRead\"\n"
            "doc_role: \"notes\"\narxiv_id: \"2606.11111\"\ninput_scope: \"partial\"\n"
            "year: 2026\ndomain: \"[[Agents]]\"\nstatus: \"deep-read\"\ndate_read: 2026-12-01\n---\n# Partial Read Paper\n\n"
            + ("当前已直读引言与第 3 节方法推导 `[Sec 1, Sec 3]`，第 4 节硬件实验表格因附录缺失暂列为待核查项。作者将状态约束改写为增广拉格朗日形式以降低条件数，通过分块消元保持线性阶段复杂度，但局部收敛半径依赖初始轨迹选择。\n\n" * 4)
            + "| 已读章节 | 核心内容核查 | 未读待核查部分 |\n| :--- | :--- | :--- |\n"
            "| Sec 3.1-3.2 | 给出半光滑牛顿步推导 `[Eq. 12]` | 附录硬件实测耗时分布待核查 |\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-doc", "--role", "notes", "--file", str(partial_notes), "--stem", "2026-PartRead",
        ])["status"] == "ok"

        minor_notes = tmp_path / "minor_notes.md"
        minor_notes.write_text(
            "---\ntitle: \"Clean Strong Paper\"\nshort_title: \"StrongP\"\npaper_id: \"2026-StrongP\"\n"
            "doc_role: \"notes\"\narxiv_id: \"2606.22222\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Strong Accept\"\nyear: 2026\ndomain: \"[[Agents]]\"\nstatus: \"deep-read\"\ndate_read: 2026-12-01\n---\n# Clean Strong Paper\n\n"
            + ("本文针对受限推力航天器近距交会问题提出了具备闭式递归可行性证明的安全预测控制律 `[Sec 2, Sec 3]`，并在 500 组蒙特卡洛仿真与气浮台双星对接实验中完整剥离了各子模块的归因贡献 `[Tab 2, Tab 3]`。" * 10)
            + "\n\n| 声称贡献 | 方法章节 | 实验表 | 归因状态 |\n| :--- | :--- | :--- | :--- |\n| C1 递归可行集 | Sec 3 | Tab 2 | 已完整剥离归因 |\n\n"
            + "| # | 严重度 | 定位 | 修改建议 |\n| :-: | :---: | :--- | :--- |\n| 1 | MINOR | `[Fig. 4]` 坐标轴单位字体偏小 | 放大图例字号 |\n",
            encoding="utf-8",
        )
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-doc", "--role", "notes", "--file", str(minor_notes), "--stem", "2026-StrongP",
        ])["status"] == "ok"


# ---------------------------------------------------------------------------
# Group 10: Lifecycle, Candidate Auto-Clearance, pdf_file/zotero_uri, query-papers & export-bib
# ---------------------------------------------------------------------------

def test_10_lifecycle_bib_query_and_config() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        cfg_tmp = tmp_path / "test.obsidian.config.local.json"
        vault = tmp_path / "QuickInitVault"
        init_cfg = run_json_cmd([
            PY, "scripts/init_obsidian_vault.py", "--vault", str(vault), "--save-config", "--config-file", str(cfg_tmp),
        ])
        assert init_cfg["saved_config"] == str(cfg_tmp.resolve()) and cfg_tmp.exists()
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["vault_path"] == str(vault.resolve())
        assert "3 步冷启动" in (vault / "00_Dashboard/Welcome_Home.md").read_text(encoding="utf-8")
        assert "zotero_uri" in (vault / "00_Dashboard/Paper_Dashboard.base").read_text(encoding="utf-8")

        rob_cands = tmp_path / "rob_cands.json"
        rob_cands.write_text(json.dumps({
            "papers": [
                {"title": "Candidate One Robotics", "year": 2026, "doi": "10.1109/tro.2026.55555", "url": "https://doi.org/10.1109/tro.2026.55555", "abstract": "First."},
                {"title": "Candidate Two Robotics", "year": 2026, "arxiv_id": "2607.88888", "url": "https://arxiv.org/abs/2607.88888", "abstract": "Second."},
            ]
        }), encoding="utf-8")
        run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "save-candidates", "--domain", "Robotics", "--input-json", str(rob_cands)])

        c1_brief = tmp_path / "c1_brief.md"
        c1_brief.write_text(
            "---\ntitle: \"Candidate One Robotics\"\nshort_title: \"CandOne\"\npaper_id: \"2026-CandOne\"\n"
            "doc_role: \"brief\"\ndoi: \"10.1109/tro.2026.55555\"\narxiv_id: \"\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Robotics]]\"\ncitekey: \"cand2026\"\nuser_research_field: \"Robotics\"\n"
            "reading_priority: \"A\"\ndate_read: 2026-12-02\n---\n"
            "# CandOne\n\n```bibtex\n@article{cand2026,\n  title={Candidate One Robotics},\n  author={Chen, Lin},\n  year={2026}\n}\n```\n",
            encoding="utf-8",
        )
        err_zot = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint", "save-doc", "--role", "brief", "--file", str(c1_brief), "--stem", "2026-CandOne", "--zotero-uri", "ftp://invalid"],
            expect_ok=False,
        )
        assert "zotero://" in err_zot

        s_c1_b = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(c1_brief), "--stem", "2026-CandOne",
            "--domain", "Robotics", "--pdf-file", "/papers/cand1.pdf", "--zotero-uri", "zotero://select/library/items/ABCD1234",
        ])
        assert s_c1_b["effective_status"] == "skimmed" and s_c1_b["moc"]["cleared_candidates"] == 1
        rob_moc_txt = (vault / "01_AI_Papers/Domains/Robotics.md").read_text(encoding="utf-8")
        assert "10.1109/tro.2026.55555" not in rob_moc_txt and "| #1 | 2026 | [Candidate Two Robotics]" in rob_moc_txt

        qp1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "query-papers", "--domain", "Robotics", "--priority", "A", "--missing-role", "notes",
        ])
        assert qp1["matched_count"] == 1 and qp1["papers"][0]["stem"] == "2026-CandOne"
        assert qp1["papers"][0]["pdf_file"] == "/papers/cand1.pdf" and qp1["papers"][0]["zotero_uri"] == "zotero://select/library/items/ABCD1234"

        c1_notes = tmp_path / "c1_notes.md"
        c1_notes.write_text(
            "---\ntitle: \"Candidate One Robotics — Notes\"\nshort_title: \"CandOne\"\npaper_id: \"2026-CandOne\"\n"
            "doc_role: \"notes\"\ndoi: \"10.1109/tro.2026.55555\"\narxiv_id: \"\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Accept\"\nyear: 2026\ndomain: \"[[Robotics]]\"\ndate_read: 2026-12-02\n---\n# Notes\n",
            encoding="utf-8",
        )
        s_c1_n = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(c1_notes), "--stem", "2026-CandOne", "--domain", "Robotics",
        ])
        assert s_c1_n["effective_status"] == "deep-read"
        assert 'status: "deep-read"' in (vault / "01_AI_Papers/Notes/2026-CandOne/2026-CandOne_Brief.md").read_text(encoding="utf-8")
        assert "| deep-read |" in (vault / "01_AI_Papers/Domains/Robotics.md").read_text(encoding="utf-8")

        # Non-downgrade + explicit --status cited
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(c1_brief), "--stem", "2026-CandOne", "--domain", "Robotics",
        ])["effective_status"] == "deep-read"
        assert run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(c1_brief), "--stem", "2026-CandOne", "--domain", "Robotics", "--status", "cited",
        ])["effective_status"] == "cited"

        # Colliding citekey disambiguation in export-bib
        c2_brief = tmp_path / "c2_brief.md"
        c2_brief.write_text(
            "---\ntitle: \"Candidate Two Robotics\"\nshort_title: \"CandTwo\"\npaper_id: \"2026-CandTwo\"\n"
            "doc_role: \"brief\"\ndoi: \"\"\narxiv_id: \"2607.88888\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[Robotics]]\"\ncitekey: \"cand2026\"\ndate_read: 2026-12-02\n---\n"
            "# CandTwo\n\n```bibtex\n@misc{cand2026,\n  title={Candidate Two Robotics},\n  author={Zhao, Ming},\n  year={2026}\n}\n```\n",
            encoding="utf-8",
        )
        s_c2_b = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(c2_brief), "--stem", "2026-CandTwo", "--domain", "Robotics",
        ])
        assert s_c2_b["moc"]["cleared_candidates"] == 1

        bib_out = tmp_path / "references.bib"
        eb_res = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "export-bib", "--domain", "Robotics", "--out", str(bib_out)])
        assert eb_res["exported_count"] == 2 and len(eb_res["renamed_citekeys"]) == 1, eb_res
        bib_text = bib_out.read_text(encoding="utf-8")
        assert "@article{cand2026," in bib_text and "@misc{cand2026b," in bib_text

        # Citekey collision suffixes past 25 (`aa`, `ab`, ... instead of `{`, `|`)
        import save_to_obsidian as sto

        assert sto._alpha_suffix(1) == "b" and sto._alpha_suffix(25) == "z"
        assert sto._alpha_suffix(26) == "aa" and sto._alpha_suffix(27) == "ab" and sto._alpha_suffix(52) == "ba"
        many_vault = init_test_vault(tmp_path, name="ManyBibVault")
        for idx in range(28):
            stem = f"2026-Many-{idx:02d}"
            pdir = many_vault / "01_AI_Papers/Notes" / stem
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / f"{stem}_Brief.md").write_text(
                f"---\ntitle: \"Paper {idx}\"\npaper_id: \"{stem}\"\ndoc_role: \"brief\"\n"
                f"doi: \"10.1000/many.{idx:02d}\"\nyear: 2026\ndomain: \"[[Many]]\"\ndate_read: 2026-12-02\n---\n"
                f"```bibtex\n@article{{same2026,\n  title={{Paper {idx}}}\n}}\n```\n",
                encoding="utf-8",
            )
        many_bib = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(many_vault), "export-bib", "--domain", "Many"])
        assert many_bib["exported_count"] == 28, many_bib
        assert "@article{same2026z," in many_bib["bibtex"]
        assert "@article{same2026aa," in many_bib["bibtex"] and "@article{same2026ab," in many_bib["bibtex"]
        assert "@article{same2026{," not in many_bib["bibtex"]


# ---------------------------------------------------------------------------
# Group 11: Cross-Platform Installer (`install.py` on Windows/macOS/Linux + `install.sh` on POSIX)
# ---------------------------------------------------------------------------

def test_11_installers_cross_platform() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        proj = tmp_path / "py_install_project"
        proj.mkdir()

        # 1. Cross-platform `scripts/install.py --target all --scope project`
        res1 = run_json_cmd([PY, "scripts/install.py", "--target", "all", "--scope", "project", "--project-dir", str(proj), "--json"])
        assert res1["status"] == "ok", res1
        expected_files = [
            ".agents/skills/research-lets-go/SKILL.md",
            ".claude/skills/research-lets-go/SKILL.md",
            ".claude/agents/rlg-blind-peer-reviewer.md",
            ".dsh/skills/research-lets-go/SKILL.md",
            ".kimi/skills/research-lets-go/SKILL.md",
            ".kimi-code/skills/research-lets-go/SKILL.md",
            ".kimi-code/agents/rlg-blind-peer-reviewer.md",
            ".zcode/skills/research-lets-go/SKILL.md",
            ".zcode/agents/rlg-attribution-auditor.md",
        ]
        for rel in expected_files:
            assert (proj / rel).exists(), f"install.py missing expected path: {rel}"

        # 2. Idempotent re-run reports `ok` (not error)
        res2 = run_json_cmd([PY, "scripts/install.py", "--target", "all", "--scope", "project", "--project-dir", str(proj), "--json"])
        assert all(r["status"] == "ok" for r in res2["results"]), res2["results"]

        # 3. `--check-env --json` works cleanly
        chk = run_json_cmd([PY, "scripts/install.py", "--target", "all", "--scope", "project", "--project-dir", str(proj), "--check-env", "--json"])
        assert chk["status"] == "ok" and chk["pdf_environment"]["libreoffice_needed_for_pdf"] is False
        assert all(t["installed"] for t in chk["targets"]), chk["targets"]

        # 4. `--uninstall` cleanly removes junctions/symlinks/hardlinks WITHOUT touching source repo!
        un = run_json_cmd([PY, "scripts/install.py", "--target", "all", "--scope", "project", "--project-dir", str(proj), "--uninstall", "--json"])
        assert un["status"] == "ok"
        for rel in expected_files:
            assert not (proj / rel).exists(), f"uninstall left behind: {rel}"
        assert (REPO_ROOT / "SKILL.md").exists(), "CRITICAL: uninstall must NEVER touch source repo!"

        # 5. `--mode copy` standalone copy works cleanly & excludes .git / local config
        copy_proj = tmp_path / "copy_project"
        copy_proj.mkdir()
        res_cp = run_json_cmd([
            PY, "scripts/install.py", "--target", "kimi", "--scope", "project", "--project-dir", str(copy_proj), "--mode", "copy", "--json",
        ])
        assert (copy_proj / ".kimi-code/skills/research-lets-go/SKILL.md").exists()
        assert not (copy_proj / ".kimi-code/skills/research-lets-go/.git").exists()
        assert all(r["status"] == "copied" for r in res_cp["results"]), res_cp["results"]

        # 6. Unit checks for install.py Batch 2 fixes: OneDrive reparse tag, virtualenv pip --user, pdfplumber backend
        import install as inst_mod

        venv_cmds = inst_mod._build_pdf_pip_attempts(in_venv=True)
        assert all("--user" not in cmd for cmd in venv_cmds), venv_cmds
        non_venv_cmds = inst_mod._build_pdf_pip_attempts(in_venv=False)
        assert all("--user" in cmd for cmd in non_venv_cmds), non_venv_cmds

        # Verify is_windows_junction rejects OneDrive cloud reparse tag (0x9000601A) and accepts mount point (0xA0000003)
        orig_is_win = inst_mod.IS_WINDOWS
        orig_lstat = inst_mod.os.lstat
        orig_isj = getattr(inst_mod.os.path, "isjunction", None)
        try:
            inst_mod.IS_WINDOWS = True
            if hasattr(inst_mod.os.path, "isjunction"):
                delattr(inst_mod.os.path, "isjunction")

            class _FakeStat:
                def __init__(self, tag: int) -> None:
                    self.st_reparse_tag = tag

            inst_mod.os.lstat = lambda _p: _FakeStat(0x9000601A)  # OneDrive placeholder
            assert inst_mod.is_windows_junction(proj) is False
            inst_mod.os.lstat = lambda _p: _FakeStat(inst_mod.IO_REPARSE_TAG_MOUNT_POINT)
            assert inst_mod.is_windows_junction(proj) is True
        finally:
            inst_mod.IS_WINDOWS = orig_is_win
            inst_mod.os.lstat = orig_lstat
            if orig_isj is not None:
                setattr(inst_mod.os.path, "isjunction", orig_isj)

        # Verify install.ps1 prefers active venv/Conda python and guards 0-byte WindowsApps stub
        ps1_txt = (REPO_ROOT / "scripts/install.ps1").read_text(encoding="utf-8")
        assert "VIRTUAL_ENV" in ps1_txt and "CONDA_PREFIX" in ps1_txt and "WindowsApps" in ps1_txt

        # Verify detect_pdf_environment includes pdfplumber in recommended_backend
        detect_src = inspect.getsource(inst_mod.detect_pdf_environment)
        assert '"pdfplumber" if py_mods["pdfplumber"]' in detect_src, detect_src

        # 7. POSIX `scripts/install.sh` parity test (including `claude` & `gpt` aliases and missing flag guards)
        if os.name != "nt":
            sh_proj = tmp_path / "sh_project"
            sh_proj.mkdir()
            for tgt in ("deepseek-harness", "kimi", "zcode", "claude", "gpt"):
                run_ok(["bash", "scripts/install.sh", "--target", tgt, "--scope", "project", "--project-dir", str(sh_proj)])
            assert (sh_proj / ".dsh/skills/research-lets-go/SKILL.md").exists()
            assert (sh_proj / ".kimi-code/agents/rlg-blind-peer-reviewer.md").exists()
            assert (sh_proj / ".zcode/agents/rlg-attribution-auditor.md").exists()
            assert (sh_proj / ".claude/skills/research-lets-go/SKILL.md").exists()
            assert (sh_proj / ".agents/skills/research-lets-go/SKILL.md").exists()

            bad_sh = subprocess.run(
                ["bash", "scripts/install.sh", "--target"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            assert bad_sh.returncode != 0 and "--target requires a value" in bad_sh.stderr, bad_sh.stderr


# ---------------------------------------------------------------------------
# Group 12: Lightweight Token-Saving PDF Extractor (`scripts/extract_pdf.py`)
# ---------------------------------------------------------------------------

def test_12_pdf_extractor_offline() -> None:
    import extract_pdf as ep

    # 1. `check` CLI returns valid JSON schema
    chk = run_json_cmd([PY, "scripts/extract_pdf.py", "check"])
    assert chk["status"] == "ok" and "recommended_text_backend" in chk and "recommended_render_backend" in chk

    # 2. Page selector parsing
    assert ep.parse_page_spec("1-3, 7, 10-11", 12) == [1, 2, 3, 7, 10, 11]
    assert ep.parse_page_spec("5-3", 10) == [3, 4, 5]
    assert ep.parse_page_spec(None, 4) == [1, 2, 3, 4]

    # 3. Soft-hyphen repair & whitespace cleanup
    assert ep.clean_page_text("hierarchi-\ncal plan-\nning\n\n\n\nSection 2") == "hierarchical planning\n\nSection 2"

    # 4. Reference stripping PRESERVING Appendix A after References
    fake_pages = [
        (1, "Title of Paper\nAbstract\nWe propose a method.\n1. Introduction\nFig. 1. System overview diagram.\n" + "Body intro. " * 20),
        (2, "2. Methodology\nTable 1. Baseline comparison metrics.\nFig. 2 illustrates the trend cleanly.\n" + "Method math. " * 40),
        (3, "3. Experiments\nResults show 95% accuracy.\n" + "Experiment details. " * 50),
        (4, "4. Conclusion\nIn conclusion, our framework reduces latency by 40%.\n"),
        (5, "References\n[1] Smith et al. 2020.\n[2] Doe et al. 2021.\n" + "[9] Ref entry. " * 40),
        (6, "[40] Last ref.\nAppendix A. Parameter Settings\nTable A.1. Solver weights used in simulation.\n"),
    ]
    stripped_pages, ref_meta = ep.strip_references_from_pages(fake_pages)
    assert ref_meta["stripped"] is True and ref_meta["references_start_page"] == 5 and ref_meta["appendix_resumed_page"] == 6, ref_meta
    joined_stripped = "\n".join(t for _, t in stripped_pages)
    assert "[1] Smith et al." not in joined_stripped
    assert "Appendix A. Parameter Settings" in joined_stripped and "Table A.1." in joined_stripped

    # 5. Outline ignores inline sentence 'Fig. 2 illustrates...' while indexing real captions
    outline = ep.extract_outline_info(fake_pages)
    cap_texts = [c["caption"] for c in outline["captions"]]
    assert any("Fig. 1. System overview diagram." in c for c in cap_texts), cap_texts
    assert any("Table 1. Baseline comparison metrics." in c for c in cap_texts), cap_texts
    assert not any("Fig. 2 illustrates" in c for c in cap_texts), cap_texts

    # 6. Brief slice selects pages 1, 2 + Conclusion (page 4) + captions and measurably reduces chars
    br = ep.build_brief_slice(fake_pages)
    assert 1 in br["selected_pages"] and 2 in br["selected_pages"] and 4 in br["selected_pages"], br["selected_pages"]
    assert 3 not in br["selected_pages"]
    assert br["est_tokens_saved_pct"] > 20.0, br

    # 7. PyMuPDF natural reading order (must NOT use sort=True which scrambles 2-column IEEE/CVPR/ACL PDFs)
    extract_src = inspect.getsource(ep.extract_all_pages)
    assert 'get_text("text")' in extract_src and "sort=True" not in extract_src, extract_src

    # 8. Long-appendix 28-page NeurIPS-style paper (References on p.10, Appendix on p.13-28)
    #    and IEEE Roman numeral / spaced small-caps References + diverse Appendix headings
    neurips_pages = [(p, f"Section {p} body content on page {p}.") for p in range(1, 10)]
    neurips_pages.extend([
        (10, "References\n[1] A. Smith, B. Jones. Deep Learning. NeurIPS, 2020.\nA. Vaswani et al. Attention is all you need."),
        (11, "C. Wang, D. Li, and E. Zhang.\nB. Doe (2021). Control Theory.\nA. Smith."),
        (12, "[99] Final Reference Entry, 2024."),
        (13, "A. Proof of Lemma 1\nDetailed proof of lemma 1 here."),
    ])
    neurips_pages.extend([(p, f"Appendix detail page {p}.") for p in range(14, 29)])
    n_stripped, n_meta = ep.strip_references_from_pages(neurips_pages)
    assert n_meta["stripped"] is True and n_meta["references_start_page"] == 10 and n_meta["appendix_resumed_page"] == 13, n_meta
    n_joined = "\n".join(t for _, t in n_stripped)
    assert "A. Smith, B. Jones." not in n_joined and "A. Vaswani et al." not in n_joined and "C. Wang, D. Li" not in n_joined
    assert "A. Proof of Lemma 1" in n_joined and "Appendix detail page 28." in n_joined

    # IEEE Roman numeral & spaced small-caps References + punctuated/optional-letter Appendix headings
    for ref_hdr, app_hdr in [
        ("VII. REFERENCES", "Appendix A: Hyperparameters & Implementation Details"),
        ("R EFERENCES", "Appendix A (Proof of Theorem 1)"),
        ("VIII. References", "Appendix: Additional Results"),
        ("References", "A. Proof of Lemma 1"),
        ("参考文献", "附录 A：参数表"),
    ]:
        sample = [
            (1, "Abstract\nIntro text."),
            (2, "2. Method\nMethod text."),
            (3, f"{ref_hdr}\n[1] Author A, Author B. Paper. 2022.\nA. Author, B. Coauthor. Other Paper. 2021."),
            (4, f"[20] Last citation.\n{app_hdr}\nPreserved appendix payload."),
        ]
        s_pages, s_meta = ep.strip_references_from_pages(sample)
        s_txt = "\n".join(t for _, t in s_pages)
        assert s_meta["stripped"] is True and s_meta["references_start_page"] == 3 and s_meta["appendix_resumed_page"] == 4, (ref_hdr, app_hdr, s_meta)
        assert "Author A, Author B." not in s_txt and "A. Author, B. Coauthor." not in s_txt, (ref_hdr, app_hdr, s_txt)
        assert app_hdr in s_txt and "Preserved appendix payload." in s_txt, (ref_hdr, app_hdr, s_txt)

    # 9. CONCLUSION_HEADING_RE anchored at end-of-line: body prose does NOT false-match
    assert ep.CONCLUSION_HEADING_RE.match("4. Conclusion") is not None
    assert ep.CONCLUSION_HEADING_RE.match("6. Conclusions and Future Work") is not None
    assert ep.CONCLUSION_HEADING_RE.match("5. 结论与展望") is not None
    assert ep.CONCLUSION_HEADING_RE.match("Conclusion of Theorem 1 shows rapid convergence.") is None
    assert ep.CONCLUSION_HEADING_RE.match("结论表明该方法在强干扰下依然稳定。") is None

    # 10. cmd_render uses get_pdf_page_count (NOT extract_all_pages) so scanned image-only PDFs render properly
    render_src = inspect.getsource(ep.cmd_render)
    assert "get_pdf_page_count" in render_src and "extract_all_pages" not in render_src, render_src
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = pathlib.Path(tmp)
        nested_txt_out = tmp_p / "sub" / "dir" / "out.txt"
        ep._write_out_file(str(nested_txt_out), "hello\n")
        assert nested_txt_out.read_text(encoding="utf-8") == "hello\n"

        # Runtime proof that cmd_render works on scanned PDFs without calling extract_all_pages
        fake_pdf = tmp_p / "scanned.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
        orig_ext = ep.extract_all_pages
        orig_cnt = ep.get_pdf_page_count
        orig_ren = ep.render_pages_to_png
        try:
            def _boom(*_a: Any, **_kw: Any) -> Any:
                raise AssertionError("cmd_render must NOT invoke extract_all_pages!")

            ep.extract_all_pages = _boom
            ep.get_pdf_page_count = lambda _p: 5
            ep.render_pages_to_png = lambda _p, pages, out_dir, dpi=150: ("pymupdf", [str(out_dir / f"p{x}.png") for x in pages])
            import io
            import contextlib

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ep.cmd_render(
                    argparse.Namespace(pdf=str(fake_pdf), pages="2,4", out_dir=str(tmp_p / "figs"), dpi=150, allow_many=False)
                )
            ren_payload = json.loads(buf.getvalue())
            assert ren_payload["status"] == "ok" and ren_payload["rendered_pages"] == [2, 4], ren_payload
        finally:
            ep.extract_all_pages = orig_ext
            ep.get_pdf_page_count = orig_cnt
            ep.render_pages_to_png = orig_ren


# ---------------------------------------------------------------------------
# Group 13: Optional Read-Only Zotero SSOT Identity Bridge & Vault Dedup
# ---------------------------------------------------------------------------

def _create_synthetic_zotero_dir_upstream(base_dir: pathlib.Path) -> pathlib.Path:
    import sqlite3

    zdir = base_dir / "MockZotero"
    zdir.mkdir(parents=True, exist_ok=True)
    pdf_dir = zdir / "storage" / "PDFKEY01"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    (pdf_dir / "paper.pdf").write_bytes(b"%PDF-1.4\n%Mock academic paper content\n%%EOF\n")

    db = sqlite3.connect(str(zdir / "zotero.sqlite"))
    db.executescript(
        """
        CREATE TABLE libraries (libraryID INTEGER PRIMARY KEY, type TEXT);
        CREATE TABLE itemTypes (itemTypeID INTEGER PRIMARY KEY, typeName TEXT);
        CREATE TABLE items (itemID INTEGER PRIMARY KEY, itemTypeID INTEGER, libraryID INTEGER, key TEXT);
        CREATE TABLE deletedItems (itemID INTEGER PRIMARY KEY);
        CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
        CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
        CREATE TABLE itemData (itemID INTEGER, fieldID INTEGER, valueID INTEGER);
        CREATE TABLE creatorTypes (creatorTypeID INTEGER PRIMARY KEY, creatorType TEXT);
        CREATE TABLE creators (creatorID INTEGER PRIMARY KEY, firstName TEXT, lastName TEXT);
        CREATE TABLE itemCreators (itemID INTEGER, creatorID INTEGER, creatorTypeID INTEGER, orderIndex INTEGER);
        CREATE TABLE collections (collectionID INTEGER PRIMARY KEY, collectionName TEXT, parentCollectionID INTEGER, libraryID INTEGER, key TEXT);
        CREATE TABLE collectionItems (collectionID INTEGER, itemID INTEGER);
        CREATE TABLE itemAttachments (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, contentType TEXT, path TEXT);
        CREATE TABLE tags (tagID INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE itemTags (itemID INTEGER, tagID INTEGER);
        CREATE TABLE itemAnnotations (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, type TEXT, authorName TEXT, comment TEXT, text TEXT, pageLabel TEXT);
        CREATE TABLE itemNotes (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, note TEXT);

        INSERT INTO libraries VALUES (1, 'user'), (2, 'group');
        INSERT INTO itemTypes VALUES (1, 'journalArticle'), (2, 'conferencePaper'), (3, 'attachment');
        INSERT INTO fields VALUES (1, 'title'), (2, 'date'), (3, 'DOI'), (4, 'publicationTitle'), (5, 'language'), (6, 'abstractNote'), (7, 'url');
        INSERT INTO creatorTypes VALUES (1, 'author');
        INSERT INTO creators VALUES (1, 'Alice', 'Chen'), (2, 'Bob', 'Wang');

        INSERT INTO collections VALUES (1, 'ResearchPapers', NULL, 1, 'PARCOL01');
        INSERT INTO collections VALUES (2, 'Robust-Control', 1, 1, 'DOMCOL01');
        INSERT INTO collections VALUES (3, 'Multi-Agent', 1, 1, 'DOMCOL02');
        INSERT INTO collections VALUES (9, 'GroupShared', NULL, 2, 'GRPCOL01');

        -- Item 1 (user library): Journal article with PDF in DOMCOL01
        INSERT INTO items VALUES (10, 1, 1, 'ZOTKEY01');
        INSERT INTO items VALUES (11, 3, 1, 'PDFKEY01');
        INSERT INTO itemAttachments VALUES (11, 10, 'application/pdf', 'storage:paper.pdf');
        INSERT INTO itemDataValues VALUES
            (1, 'Adaptive Fault-Tolerant MPC for Autonomous Systems'),
            (2, '2026-06-19'),
            (3, '10.1000/demo.2026.001'),
            (4, 'IEEE TAC'),
            (5, 'en'),
            (6, 'Robust model predictive control under actuator faults.');
        INSERT INTO itemData VALUES (10, 1, 1), (10, 2, 2), (10, 3, 3), (10, 4, 4), (10, 5, 5), (10, 6, 6);
        INSERT INTO itemCreators VALUES (10, 1, 1, 0);
        INSERT INTO collectionItems VALUES (1, 10), (2, 10);

        -- Item 2 (user library): Conference paper in PARCOL01 only (pending child collection sync)
        INSERT INTO items VALUES (20, 2, 1, 'ZOTKEY02');
        INSERT INTO itemDataValues VALUES
            (21, 'Distributed Consensus under Communication Delays'),
            (22, '2025-11-10'),
            (23, '10.1000/demo.2025.002'),
            (24, 'IEEE CDC'),
            (25, 'Multi-agent consensus with bounded latency.');
        INSERT INTO itemData VALUES (20, 1, 21), (20, 2, 22), (20, 3, 23), (20, 4, 24), (20, 6, 25);
        INSERT INTO itemCreators VALUES (20, 2, 1, 0);
        INSERT INTO collectionItems VALUES (1, 20);

        -- Item 3 (user library): Deleted item (must be excluded)
        INSERT INTO items VALUES (30, 1, 1, 'DELKEY99');
        INSERT INTO deletedItems VALUES (30);

        -- Item 4 (group library): Must be excluded from user library queries
        INSERT INTO items VALUES (40, 1, 2, 'GRPKEY01');
        INSERT INTO itemDataValues VALUES (41, 'Group Library Only Paper');
        INSERT INTO itemData VALUES (40, 1, 41);
        INSERT INTO collectionItems VALUES (9, 40);
        """
    )
    db.commit()
    db.close()
    return zdir


def test_13_zotero_read_only_ssot() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)
        zdir = _create_synthetic_zotero_dir_upstream(tmp_path)

        # 1. Read-only Zotero bridge check, fetch (--key / --doi / --title), list (--collection SQL filter)
        chk = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "check"])
        assert chk["ready"] is True and chk["library_id"] == 1 and chk["regular_item_count"] == 2, chk
        assert all(c["key"] != "GRPCOL01" for c in chk["collections"]), chk

        fetched = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--key", "ZOTKEY01"])
        assert fetched["zotero_key"] == "ZOTKEY01" and fetched["pdf_key"] == "PDFKEY01", fetched
        assert fetched["pdf_path"] and pathlib.Path(fetched["pdf_path"]).is_file()
        assert "ResearchPapers/Robust-Control" in fetched["collection_paths"]

        fetched_doi = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--doi", "https://doi.org/10.1000/DEMO.2026.001"])
        assert fetched_doi["zotero_key"] == "ZOTKEY01", fetched_doi

        fetched_title = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--title", "Distributed Consensus under Communication Delays"])
        assert fetched_title["zotero_key"] == "ZOTKEY02", fetched_title

        # Group-library item and deleted item must NOT be returned
        run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--key", "GRPKEY01"], expect_ok=False)
        run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--key", "DELKEY99"], expect_ok=False)

        # Attachment key must fail with explicit parent key hint
        att_err = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--key", "PDFKEY01"], expect_ok=False)
        assert "attachment" in att_err and "ZOTKEY01" in att_err, att_err

        listed_col = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "list", "--collection", "DOMCOL01"])
        assert listed_col["count"] == 1 and listed_col["items"][0]["zotero_key"] == "ZOTKEY01", listed_col
        listed_missing = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "list", "--collection", "NONEXISTENT"])
        assert listed_missing["count"] == 0, listed_missing
        listed_lim = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "list", "--limit", "1"])
        assert listed_lim["count"] == 1, listed_lim

        # 2. Zotero sync JS generation & read-only collection verification
        js_out = tmp_path / "sync.js"
        js_res = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "generate-sync-js",
            "--parent-name", "ResearchPapers", "--parent-key", "PARCOL01",
            "--item", "ZOTKEY02:Multi-Agent", "--out", str(js_out),
        ])
        assert js_res["status"] == "ok" and "ZOTKEY02" in js_out.read_text(encoding="utf-8")

        ver_ok = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
            "verify-collection", "--key", "ZOTKEY01", "--expected", "DOMCOL01", "--strict",
        ])
        assert ver_ok["sync_status"] == "verified", ver_ok

        ver_pnd = run_json_cmd(
            [
                PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
                "verify-collection", "--key", "ZOTKEY02", "--expected", "DOMCOL02", "--strict",
            ],
            expect_ok=False,
        )
        assert ver_pnd is not None

        # 3. Strict pre-write validation of Zotero YAML fields & CLI flags
        bad_zk = tmp_path / "bad_zk.md"
        bad_zk.write_text(
            "---\ntitle: \"Bad Key\"\npaper_id: \"2026-Bad-Key\"\ndoc_role: \"notes\"\n"
            "zotero_key: \"TOO_SHORT\"\nyear: 2026\ndate_read: 2026-12-01\n---\n# Bad\n",
            encoding="utf-8",
        )
        err_zk = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint", "validate", "--role", "notes", "--file", str(bad_zk)],
            expect_ok=False,
        )
        assert "zotero_key" in err_zk, err_zk

        # 4. Flat Notes/<Stem>/ save-doc with Zotero SSOT auto-URI, vault-wide dedup, and disambiguation
        p1_brief = tmp_path / "p1_brief.md"
        p1_brief.write_text(
            "---\ntitle: \"Adaptive Fault-Tolerant MPC\"\npaper_id: \"2026-Chen-FaultMPC\"\ndoc_role: \"brief\"\n"
            "doi: \"10.1000/demo.2026.001\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Robust-Control]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n"
            "# Brief\n\n```bibtex\n@article{chen2026fault,\n  title={Adaptive Fault-Tolerant MPC},\n  author={Chen, Alice},\n  year={2026}\n}\n```\n\n"
            "<!-- USER-NOTES-START -->\n- KEEP_ZOT1_NOTE\n",
            encoding="utf-8",
        )
        r1 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(p1_brief), "--stem", "2026-Chen-FaultMPC",
            "--domain", "Robust-Control", "--zotero-key", "ZOTKEY01", "--pdf-key", "PDFKEY01",
            "--zotero-collection", "ResearchPapers/Robust-Control", "--zotero-sync-status", "verified",
        ])
        assert pathlib.Path(r1["paper_dir"]) == (vault / "01_AI_Papers/Notes/2026-Chen-FaultMPC").resolve(), r1
        saved_p1 = pathlib.Path(r1["file"]).read_text(encoding="utf-8")
        assert 'zotero_key: "ZOTKEY01"' in saved_p1 and 'pdf_key: "PDFKEY01"' in saved_p1
        assert 'zotero_uri: "zotero://select/library/items/ZOTKEY01"' in saved_p1
        assert 'zotero_pdf_uri: "zotero://open-pdf/library/items/PDFKEY01"' in saved_p1

        # Same zotero_key with different requested stem MUST reuse canonical folder and preserve user notes
        r1_dup = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(p1_brief), "--stem", "2026-Renamed-Stem",
            "--domain", "Robust-Control", "--zotero-key", "ZOTKEY01",
        ])
        assert r1_dup["paper_dir"] == r1["paper_dir"] and r1_dup["stem"] == "2026-Chen-FaultMPC", r1_dup
        assert r1_dup["preserved_user_notes"] is True
        assert "KEEP_ZOT1_NOTE" in pathlib.Path(r1_dup["file"]).read_text(encoding="utf-8")

        # Different zotero_key with SAME stem MUST disambiguate cleanly (-zotero-<KEY>)
        p2_brief = tmp_path / "p2_brief.md"
        p2_brief.write_text(
            "---\ntitle: \"Adaptive Fault-Tolerant MPC\"\npaper_id: \"2026-Chen-FaultMPC\"\ndoc_role: \"brief\"\n"
            "zotero_key: \"OTHRKEY9\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Robust-Control]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n"
            "# Other Paper\n\n```bibtex\n@article{chen2026other,\n  title={Adaptive Fault-Tolerant MPC},\n  author={Chen, Alice},\n  year={2026}\n}\n```\n",
            encoding="utf-8",
        )
        r2 = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(p2_brief), "--stem", "2026-Chen-FaultMPC",
            "--domain", "Robust-Control",
        ])
        assert r2["stem"] == "2026-Chen-FaultMPC-zotero-OTHRKEY9", r2
        assert "KEEP_ZOT1_NOTE" not in pathlib.Path(r2["file"]).read_text(encoding="utf-8")

        # 5. Bundle atomic identity check MUST block mismatched zotero_key across files
        b_notes = tmp_path / "b_notes.md"
        b_qa = tmp_path / "b_qa.md"
        b_notes.write_text(
            "---\ntitle: \"Paper X\"\npaper_id: \"2026-Mismatch\"\ndoc_role: \"notes\"\n"
            "zotero_key: \"AAAA1111\"\ninput_scope: \"full-text\"\nyear: 2026\ndate_read: 2026-12-01\n---\n# N\n",
            encoding="utf-8",
        )
        b_qa.write_text(
            "---\ntitle: \"Paper X\"\npaper_id: \"2026-Mismatch\"\ndoc_role: \"advisor-qa\"\n"
            "zotero_key: \"BBBB2222\"\ninput_scope: \"full-text\"\nyear: 2026\ndate_read: 2026-12-01\n---\n# Q\n",
            encoding="utf-8",
        )
        b_brief = tmp_path / "b_brief.md"
        b_brief.write_text(
            "---\ntitle: \"Paper X\"\npaper_id: \"2026-Mismatch\"\ndoc_role: \"brief\"\n"
            "zotero_key: \"AAAA1111\"\ninput_scope: \"full-text\"\nyear: 2026\ndate_read: 2026-12-01\n---\n# B\n",
            encoding="utf-8",
        )
        run_json_cmd(
            [
                PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
                "save-bundle", "--brief-file", str(b_brief), "--notes-file", str(b_notes),
                "--qa-file", str(b_qa), "--stem", "2026-Mismatch",
            ],
            expect_ok=False,
        )
        assert not (vault / "01_AI_Papers/Notes/2026-Mismatch").exists()

        # 6. list-domain, query-papers --zotero-key, export-bib dedup & vault-status duplicate_zotero_key_count
        ld = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "list-domain", "--domain", "Robust-Control"])
        assert {p["zotero_key"] for p in ld["papers"]} == {"ZOTKEY01", "OTHRKEY9"}, ld

        qp = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "query-papers", "--zotero-key", "ZOTKEY01"])
        assert qp["matched_count"] == 1 and qp["papers"][0]["pdf_key"] == "PDFKEY01", qp

        # Inject a manually copied duplicate folder carrying the same zotero_key -> export-bib dedups & vault-status catches it
        dup_dir = vault / "01_AI_Papers/Notes/2026-Manual-Dup"
        dup_dir.mkdir(parents=True)
        (dup_dir / "2026-Manual-Dup_Brief.md").write_text(
            "---\ntitle: \"Different Title Same Zotero\"\npaper_id: \"2026-Manual-Dup\"\ndoc_role: \"brief\"\n"
            "zotero_uri: \"zotero://select/library/items/ZOTKEY01\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Robust-Control]]\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n"
            "# Dup\n\n```bibtex\n@article{chen2026dup,\n  title={Different Title Same Zotero},\n  author={Chen, Alice},\n  year={2026}\n}\n```\n",
            encoding="utf-8",
        )
        bib = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "export-bib"])
        assert bib["exported_count"] == 2 and bib["deduped_duplicates"] == 1, bib

        vs = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        assert vs["health_lint"]["duplicate_zotero_key_count"] == 1, vs["health_lint"]
        assert vs["health_lint"]["duplicate_zotero_keys"][0]["zotero_key"] == "ZOTKEY01", vs["health_lint"]


# ---------------------------------------------------------------------------
# Group 13: Zotero SSOT Identity Bridge, Dual-Dimension Classification & Evidence Isolation
# ---------------------------------------------------------------------------

def _create_synthetic_zotero_dir(base_dir: pathlib.Path) -> pathlib.Path:
    import sqlite3

    zdir = base_dir / "MockZotero"
    zdir.mkdir(parents=True, exist_ok=True)
    pdf_dir = zdir / "storage" / "PDFKEY01"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    (pdf_dir / "paper.pdf").write_bytes(b"%PDF-1.4\n%Mock academic paper content\n%%EOF\n")

    db = sqlite3.connect(str(zdir / "zotero.sqlite"))
    db.executescript(
        """
        CREATE TABLE itemTypes (itemTypeID INTEGER PRIMARY KEY, typeName TEXT);
        CREATE TABLE items (itemID INTEGER PRIMARY KEY, itemTypeID INTEGER, key TEXT);
        CREATE TABLE deletedItems (itemID INTEGER PRIMARY KEY);
        CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
        CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
        CREATE TABLE itemData (itemID INTEGER, fieldID INTEGER, valueID INTEGER);
        CREATE TABLE creatorTypes (creatorTypeID INTEGER PRIMARY KEY, creatorType TEXT);
        CREATE TABLE creators (creatorID INTEGER PRIMARY KEY, firstName TEXT, lastName TEXT);
        CREATE TABLE itemCreators (itemID INTEGER, creatorID INTEGER, creatorTypeID INTEGER, orderIndex INTEGER);
        CREATE TABLE collections (collectionID INTEGER PRIMARY KEY, collectionName TEXT, parentCollectionID INTEGER, key TEXT);
        CREATE TABLE collectionItems (collectionID INTEGER, itemID INTEGER);
        CREATE TABLE itemAttachments (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, contentType TEXT, path TEXT);
        CREATE TABLE tags (tagID INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE itemTags (itemID INTEGER, tagID INTEGER);
        CREATE TABLE itemAnnotations (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, type TEXT, authorName TEXT, comment TEXT, text TEXT, pageLabel TEXT);
        CREATE TABLE itemNotes (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, note TEXT);

        INSERT INTO itemTypes VALUES (1, 'journalArticle'), (2, 'report'), (3, 'attachment'), (4, 'conferencePaper');
        INSERT INTO fields VALUES (1, 'title'), (2, 'date'), (3, 'DOI'), (4, 'publicationTitle'), (5, 'language'), (6, 'abstractNote'), (7, 'url');
        INSERT INTO creatorTypes VALUES (1, 'author');
        INSERT INTO creators VALUES (1, 'Alice', 'Chen'), (2, 'Jane', 'Doe');

        INSERT INTO collections VALUES (1, 'ResearchPapers', NULL, 'PARCOL01');
        INSERT INTO collections VALUES (2, 'On-Orbit-Servicing', 1, 'DOMCOL01');
        INSERT INTO collections VALUES (3, 'Multi-Agent-Control', 1, 'DOMCOL02');

        -- Item 1: Academic paper with PDF attachment in DOMCOL01
        INSERT INTO items VALUES (10, 1, 'ZOTKEY01');
        INSERT INTO items VALUES (11, 3, 'PDFKEY01');
        INSERT INTO itemAttachments VALUES (11, 10, 'application/pdf', 'storage:paper.pdf');
        INSERT INTO itemDataValues VALUES
            (1, 'Demo-Control: Adaptive Fault Detection for Autonomous Satellites'),
            (2, '2026-06-19'),
            (3, '10.1000/demo.2026.001'),
            (4, 'Electronics'),
            (5, 'en'),
            (6, 'On-orbit servicing and proximity fault detection for autonomous spacecraft.');
        INSERT INTO itemData VALUES (10, 1, 1), (10, 2, 2), (10, 3, 3), (10, 4, 4), (10, 5, 5), (10, 6, 6);
        INSERT INTO itemCreators VALUES (10, 1, 1, 0);
        INSERT INTO collectionItems VALUES (1, 10), (2, 10);

        -- Item 2: Engineering report without PDF yet (in parent collection only -> pending sync to child)
        INSERT INTO items VALUES (20, 2, 'ENGKEY02');
        INSERT INTO itemDataValues VALUES
            (21, 'Bench Testing Report of Embedded Compute Module'),
            (22, '2019-07-22'),
            (23, 'NASA NTRS'),
            (24, 'On-orbit servicing thermal and power cycle bench test report.');
        INSERT INTO itemData VALUES (20, 1, 21), (20, 2, 22), (20, 4, 23), (20, 6, 24);
        INSERT INTO itemCreators VALUES (20, 2, 1, 0);
        INSERT INTO collectionItems VALUES (1, 20);

        -- Item 3: Pending-fulltext conference paper (no PDF attachment)
        INSERT INTO items VALUES (30, 4, 'PNDKEY03');
        INSERT INTO itemDataValues VALUES
            (31, 'Proximity Guidance with Vision Transformer Attention'),
            (32, '2026-09-15'),
            (33, 'On-orbit servicing proximity guidance in edge AI controllers.');
        INSERT INTO itemData VALUES (30, 1, 31), (30, 2, 32), (30, 6, 33);
        INSERT INTO collectionItems VALUES (1, 30), (2, 30);

        -- Item 4: Deleted item (must be excluded!)
        INSERT INTO items VALUES (40, 1, 'DELKEY99');
        INSERT INTO deletedItems VALUES (40);
        """
    )
    db.commit()
    db.close()
    return zdir


def test_13_zotero_ssot_and_classification() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)
        zdir = _create_synthetic_zotero_dir(tmp_path)

        rules_file = vault / "00_Dashboard" / "classification-rules.json"
        rules_file.write_text(
            json.dumps(
                {
                    "version": 1,
                    "fallback": "待分类",
                    "categories": [
                        {"name": "On-Orbit-Servicing", "patterns": ["on-orbit servicing", "proximity", "spacecraft", "fault detection"]},
                        {"name": "Multi-Agent-Control", "patterns": ["multi-agent", "cooperative control"]},
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        # 1. Read-only Zotero bridge check, fetch, list (excludes deleted item)
        chk = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "check"])
        assert chk["ready"] is True and chk["regular_item_count"] == 3, chk

        fetched = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "fetch", "--key", "ZOTKEY01"])
        assert fetched["zotero_key"] == "ZOTKEY01" and fetched["pdf_key"] == "PDFKEY01", fetched
        assert fetched["pdf_path"] and pathlib.Path(fetched["pdf_path"]).is_file()
        assert "ResearchPapers/On-Orbit-Servicing" in fetched["collection_paths"]

        listed = run_json_cmd([PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "list", "--collection", "DOMCOL01"])
        assert listed["count"] == 2 and {i["zotero_key"] for i in listed["items"]} == {"ZOTKEY01", "PNDKEY03"}

        # 2. Dual-dimension classification across all 3 material natures
        c_acad = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
            "classify", "--key", "ZOTKEY01", "--rules", str(rules_file), "--vault", str(vault),
        ])
        assert c_acad["dimension_1_domain"]["primary_domain"] == "On-Orbit-Servicing"
        assert c_acad["dimension_2_material"]["material_type"] == "academic-paper"
        assert c_acad["dimension_2_material"]["counted_as_academic_evidence"] is True

        c_eng = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
            "classify", "--key", "ENGKEY02", "--rules", str(rules_file), "--vault", str(vault),
        ])
        assert c_eng["dimension_2_material"]["material_type"] == "engineering-doc"
        assert c_eng["dimension_2_material"]["counted_as_academic_evidence"] is False

        c_pnd = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
            "classify", "--key", "PNDKEY03", "--rules", str(rules_file), "--vault", str(vault),
        ])
        assert c_pnd["dimension_2_material"]["material_type"] == "pending-fulltext"
        assert c_pnd["dimension_2_material"]["counted_as_academic_evidence"] is False

        # 3. Zotero sync JS generation & read-only collection verification
        js_out = tmp_path / "sync.js"
        js_res = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "generate-sync-js",
            "--parent-name", "ResearchPapers", "--parent-key", "PARCOL01",
            "--item", "ENGKEY02:On-Orbit-Servicing", "--out", str(js_out),
        ])
        assert js_res["status"] == "ok" and "ENGKEY02" in js_out.read_text(encoding="utf-8")

        ver_ok = run_json_cmd([
            PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
            "verify-collection", "--key", "ZOTKEY01", "--expected", "DOMCOL01", "--strict",
        ])
        assert ver_ok["sync_status"] == "verified"

        ver_pnd = run_json_cmd(
            [
                PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir),
                "verify-collection", "--key", "ENGKEY02", "--expected", "DOMCOL01", "--strict",
            ],
            expect_ok=False,
        )
        assert ver_pnd is not None

        # Passing a PDF attachment key instead of parent key MUST fail with parent hint
        att_cls_err = run_json_cmd(
            [PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "classify", "--key", "PDFKEY01"],
            expect_ok=False,
        )
        assert "attachment" in att_cls_err and "ZOTKEY01" in att_cls_err, att_cls_err
        att_ver_err = run_json_cmd(
            [PY, "scripts/zotero_bridge.py", "--data-dir", str(zdir), "verify-collection", "--key", "PDFKEY01", "--expected", "DOMCOL01"],
            expect_ok=False,
        )
        assert "attachment" in att_ver_err and "ZOTKEY01" in att_ver_err, att_ver_err

        # 4. Evidence isolation hard guardrail: engineering-doc with counted_as_academic_evidence: true MUST fail
        #    (both when declared in YAML AND when overridden via CLI --material-type)
        bad_eng = tmp_path / "bad_eng.md"
        bad_eng.write_text(
            "---\ntitle: \"Bad Engineering\"\npaper_id: \"2019-Bad-Eng\"\ndoc_role: \"notes\"\n"
            "material_type: \"engineering-doc\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ENGKEY02\"\nyear: 2019\ndate_read: 2026-12-01\n---\n# Bad\n",
            encoding="utf-8",
        )
        err_iso = run_json_cmd(
            [PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint", "save-doc", "--role", "notes", "--file", str(bad_eng), "--domain", "On-Orbit-Servicing"],
            expect_ok=False,
        )
        assert "Evidence isolation guardrail violated" in err_iso, err_iso

        bad_eng_cli = tmp_path / "bad_eng_cli.md"
        bad_eng_cli.write_text(
            "---\ntitle: \"Bad Engineering CLI\"\npaper_id: \"2019-Bad-Eng-CLI\"\ndoc_role: \"notes\"\n"
            "counted_as_academic_evidence: true\n"
            "zotero_key: \"ENGKEY99\"\nyear: 2019\ndate_read: 2026-12-01\n---\n# Bad CLI\n",
            encoding="utf-8",
        )
        err_iso_cli = run_json_cmd(
            [
                PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
                "save-doc", "--role", "notes", "--file", str(bad_eng_cli),
                "--domain", "On-Orbit-Servicing", "--material-type", "engineering-doc",
            ],
            expect_ok=False,
        )
        assert "Evidence isolation guardrail violated" in err_iso_cli, err_iso_cli

        # 5. Save academic paper, pending-fulltext, and engineering-doc into dual-dimension folders
        acad_md = tmp_path / "acad.md"
        acad_md.write_text(
            "---\ntitle: \"DemoControl Paper\"\npaper_id: \"2026-Chen-DemoControl\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ZOTKEY01\"\npdf_key: \"PDFKEY01\"\ndoi: \"10.1000/demo.2026.001\"\n"
            "input_scope: \"full-text\"\nyear: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\n"
            "status: \"deep-read\"\ndate_read: 2026-12-01\n---\n# DemoControl\n\n<!-- USER-NOTES-START -->\n- KEEP_ZOT1\n",
            encoding="utf-8",
        )
        r_acad = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(acad_md), "--stem", "2026-Chen-DemoControl",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
        ])
        assert "On-Orbit-Servicing" in r_acad["paper_dir"] and "学术论文" in r_acad["paper_dir"], r_acad

        # Same zotero_key with different requested stem MUST reuse canonical folder (vault-wide dedup!)
        r_acad_dup = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(acad_md), "--stem", "2026-Different-Stem",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
        ])
        assert r_acad_dup["paper_dir"] == r_acad["paper_dir"] and r_acad_dup["stem"] == "2026-Chen-DemoControl", r_acad_dup
        assert r_acad_dup["preserved_user_notes"] is True

        # Different zotero_key with SAME stem MUST disambiguate cleanly (-zotero-<KEY>)
        diff_zk_md = tmp_path / "diff_zk.md"
        diff_zk_md.write_text(
            "---\ntitle: \"DemoControl Paper\"\npaper_id: \"2026-Chen-DemoControl\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"OTHRKEY9\"\ninput_scope: \"full-text\"\nyear: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\n"
            "status: \"deep-read\"\ndate_read: 2026-12-01\n---\n# Other\n",
            encoding="utf-8",
        )
        r_diff = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(diff_zk_md), "--stem", "2026-Chen-DemoControl",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
        ])
        assert r_diff["stem"] == "2026-Chen-DemoControl-zotero-OTHRKEY9", r_diff
        assert "KEEP_ZOT1" not in pathlib.Path(r_diff["file"]).read_text(encoding="utf-8")

        pnd_md = tmp_path / "pnd.md"
        pnd_md.write_text(
            "---\ntitle: \"Pending ViT Radiation\"\npaper_id: \"2026-Pending-ViT\"\ndoc_role: \"notes\"\n"
            "material_type: \"pending-fulltext\"\ncounted_as_academic_evidence: false\n"
            "zotero_key: \"PNDKEY03\"\ninput_scope: \"abstract-only\"\n"
            "reviewer_decision: \"Deferred (Abstract-Only)\"\nyear: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\n"
            "status: \"skimmed\"\ndate_read: 2026-12-01\n---\n# Pending\n\n摘要线索待全文核查。\n" + ("待核查内容说明。" * 35),
            encoding="utf-8",
        )
        r_pnd = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-doc", "--role", "notes", "--file", str(pnd_md), "--stem", "2026-Pending-ViT",
            "--domain", "On-Orbit-Servicing", "--material-type", "pending-fulltext",
        ])
        assert "待全文" in r_pnd["paper_dir"], r_pnd

        eng_md = tmp_path / "eng.md"
        eng_md.write_text(
            "---\ntitle: \"TX2 Proton Test Report\"\npaper_id: \"2019-NASA-TX2\"\ndoc_role: \"notes\"\n"
            "material_type: \"engineering-doc\"\ncounted_as_academic_evidence: false\n"
            "zotero_key: \"ENGKEY02\"\ninput_scope: \"full-text\"\nyear: 2019\ndomain: \"[[On-Orbit-Servicing]]\"\n"
            "status: \"deep-read\"\ndate_read: 2026-12-01\n---\n# TX2 Report\n\n" + ("工程测试台架记录与断电恢复边界说明。" * 20),
            encoding="utf-8",
        )
        r_eng = run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-doc", "--role", "notes", "--file", str(eng_md), "--stem", "2019-NASA-TX2",
            "--domain", "On-Orbit-Servicing", "--material-type", "engineering-doc",
        ])
        assert "工程文档" in r_eng["paper_dir"], r_eng

        # 6. Verify MOC isolation & list-domain / query-papers filtering
        moc_txt = (vault / "01_AI_Papers/Domains/On-Orbit-Servicing.md").read_text(encoding="utf-8")
        sec_paper = moc_txt.split("## 待全文学术题录")[0]
        assert "2026-Chen-DemoControl_Notes" in sec_paper
        assert "2026-Pending-ViT_Notes" not in sec_paper
        assert "2019-NASA-TX2_Notes" not in sec_paper
        assert "2026-Pending-ViT_Notes" in moc_txt and "2019-NASA-TX2_Notes" in moc_txt

        ld_all = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "list-domain", "--domain", "On-Orbit-Servicing"])
        assert ld_all["evidence_breakdown"] == {"academic_paper": 2, "pending_fulltext": 1, "engineering_doc": 1}, ld_all
        ld_acad = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "list-domain", "--domain", "On-Orbit-Servicing", "--academic-only"])
        assert ld_acad["paper_count"] == 2 and all(p["counted_as_academic_evidence"] for p in ld_acad["papers"])

        qp_zk = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "query-papers", "--zotero-key", "ENGKEY02"])
        assert qp_zk["matched_count"] == 1 and qp_zk["papers"][0]["material_type"] == "engineering-doc"

        # 7. Promoting pending-fulltext -> academic-paper MUST move MOC row out of Pending table into Core table
        pnd_promoted = tmp_path / "pnd_promoted.md"
        pnd_promoted.write_text(
            "---\ntitle: \"Pending ViT Radiation\"\npaper_id: \"2026-Pending-ViT\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"PNDKEY03\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Weak Accept\"\nyear: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\n"
            "status: \"deep-read\"\ndate_read: 2026-12-02\n---\n# Promoted Full Paper\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(pnd_promoted), "--stem", "2026-Pending-ViT",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
            "--moc-summary", "PromotedAcademicSummary",
        ])
        moc_promoted = (vault / "01_AI_Papers/Domains/On-Orbit-Servicing.md").read_text(encoding="utf-8")
        sec_core, sec_rest = moc_promoted.split("## 待全文学术题录", 1)
        sec_pending = sec_rest.split("## 工程文档与实测参考", 1)[0]
        assert "2026-Pending-ViT_Notes" in sec_core and "PromotedAcademicSummary" in sec_core, moc_promoted
        assert "2026-Pending-ViT_Notes" not in sec_pending, moc_promoted

        # 8. export-bib supports --academic-only
        bib_res = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "export-bib", "--academic-only"])
        assert bib_res["status"] == "ok" and bib_res["matched_papers"] == 3, bib_res


# ---------------------------------------------------------------------------
# Group 14: MinerU PDF Processing, Artifact Archival, SHA-256 & Vault Health Lint
# ---------------------------------------------------------------------------

def test_14_mineru_archive_and_artifacts() -> None:
    import mineru_archive as ma

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vault = init_test_vault(tmp_path)

        # 1. `mineru_archive.py check` returns valid JSON
        chk = run_json_cmd([PY, "scripts/mineru_archive.py", "check"])
        assert chk["status"] == "ok" and "ready" in chk

        # 2. Mock MinerU runner test (guarded read-only source + SHA-256 + staging logs)
        src_pdf = tmp_path / "测试中文名论文.pdf"
        src_pdf.write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n")
        orig_sha = ma.sha256_file(src_pdf)

        mock_mineru_py = tmp_path / "mock_mineru.py"
        mock_mineru_py.write_text(
            "import sys, pathlib\n"
            "args = sys.argv[1:]\n"
            "out = pathlib.Path(args[args.index('-o') + 1]) / 'input' / 'auto'\n"
            "(out / 'images').mkdir(parents=True, exist_ok=True)\n"
            "(out / 'images' / 'fig1.png').write_bytes(b'\\x89PNG\\r\\n\\x1a\\nMOCKIMG')\n"
            "(out / 'input.md').write_text('# Extracted Paper\\n\\n![](images/fig1.png)\\n\\nBody text.\\n', encoding='utf-8')\n",
            encoding="utf-8",
        )
        if os.name == "nt":
            mock_exe = tmp_path / "mock_mineru.cmd"
            mock_exe.write_text(f'@echo off\n"{PY}" "{mock_mineru_py}" %*\n', encoding="utf-8")
        else:
            mock_exe = tmp_path / "mock_mineru.sh"
            mock_exe.write_text(f"#!/bin/sh\nexec '{PY}' '{mock_mineru_py}' \"$@\"\n", encoding="utf-8")
            mock_exe.chmod(0o755)

        staging_out = tmp_path / "staging_run_1"
        run_res = run_json_cmd([
            PY, "scripts/mineru_archive.py", "run",
            "--input", str(src_pdf), "--output", str(staging_out), "--mineru", str(mock_exe),
        ])
        assert run_res["final_status"] == "MINERU_COMPLETED_CLEAN", run_res
        assert run_res["source_pdf_sha256"] == orig_sha
        assert pathlib.Path(run_res["primary_markdown"]).is_file()

        # 3. Save analytical note first, then archive PDF + MinerU fulltext + images + Chinese translation
        notes_f = tmp_path / "notes.md"
        notes_f.write_text(
            "---\ntitle: \"Extracted Paper — 精读\"\npaper_id: \"2026-Demo-MinerU\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"MNRKEY01\"\npdf_key: \"MNRPDF01\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\nstatus: \"deep-read\"\ndate_read: 2026-12-01\n---\n"
            "# Extracted Paper\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(notes_f), "--stem", "2026-Demo-MinerU",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
            "--moc-summary", "UniqueMinerUSummaryCheck",
        ])

        extra_fig_dir = tmp_path / "extra_figs"
        extra_fig_dir.mkdir()
        (extra_fig_dir / "tr_fig.png").write_bytes(b"\x89PNG\r\n\x1a\nTRFIG")
        trans_f = tmp_path / "trans.md"
        trans_f.write_text(
            "---\ntitle: \"提取论文（中文翻译）\"\n---\n# 提取论文\n\n![图1](extra_figs/tr_fig.png)\n\n正文译文内容。\n",
            encoding="utf-8",
        )

        arch = run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2026-Demo-MinerU", "--title", "Extracted Paper", "--domain", "On-Orbit-Servicing",
            "--material-type", "academic-paper", "--year", "2026",
            "--zotero-key", "MNRKEY01", "--pdf-key", "MNRPDF01",
            "--pdf", str(src_pdf), "--mineru-dir", str(staging_out / "raw"),
            "--translation-md", str(trans_f), "--extra-images-dir", str(extra_fig_dir),
        ])
        assert arch["status"] == "ok" and arch["source_pdf_sha256"] == orig_sha, arch
        assert arch["copied_image_count"] == 2 and arch["translation_action"] == "written"
        pdir = pathlib.Path(arch["paper_dir"])
        assert (pdir / "2026-Demo-MinerU.pdf").is_file()
        assert (pdir / "images" / "fig1.png").is_file() and (pdir / "images" / "tr_fig.png").is_file()
        assert "![](images/fig1.png)" in (pdir / "2026-Demo-MinerU_Fulltext.md").read_text(encoding="utf-8")
        assert "![图1](images/tr_fig.png)" in (pdir / "2026-Demo-MinerU_Translation.md").read_text(encoding="utf-8")

        # Sibling _Notes.md automatically synced with pdf/fulltext/translation links & SHA-256
        synced_notes = (pdir / "2026-Demo-MinerU_Notes.md").read_text(encoding="utf-8")
        assert 'pdf_file: "[[2026-Demo-MinerU.pdf]]"' in synced_notes
        assert 'fulltext_file: "[[2026-Demo-MinerU_Fulltext]]"' in synced_notes
        assert 'translation_file: "[[2026-Demo-MinerU_Translation]]"' in synced_notes
        assert f'source_pdf_sha256: "{orig_sha}"' in synced_notes

        # Domain MOC row preserves summary cleanly when updated with Fulltext/Translation/PDF links
        moc_after = (vault / "01_AI_Papers/Domains/On-Orbit-Servicing.md").read_text(encoding="utf-8")
        assert "| UniqueMinerUSummaryCheck |" in moc_after, moc_after
        assert "| 精读]] |" not in moc_after, moc_after

        # Existing translation is NOT overwritten by default
        arch2 = run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2026-Demo-MinerU", "--title", "Extracted Paper", "--domain", "On-Orbit-Servicing",
            "--material-type", "academic-paper", "--year", "2026",
            "--zotero-key", "MNRKEY01", "--translation-md", str(trans_f),
        ])
        assert arch2["translation_action"] == "skipped_existing"
        assert arch2["mineru_status"] == "MINERU_COMPLETED_CLEAN", arch2

        # 3b. Incremental workflow: archive PDF+Fulltext FIRST (with URL-encoded & titled image), then Translation LATER
        inc_notes = tmp_path / "inc_notes.md"
        inc_notes.write_text(
            "---\ntitle: \"Incremental Paper\"\npaper_id: \"2026-Inc-Demo\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"INCKEY01\"\npdf_key: \"INCPDF01\"\ninput_scope: \"full-text\"\n"
            "year: 2026\ndomain: \"[[On-Orbit-Servicing]]\"\nstatus: \"deep-read\"\ndate_read: 2026-12-01\n"
            "tags:\n  - migrated-from-legacy\n---\n# Incremental\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(inc_notes), "--stem", "2026-Inc-Demo",
            "--domain", "On-Orbit-Servicing", "--material-type", "academic-paper",
        ])
        (tmp_path / "img dir").mkdir()
        (tmp_path / "img dir" / "fig 1.png").write_bytes(b"\x89PNG\r\n\x1a\nSPACED")
        (tmp_path / "fig2.png").write_bytes(b"\x89PNG\r\n\x1a\nTITLED")
        inc_ft = tmp_path / "inc_ft.md"
        inc_ft.write_text('# Inc\n\n![a](img%20dir/fig%201.png)\n![b](fig2.png "Fig 2 caption")\n', encoding="utf-8")
        arch_inc1 = run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2026-Inc-Demo", "--title", "Incremental Paper", "--domain", "On-Orbit-Servicing",
            "--material-type", "academic-paper", "--year", "2026",
            "--zotero-key", "INCKEY01", "--pdf-key", "INCPDF01",
            "--pdf", str(src_pdf), "--fulltext-md", str(inc_ft),
        ])
        assert arch_inc1["copied_image_count"] == 2 and arch_inc1["mineru_status"] == "MINERU_COMPLETED_CLEAN", arch_inc1
        inc_ft_sha = arch_inc1["source_fulltext_sha256"]
        assert inc_ft_sha, arch_inc1

        inc_tr = tmp_path / "inc_tr.md"
        inc_tr.write_text("---\ntitle: \"增量译文\"\n---\n# 增量译文\n\n中文正文。\n", encoding="utf-8")
        # Even if caller passes --language zh-CN, an explicit translation MUST NOT become chinese-original
        # and MUST preserve mineru_status=MINERU_COMPLETED_CLEAN & sync back into _Fulltext.md!
        arch_inc2 = run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2026-Inc-Demo", "--title", "Incremental Paper", "--domain", "On-Orbit-Servicing",
            "--material-type", "academic-paper", "--year", "2026", "--language", "zh-CN",
            "--zotero-key", "INCKEY01", "--pdf-key", "INCPDF01",
            "--translation-md", str(inc_tr),
        ])
        assert arch_inc2["mineru_status"] == "MINERU_COMPLETED_CLEAN", arch_inc2
        assert arch_inc2["source_fulltext_sha256"] == inc_ft_sha, arch_inc2
        inc_dir = pathlib.Path(arch_inc2["paper_dir"])
        for fn in ("2026-Inc-Demo_Notes.md", "2026-Inc-Demo_Fulltext.md", "2026-Inc-Demo_Translation.md"):
            txt = (inc_dir / fn).read_text(encoding="utf-8")
            assert 'mineru_status: "MINERU_COMPLETED_CLEAN"' in txt, (fn, txt[:500])
            assert 'translation_status: "draft-unproofread"' in txt, (fn, txt[:500])
            assert f'source_fulltext_sha256: "{inc_ft_sha}"' in txt, (fn, txt[:500])
            assert 'translation_file: "[[2026-Inc-Demo_Translation]]"' in txt, (fn, txt[:500])
        assert "[[2026-Inc-Demo_Translation|中文译文]]" in (inc_dir / "2026-Inc-Demo_Fulltext.md").read_text(encoding="utf-8")

        # 3c. Verify MinerU 3.4.5 backend names & page-range flags (-s/-e) accepted by CLI
        staging_out_3x = tmp_path / "staging_run_3x"
        run_res_3x = run_json_cmd([
            PY, "scripts/mineru_archive.py", "run",
            "--input", str(src_pdf), "--output", str(staging_out_3x),
            "--mineru", str(mock_exe), "--backend", "vlm-engine",
            "--start-page", "0", "--end-page", "0",
        ])
        assert run_res_3x["final_status"] == "MINERU_COMPLETED_CLEAN" and "-s" in run_res_3x["command"] and "-e" in run_res_3x["command"], run_res_3x

        # Missing image reference MUST fail cleanly
        bad_ft = tmp_path / "bad_ft.md"
        bad_ft.write_text("# Broken\n\n![](images/nonexistent.jpg)\n", encoding="utf-8")
        run_json_cmd(
            [
                PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
                "--stem", "2026-Broken-Img", "--domain", "On-Orbit-Servicing", "--fulltext-md", str(bad_ft),
            ],
            expect_ok=False,
        )

        # 4. Vault health lint: zero broken links/images/duplicates & zero false style errors on fulltext/translation
        vs = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        hl = vs["health_lint"]
        assert hl["yaml_warning_count"] == 0, hl
        assert hl["broken_wikilink_count"] == 0, hl
        assert hl["broken_image_count"] == 0, hl
        assert hl["duplicate_zotero_key_count"] == 0, hl

        # Inject a broken image, duplicate Zotero key, AND semantic evidence-isolation violation -> vault-status MUST catch all!
        dup_dir = vault / "01_AI_Papers/Notes/On-Orbit-Servicing/学术论文/2026-Dup-Test"
        dup_dir.mkdir(parents=True)
        (dup_dir / "2026-Dup-Test_Fulltext.md").write_text(
            "---\ntitle: \"Dup\"\npaper_id: \"2026-Dup-Test\"\ndoc_role: \"fulltext\"\n"
            "material_type: \"engineering-doc\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"MNRKEY01\"\nyear: 2026\ndate_read: 2026-12-01\n---\n![](images/missing_fig.png)\n",
            encoding="utf-8",
        )
        vs2 = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        assert vs2["health_lint"]["broken_image_count"] == 1, vs2["health_lint"]
        assert vs2["health_lint"]["duplicate_zotero_key_count"] == 1, vs2["health_lint"]
        assert vs2["health_lint"]["yaml_warning_count"] == 1, vs2["health_lint"]
        assert "Evidence isolation guardrail violated" in vs2["health_lint"]["yaml_warnings"][0]["error"]


# ---------------------------------------------------------------------------
# Group 15: Paper_Dashboard.base Columns & Dual/Flat Paper_Console.md Verification
# ---------------------------------------------------------------------------

def _parse_base_views(base_text: str) -> dict[str, list[str]]:
    views: dict[str, list[str]] = {}
    chunks = re.split(r"(?m)^  - type: table\s*$", base_text)
    for chunk in chunks[1:]:
        m_name = re.search(r"(?m)^    name:\s*(.+?)\s*$", chunk)
        if not m_name:
            continue
        vname = m_name.group(1).strip()
        m_order = re.search(r"(?ms)^    order:\s*\n((?:      - .+\n?)+)", chunk)
        cols = [
            line.strip()[2:].strip()
            for line in (m_order.group(1).splitlines() if m_order else [])
            if line.strip().startswith("- ")
        ]
        views[vname] = cols
    return views


def _build_console_node_harness() -> str:
    return r'''
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf-8"));
const consoleCodeRaw = fs.readFileSync(cfg.consoleJsPath, "utf-8");

function parseSimpleYaml(fmText) {
  const out = {};
  const lines = fmText.split(/\r?\n/);
  let curListKey = null;
  for (const rawLine of lines) {
    if (!rawLine.trim() || rawLine.trim().startsWith("#")) continue;
    const listMatch = rawLine.match(/^\s+-\s+(.*)$/);
    if (listMatch && curListKey) {
      out[curListKey].push(parseScalar(listMatch[1]));
      continue;
    }
    curListKey = null;
    const kv = rawLine.match(/^([A-Za-z0-9_-]+):\s*(.*)$/);
    if (!kv) continue;
    const k = kv[1];
    const v = kv[2].trim();
    if (v === "") {
      out[k] = [];
      curListKey = k;
    } else if (v === "[]") {
      out[k] = [];
    } else {
      out[k] = parseScalar(v);
    }
  }
  return out;
}

function parseScalar(raw) {
  const s = String(raw || "").trim();
  if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) {
    return s.slice(1, -1);
  }
  if (s === "true") return true;
  if (s === "false") return false;
  if (/^-?\d+$/.test(s)) return Number(s);
  return s;
}

function walkVault(vaultDir) {
  const files = [];
  function rec(dir) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) rec(full);
      else {
        const rel = path.relative(vaultDir, full).replace(/\\/g, "/");
        const ext = path.extname(ent.name).replace(/^\./, "");
        const folder = rel.includes("/") ? rel.slice(0, rel.lastIndexOf("/")) : "";
        files.push({
          absPath: full,
          path: rel,
          name: ent.name,
          basename: ext ? ent.name.slice(0, -(ext.length + 1)) : ent.name,
          extension: ext,
          parent: { path: folder },
        });
      }
    }
  }
  rec(vaultDir);
  return files;
}

function stripTags(html) {
  return String(html || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function makeClassList(el) {
  const getSet = () => new Set(String(el.className || "").split(/\s+/).filter(Boolean));
  const saveSet = (set) => { el.className = Array.from(set).join(" "); };
  return {
    add(...cls) { const s = getSet(); for (const c of cls) if (c) s.add(c); saveSet(s); },
    remove(...cls) { const s = getSet(); for (const c of cls) s.delete(c); saveSet(s); },
    toggle(c, force) {
      const s = getSet();
      const has = s.has(c);
      const next = force === undefined ? !has : Boolean(force);
      if (next) s.add(c); else s.delete(c);
      saveSet(s);
      return next;
    },
    contains(c) { return getSet().has(c); },
  };
}

class MockElement {
  constructor(tag) {
    this.tagName = String(tag || "div").toUpperCase();
    this.className = "";
    this.classList = makeClassList(this);
    this.children = [];
    this.parentElement = null;
    this.attributes = {};
    this.listeners = {};
    this._text = "";
    this._html = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.tabIndex = 0;
    this.scrollTop = 0;
    this.clientHeight = 900;
    this.offsetHeight = 40;
    this.title = "";
    this.type = "";
    this.placeholder = "";
    this._props = {};
    this.style = {
      display: "",
      setProperty: (k, v) => { this._props[k] = v; },
      getPropertyValue: (k) => this._props[k] || "",
    };
    this.dataset = new Proxy({}, {
      get: (_, prop) => this.attributes["data-" + String(prop).replace(/[A-Z]/g, m => "-" + m.toLowerCase())] || "",
      set: (_, prop, val) => {
        this.attributes["data-" + String(prop).replace(/[A-Z]/g, m => "-" + m.toLowerCase())] = String(val);
        return true;
      },
    });
  }
  get textContent() {
    if (this.children.length) return this.children.map(c => c.textContent).join(" ").replace(/\s+/g, " ").trim();
    if (this._html) return stripTags(this._html);
    return this._text;
  }
  set textContent(v) {
    this.children = [];
    this._html = "";
    this._text = String(v ?? "");
  }
  get innerHTML() {
    if (this._html) return this._html;
    if (this.children.length) return this.children.map(c => c.outerHTML).join("");
    return this._text;
  }
  set innerHTML(v) {
    this.children = [];
    this._text = "";
    this._html = String(v ?? "");
  }
  get outerHTML() {
    return `<${this.tagName.toLowerCase()} class="${this.className}">${this.innerHTML}</${this.tagName.toLowerCase()}>`;
  }
  empty() {
    this.children = [];
    this._text = "";
    this._html = "";
  }
  appendChild(child) {
    child.parentElement = this;
    this.children.push(child);
    return child;
  }
  appendText(txt) {
    const sp = new MockElement("span");
    sp.textContent = String(txt ?? "");
    return this.appendChild(sp);
  }
  createEl(tag, opts = {}) {
    const el = new MockElement(tag);
    if (opts.cls) el.className = opts.cls;
    if (opts.text !== undefined) el.textContent = opts.text;
    if (opts.value !== undefined) el.value = String(opts.value);
    if (opts.type !== undefined) el.type = String(opts.type);
    if (opts.placeholder !== undefined) el.placeholder = String(opts.placeholder);
    if (opts.attr) {
      for (const [k, v] of Object.entries(opts.attr)) el.setAttribute(k, v);
    }
    this.appendChild(el);
    return el;
  }
  createDiv(opts) { return this.createEl("div", opts); }
  createSpan(opts) { return this.createEl("span", opts); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k] ?? null; }
  addEventListener(evt, fn) {
    if (!this.listeners[evt]) this.listeners[evt] = [];
    this.listeners[evt].push(fn);
  }
  async dispatch(evt, evtObj = {}) {
    const fns = this.listeners[evt] || [];
    for (const fn of fns) {
      await fn({ target: this, preventDefault() {}, stopPropagation() {}, ...evtObj });
    }
  }
  matchesSingle(sel) {
    let rest = sel.trim();
    const attrMatches = [];
    rest = rest.replace(/\[([^\]=]+)(?:="([^"]*)")?\]/g, (_, k, v) => {
      attrMatches.push([k, v]);
      return "";
    });
    const parts = rest.split(".");
    const tag = parts[0];
    const classes = parts.slice(1).filter(Boolean);
    if (tag && this.tagName !== tag.toUpperCase()) return false;
    for (const c of classes) {
      if (!this.classList.contains(c)) return false;
    }
    for (const [k, v] of attrMatches) {
      const actual = this.getAttribute(k);
      if (v === undefined ? actual === null : actual !== v) return false;
    }
    return true;
  }
  querySelectorAll(selector) {
    const chain = selector.trim().split(/\s+/);
    const out = [];
    const matchChain = (el, idx) => {
      if (!el.matchesSingle(chain[idx])) return false;
      if (idx === 0) return true;
      let p = el.parentElement;
      while (p) {
        if (matchChain(p, idx - 1)) return true;
        p = p.parentElement;
      }
      return false;
    };
    const walk = (node) => {
      for (const ch of node.children) {
        if (matchChain(ch, chain.length - 1)) out.push(ch);
        walk(ch);
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest(selector) {
    let cur = this;
    while (cur) {
      if (cur.matchesSingle(selector)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }
}

async function runConsoleInstance(vaultDir, { reversePages = false, forceLayoutMode = null } = {}) {
  const allFiles = walkVault(vaultDir);
  const fileByPath = new Map(allFiles.map(f => [f.path, f]));
  const pages = [];
  for (const f of allFiles) {
    if (f.extension.toLowerCase() !== "md") continue;
    const raw = fs.readFileSync(f.absPath, "utf-8");
    const m = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/);
    const fm = m ? parseSimpleYaml(m[1]) : {};
    pages.push({
      ...fm,
      file: {
        path: f.path,
        name: f.basename,
        folder: f.parent.path,
        tags: Array.isArray(fm.tags) ? fm.tags : [],
      },
    });
  }

  const previewView = new MockElement("div");
  previewView.className = "markdown-preview-view rlg-paper-console-wide";
  previewView.clientHeight = 920;
  const container = previewView.createDiv({ cls: "block-language-dataviewjs" });

  let disconnectedCount = 0;
  class MockResizeObserver {
    constructor(cb) { this.cb = cb; }
    observe() {}
    disconnect() { disconnectedCount++; }
  }

  const cleanups = [];
  const win = {
    innerHeight: 960,
    addEventListener() {},
    removeEventListener() {},
    open() {},
  };
  const doc = { createElement: (t) => new MockElement(t) };
  const app = {
    vault: {
      getFiles: () => allFiles,
      getAbstractFileByPath: (p) => fileByPath.get(p) || null,
      cachedRead: async (af) => fs.readFileSync(af.absPath, "utf-8"),
    },
    metadataCache: {
      getFirstLinkpathDest: (raw) => {
        const clean = String(raw || "").replace(/^\[\[|\]\]$/g, "").split("|")[0].trim().toLowerCase();
        return allFiles.find(f => f.path.toLowerCase() === clean || f.name.toLowerCase() === clean || f.basename.toLowerCase() === clean) || null;
      },
    },
    workspace: { openLinkText() {} },
  };
  const dv = {
    app,
    container,
    component: {
      register: (fn) => cleanups.push(fn),
      addChild() {},
      removeChild() {},
    },
    current: () => ({ file: { path: "00_Dashboard/Paper_Console.md" } }),
    pages: (query) => {
      const folder = String(query || "").replace(/^"|"$/g, "");
      let matched = pages.filter(p => p.file.path === folder || p.file.path.startsWith(folder + "/"));
      if (reversePages) matched = matched.slice().reverse();
      return { array: () => matched };
    },
    io: {
      load: async (p) => {
        const f = fileByPath.get(p);
        return f ? fs.readFileSync(f.absPath, "utf-8") : "";
      },
    },
    el: (tag, text, opts = {}) => {
      const target = opts.container || container;
      return target.createEl(tag, { text });
    },
  };

  let code = consoleCodeRaw;
  if (forceLayoutMode) {
    code = code.replace(/const LAYOUT_MODE = "auto";/, `const LAYOUT_MODE = "${forceLayoutMode}";`);
  }

  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction("dv", "app", "window", "document", "ResizeObserver", code);
  await fn(dv, app, win, doc, MockResizeObserver);

  const getTabCounts = () => {
    const out = {};
    for (const btn of container.querySelectorAll(".rlg-tab")) {
      const k = btn.getAttribute("data-tab");
      const cnt = Number(btn.querySelector(".rlg-tab-cnt").textContent);
      out[k] = { count: cnt, isZero: btn.classList.contains("is-zero"), isActive: btn.classList.contains("is-active") };
    }
    return out;
  };
  const getCardIds = () => container.querySelectorAll(".rlg-item").map(el => el.dataset.id);
  const getCardById = (id) => container.querySelectorAll(".rlg-item").find(el => el.dataset.id === id);

  return { container, previewView, win, cleanups, getDisconnected: () => disconnectedCount, getTabCounts, getCardIds, getCardById };
}

async function flush() {
  await new Promise(r => setTimeout(r, 25));
}

(async () => {
  // --- RUN A & B: Dual-dimension vault (normal order vs reversed order -> deterministic aggregation!) ---
  const dualA = await runConsoleInstance(cfg.dualVault, { reversePages: false });
  const dualB = await runConsoleInstance(cfg.dualVault, { reversePages: true });

  // Dynamic height set & ResizeObserver cleanup works
  assert.ok(dualA.container.querySelector(".rlg-wrap").style.getPropertyValue("--rlg-pane-h").endsWith("px"));
  for (const c of dualA.cleanups) c();
  assert.strictEqual(dualA.getDisconnected(), 1, "ResizeObserver must disconnect on component unload");

  // Unfiltered dual tab counts: 5 papers (3 academic, 1 pending, 1 eng) + 4 knowledge (3 MOCs + 1 concept)
  const initA = dualA.getTabCounts();
  const initB = dualB.getTabCounts();
  assert.deepStrictEqual(initA, initB, "Tab counts must be independent of page iteration order");
  assert.strictEqual(initA["全部"].count, 5);
  assert.strictEqual(initA["学术论文"].count, 3);
  assert.strictEqual(initA["待全文"].count, 1);
  assert.strictEqual(initA["工程文档"].count, 1);
  assert.strictEqual(initA["领域与概念"].count, 4);

  // Unfiltered statsBox shows total & fulltext count (Papers 1, 4, 5 have fulltext/pdf = 3)
  const statsInit = dualA.container.querySelector(".rlg-stats").textContent;
  assert.ok(statsInit.includes("共 5 篇") && statsInit.includes("含全文 3"), `Unexpected unfiltered stats: ${statsInit}`);

  // DOMAINS dropdown includes Stage-1 empty Domain MOC "Future-Topic"
  const domSelA = dualA.container.querySelector('select[data-filter="domain"]');
  const domOpts = domSelA.children.map(o => o.value);
  assert.ok(domOpts.includes("Future-Topic"), `DOMAINS missing empty MOC: ${domOpts}`);
  assert.ok(domOpts.includes("SatNet") && domOpts.includes("Edge-AI"));

  // Deterministic aggregation check on Paper 1 (Notes A/5★ overrides Brief C/2★; Brief title overrides Notes suffix)
  const p1Id = "01_AI_Papers/Notes/SatNet/学术论文/2025-Zhang-Split";
  const p3Id = "01_AI_Papers/Notes/SatNet/待全文/2025-Pending-Laser";
  const p5Id = "01_AI_Papers/Notes/Edge-AI/学术论文/2026-MinerU-Only";

  for (const inst of [dualA, dualB]) {
    const c1 = inst.getCardById(p1Id);
    assert.ok(c1, "Paper 1 card missing");
    assert.strictEqual(c1.querySelector(".rlg-item-title").textContent, "Satellite Split Inference");
    assert.ok(c1.querySelector(".rlg-pill-prio-a"), "Paper 1 must take priority A from _Notes over C from _Brief");
    const star1 = c1.querySelector(".rlg-pill-star");
    assert.ok(star1 && star1.textContent.trim() === "5", "Paper 1 must take rating 5 from _Notes over 2 from _Brief");
    const tags1 = c1.querySelectorAll(".rlg-res-tag").map(e => e.textContent);
    assert.deepStrictEqual(tags1, ["速览", "精读", "组会", "原文", "译文"]);

    // Unrated paper (Paper 3) omits star pill cleanly and shows 仅摘要 warn tag
    const c3 = inst.getCardById(p3Id);
    assert.ok(c3 && !c3.querySelector(".rlg-pill-star"), "Unrated paper must omit star pill");
    assert.ok(c3.querySelector(".rlg-res-tag.is-warn")?.textContent === "仅摘要");

    // MinerU-only folder (Paper 5) indexed with folder domain fallback & fulltext role
    const c5 = inst.getCardById(p5Id);
    assert.ok(c5, "MinerU-only paper must be indexed");
    assert.deepStrictEqual(c5.querySelectorAll(".rlg-res-tag").map(e => e.textContent), ["原文"]);
  }

  // Faceted filter 1: Domain = SatNet -> 全部=3, 学术论文=2, 待全文=1, 工程文档=0 (is-zero), 领域与概念=2
  domSelA.value = "SatNet";
  await domSelA.dispatch("change");
  await flush();
  const satCounts = dualA.getTabCounts();
  assert.strictEqual(satCounts["全部"].count, 3);
  assert.strictEqual(satCounts["学术论文"].count, 2);
  assert.strictEqual(satCounts["待全文"].count, 1);
  assert.strictEqual(satCounts["工程文档"].count, 0);
  assert.strictEqual(satCounts["工程文档"].isZero, true);
  assert.strictEqual(satCounts["领域与概念"].count, 2);
  assert.ok(dualA.container.querySelector(".rlg-tabs").classList.contains("is-filtered"));
  assert.ok(domSelA.classList.contains("is-active-filter"));
  const scopeSat = dualA.container.querySelector(".rlg-scope-pill");
  assert.ok(scopeSat && scopeSat.getAttribute("role") === "status" && scopeSat.textContent.includes("当前 3 / 共 5"), scopeSat?.textContent);

  // Faceted filter 2: Domain = Edge-AI (includes Paper 1 via secondary_domains!) -> 全部=3 (P1, P4, P5), 学术=2, 待全文=0, 工程=1, 领域与概念=1
  domSelA.value = "Edge-AI";
  await domSelA.dispatch("change");
  await flush();
  const edgeCounts = dualA.getTabCounts();
  assert.strictEqual(edgeCounts["全部"].count, 3);
  assert.strictEqual(edgeCounts["学术论文"].count, 2);
  assert.strictEqual(edgeCounts["待全文"].count, 0);
  assert.strictEqual(edgeCounts["工程文档"].count, 1);
  assert.strictEqual(edgeCounts["领域与概念"].count, 1);

  // Faceted filter 3: Reset, then Priority = A -> 全部=2 (P1, P3), 学术=1, 待全文=1, 工程=0
  const resetBtn = dualA.container.querySelector(".rlg-btn-reset");
  await resetBtn.dispatch("click");
  await flush();
  assert.strictEqual(dualA.getTabCounts()["全部"].count, 5);
  const prioSelA = dualA.container.querySelector('select[data-filter="priority"]');
  prioSelA.value = "A";
  await prioSelA.dispatch("change");
  await flush();
  const prioCounts = dualA.getTabCounts();
  assert.strictEqual(prioCounts["全部"].count, 2);
  assert.strictEqual(prioCounts["学术论文"].count, 1);
  assert.strictEqual(prioCounts["待全文"].count, 1);
  assert.strictEqual(prioCounts["工程文档"].count, 0);

  // Faceted filter 4: Reset, then onlyFulltext = true -> P1, P4, P5 (3 total: 2 academic, 0 pending, 1 eng)
  await resetBtn.dispatch("click");
  await flush();
  const ftChk = dualA.container.querySelector('input[data-filter="onlyFulltext"]');
  ftChk.checked = true;
  await ftChk.dispatch("change");
  await flush();
  const ftCounts = dualA.getTabCounts();
  assert.strictEqual(ftCounts["全部"].count, 3);
  assert.strictEqual(ftCounts["学术论文"].count, 2);
  assert.strictEqual(ftCounts["待全文"].count, 0);
  assert.strictEqual(ftCounts["工程文档"].count, 1);

  // Reset restores onlyFulltext & sort too!
  const sortSelA = dualA.container.querySelector('select[data-filter="sort"]');
  sortSelA.value = "priority";
  await sortSelA.dispatch("change");
  await flush();
  assert.ok(dualA.container.querySelector(".rlg-flat-note").textContent.includes("按契合度"));
  await resetBtn.dispatch("click");
  await flush();
  assert.strictEqual(ftChk.checked, false);
  assert.strictEqual(sortSelA.value, "default");
  assert.strictEqual(dualA.getTabCounts()["全部"].count, 5);

  // Sorting orders: priority (A5 -> A0 -> B4 -> C3 -> none), rating (5 -> 4 -> 3 -> 0), year (2026 -> 2025 -> 2024 -> 2023)
  sortSelA.value = "priority";
  await sortSelA.dispatch("change");
  await flush();
  const byPrio = dualA.getCardIds();
  assert.strictEqual(byPrio[0], p1Id, `Expected P1 (A, 5★) first, got ${byPrio}`);
  assert.strictEqual(byPrio[1], p3Id, `Expected P3 (A, unrated) second, got ${byPrio}`);
  assert.strictEqual(byPrio[4], p5Id, `Expected P5 (no priority) last, got ${byPrio}`);

  sortSelA.value = "rating";
  await sortSelA.dispatch("change");
  await flush();
  const byRating = dualA.getCardIds();
  assert.strictEqual(byRating[0], p1Id, "5★ first");
  assert.ok(byRating[1].includes("2024-Li-Sparse"), "4★ second");
  assert.ok(byRating[2].includes("2023-NASA-Spec"), "3★ third");
  assert.ok(dualA.container.querySelector(".rlg-flat-note").textContent.includes("按评分"));

  sortSelA.value = "year";
  await sortSelA.dispatch("change");
  await flush();
  const byYear = dualA.getCardIds();
  assert.strictEqual(byYear[0], p5Id, "2026 first");
  assert.ok(byYear[4].includes("2023-NASA-Spec"), "2023 last");
  assert.ok(dualA.container.querySelector(".rlg-flat-note").textContent.includes("按年份"));

  // Search body across _Fulltext and _Translation (5 roles)
  await resetBtn.dispatch("click");
  await flush();
  const bodyChk = dualA.container.querySelector('input[data-filter="searchBody"]');
  const searchInput = dualA.container.querySelector("input.rlg-input");
  bodyChk.checked = true;
  await bodyChk.dispatch("change");
  await flush();
  for (const token of ["FULLTEXT_ONLY_TOKEN_99", "译文专属检索词八八"]) {
    searchInput.value = token;
    await searchInput.dispatch("keydown", { key: "Enter" });
    await flush();
    const sc = dualA.getTabCounts();
    assert.strictEqual(sc["全部"].count, 1, `Body search failed for ${token}`);
    assert.strictEqual(sc["学术论文"].count, 1);
    assert.strictEqual(sc["领域与概念"].count, 0);
    assert.strictEqual(dualA.getCardIds()[0], p1Id);
  }

  // Search clear button clears query & restores counts
  const searchClear = dualA.container.querySelector(".rlg-search-clear");
  await searchClear.dispatch("click");
  await flush();
  assert.strictEqual(searchInput.value, "");
  assert.strictEqual(dualA.getTabCounts()["全部"].count, 5);

  // Right reader sticky header checks: Paper 1 has 5 enabled role tabs, rating ★5, priority A, citekey & zoteroKey
  await dualA.getCardById(p1Id).dispatch("click");
  await flush();
  const hd1Meta = dualA.container.querySelector(".rlg-hd-meta").textContent;
  assert.ok(hd1Meta.includes("学术论文") && hd1Meta.includes("A 级") && hd1Meta.includes("5") && hd1Meta.includes("@zhang2025split") && hd1Meta.includes("ZOTKEY01"), hd1Meta);
  const roleBtns1 = dualA.container.querySelectorAll(".rlg-role-tab");
  assert.strictEqual(roleBtns1.length, 5);
  assert.strictEqual(roleBtns1.filter(b => !b.disabled).length, 5);
  // Alt+4 switches active role tab to 原文 (fulltext)
  await dualA.container.querySelector(".rlg-wrap").dispatch("keydown", { altKey: true, key: "4" });
  await flush();
  assert.ok(dualA.container.querySelector('.rlg-role-tab[data-role="fulltext"]').classList.contains("is-active"));

  // Paper 3 (pending-fulltext, abstract-only, unrated): reader omits star pill, shows warn hint & disables absent roles
  await dualA.getCardById(p3Id).dispatch("click");
  await flush();
  assert.strictEqual(dualA.container.querySelector(".rlg-hd-meta .rlg-pill-star"), null);
  assert.ok(dualA.container.querySelector(".rlg-role-hint.is-warn").textContent.includes("仅摘要"));
  assert.strictEqual(dualA.container.querySelector('.rlg-role-tab[data-role="fulltext"]').disabled, true);

  // Knowledge tab: hides paper-only filters & displays evidence-isolated Domain MOC subtitles
  await resetBtn.dispatch("click");
  await flush();
  const knowTabBtn = dualA.container.querySelector('.rlg-tab[data-tab="领域与概念"]');
  await knowTabBtn.dispatch("click");
  await flush();
  assert.strictEqual(prioSelA.parentElement.style.display, "none");
  assert.strictEqual(ftChk.parentElement.style.display, "none");
  assert.ok(dualA.container.querySelector(".rlg-stats").textContent.includes("地图 3 · 概念 1"));
  const satMocCard = dualA.getCardById("01_AI_Papers/Domains/SatNet.md");
  assert.ok(satMocCard && satMocCard.querySelector(".rlg-item-sub").textContent.includes("学术 2 · 待全文 1 · 工程 0"), satMocCard?.textContent);
  const edgeMocCard = dualA.getCardById("01_AI_Papers/Domains/Edge-AI.md");
  assert.ok(edgeMocCard && edgeMocCard.querySelector(".rlg-item-sub").textContent.includes("学术 2 · 待全文 0 · 工程 1"), edgeMocCard?.textContent);

  // --- RUN C: Forced LAYOUT_MODE = "flat" on dual vault -> flat tabs + dynamic counts ---
  const flatForced = await runConsoleInstance(cfg.dualVault, { forceLayoutMode: "flat" });
  const ffInit = flatForced.getTabCounts();
  assert.ok("已精读" in ffInit && "仅速览" in ffInit && "含组会" in ffInit, "Flat mode must show flat tabs");
  assert.strictEqual(ffInit["全部"].count, 5);
  assert.strictEqual(ffInit["含组会"].count, 1);
  const ffDomSel = flatForced.container.querySelector('select[data-filter="domain"]');
  ffDomSel.value = "Edge-AI";
  await ffDomSel.dispatch("change");
  await flush();
  const ffEdge = flatForced.getTabCounts();
  assert.strictEqual(ffEdge["全部"].count, 3);
  assert.strictEqual(ffEdge["含组会"].count, 1);

  // --- RUN D: Pure flat sandbox vault with LAYOUT_MODE = "auto" -> auto-detects flat mode & 3-slot switcher ---
  const pureFlat = await runConsoleInstance(cfg.flatVault);
  const pfInit = pureFlat.getTabCounts();
  assert.ok("已精读" in pfInit && !("学术论文" in pfInit), "Auto mode must select flat layout on pure flat vault");
  assert.strictEqual(pfInit["全部"].count, 2);
  assert.strictEqual(pfInit["已精读"].count, 1);
  assert.strictEqual(pfInit["仅速览"].count, 1);
  assert.strictEqual(pfInit["含组会"].count, 1);
  assert.strictEqual(pureFlat.container.querySelectorAll(".rlg-role-tab").length, 3, "Pure flat vault uses 3-slot role switcher");
  const pfPrio = pureFlat.container.querySelector('select[data-filter="priority"]');
  pfPrio.value = "A";
  await pfPrio.dispatch("change");
  await flush();
  const pfFiltered = pureFlat.getTabCounts();
  assert.strictEqual(pfFiltered["全部"].count, 1);
  assert.strictEqual(pfFiltered["已精读"].count, 1);
  assert.strictEqual(pfFiltered["仅速览"].count, 0);

  console.log(JSON.stringify({ status: "ok", checks: "all_passed" }));
})().catch(err => {
  console.error(err);
  process.exit(1);
});
'''


def test_15_paper_dashboard_and_console() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)

        # 1. Verify Paper_Dashboard.base columns & updated docs (default + custom folders)
        vault = init_test_vault(tmp_path, "DualVault")
        base_txt = (vault / "00_Dashboard/Paper_Dashboard.base").read_text(encoding="utf-8")
        views = _parse_base_views(base_txt)
        assert "reading_priority" in views["All Notes (全部文献与资料)"]
        assert "rating" in views["All Notes (全部文献与资料)"]
        assert "reviewer_decision" in views["All Notes (全部文献与资料)"]
        assert "reading_priority" in views["Academic Papers (学术论文精读)"]
        assert "rating" in views["Academic Papers (学术论文精读)"]
        assert "date_read" in views["Academic Papers (学术论文精读)"]
        assert "reading_priority" in views["Pending Fulltext (待全文)"]
        assert "reading_priority" in views["Engineering Docs (工程文档)"]
        assert "rating" in views["Engineering Docs (工程文档)"]
        assert "status" in views["Engineering Docs (工程文档)"]
        assert "material_type" in views["Brief & Citations (速览卡片)"]
        assert "zotero_key" in views["Brief & Citations (速览卡片)"]
        assert "reading_priority" in views["Brief & Citations (速览卡片)"]
        assert "rating" in views["Brief & Citations (速览卡片)"]

        welcome_txt = (vault / "00_Dashboard/Welcome_Home.md").read_text(encoding="utf-8")
        papers_readme_txt = (vault / "01_AI_Papers/README_论文阅读库指南.md").read_text(encoding="utf-8")
        assert "四视图" not in welcome_txt and "Paper_Console.md" in welcome_txt
        assert "四视图" not in papers_readme_txt and "Paper_Console.md" in papers_readme_txt

        # Custom folders config check
        custom_vault = tmp_path / "CustomVault"
        custom_cfg = tmp_path / "custom.config.json"
        custom_cfg.write_text(json.dumps({
            "vault_path": str(custom_vault),
            "folders": {
                "dashboard": "Hub",
                "ai_notes": "Lib/Papers",
                "ai_domains": "Lib/Domains",
                "ai_concepts": "Lib/Concepts",
            },
        }), encoding="utf-8")
        run_ok([PY, "scripts/init_obsidian_vault.py", "--config", str(custom_cfg)])
        custom_base = (custom_vault / "Hub/Paper_Dashboard.base").read_text(encoding="utf-8")
        assert 'file.inFolder("Lib/Papers")' in custom_base
        assert 'file.inFolder("Lib/Concepts")' in custom_base

        # 2. Validate extras/paper-console/Paper_Console.md & README.md
        console_md = REPO_ROOT / "extras/paper-console/Paper_Console.md"
        console_readme = REPO_ROOT / "extras/paper-console/README.md"
        assert console_md.is_file() and console_readme.is_file()
        console_text = console_md.read_text(encoding="utf-8")
        assert "rlg-paper-console-wide" in console_text
        m_js = re.search(r"```dataviewjs\r?\n([\s\S]*?)\r?\n```", console_text)
        assert m_js, "Paper_Console.md missing dataviewjs code block"
        console_js = m_js.group(1)

        node_exe = shutil.which("node")
        if not node_exe:
            return

        # 2a. JS syntax check via `node --check`
        syntax_js = tmp_path / "console_syntax_check.js"
        syntax_js.write_text(f"async function __rlgSyntaxCheck() {{\n{console_js}\n}}\n", encoding="utf-8")
        run_ok([node_exe, "--check", str(syntax_js)])

        # 3. Build rich dual-dimension sandbox vault using real repo scripts
        # Paper 1: Academic, SatNet + secondary Edge-AI, 5 roles, conflicting sibling priority/rating
        p1_brief = tmp_path / "p1_brief.md"
        p1_brief.write_text(
            "---\ntitle: \"Satellite Split Inference\"\nshort_title: \"SplitInf\"\n"
            "paper_id: \"2025-Zhang-Split\"\ndoc_role: \"brief\"\n"
            "authors:\n  - \"Alice Zhang\"\n  - \"Bob Li\"\nvenue: \"IEEE JSAC\"\ncitekey: \"zhang2025split\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ZOTKEY01\"\npdf_key: \"ZOTPDF01\"\ninput_scope: \"full-text\"\n"
            "year: 2025\ndomain: \"[[SatNet]]\"\nreading_priority: \"C\"\nstatus: \"skimmed\"\nrating: 2\n"
            "date_read: 2026-12-01\n---\n# Brief\n",
            encoding="utf-8",
        )
        p1_notes = tmp_path / "p1_notes.md"
        p1_notes.write_text(
            "---\ntitle: \"Satellite Split Inference — 精读与审稿审核\"\nshort_title: \"SplitInf\"\n"
            "paper_id: \"2025-Zhang-Split\"\ndoc_role: \"notes\"\nvenue: \"JSAC Draft\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ZOTKEY01\"\npdf_key: \"ZOTPDF01\"\ninput_scope: \"full-text\"\n"
            "reviewer_decision: \"Weak Accept\"\nyear: 2025\ndomain: \"[[SatNet]]\"\n"
            "secondary_domains:\n  - \"[[Edge-AI]]\"\n"
            "reading_priority: \"A\"\nstatus: \"deep-read\"\nrating: 5\ndate_read: 2026-12-02\n---\n"
            "# Notes\n\nBody details for split inference.\n",
            encoding="utf-8",
        )
        p1_qa = tmp_path / "p1_qa.md"
        p1_qa.write_text(
            "---\ntitle: \"Satellite Split Inference — 导师核心质询与组会答辩\"\nshort_title: \"SplitInf\"\n"
            "paper_id: \"2025-Zhang-Split\"\ndoc_role: \"advisor-qa\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ZOTKEY01\"\ninput_scope: \"full-text\"\nyear: 2025\ndomain: \"[[SatNet]]\"\n"
            "status: \"prep\"\ndate_read: 2026-12-02\n---\n# QA\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-bundle",
            "--brief-file", str(p1_brief), "--notes-file", str(p1_notes), "--qa-file", str(p1_qa),
            "--stem", "2025-Zhang-Split", "--domain", "SatNet", "--material-type", "academic-paper",
        ])
        mock_pdf = tmp_path / "p1.pdf"
        mock_pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
        p1_ft = tmp_path / "p1_ft.md"
        p1_ft.write_text("# Fulltext\n\nContains FULLTEXT_ONLY_TOKEN_99 in extracted body.\n", encoding="utf-8")
        p1_tr = tmp_path / "p1_tr.md"
        p1_tr.write_text("---\ntitle: \"卫星切分推理（中文翻译）\"\n---\n# 译文\n\n这里包含译文专属检索词八八。\n", encoding="utf-8")
        run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2025-Zhang-Split", "--title", "Satellite Split Inference", "--domain", "SatNet",
            "--material-type", "academic-paper", "--year", "2025",
            "--zotero-key", "ZOTKEY01", "--pdf-key", "ZOTPDF01",
            "--pdf", str(mock_pdf), "--fulltext-md", str(p1_ft), "--translation-md", str(p1_tr),
        ])

        # Paper 2: Academic, SatNet, 2024, priority B, rating 4, NO fulltext/pdf
        p2_notes = tmp_path / "p2_notes.md"
        p2_notes.write_text(
            "---\ntitle: \"Sparse Quantized SatNet\"\npaper_id: \"2024-Li-Sparse\"\ndoc_role: \"notes\"\n"
            "material_type: \"academic-paper\"\ncounted_as_academic_evidence: true\n"
            "zotero_key: \"ZOTKEY02\"\ninput_scope: \"full-text\"\nyear: 2024\ndomain: \"[[SatNet]]\"\n"
            "reading_priority: \"B\"\nstatus: \"deep-read\"\nrating: 4\ndate_read: 2026-12-01\n---\n# P2\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(p2_notes),
            "--stem", "2024-Li-Sparse", "--domain", "SatNet", "--material-type", "academic-paper",
        ])

        # Paper 3: Pending fulltext, SatNet, 2025, priority A, UNRATED, abstract-only
        p3_notes = tmp_path / "p3_notes.md"
        p3_notes.write_text(
            "---\ntitle: \"Laser Inter-Satellite Survey\"\npaper_id: \"2025-Pending-Laser\"\ndoc_role: \"notes\"\n"
            "material_type: \"pending-fulltext\"\ncounted_as_academic_evidence: false\n"
            "zotero_key: \"ZOTKEY03\"\ninput_scope: \"abstract-only\"\n"
            "reviewer_decision: \"Deferred (Abstract-Only)\"\nyear: 2025\ndomain: \"[[SatNet]]\"\n"
            "reading_priority: \"A\"\nstatus: \"skimmed\"\ndate_read: 2026-12-01\n---\n# P3\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(p3_notes),
            "--stem", "2025-Pending-Laser", "--domain", "SatNet", "--material-type", "pending-fulltext",
        ])

        # Paper 4: Engineering doc, Edge-AI, 2023, priority C, rating 3, WITH fulltext & pdf
        p4_notes = tmp_path / "p4_notes.md"
        p4_notes.write_text(
            "---\ntitle: \"Radiation Hardened SoC Spec\"\npaper_id: \"2023-NASA-Spec\"\ndoc_role: \"notes\"\n"
            "material_type: \"engineering-doc\"\ncounted_as_academic_evidence: false\n"
            "zotero_key: \"ZOTKEY04\"\ninput_scope: \"full-text\"\nyear: 2023\ndomain: \"[[Edge-AI]]\"\n"
            "reading_priority: \"C\"\nstatus: \"deep-read\"\nrating: 3\ndate_read: 2026-12-01\n---\n# P4\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(p4_notes),
            "--stem", "2023-NASA-Spec", "--domain", "Edge-AI", "--material-type", "engineering-doc",
        ])
        p4_ft = tmp_path / "p4_ft.md"
        p4_ft.write_text("# Spec Fulltext\n\nHardware specs.\n", encoding="utf-8")
        run_json_cmd([
            PY, "scripts/mineru_archive.py", "--vault", str(vault), "archive",
            "--stem", "2023-NASA-Spec", "--title", "Radiation Hardened SoC Spec", "--domain", "Edge-AI",
            "--material-type", "engineering-doc", "--year", "2023",
            "--zotero-key", "ZOTKEY04", "--pdf", str(mock_pdf), "--fulltext-md", str(p4_ft),
        ])

        # Paper 5: MinerU-only folder (no _Notes/_Brief, no YAML domain -> folder domain fallback!)
        p5_dir = vault / "01_AI_Papers/Notes/Edge-AI/学术论文/2026-MinerU-Only"
        p5_dir.mkdir(parents=True)
        (p5_dir / "2026-MinerU-Only_Fulltext.md").write_text(
            "---\ntitle: \"MinerU Pre-Archived Paper (原文全文)\"\npaper_id: \"2026-MinerU-Only\"\n"
            "doc_role: \"fulltext\"\nyear: 2026\ninput_scope: \"full-text\"\ndate_read: 2026-12-03\n---\n# Raw\n",
            encoding="utf-8",
        )

        # Folder-guide README inside Notes MUST be skipped
        (vault / "01_AI_Papers/Notes/README_ignore.md").write_text(
            "---\ntitle: \"Guide\"\ntype: \"folder-guide\"\n---\n# Ignore\n",
            encoding="utf-8",
        )

        # Stage-1 empty Domain MOC (0 papers) + Concept card under SatNet
        (vault / "01_AI_Papers/Domains/Future-Topic.md").write_text(
            "---\ntitle: \"Future-Topic\"\ntype: \"domain-moc\"\ntags:\n  - domain-moc\n---\n# Future\n",
            encoding="utf-8",
        )
        concept_body = tmp_path / "concept_sl.md"
        concept_body.write_text(
            "> [!tip] 核心机制速览（输入 → 输出）\n> - 将神经网络按层切分至星上与地面协同执行。\n\n"
            "> [!example] 跨学科同构映射与适用边界\n> - 类似分布式控制中的前后级解耦，但受星地链路带宽约束。\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault),
            "save-concept", "--slug", "Split-Learning", "--name", "切分推理 (Split Learning)",
            "--aliases", "SL", "--domain", "SatNet", "--from-paper", "2025-Zhang-Split_Notes",
            "--content-file", str(concept_body),
        ])

        # 4. Build pure flat sandbox vault (no material_type, no dual folders, no fulltext)
        flat_vault = init_test_vault(tmp_path, "FlatVault")
        f1_notes = tmp_path / "f1_notes.md"
        f1_notes.write_text(
            "---\ntitle: \"Flat Deep Paper\"\npaper_id: \"2025-Flat-Deep\"\ndoc_role: \"notes\"\n"
            "arxiv_id: \"2501.00001\"\ninput_scope: \"full-text\"\nyear: 2025\ndomain: \"[[Agents]]\"\n"
            "reading_priority: \"A\"\nstatus: \"deep-read\"\nrating: 5\ndate_read: 2026-12-01\n---\n# Flat1\n",
            encoding="utf-8",
        )
        f1_qa = tmp_path / "f1_qa.md"
        f1_qa.write_text(
            "---\ntitle: \"Flat Deep Paper — 导师核心质询与组会答辩\"\npaper_id: \"2025-Flat-Deep\"\ndoc_role: \"advisor-qa\"\n"
            "arxiv_id: \"2501.00001\"\ninput_scope: \"full-text\"\nyear: 2025\ndomain: \"[[Agents]]\"\n"
            "status: \"prep\"\ndate_read: 2026-12-01\n---\n# QA1\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(flat_vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(f1_notes), "--stem", "2025-Flat-Deep", "--domain", "Agents",
        ])
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(flat_vault), "--no-style-lint",
            "save-doc", "--role", "advisor-qa", "--file", str(f1_qa), "--stem", "2025-Flat-Deep", "--domain", "Agents",
        ])
        f2_brief = tmp_path / "f2_brief.md"
        f2_brief.write_text(
            "---\ntitle: \"Flat Skim Paper\"\npaper_id: \"2024-Flat-Skim\"\ndoc_role: \"brief\"\n"
            "input_scope: \"full-text\"\nyear: 2024\ndomain: \"[[Agents]]\"\n"
            "reading_priority: \"B\"\nstatus: \"skimmed\"\nrating: 3\ndate_read: 2026-12-01\n---\n# Flat2\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(flat_vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(f2_brief), "--stem", "2024-Flat-Skim", "--domain", "Agents",
        ])

        # 5. Execute Node.js functional verification harness against the exact Paper_Console.md script
        extracted_js = tmp_path / "paper_console_extracted.js"
        extracted_js.write_text(console_js, encoding="utf-8")
        harness_js = tmp_path / "test_console_harness.js"
        harness_js.write_text(_build_console_node_harness(), encoding="utf-8")
        harness_cfg = tmp_path / "harness_cfg.json"
        harness_cfg.write_text(json.dumps({
            "consoleJsPath": str(extracted_js),
            "dualVault": str(vault),
            "flatVault": str(flat_vault),
        }), encoding="utf-8")
        node_res = run_json_cmd([node_exe, str(harness_js), str(harness_cfg)])
        assert node_res["status"] == "ok", node_res


TEST_GROUPS: list[tuple[str, str, Callable[[], None]]] = [
    ("00_static_integrity", "Syntax, SKILL.md frontmatter, privacy lint, multi-agent configs & SSOT parity", test_00_static_integrity),
    ("01_yaml_and_atomic_bundle", "Strict pre-write YAML gate, atomic save-bundle & abstract-only guardrail", test_01_yaml_and_atomic_bundle),
    ("02_identity_disambiguation", "DOI/arXiv collision isolation, OpenAlex arXiv DOI, bundle pairwise check & list-domain", test_02_identity_disambiguation),
    ("03_ideas_and_baseline_spec", "Ideas non-overwrite & zero-to-one L0 baseline-spec + Type-A/B/C helpers", test_03_ideas_and_baseline_spec),
    ("04_search_dedup_and_export", "3-tier search dedup, query compiler, meta-word stripping & WOS/CNKI export", test_04_search_dedup_and_export),
    ("05_search_precision", "v1.6 search precision (`locate`, title_and_abstract, block_coverage & --exclude)", test_05_search_precision),
    ("06_candidates_and_moc", "Candidate queue anti-hallucination gate, dedup & human-note protection", test_06_candidates_and_moc),
    ("07_daily_steward_and_memory", "Research Memory, daily logs, weekly review & read-only vault-status lint", test_07_daily_steward_and_memory),
    ("08_cross_disciplinary_concepts", "Cross-disciplinary memory & hover concept cards (aliases + table-escaped links)", test_08_cross_disciplinary_concepts),
    ("09_style_and_slot_linter", "Cross-model style/slot linter (clichés, quotes, partial scope, MINOR-only)", test_09_style_and_slot_linter),
    ("10_lifecycle_bib_query_and_config", "Lifecycle states, MOC auto-clearance, pdf/zotero, query-papers, export-bib & --save-config", test_10_lifecycle_bib_query_and_config),
    ("11_installers_cross_platform", "Cross-platform `install.py` (Windows/macOS/Linux) + POSIX `install.sh`", test_11_installers_cross_platform),
    ("12_pdf_extractor_offline", "Token-saving `extract_pdf.py` (page ranges, reference stripping w/ Appendix, brief slice)", test_12_pdf_extractor_offline),
    ("13_zotero_read_only_ssot", "Optional read-only Zotero SSOT bridge, library scoping, vault dedup & sync JS", test_13_zotero_read_only_ssot),
    ("14_zotero_dual_classification", "Zotero read-only SSOT, dual-dimension classification, MOC/evidence isolation & sync JS", test_13_zotero_ssot_and_classification),
    ("15_mineru_archive_and_artifacts", "Guarded MinerU run, PDF/fulltext/images/translation archival, SHA-256 & health lint", test_14_mineru_archive_and_artifacts),
    ("16_paper_dashboard_and_console", "Paper_Dashboard.base columns & Dual/Flat Paper_Console.md faceted counts, ranking, sorting", test_15_paper_dashboard_and_console),
]


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Standalone offline regression runner for Research, Let's Go!")
    parser.add_argument("--list", action="store_true", help="List available test groups and exit.")
    parser.add_argument("--group", nargs="+", help="Run only groups matching ID or numeric prefix (e.g. --group 05 11).")
    parser.add_argument("--filter", help="Run only groups whose name or description contains this substring.")
    args = parser.parse_args(argv)

    if args.list:
        for gid, desc, _ in TEST_GROUPS:
            print(f"  {gid:<34s} {desc}")
        return

    selected = list(TEST_GROUPS)
    if args.group:
        wanted = [g.strip().lower() for g in args.group]
        selected = [
            item for item in selected
            if any(item[0].lower() == w or item[0].lower().startswith(f"{w}_") or item[0].lower().startswith(w) for w in wanted)
        ]
    if args.filter:
        f_low = args.filter.strip().lower()
        selected = [item for item in selected if f_low in item[0].lower() or f_low in item[1].lower()]

    if not selected:
        raise SystemExit("Error: No test groups matched your selection. Run with --list to inspect available groups.")

    t_all = time.perf_counter()
    failures: list[tuple[str, str]] = []
    for gid, desc, fn in selected:
        t0 = time.perf_counter()
        try:
            fn()
            elapsed = time.perf_counter() - t0
            print(f"[PASS] {gid:<34s} ({elapsed:.2f}s) — {desc}")
        except Exception:
            elapsed = time.perf_counter() - t0
            tb = traceback.format_exc()
            print(f"[FAIL] {gid:<34s} ({elapsed:.2f}s) — {desc}\n{tb}", file=sys.stderr)
            failures.append((gid, tb))

    total_elapsed = time.perf_counter() - t_all
    if failures:
        print(f"\nFAILED: {len(failures)}/{len(selected)} group(s) failed in {total_elapsed:.2f}s.", file=sys.stderr)
        raise SystemExit(1)
    print(f"\nALL {len(selected)} REGRESSION GROUPS PASSED in {total_elapsed:.2f}s.")


if __name__ == "__main__":
    main()
