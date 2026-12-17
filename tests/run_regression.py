#!/usr/bin/env python3
"""Standalone, cross-platform offline regression suite for Research, Let's Go! (科研-现在就出发).

Runs identically on Windows, macOS, and Linux with Python 3.9+ stdlib only (zero network access).

Usage:
  python tests/run_regression.py                  # Run all 18 self-contained test groups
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
    desc_lines = [
        line.strip()
        for line in fm.splitlines()
        if not line.startswith("name:") and not line.startswith("description:")
    ]
    desc_text = " ".join(desc_lines).strip()
    assert 40 <= len(desc_text) <= 350, (
        f"SKILL.md description should stay concise (<= 350 chars to avoid Codex skill-index truncation), got {len(desc_text)}"
    )
    assert "<!-- SHARED-CORE-START -->" in skill_text and "<!-- SHARED-CORE-END -->" in skill_text

    # 3. No hardcoded personal paths leaked into tracked repo files
    import shutil

    gitignore_lines = {
        ln.strip()
        for ln in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }
    for local_cfg_name in ("obsidian.config.local.json", "radar.config.local.json"):
        assert local_cfg_name in gitignore_lines, f".gitignore must ignore {local_cfg_name}"
    if (REPO_ROOT / ".git").exists() and shutil.which("git"):
        tracked_local = run_ok([
            "git", "-C", str(REPO_ROOT), "ls-files",
            "obsidian.config.local.json", "radar.config.local.json",
        ]).stdout.strip()
        assert not tracked_local, f"Local config file must not be tracked by git: {tracked_local}"

    skip = {
        "obsidian.config.local.json",
        "radar.config.local.json",
        "CONTRIBUTING.md",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/workflows/ci.yml",
        "tests/run_regression.py",
    }
    personal_path_re = re.compile(
        r"(?:"
        r"(?<![A-Za-z0-9_])(?:/Users/|/home/)[A-Za-z0-9._-]+"
        r"|(?<![A-Za-z0-9_])[A-Za-z]:[/\\]{1,2}Users[/\\]{1,2}[A-Za-z0-9._-]+"
        r"|(?<![A-Za-z0-9_\\])[D-Z]:[/\\]{1,2}[A-Za-z0-9_\u4e00-\u9fff][A-Za-z0-9._\u4e00-\u9fff-]*"
        r")",
        flags=re.IGNORECASE,
    )
    leaks: list[str] = []
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel in skip:
            continue
        if p.suffix in {".md", ".py", ".sh", ".ps1", ".json", ".yml", ".yaml", ".toml", ".base"}:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if personal_path_re.search(txt):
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

    # Verify OpenAI Codex custom TOML subagents (with hard read-only sandboxes for audit/blind-review)
    codex_agents = sorted((REPO_ROOT / "adapters/gpt/agents").glob("rlg-*.toml"))
    assert len(codex_agents) == 4, f"Expected 4 Codex TOML subagents, got {[p.name for p in codex_agents]}"
    try:
        import tomllib as _tomllib  # Python 3.11+
    except ImportError:
        _tomllib = None
    for toml_path in codex_agents:
        toml_txt = toml_path.read_text(encoding="utf-8")
        if _tomllib is not None:
            parsed = _tomllib.loads(toml_txt)
            assert parsed.get("name") == toml_path.stem, parsed
            assert parsed.get("description") and parsed.get("developer_instructions"), parsed
            if toml_path.stem in {"rlg-attribution-auditor", "rlg-blind-peer-reviewer"}:
                assert parsed.get("sandbox_mode") == "read-only", parsed
                assert parsed.get("model_reasoning_effort") == "high", parsed
        else:
            assert f'name = "{toml_path.stem}"' in toml_txt and "developer_instructions =" in toml_txt
            if toml_path.stem in {"rlg-attribution-auditor", "rlg-blind-peer-reviewer"}:
                assert 'sandbox_mode = "read-only"' in toml_txt
                assert 'model_reasoning_effort = "high"' in toml_txt

    assert (REPO_ROOT / "references/subagent-orchestration.md").exists()
    assert (REPO_ROOT / "references/deepseek-domestic-tuning.md").exists()
    dsh_patch = (REPO_ROOT / "adapters/deepseek-harness/cordis.patch.example.yml").read_text(encoding="utf-8")
    assert "@deepseek-ai/dsh-tool-subagent" in dsh_patch and "@deepseek-ai/dsh-skill-filesystem" in dsh_patch
    assert (REPO_ROOT / "adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md").exists()

    # 5. Local & ChatGPT Projects / Plugins / Domestic SSOT parity
    ssot = run_json_cmd([PY, "scripts/build_chatgpt_pack.py", "--check"])
    assert ssot["status"] == "ok", ssot
    assert (REPO_ROOT / "adapters/gpt/chatgpt-dist/CHATGPT_PROJECT_INSTRUCTIONS.md").exists()

    # Verify Agent Plugins 1.0 ZIP builder offline in a temp directory (without mutating repo files)
    import zipfile
    import build_chatgpt_pack as pack_mod

    with tempfile.TemporaryDirectory() as ztmp:
        out_zip = pathlib.Path(ztmp) / "research-lets-go-plugin.zip"
        expected_kb = pack_mod.collect_expected_knowledge()
        zres = pack_mod.build_plugin_zip(out_zip, expected_kb)
        assert out_zip.exists() and zres["plugin_entry_count"] == len(expected_kb) + 3, zres
        with zipfile.ZipFile(out_zip, "r") as zf:
            names = set(zf.namelist())
            assert "plugin.json" in names
            assert "skills/research-lets-go/SKILL.md" in names
            assert "skills/research-lets-go/agents/openai.yaml" in names
            manifest = json.loads(zf.read("plugin.json").decode("utf-8"))
            assert manifest["name"] == "research-lets-go" and manifest["skills"] == "./skills/"
            assert manifest["extensions"]["com.openai"]["interface"]["displayName"]
            plugin_skill = zf.read("skills/research-lets-go/SKILL.md").decode("utf-8")
            ref_targets = re.findall(r"\(\./references/([^)]+)\)", plugin_skill)
            assert ref_targets, "Plugin SKILL.md should preserve relative ./references/ links"
            for ref_name in ref_targets:
                assert f"skills/research-lets-go/references/{ref_name}" in names, ref_name

        # Verify unified multi-skill Research Skill Suite plugin ZIP offline using a mock suite root (CI-safe)
        mock_suite = pathlib.Path(ztmp) / "mock_suite"
        for sib in ("journal-presets", "cite-guard", "eq2word", "tab2word"):
            sdir = mock_suite / sib
            (sdir / "agents").mkdir(parents=True)
            (sdir / "scripts").mkdir(parents=True)
            (sdir / "SKILL.md").write_text(f"---\nname: {sib}\ndescription: Mock {sib}.\n---\n# {sib}\n", encoding="utf-8")
            (sdir / "agents" / "openai.yaml").write_text(f'interface:\n  display_name: "{sib}"\n', encoding="utf-8")
            (sdir / "scripts" / "tool.py").write_text("print('ok')\n", encoding="utf-8")
        # Plant ignored artifacts inside eq2word to verify they never leak into the plugin ZIP
        (mock_suite / "eq2word" / ".venv").mkdir(parents=True)
        (mock_suite / "eq2word" / ".venv" / "secret.txt").write_text("skip", encoding="utf-8")
        (mock_suite / "eq2word" / "scripts" / "__pycache__").mkdir(parents=True)
        (mock_suite / "eq2word" / "scripts" / "__pycache__" / "tool.cpython-312.pyc").write_bytes(b"pyc")

        suite_zip = pathlib.Path(ztmp) / "research-skill-suite-plugin.zip"
        sres = pack_mod.build_suite_plugin_zip(suite_zip, expected_kb, mock_suite)
        assert sres["included_skills"] == ["research-lets-go", "journal-presets", "cite-guard", "eq2word", "tab2word"], sres
        assert sres["missing_skills"] == [], sres
        with zipfile.ZipFile(suite_zip, "r") as zf:
            snames = set(zf.namelist())
            smanifest = json.loads(zf.read("plugin.json").decode("utf-8"))
            assert smanifest["name"] == "research-skill-suite" and smanifest["skills"] == "./skills/"
            assert smanifest["extensions"]["com.openai"]["interface"]["displayName"]
            for sname in sres["included_skills"]:
                assert f"skills/{sname}/SKILL.md" in snames, sname
                assert f"skills/{sname}/agents/openai.yaml" in snames, sname
            assert not any(".venv" in n or "__pycache__" in n or n.endswith(".pyc") for n in snames), snames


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
            ".codex/agents/rlg-attribution-auditor.toml",
            ".codex/agents/rlg-blind-peer-reviewer.toml",
            ".codex/agents/rlg-literature-critic.toml",
            ".codex/agents/rlg-baseline-hunter.toml",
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

        # 7. Cross-platform `--with-suite --suite-root` install / check-env / uninstall test (CI-safe mock suite)
        mock_suite = tmp_path / "mock_suite"
        for sib in ("journal-presets", "cite-guard"):
            sdir = mock_suite / sib
            sdir.mkdir(parents=True)
            (sdir / "SKILL.md").write_text(f"---\nname: {sib}\ndescription: Mock {sib}.\n---\n", encoding="utf-8")
        suite_proj = tmp_path / "suite_project"
        suite_proj.mkdir()
        s_ins = run_json_cmd([
            PY, "scripts/install.py", "--target", "codex", "--scope", "project",
            "--project-dir", str(suite_proj), "--with-suite", "--suite-root", str(mock_suite), "--json",
        ])
        assert s_ins["status"] == "ok", s_ins
        assert s_ins["suite"]["found"] == ["journal-presets", "cite-guard"], s_ins["suite"]
        assert s_ins["suite"]["missing"] == ["eq2word", "tab2word"], s_ins["suite"]
        for rel in (
            ".agents/skills/research-lets-go/SKILL.md",
            ".agents/skills/journal-presets/SKILL.md",
            ".agents/skills/cite-guard/SKILL.md",
            ".codex/agents/rlg-attribution-auditor.toml",
        ):
            assert (suite_proj / rel).exists(), f"--with-suite missing: {rel}"

        s_chk = run_json_cmd([
            PY, "scripts/install.py", "--target", "codex", "--scope", "project",
            "--project-dir", str(suite_proj), "--with-suite", "--suite-root", str(mock_suite), "--check-env", "--json",
        ])
        assert all(t["installed"] for t in s_chk["targets"]), s_chk["targets"]

        s_un = run_json_cmd([
            PY, "scripts/install.py", "--target", "codex", "--scope", "project",
            "--project-dir", str(suite_proj), "--with-suite", "--suite-root", str(mock_suite), "--uninstall", "--json",
        ])
        assert s_un["status"] == "ok"
        assert not (suite_proj / ".agents/skills/journal-presets").exists()
        assert not (suite_proj / ".agents/skills/cite-guard").exists()
        assert (mock_suite / "journal-presets" / "SKILL.md").exists(), "uninstall must NEVER touch suite sources!"

        # 8. POSIX `scripts/install.sh` parity test (including `claude`, `gpt`, `--with-suite`, and missing flag guards)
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
            assert (sh_proj / ".codex/agents/rlg-attribution-auditor.toml").exists()
            assert (sh_proj / ".codex/agents/rlg-blind-peer-reviewer.toml").exists()

            sh_suite = tmp_path / "sh_suite_project"
            sh_suite.mkdir()
            run_ok([
                "bash", "scripts/install.sh", "--target", "codex", "--scope", "project",
                "--project-dir", str(sh_suite), "--with-suite", "--suite-root", str(mock_suite),
            ])
            assert (sh_suite / ".agents/skills/journal-presets/SKILL.md").exists()
            assert (sh_suite / ".agents/skills/cite-guard/SKILL.md").exists()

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

        # Verify `_import_pymupdf` prefers `pymupdf` over deprecated `fitz` and falls back cleanly
        sentinel_pymupdf = object()
        sentinel_fitz = object()
        saved_pymupdf = sys.modules.get("pymupdf")
        saved_fitz = sys.modules.get("fitz")
        try:
            sys.modules["pymupdf"] = sentinel_pymupdf  # type: ignore[assignment]
            sys.modules["fitz"] = sentinel_fitz  # type: ignore[assignment]
            assert ep._import_pymupdf() is sentinel_pymupdf
            sys.modules["pymupdf"] = None  # type: ignore[assignment]
            assert ep._import_pymupdf() is sentinel_fitz
        finally:
            if saved_pymupdf is None:
                sys.modules.pop("pymupdf", None)
            else:
                sys.modules["pymupdf"] = saved_pymupdf
            if saved_fitz is None:
                sys.modules.pop("fitz", None)
            else:
                sys.modules["fitz"] = saved_fitz


# ---------------------------------------------------------------------------
# Group 13: Optional Read-Only Zotero SSOT Identity Bridge & Vault Dedup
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
        zdir = _create_synthetic_zotero_dir(tmp_path)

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
# Group 14: Optional DataviewJS Paper Console & In-Page Customize Panel
# ---------------------------------------------------------------------------

def _build_console_node_harness() -> str:
    return r'''
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf-8"));
const consoleCodeRaw = fs.readFileSync(cfg.consoleJsPath, "utf-8");

function walkVault(rootDir) {
  const files = [];
  function walk(cur) {
    for (const ent of fs.readdirSync(cur, { withFileTypes: true })) {
      if (ent.name.startsWith(".")) continue;
      const abs = path.join(cur, ent.name);
      if (ent.isDirectory()) walk(abs);
      else {
        const rel = path.relative(rootDir, abs).split(path.sep).join("/");
        const ext = path.extname(ent.name).slice(1);
        const basename = ext ? ent.name.slice(0, -(ext.length + 1)) : ent.name;
        const parentPath = rel.includes("/") ? rel.slice(0, rel.lastIndexOf("/")) : "";
        const st = fs.statSync(abs);
        files.push({ path: rel, name: ent.name, basename, extension: ext, parent: { path: parentPath }, stat: { mtime: st.mtimeMs }, absPath: abs });
      }
    }
  }
  walk(rootDir);
  return files;
}

function parseSimpleYaml(fmText) {
  const out = {};
  const lines = fmText.replace(/\r\n/g, "\n").split("\n");
  let curListKey = null;
  for (const raw of lines) {
    const line = raw.trimEnd();
    if (!line.trim() || line.trim().startsWith("#")) continue;
    const mItem = line.match(/^\s*-\s+(.*)$/);
    if (mItem && curListKey) {
      let v = mItem[1].trim();
      if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
      out[curListKey].push(v);
      continue;
    }
    const mKv = line.match(/^([A-Za-z0-9_-]+):\s*(.*)$/);
    if (!mKv) continue;
    const k = mKv[1];
    let v = mKv[2].trim();
    if (v === "") { out[k] = []; curListKey = k; continue; }
    curListKey = null;
    if (v === "[]") out[k] = [];
    else if (v === "true") out[k] = true;
    else if (v === "false") out[k] = false;
    else if (/^-?\d+$/.test(v)) out[k] = Number(v);
    else if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) out[k] = v.slice(1, -1);
    else out[k] = v;
  }
  return out;
}

function stripTags(html) {
  return String(html || "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
}

function makeClassList(el) {
  const getSet = () => new Set(String(el.className || "").split(/\s+/).filter(Boolean));
  const saveSet = (s) => { el.className = Array.from(s).join(" "); };
  return {
    add(...cs) { const s = getSet(); cs.forEach(c => c && s.add(c)); saveSet(s); },
    remove(...cs) { const s = getSet(); cs.forEach(c => s.delete(c)); saveSet(s); },
    toggle(c, force) {
      const s = getSet();
      const next = force === undefined ? !s.has(c) : Boolean(force);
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
      setProperty: (k, v) => { this._props[k] = String(v); },
      getPropertyValue: (k) => this._props[k] || "",
      removeProperty: (k) => { delete this._props[k]; },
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
  set textContent(v) { this.children = []; this._html = ""; this._text = String(v ?? ""); }
  get innerHTML() {
    if (this._html) return this._html;
    if (this.children.length) return this.children.map(c => c.outerHTML).join("");
    return this._text;
  }
  set innerHTML(v) { this.children = []; this._text = ""; this._html = String(v ?? ""); }
  get outerHTML() { return `<${this.tagName.toLowerCase()} class="${this.className}">${this.innerHTML}</${this.tagName.toLowerCase()}>`; }
  empty() { this.children = []; this._text = ""; this._html = ""; }
  appendChild(child) { child.parentElement = this; this.children.push(child); return child; }
  appendText(txt) { const sp = new MockElement("span"); sp.textContent = String(txt ?? ""); return this.appendChild(sp); }
  createEl(tag, opts = {}) {
    const el = new MockElement(tag);
    if (opts.cls) el.className = opts.cls;
    if (opts.text !== undefined) el.textContent = opts.text;
    if (opts.value !== undefined) el.value = String(opts.value);
    if (opts.type !== undefined) el.type = String(opts.type);
    if (opts.placeholder !== undefined) el.placeholder = String(opts.placeholder);
    if (opts.attr) { for (const [k, v] of Object.entries(opts.attr)) el.setAttribute(k, v); }
    this.appendChild(el);
    return el;
  }
  createDiv(opts) { return this.createEl("div", opts); }
  createSpan(opts) { return this.createEl("span", opts); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k] ?? null; }
  addEventListener(evt, fn) { if (!this.listeners[evt]) this.listeners[evt] = []; this.listeners[evt].push(fn); }
  async dispatch(evt, evtObj = {}) {
    const fns = this.listeners[evt] || [];
    for (const fn of fns) {
      await fn({ target: this, preventDefault() {}, stopPropagation() {}, ...evtObj });
    }
  }
  matchesSingle(sel) {
    let rest = sel.trim();
    const attrMatches = [];
    rest = rest.replace(/\[([^\]=]+)(?:="([^"]*)")?\]/g, (_, k, v) => { attrMatches.push([k, v]); return ""; });
    const parts = rest.split(".");
    const tag = parts[0];
    const classes = parts.slice(1).filter(Boolean);
    if (tag && this.tagName !== tag.toUpperCase()) return false;
    for (const c of classes) { if (!this.classList.contains(c)) return false; }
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
      while (p) { if (matchChain(p, idx - 1)) return true; p = p.parentElement; }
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
    while (cur) { if (cur.matchesSingle(selector)) return cur; cur = cur.parentElement; }
    return null;
  }
}

function makeMockStorage() {
  const store = new Map();
  return {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => { store.set(k, String(v)); },
    removeItem: (k) => { store.delete(k); },
    clear: () => { store.clear(); },
  };
}

async function runConsoleInstance(vaultDir, { storage = makeMockStorage(), vaultName = "FlatVault" } = {}) {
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
      file: { path: f.path, name: f.basename, folder: f.parent.path, tags: Array.isArray(fm.tags) ? fm.tags : [] },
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
  const winListeners = {};
  const win = {
    innerHeight: 960,
    addEventListener(evt, fn) { (winListeners[evt] ||= []).push(fn); },
    removeEventListener(evt, fn) { if (winListeners[evt]) winListeners[evt] = winListeners[evt].filter(x => x !== fn); },
    open() {},
  };
  const doc = { createElement: (t) => new MockElement(t) };
  const app = {
    vault: {
      getName: () => vaultName,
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
    component: { register: (fn) => cleanups.push(fn), addChild() {}, removeChild() {} },
    current: () => ({ file: { path: "00_Dashboard/Paper_Console.md" } }),
    pages: (query) => {
      const folder = String(query || "").replace(/^"|"$/g, "");
      const matched = pages.filter(p => p.file.path === folder || p.file.path.startsWith(folder + "/"));
      return { array: () => matched };
    },
    io: { load: async (p) => { const f = fileByPath.get(p); return f ? fs.readFileSync(f.absPath, "utf-8") : ""; } },
    el: (tag, text, opts = {}) => (opts.container || container).createEl(tag, { text }),
  };

  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction("dv", "app", "window", "document", "ResizeObserver", "localStorage", consoleCodeRaw);
  await fn(dv, app, win, doc, MockResizeObserver, storage);

  const getTabCounts = () => {
    const out = {};
    for (const btn of container.querySelectorAll(".rlg-tab")) {
      const k = btn.getAttribute("data-tab");
      out[k] = { count: Number(btn.querySelector(".rlg-tab-cnt").textContent), isActive: btn.classList.contains("is-active") };
    }
    return out;
  };
  const getCardIds = () => container.querySelectorAll(".rlg-item").map(el => el.dataset.id);
  const getCardById = (id) => container.querySelectorAll(".rlg-item").find(el => el.dataset.id === id);

  return { container, previewView, win, storage, cleanups, getDisconnected: () => disconnectedCount, getTabCounts, getCardIds, getCardById };
}

async function flush() { await new Promise(r => setTimeout(r, 25)); }

(async () => {
  const sharedStorage = makeMockStorage();
  const inst = await runConsoleInstance(cfg.flatVault, { storage: sharedStorage, vaultName: "FlatTestVault" });

  // 1. Flat mode auto-detection: 3-slot switcher & dynamic faceted counts
  const initTabs = inst.getTabCounts();
  assert.ok("已精读" in initTabs && "仅速览" in initTabs && "含组会" in initTabs && !("学术论文" in initTabs), initTabs);
  assert.strictEqual(initTabs["全部"].count, 2);
  assert.strictEqual(initTabs["已精读"].count, 1);
  assert.strictEqual(initTabs["仅速览"].count, 1);
  assert.strictEqual(initTabs["含组会"].count, 1);
  assert.strictEqual(inst.container.querySelectorAll(".rlg-role-tab").length, 3);

  // 2. highlightText entity-safety: searching "amp" on "MPC & RL <Fast>" MUST NOT corrupt `&amp;`
  const searchInput = inst.container.querySelector("input.rlg-input");
  searchInput.value = "amp";
  await searchInput.dispatch("keydown", { key: "Enter" });
  await flush();
  assert.strictEqual(inst.getTabCounts()["全部"].count, 0, "Searching 'amp' must not falsely match title '&'");

  searchInput.value = "&";
  await searchInput.dispatch("keydown", { key: "Enter" });
  await flush();
  assert.strictEqual(inst.getTabCounts()["全部"].count, 1);
  const cardAmp = inst.container.querySelector(".rlg-item .rlg-item-title");
  assert.ok(cardAmp.innerHTML.includes('<mark class="rlg-mark">&amp;</mark>'), cardAmp.innerHTML);
  assert.ok(cardAmp.innerHTML.includes("&lt;Fast&gt;") && !cardAmp.innerHTML.includes("<Fast>"), cardAmp.innerHTML);

  // Clear search
  await inst.container.querySelector(".rlg-search-clear").dispatch("click");
  await flush();

  // 3. In-page Customize Drawer: open, toggle fields, adjust width/density/font/roleSlots/navStyle
  const toggleBtn = inst.container.querySelector('[data-action="toggle-settings"]');
  const panel = inst.container.querySelector('[data-panel="settings"]');
  assert.ok(panel.classList.contains("is-hidden"));
  await toggleBtn.dispatch("click");
  assert.ok(!panel.classList.contains("is-hidden"));

  // Toggle showRating=false & showZoteroBtn=false -> immediately reflected in DOM
  const ratingToggle = inst.container.querySelector('[data-setting-toggle="showRating"]');
  ratingToggle.checked = false;
  await ratingToggle.dispatch("change");
  await flush();
  assert.strictEqual(inst.container.querySelector(".rlg-pill-star"), null, "Rating badge should be hidden");

  const zotToggle = inst.container.querySelector('[data-setting-toggle="showZoteroBtn"]');
  zotToggle.checked = false;
  await zotToggle.dispatch("change");
  await flush();
  assert.strictEqual(inst.container.querySelector('[data-action="open-zotero"]'), null, "Zotero button should be hidden");

  // Density compact, maxWidth 1680, sidebarWidth 440, readerFontSize 17, roleSlots all, navStyle flat
  const densitySel = inst.container.querySelector('[data-setting="density"]');
  densitySel.value = "compact";
  await densitySel.dispatch("change");
  const maxWSel = inst.container.querySelector('[data-setting="maxWidth"]');
  maxWSel.value = "1680";
  await maxWSel.dispatch("change");
  const swSlider = inst.container.querySelector('[data-setting="sidebarWidth"]');
  swSlider.value = "440";
  await swSlider.dispatch("input");
  const fsSel = inst.container.querySelector('[data-setting="readerFontSize"]');
  fsSel.value = "17";
  await fsSel.dispatch("change");
  const roleSlotsSel = inst.container.querySelector('[data-setting="roleSlots"]');
  roleSlotsSel.value = "all";
  await roleSlotsSel.dispatch("change");
  const navStyleSel = inst.container.querySelector('[data-setting="navStyle"]');
  navStyleSel.value = "flat";
  await navStyleSel.dispatch("change");
  await flush();

  const wrap = inst.container.querySelector(".rlg-wrap");
  assert.ok(wrap.classList.contains("is-compact"));
  assert.strictEqual(wrap.style.getPropertyValue("--rlg-console-max-w"), "min(1680px, 100%)");
  assert.strictEqual(inst.previewView.style.getPropertyValue("--rlg-console-max-w"), "min(1680px, 100%)");
  assert.strictEqual(wrap.style.getPropertyValue("--rlg-sidebar-col"), "440px");
  assert.strictEqual(wrap.style.getPropertyValue("--rlg-reader-fs"), "17px");
  assert.strictEqual(inst.container.querySelectorAll(".rlg-role-tab").length, 5);
  assert.strictEqual(inst.container.querySelector(".rlg-domain-hd"), null, "navStyle=flat must hide domain tree headers");

  // 4. Reload persistence via localStorage
  const inst2 = await runConsoleInstance(cfg.flatVault, { storage: sharedStorage, vaultName: "FlatTestVault" });
  const wrap2 = inst2.container.querySelector(".rlg-wrap");
  assert.ok(wrap2.classList.contains("is-compact"), "Persisted density must survive reload");
  assert.strictEqual(wrap2.style.getPropertyValue("--rlg-sidebar-col"), "440px");
  assert.strictEqual(wrap2.style.getPropertyValue("--rlg-console-max-w"), "min(1680px, 100%)");
  assert.strictEqual(inst2.container.querySelector(".rlg-pill-star"), null, "Persisted showRating=false must survive reload");
  assert.strictEqual(inst2.container.querySelectorAll(".rlg-role-tab").length, 5);

  // 5. Live Custom Folders re-indexing without reload
  const notesDirInp = inst2.container.querySelector('[data-setting-dir="notesDir"]');
  notesDirInp.value = "AltNotes";
  await inst2.container.querySelector('[data-setting-action="apply-dirs"]').dispatch("click");
  await flush();
  assert.strictEqual(inst2.getTabCounts()["全部"].count, 1, "Custom folder live re-index must find AltNotes paper");

  // 6. Reset Defaults restores all preferences & default directories
  await inst2.container.querySelector('[data-setting-action="reset-prefs"]').dispatch("click");
  await flush();
  assert.ok(!wrap2.classList.contains("is-compact"));
  assert.strictEqual(wrap2.style.getPropertyValue("--rlg-sidebar-col"), "");
  assert.ok(inst2.container.querySelector(".rlg-pill-star"), "Reset must restore rating badge");
  assert.strictEqual(inst2.container.querySelectorAll(".rlg-role-tab").length, 3);
  assert.strictEqual(inst2.getTabCounts()["全部"].count, 2);

  // 7. ResizeObserver cleanup works
  for (const c of inst2.cleanups) c();
  assert.strictEqual(inst2.getDisconnected(), 1);

  console.log(JSON.stringify({ status: "ok", checks: "all_passed" }));
})().catch(err => {
  console.error(err);
  process.exit(1);
});
'''


def test_14_optional_paper_console() -> None:
    import shutil

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        console_md = REPO_ROOT / "extras/paper-console/Paper_Console.md"
        console_readme = REPO_ROOT / "extras/paper-console/README.md"
        assert console_md.is_file() and console_readme.is_file()
        console_text = console_md.read_text(encoding="utf-8")
        assert "rlg-paper-console-wide" in console_text
        assert "data-action" in console_text and "toggle-settings" in console_text
        m_js = re.search(r"```dataviewjs\r?\n([\s\S]*?)\r?\n```", console_text)
        assert m_js, "Paper_Console.md missing dataviewjs code block"
        console_js = m_js.group(1)

        # Build flat test vault and verify native zero-plugin Paper_Dashboard.base upgrades & guide pointers
        vault = init_test_vault(tmp_path, "ConsoleVault")
        base_text = (vault / "00_Dashboard/Paper_Dashboard.base").read_text(encoding="utf-8")
        idx_v1 = base_text.find("name: All Papers (Brief & Citations)")
        idx_v2 = base_text.find("name: Deep Notes & Peer Review")
        idx_v3 = base_text.find("name: Advisor Q&A Prep")
        assert 0 < idx_v1 < idx_v2 < idx_v3, "Paper_Dashboard.base must keep 4-view order with Brief first"
        v1_block = base_text[idx_v1:idx_v2]
        v2_block = base_text[idx_v2:idx_v3]
        for col in ("- title", "- reading_priority", "- pdf_file", "- zotero_key", "- zotero_uri", "- date_read"):
            assert col in v1_block, f"View 1 missing column {col}"
            assert col in v2_block, f"View 2 missing column {col}"
        welcome_text = (vault / "00_Dashboard/Welcome_Home.md").read_text(encoding="utf-8")
        papers_readme = (vault / "01_AI_Papers/README_论文阅读库指南.md").read_text(encoding="utf-8")
        assert "extras/paper-console/Paper_Console.md" in welcome_text and "Paper_Dashboard.base" in welcome_text
        assert "extras/paper-console/Paper_Console.md" in papers_readme and "Paper_Dashboard.base" in papers_readme
        vs_fresh = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        assert vs_fresh["health_lint"]["yaml_warning_count"] == 0, vs_fresh["health_lint"]
        assert vs_fresh["health_lint"]["broken_wikilink_count"] == 0, vs_fresh["health_lint"]

        # Place optional Paper_Console.md in 00_Dashboard/ -> vault-status MUST stay 100% clean
        shutil.copy2(console_md, vault / "00_Dashboard/Paper_Console.md")

        f1_notes = tmp_path / "f1_notes.md"
        f1_notes.write_text(
            "---\ntitle: \"MPC & RL <Fast>\"\npaper_id: \"2025-Flat-Deep\"\ndoc_role: \"notes\"\n"
            "arxiv_id: \"2501.00001\"\nzotero_key: \"CONSKEY1\"\ninput_scope: \"full-text\"\n"
            "year: 2025\ndomain: \"[[Agents]]\"\nreading_priority: \"A\"\nstatus: \"deep-read\"\n"
            "rating: 5\ndate_read: 2026-12-01\n---\n# Flat1\n",
            encoding="utf-8",
        )
        f1_qa = tmp_path / "f1_qa.md"
        f1_qa.write_text(
            "---\ntitle: \"MPC & RL <Fast> — 导师核心质询与组会答辩\"\npaper_id: \"2025-Flat-Deep\"\n"
            "doc_role: \"advisor-qa\"\narxiv_id: \"2501.00001\"\nzotero_key: \"CONSKEY1\"\n"
            "input_scope: \"full-text\"\nyear: 2025\ndomain: \"[[Agents]]\"\n"
            "status: \"prep\"\ndate_read: 2026-12-01\n---\n# QA1\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(f1_notes), "--stem", "2025-Flat-Deep", "--domain", "Agents",
        ])
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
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
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "brief", "--file", str(f2_brief), "--stem", "2024-Flat-Skim", "--domain", "Agents",
        ])

        # Also create an AltNotes paper to verify live custom-directory re-indexing inside Customize Drawer
        alt_dir = vault / "AltNotes/2026-Custom-Dir"
        alt_dir.mkdir(parents=True)
        (alt_dir / "2026-Custom-Dir_Brief.md").write_text(
            "---\ntitle: \"Custom Dir Paper\"\npaper_id: \"2026-Custom-Dir\"\ndoc_role: \"brief\"\n"
            "input_scope: \"full-text\"\nyear: 2026\ndomain: \"[[CustomDom]]\"\nstatus: \"skimmed\"\n"
            "date_read: 2026-12-02\n---\n# Alt\n",
            encoding="utf-8",
        )

        # Verify vault-status stays clean with Paper_Console.md installed in 00_Dashboard/
        vs = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        assert vs["health_lint"]["yaml_warning_count"] == 0, vs["health_lint"]
        assert vs["health_lint"]["broken_wikilink_count"] == 0, vs["health_lint"]

        node_exe = shutil.which("node")
        if not node_exe:
            return

        syntax_js = tmp_path / "console_syntax_check.js"
        syntax_js.write_text(f"async function __rlgSyntaxCheck() {{\n{console_js}\n}}\n", encoding="utf-8")
        run_ok([node_exe, "--check", str(syntax_js)])

        extracted_js = tmp_path / "paper_console_extracted.js"
        extracted_js.write_text(console_js, encoding="utf-8")
        harness_js = tmp_path / "test_console_harness.js"
        harness_js.write_text(_build_console_node_harness(), encoding="utf-8")
        harness_cfg = tmp_path / "harness_cfg.json"
        harness_cfg.write_text(
            json.dumps({"consoleJsPath": str(extracted_js), "flatVault": str(vault)}),
            encoding="utf-8",
        )
        node_res = run_json_cmd([node_exe, str(harness_js), str(harness_cfg)])
        assert node_res["status"] == "ok", node_res


def _build_departure_node_harness() -> str:
    return r'''
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const jsSrc = fs.readFileSync(cfg.homeJsPath, "utf8");
const vaultRoot = cfg.vaultDir;

class MiniNode {
  constructor(tag) {
    this.tagName = String(tag || "DIV").toUpperCase();
    this.children = [];
    this.parent = null;
    this.className = "";
    this.textContent = "";
    this.innerHTML = "";
    this.value = "";
    this.disabled = false;
    this.attrs = {};
    this.listeners = {};
    this.isConnected = true;
    this.clientHeight = 760;
    this.scrollHeight = 80;
    this.style = {
      _vars: {},
      setProperty(k, v) { this._vars[k] = v; },
    };
    this.classList = {
      _set: new Set(),
      add: (...cs) => cs.forEach(c => this.classList._set.add(c)),
      remove: (...cs) => cs.forEach(c => this.classList._set.delete(c)),
      toggle: (c, force) => {
        if (force === undefined) {
          if (this.classList._set.has(c)) this.classList._set.delete(c);
          else this.classList._set.add(c);
        } else if (force) this.classList._set.add(c);
        else this.classList._set.delete(c);
      },
      contains: (c) => this.classList._set.has(c),
    };
  }
  empty() { this.children = []; this.textContent = ""; this.innerHTML = ""; return this; }
  createEl(tag, opts = {}) {
    const el = new MiniNode(tag);
    el.parent = this;
    if (opts.cls) {
      el.className = opts.cls;
      String(opts.cls).split(/\s+/).filter(Boolean).forEach(c => el.classList.add(c));
    }
    if (opts.text !== undefined) el.textContent = String(opts.text);
    if (opts.attr) Object.assign(el.attrs, opts.attr);
    this.children.push(el);
    return el;
  }
  createDiv(opts) { return this.createEl("div", opts); }
  createSpan(opts) { return this.createEl("span", opts); }
  insertBefore(node) { this.children.unshift(node); return node; }
  addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); }
  removeEventListener() {}
  focus() {}
  contains(t) {
    if (t === this) return true;
    return this.children.some(c => c && typeof c.contains === "function" && c.contains(t));
  }
  closest() { return null; }
  getBoundingClientRect() { return { left: 0, top: 0, width: 1280, height: 760 }; }
  getContext() {
    let drawCalls = 0;
    this._drawCalls = () => drawCalls;
    return {
      save() {}, restore() {}, translate() {}, rotate() {}, scale() {}, setTransform() {},
      beginPath() {}, closePath() {}, moveTo() {}, lineTo() {},
      quadraticCurveTo() {}, bezierCurveTo() {}, arc() {}, ellipse() {}, roundRect() {},
      clip() {}, clearRect() {},
      fill() { drawCalls++; },
      stroke() { drawCalls++; },
      fillRect() { drawCalls++; },
      fillText() { drawCalls++; },
      createLinearGradient() { return { addColorStop() {} }; },
      createRadialGradient() { return { addColorStop() {} }; },
    };
  }
  findAll(pred, out = []) {
    if (pred(this)) out.push(this);
    for (const ch of this.children) {
      if (ch && typeof ch.findAll === "function") ch.findAll(pred, out);
    }
    return out;
  }
  async click() {
    for (const fn of (this.listeners.click || [])) {
      await fn({ target: this, metaKey: false, ctrlKey: false, preventDefault() {} });
    }
  }
}

global.document = {
  hidden: false,
  body: { classList: { contains: () => false } },
  createTextNode: (t) => ({ textContent: t }),
  addEventListener() {},
  removeEventListener() {},
};
global.window = { devicePixelRatio: 1, innerHeight: 760, addEventListener() {}, removeEventListener() {} };
const store = {};
global.localStorage = {
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => { store[k] = String(v); },
};

const openedLinks = [];
const wsHandlers = {};
let offrefCalls = 0;
const registeredCleanups = [];
const mockLeaf = {
  pinned: false,
  view: { file: { path: "00_Dashboard/Departure_Home.md" }, containerEl: { contains: () => true } },
  _vs: { type: "markdown", pinned: false, state: { file: "00_Dashboard/Departure_Home.md", mode: "source", source: false } },
  setPinned(v) { this.pinned = Boolean(v); this._vs.pinned = Boolean(v); },
  getViewState() { return this._vs; },
  async setViewState(next) { this._vs = next; this.pinned = Boolean(next.pinned); },
};
const mockApp = {
  vault: {
    getName: () => "TestDepartureVault",
    getAbstractFileByPath(rel) {
      return fs.existsSync(path.join(vaultRoot, rel)) ? { path: rel } : null;
    },
    async createFolder(rel) {
      fs.mkdirSync(path.join(vaultRoot, rel), { recursive: true });
    },
    async create(rel, content) {
      const full = path.join(vaultRoot, rel);
      fs.mkdirSync(path.dirname(full), { recursive: true });
      fs.writeFileSync(full, content, "utf8");
      return { path: rel };
    },
  },
  workspace: {
    openLinkText(p) { openedLinks.push(p); },
    getLeavesOfType(t) { return t === "markdown" ? [mockLeaf] : []; },
    on(ev, fn) {
      const ref = { ev, fn };
      (wsHandlers[ev] ||= []).push(fn);
      return ref;
    },
    offref() { offrefCalls++; },
  },
};

const root = new MiniNode("div");
let extraPaperMode = false;
const dv = {
  app: mockApp,
  container: root,
  component: { register(fn) { registeredCleanups.push(fn); } },
  current: () => ({ file: { path: "00_Dashboard/Departure_Home.md" } }),
  page: (p) => (p.includes("Research_Memory") ? { status: "active", target_field: "Space Robotics" } : null),
  pages: (q) => ({
    array: () => {
      if (q.includes("01_AI_Papers/Notes")) {
        const list = [{
          doc_role: "notes",
          title: "SpaceMind Control",
          file: { path: "01_AI_Papers/Notes/2026-Wu-SpaceMind/2026-Wu-SpaceMind_Notes.md", folder: "01_AI_Papers/Notes/2026-Wu-SpaceMind", name: "2026-Wu-SpaceMind_Notes" },
        }];
        if (extraPaperMode) {
          list.push({
            doc_role: "brief",
            title: "Second Paper",
            file: { path: "01_AI_Papers/Notes/2026-Lin-Second/2026-Lin-Second_Brief.md", folder: "01_AI_Papers/Notes/2026-Lin-Second", name: "2026-Lin-Second_Brief" },
          });
        }
        return list;
      }
      return [];
    },
  }),
};

(async () => {
  const fn = new Function("dv", "app", `return (async () => {\n${jsSrc}\n})();`);
  await fn(dv, mockApp);

  const canvas = root.findAll(n => n.tagName === "CANVAS")[0];
  assert(canvas && canvas._drawCalls() > 120, "Scene canvas must render scenic landscape and all 8 animals");
  assert.strictEqual(mockLeaf.pinned, true, "Launchpad should auto-pin its tab on mount");
  assert.strictEqual(mockLeaf._vs.state.mode, "preview", "Live Preview should auto-switch to Reading View");

  // Cycle scene, palette, grid, pin & pause controls
  const sceneBtn = root.findAll(n => n.attrs["data-action"] === "cycle-scene")[0];
  const palBtn = root.findAll(n => n.attrs["data-action"] === "cycle-palette")[0];
  const gridBtn = root.findAll(n => n.attrs["data-action"] === "toggle-grid")[0];
  const pinBtn = root.findAll(n => n.attrs["data-action"] === "toggle-pin")[0];
  const pauseBtn = root.findAll(n => n.attrs["data-action"] === "toggle-pause")[0];
  assert(sceneBtn && sceneBtn.textContent.includes("山海营地"), "Scene button should default to 山海营地");
  await sceneBtn.click();
  assert(sceneBtn.textContent.includes("海边咖啡馆"), "Scene button should cycle to 海边咖啡馆");
  await sceneBtn.click();
  assert(sceneBtn.textContent.includes("科研实验室"), "Scene button should cycle to 科研实验室");
  await sceneBtn.click();
  assert(sceneBtn.textContent.includes("静谧书房"), "Scene button should cycle to 静谧书房");
  await sceneBtn.click();
  assert(sceneBtn.textContent.includes("山海营地"), "Scene button should wrap back to 山海营地");
  assert(pinBtn.textContent.includes("已固定"), "Pin button should show pinned state");
  await pinBtn.click();
  assert.strictEqual(mockLeaf.pinned, false, "Clicking pin button should unpin leaf");
  await pinBtn.click();
  assert.strictEqual(mockLeaf.pinned, true, "Clicking pin button again should re-pin leaf");
  await palBtn.click();
  assert(palBtn.textContent.includes("山海青"), "Palette button should cycle to 山海青");
  await gridBtn.click();
  assert(gridBtn.textContent.includes("疏格"), "Grid toggle should switch to 疏格");
  await pauseBtn.click();
  assert(pauseBtn.textContent.includes("继续动画"), "Pause toggle should switch label");

  // Link an existing paper & save a quick idea with quotes
  const linkBtn = root.findAll(n => n.attrs["data-action"] === "toggle-picker")[0];
  await linkBtn.click();
  const pickerItems = root.findAll(n => n.classList.contains("rlg-dh-picker-item"));
  assert(pickerItems.length === 1, "Picker should list existing paper note");
  await pickerItems[0].click();

  const ta = root.findAll(n => n.tagName === "TEXTAREA")[0];
  const saveBtn = root.findAll(n => n.attrs["data-action"] === "save-idea")[0];
  ta.value = '把 "CBF" 安全层下沉到内环\n需要做一个 2 天 Toy 验证';
  await saveBtn.click();
  assert.strictEqual(ta.value, "", "Textarea should clear after save");

  // Save duplicate title -> must auto-increment suffix and never overwrite
  ta.value = '把 "CBF" 安全层下沉到内环';
  await saveBtn.click();

  // Clicking 长文写作 with empty textarea must create clean "随手长文灵感" note & open it
  const longBtn = root.findAll(n => n.attrs["data-action"] === "long-write")[0];
  await longBtn.click();
  assert(openedLinks.some(p => p.includes("随手长文灵感")), "Long-write should open newly created note");

  const inboxFiles = fs.readdirSync(path.join(vaultRoot, "02_My_Ideas/Inbox")).filter(f => f.endsWith(".md"));
  assert.strictEqual(inboxFiles.length, 3, "Should create 2 quick ideas + 1 blank long-write note without overwrite");
  const longFile = inboxFiles.find(f => f.includes("随手长文灵感"));
  const longText = fs.readFileSync(path.join(vaultRoot, "02_My_Ideas/Inbox", longFile), "utf8");
  assert(longText.includes('title: "随手长文灵感"'), "Blank long-write must use clean title");

  // Re-focusing pinned tab must refresh live vault counts
  extraPaperMode = true;
  for (const fn of (wsHandlers["active-leaf-change"] || [])) fn(mockLeaf);
  const footSpan = root.findAll(n => n.classList.contains("rlg-dh-card-foot"))[0].children[0];
  assert(footSpan.textContent.includes("论文 2"), "Refocusing pinned tab must refresh live paper count");

  // Deterministic teardown via dv.component.register(cleanup)
  assert.strictEqual(registeredCleanups.length, 1, "Must register cleanup with dv.component");
  registeredCleanups[0]();
  assert(offrefCalls >= 2, "Cleanup must unregister workspace event listeners");

  console.log(JSON.stringify({ status: "ok", drawCalls: canvas._drawCalls(), inboxFiles }));
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
'''


def test_15_optional_departure_home() -> None:
    import shutil

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        home_md = REPO_ROOT / "extras/departure-home/Departure_Home.md"
        home_readme = REPO_ROOT / "extras/departure-home/README.md"
        assert home_md.is_file() and home_readme.is_file()

        home_text = home_md.read_text(encoding="utf-8")
        readme_text = home_readme.read_text(encoding="utf-8")
        assert "rlg-departure-home" in home_text
        for animal_id in ("sloth", "bird", "leopard", "bear", "fox", "rabbit", "goose", "whale"):
            assert f'id: "{animal_id}"' in home_text, f"Missing companion animal {animal_id}"
        for animal_name in ("悠悠懒", "呆呆鸟", "闪闪豹", "敦敦熊", "忽忽狐", "颠颠兔", "喔喔鹅", "懵懵鲸"):
            assert animal_name in home_text and animal_name in readme_text, f"Missing animal name {animal_name}"

        m_js = re.search(r"```dataviewjs\r?\n([\s\S]*?)\r?\n```", home_text)
        assert m_js, "Departure_Home.md missing dataviewjs code block"
        home_js = m_js.group(1)

        vault = init_test_vault(tmp_path, "DepartureVault")
        welcome_text = (vault / "00_Dashboard/Welcome_Home.md").read_text(encoding="utf-8")
        assert "extras/departure-home/Departure_Home.md" in welcome_text
        shutil.copy2(home_md, vault / "00_Dashboard/Departure_Home.md")

        # Add one paper note so inspired_by wikilink resolves cleanly in vault-status
        p_note = tmp_path / "p_note.md"
        p_note.write_text(
            "---\ntitle: \"SpaceMind Control\"\npaper_id: \"2026-Wu-SpaceMind\"\ndoc_role: \"notes\"\n"
            "arxiv_id: \"2604.14399\"\ninput_scope: \"full-text\"\nyear: 2026\n"
            "domain: \"[[Space-Robotics]]\"\nstatus: \"deep-read\"\ndate_read: 2026-12-10\n---\n# SpaceMind\n",
            encoding="utf-8",
        )
        run_json_cmd([
            PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "--no-style-lint",
            "save-doc", "--role", "notes", "--file", str(p_note), "--stem", "2026-Wu-SpaceMind", "--domain", "Space-Robotics",
        ])

        node_exe = shutil.which("node")
        if node_exe:
            syntax_js = tmp_path / "departure_syntax_check.js"
            syntax_js.write_text(f"async function __rlgDepartureCheck() {{\n{home_js}\n}}\n", encoding="utf-8")
            run_ok([node_exe, "--check", str(syntax_js)])

            extracted_js = tmp_path / "departure_extracted.js"
            extracted_js.write_text(home_js, encoding="utf-8")
            harness_js = tmp_path / "test_departure_harness.js"
            harness_js.write_text(_build_departure_node_harness(), encoding="utf-8")
            harness_cfg = tmp_path / "departure_cfg.json"
            harness_cfg.write_text(
                json.dumps({"homeJsPath": str(extracted_js), "vaultDir": str(vault)}),
                encoding="utf-8",
            )
            node_res = run_json_cmd([node_exe, str(harness_js), str(harness_cfg)])
            assert node_res["status"] == "ok", node_res
            assert len(node_res["inboxFiles"]) == 3, node_res

        # Verify vault-status stays 100% clean with Departure_Home.md + newly saved Inbox notes
        vs = run_json_cmd([PY, "scripts/save_to_obsidian.py", "--vault", str(vault), "vault-status"])
        assert vs["health_lint"]["yaml_warning_count"] == 0, vs["health_lint"]
        assert vs["health_lint"]["broken_wikilink_count"] == 0, vs["health_lint"]

        # Verify init_obsidian_vault.py --with-extras (custom folder patching, offline Dataview merge & pinned workspace)
        fake_dv_src = tmp_path / "fake_dataview_release"
        fake_dv_src.mkdir()
        (fake_dv_src / "main.js").write_text("/* dataview stub */\n", encoding="utf-8")
        (fake_dv_src / "manifest.json").write_text('{"id":"dataview","version":"0.5.68"}\n', encoding="utf-8")
        (fake_dv_src / "styles.css").write_text("/* dv */\n", encoding="utf-8")

        custom_vault = tmp_path / "CustomExtrasVault"
        custom_cfg = tmp_path / "custom_extras.config.json"
        custom_cfg.write_text(
            json.dumps({
                "vault_path": str(custom_vault),
                "folders": {
                    "dashboard": "Research/Hub",
                    "ai_notes": "Research/Papers/Notes",
                    "ai_domains": "Research/Papers/Domains",
                    "ai_concepts": "Research/Papers/Concepts",
                    "idea_inbox": "Research/Ideas/Inbox",
                    "idea_sparks": "Research/Ideas/Sparks",
                    "idea_questions": "Research/Ideas/Questions",
                    "daily_logs": "Research/Logs",
                    "templates": "Research/Templates",
                },
            }),
            encoding="utf-8",
        )
        init_res = run_json_cmd([
            PY, "scripts/init_obsidian_vault.py",
            "--config-file", str(custom_cfg),
            "--with-extras",
            "--dataview-source-dir", str(fake_dv_src),
        ])
        assert init_res["extras"]["dataview"]["status"] == "installed-local", init_res
        assert init_res["extras"]["workspace"] == "seeded-pinned", init_res

        installed_dep = (custom_vault / "Research/Hub/Departure_Home.md").read_text(encoding="utf-8")
        installed_con = (custom_vault / "Research/Hub/Paper_Console.md").read_text(encoding="utf-8")
        assert 'const DASHBOARD_DIR = "Research/Hub";' in installed_dep
        assert 'const IDEA_INBOX_DIR = "Research/Ideas/Inbox";' in installed_dep
        assert 'const NOTES_DIR = "Research/Papers/Notes";' in installed_con
        assert 'const CONCEPTS_DIR = "Research/Papers/Concepts";' in installed_con

        cp_list = json.loads((custom_vault / ".obsidian/community-plugins.json").read_text(encoding="utf-8"))
        assert "dataview" in cp_list, cp_list
        dv_cfg = json.loads((custom_vault / ".obsidian/plugins/dataview/data.json").read_text(encoding="utf-8"))
        assert dv_cfg["enableDataviewJs"] is True, dv_cfg
        ws_seeded = json.loads((custom_vault / ".obsidian/workspace.json").read_text(encoding="utf-8"))
        ws_leaf = ws_seeded["main"]["children"][0]["children"][0]["state"]
        assert ws_leaf["pinned"] is True and ws_leaf["state"]["file"] == "Research/Hub/Departure_Home.md"
        assert ws_leaf["state"]["mode"] == "preview"

        # Non-destructive merge check: existing plugin, custom Dataview setting & existing workspace MUST survive
        (custom_vault / ".obsidian/community-plugins.json").write_text('["obsidian-git"]\n', encoding="utf-8")
        (custom_vault / ".obsidian/plugins/dataview/data.json").write_text('{"refreshInterval": 5000}\n', encoding="utf-8")
        (custom_vault / ".obsidian/workspace.json").write_text('{"sentinel": true}\n', encoding="utf-8")
        init_res2 = run_json_cmd([
            PY, "scripts/init_obsidian_vault.py",
            "--config-file", str(custom_cfg),
            "--with-extras",
            "--dataview-source-dir", str(fake_dv_src),
        ])
        assert init_res2["extras"]["dataview"]["status"] == "already-installed", init_res2
        assert init_res2["extras"]["workspace"] == "preserved-existing", init_res2
        cp_merged = json.loads((custom_vault / ".obsidian/community-plugins.json").read_text(encoding="utf-8"))
        assert cp_merged == ["obsidian-git", "dataview"], cp_merged
        dv_merged = json.loads((custom_vault / ".obsidian/plugins/dataview/data.json").read_text(encoding="utf-8"))
        assert dv_merged["refreshInterval"] == 5000 and dv_merged["enableDataviewJs"] is True
        assert json.loads((custom_vault / ".obsidian/workspace.json").read_text(encoding="utf-8")) == {"sentinel": True}

        # --no-dataview mode skips .obsidian/plugins/dataview cleanly
        nodv_vault = tmp_path / "NoDvVault"
        nodv_res = run_json_cmd([
            PY, "scripts/init_obsidian_vault.py",
            "--vault", str(nodv_vault),
            "--with-departure-home",
            "--no-dataview",
        ])
        assert nodv_res["extras"]["dataview"]["status"] == "skipped-by-flag", nodv_res
        assert (nodv_vault / "00_Dashboard/Departure_Home.md").is_file()
        assert not (nodv_vault / ".obsidian/plugins/dataview").exists()



# ---------------------------------------------------------------------------
# Group 16: Stage 1R Weekly Radar (Papers + News + Dedup + Dual Renderer)
# ---------------------------------------------------------------------------

def test_16_weekly_radar_offline() -> None:
    import contextlib
    import email.message
    import html as html_mod
    import io
    import shutil
    import urllib.error
    import urllib.request

    import fetch_news as fn_mod
    import install as inst_mod
    import radar_brief as rb_mod
    import save_to_obsidian as sto_mod
    import search_papers as sp_mod

    def _run_cli(args: list[str], *, expect_ok: bool = True, extra_env: dict[str, str | None] | None = None) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("RESEARCH_LETS_GO_RADAR_CONFIG", None)
        env.pop("RESEARCH_LETS_GO_VAULT", None)
        if extra_env:
            for k, v in extra_env.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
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
            assert proc.returncode == 0, f"Expected rc=0, got {proc.returncode}\nCMD: {args}\nOUT:\n{proc.stdout}\nERR:\n{proc.stderr}"
        else:
            assert proc.returncode != 0, f"Expected rc!=0, succeeded\nCMD: {args}\nOUT:\n{proc.stdout}"
        return proc

    def _headers(pairs: dict[str, str]) -> email.message.Message:
        msg = email.message.Message()
        for k, v in pairs.items():
            msg[k] = v
        return msg

    # 1. Privacy / installer hygiene (incl. --mode copy in an isolated temp dir)
    assert "radar.config.local.json" in inst_mod.COPY_IGNORE_NAMES
    example_cfg = json.loads((REPO_ROOT / "radar.config.example.json").read_text(encoding="utf-8"))
    assert "default_profile" in example_cfg and example_cfg["default_profile"] in example_cfg["profiles"]
    assert example_cfg["profiles"][example_cfg["default_profile"]].get("venue_issns") == []
    assert example_cfg["profiles"][example_cfg["default_profile"]].get("pillar_default")
    assert (REPO_ROOT / "references" / "weekly-radar.md").exists()

    chk_env = run_json_cmd([PY, "scripts/install.py", "--check-env", "--json"])
    assert "radar_config_exists" in chk_env and isinstance(chk_env["radar_config_exists"], bool)

    with tempfile.TemporaryDirectory() as copy_tmp:
        ct = pathlib.Path(copy_tmp)
        fake_src = ct / "src_skill"
        fake_src.mkdir()
        (fake_src / "SKILL.md").write_text("---\nname: research-lets-go\n---\n", encoding="utf-8")
        (fake_src / "radar.config.local.json").write_text('{"secret": true}\n', encoding="utf-8")
        (fake_src / "obsidian.config.local.json").write_text('{"vault_path": "X"}\n', encoding="utf-8")
        dest_parent = ct / "dest"
        orig_skill_dir = inst_mod.SKILL_DIR
        try:
            inst_mod.SKILL_DIR = fake_src
            res_copy = inst_mod.link_skill_dir(dest_parent, "tmp-copy", mode="copy", force=True)
            assert res_copy["status"] == "copied", res_copy
        finally:
            inst_mod.SKILL_DIR = orig_skill_dir
        copied_root = dest_parent / inst_mod.SKILL_NAME
        assert (copied_root / "SKILL.md").exists()
        assert not (copied_root / "radar.config.local.json").exists()
        assert not (copied_root / "obsidian.config.local.json").exists()

    # 2. search_papers.py: unit helpers, date overrides, scan-venues, Crossref updated-by/update-to, DataCite, --config
    assert sp_mod.normalize_issn("07315090") == "0731-5090"
    assert sp_mod.normalize_issn("1234-567x") == "1234-567X"
    assert sp_mod.normalize_issn("ISSN 0018-9251") == "0018-9251"
    assert sp_mod.normalize_issn("bad-issn") == ""
    assert sp_mod.normalize_issn("0731-5090-1") == ""
    assert sp_mod.normalize_issn("０７３１-５０９０") == ""

    assert sp_mod._is_rate_limit_error(urllib.error.HTTPError("https://x", 429, "Too Many", {}, None)) is True
    assert sp_mod._is_rate_limit_error(urllib.error.HTTPError("https://x", 404, "Page 429", {}, None)) is False
    assert sp_mod._is_rate_limit_error(RuntimeError("HTTP 429 rate limit exceeded")) is True
    assert sp_mod._is_rate_limit_error(RuntimeError("paper id 14290 not found")) is False

    f_d, t_d = sp_mod.resolve_date_window(days=14, today=dt.date(2026, 12, 17))
    assert (f_d, t_d) == ("2026-12-03", None), (f_d, t_d)
    assert sp_mod.resolve_date_window(to_date="2026-12-10", days=7) == ("2026-12-03", "2026-12-10")
    for bad_kw in (
        {"from_date": "2026-02-30"},
        {"days": 10**9},
        {"days": 0},
        {"days": True},
        {"from_date": "2026-12-20", "to_date": "2026-12-01"},
    ):
        try:
            sp_mod.resolve_date_window(**bad_kw)
            raise AssertionError(f"Expected ValueError for {bad_kw}")
        except ValueError:
            pass

    assert sp_mod._parse_delimited_list(["cs.OR|OR Spectrum, cs.RO"]) == ["cs.OR", "OR Spectrum", "cs.RO"]
    assert sp_mod.matches_exclude_venues({"venue": "HAL Open Science", "url": ""}, ["hal"]) is True
    assert sp_mod.matches_exclude_venues({"venue": "Ophthalmology Journal", "url": ""}, ["hal"]) is False
    assert sp_mod.matches_exclude_venues({"venue": "Journal X", "doi": "10.5281/zenodo.99"}, ["zenodo"]) is True

    ax_old_base, _ = sp_mod.normalize_arxiv("10.48550/arXiv.math/0601001v2")
    assert ax_old_base == "math/0601001", ax_old_base

    ranked_recent = sp_mod.rank_records(
        [
            {"title": "Older High Cite", "year": 2026, "publication_date": "2026-02-01", "citation_count": 500, "primary_source": "openalex", "best_rank": 1},
            {"title": "Newer Zero Cite", "year": 2026, "publication_date": "2026-12-15", "citation_count": 0, "primary_source": "openalex", "best_rank": 5},
        ],
        sort="recent",
    )
    assert ranked_recent[0]["title"] == "Newer Zero Cite", ranked_recent

    merged_rec = sp_mod.merge_duplicate_records(
        {"title": "M", "year": 2026, "publication_date": "2026", "updated_date": "2026-12-01", "scanned_issn": "0731-5090", "primary_source": "openalex", "verified_by": ["openalex"], "angles": []},
        {"title": "M", "year": 2026, "publication_date": "2026-12-10", "updated_date": "2026-12-14", "scanned_issn": "0018-9251", "primary_source": "arxiv", "verified_by": ["arxiv"], "angles": []},
    )
    assert merged_rec["publication_date"] == "2026-12-10"
    assert merged_rec["updated_date"] == "2026-12-14"
    assert set(merged_rec.get("scanned_issns") or []) == {"0731-5090", "0018-9251"}

    captured_sp_urls: list[str] = []
    orig_sp_get = sp_mod.http_get_bytes

    sample_arxiv_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2612.01001v1</id>
        <published>2026-12-10T12:00:00Z</published>
        <updated>2026-12-12T08:00:00Z</updated>
        <title>Recent Modular Planning Framework</title>
        <summary>Abstract text here.</summary>
        <author><name>Alice Smith</name></author>
        <arxiv:journal_ref>IEEE Robotics Letters 2026</arxiv:journal_ref>
        <arxiv:primary_category term="cs.RO"/>
      </entry>
      <entry>
        <id>http://arxiv.org/abs/2612.01002v1</id>
        <published>2026-12-11T09:00:00Z</published>
        <title>Under Review Preprint Paper</title>
        <summary>Abstract.</summary>
        <author><name>Cara Wu</name></author>
        <arxiv:journal_ref>Submitted to ICRA 2027</arxiv:journal_ref>
        <arxiv:primary_category term="cs.RO"/>
      </entry>
      <entry>
        <id>http://arxiv.org/abs/2512.09999v1</id>
        <published>2025-12-22T00:00:00Z</published>
        <title>Late December 2025 Paper</title>
        <summary>Should pass when from_date overrides from_year=2026.</summary>
        <author><name>Bob Jones</name></author>
        <arxiv:primary_category term="cs.RO"/>
      </entry>
      <entry>
        <id>http://arxiv.org/abs/2501.00002v1</id>
        <published>2025-01-05T00:00:00Z</published>
        <title>Older Paper Outside Window</title>
        <summary>Should be filtered out.</summary>
        <author><name>Bob Jones</name></author>
        <arxiv:primary_category term="cs.RO"/>
      </entry>
    </feed>"""

    def _fake_sp_get(url: str, timeout: int = 15, mailto: str | None = None) -> bytes:
        captured_sp_urls.append(url)
        if "api.openalex.org/works" in url:
            if "9999-9999" in url or "8888-8888" in url:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
            if "Exact+Title+Query" in url or "Exact%20Title%20Query" in url:
                return json.dumps({
                    "results": [
                        {
                            "id": "https://openalex.org/W2",
                            "display_name": "Exact Title Query Benchmark Study Note",
                            "doi": "https://doi.org/10.1000/retracted.sub",
                            "publication_year": 2026,
                            "is_retracted": True,
                            "authorships": [{"author": {"display_name": "Zed"}}],
                        },
                        {
                            "id": "https://openalex.org/W1",
                            "display_name": "Exact Title Query Benchmark Study",
                            "doi": "https://doi.org/10.1000/clean.top",
                            "publication_year": 2026,
                            "is_retracted": False,
                            "authorships": [{"author": {"display_name": "Ada"}}],
                        },
                    ]
                }).encode("utf-8")
            if "Nonexistent" in url:
                return json.dumps({"results": []}).encode("utf-8")
            return json.dumps({
                "results": [
                    {
                        "id": "https://openalex.org/W100",
                        "display_name": "Pre-Assigned Next-Year Journal Paper",
                        "doi": "https://doi.org/10.1000/j.demo.100",
                        "publication_year": 2027,
                        "publication_date": "2027-02-01",
                        "type": "article",
                        "primary_location": {"source": {"display_name": "Journal of Demo Control"}},
                        "authorships": [{"author": {"display_name": "Carol Lee"}}],
                    },
                    {
                        "id": "https://openalex.org/W102",
                        "display_name": "OpenAlex Flagged Retracted Work",
                        "doi": "https://doi.org/10.1000/j.demo.ret",
                        "publication_year": 2026,
                        "publication_date": "2026-12-11",
                        "is_retracted": True,
                        "type": "article",
                        "primary_location": {"source": {"display_name": "Journal of Demo Control"}},
                        "authorships": [{"author": {"display_name": "Eve Park"}}],
                    },
                    {
                        "id": "https://openalex.org/W101",
                        "display_name": "Dataset Upload on Zenodo",
                        "doi": "https://doi.org/10.5281/zenodo.12345",
                        "publication_year": 2026,
                        "publication_date": "2026-12-12",
                        "type": "dataset",
                        "primary_location": {"source": {"display_name": "Zenodo (CERN)"}},
                        "authorships": [{"author": {"display_name": "Dan Kim"}}],
                    },
                ]
            }).encode("utf-8")
        if "api.semanticscholar.org/" in url:
            return json.dumps({
                "data": [
                    {
                        "paperId": "S1",
                        "title": "S2 Late 2025 Hit",
                        "year": 2025,
                        "publicationDate": "2025-12-24",
                        "authors": [{"name": "Lin"}],
                        "venue": "Conf",
                        "externalIds": {"DOI": "10.1000/s2.1"},
                    },
                    {
                        "paperId": "S2",
                        "title": "S2 Too Early Hit",
                        "year": 2025,
                        "publicationDate": "2025-03-01",
                        "authors": [{"name": "Lin"}],
                        "venue": "Conf",
                        "externalIds": {"DOI": "10.1000/s2.old"},
                    },
                ]
            }).encode("utf-8")
        if "export.arxiv.org/api/query" in url:
            if "Nonexistent" in url:
                return b'<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'
            return sample_arxiv_xml
        if "api.datacite.org/dois/" in url:
            if "math%2F0601001" in url or "math%2f0601001" in url:
                return json.dumps({
                    "data": {
                        "attributes": {
                            "titles": [{"title": "Classic Old-Style arXiv Paper"}],
                            "creators": [{"name": "Gauss, C."}],
                            "publicationYear": 2006,
                            "publisher": "arXiv",
                            "types": {"resourceTypeGeneral": "Preprint"},
                        }
                    }
                }).encode("utf-8")
            if "dc-only" in url:
                return json.dumps({
                    "data": {
                        "attributes": {
                            "titles": [{"title": "DataCite Fallback Record"}],
                            "creators": [{"givenName": "Fay", "familyName": "Wu"}],
                            "publicationYear": 2026,
                            "publisher": "DataCiteRepo",
                            "dates": [{"date": "2026-12-09", "dateType": "Issued"}],
                            "types": {"resourceTypeGeneral": "Dataset"},
                        }
                    }
                }).encode("utf-8")
            return json.dumps({
                "data": {
                    "attributes": {
                        "titles": [{"title": "Recent Modular Planning Framework"}],
                        "creators": [{"givenName": "Alice", "familyName": "Smith"}],
                        "publicationYear": 2026,
                        "publisher": "arXiv",
                        "url": "https://arxiv.org/abs/2612.01001",
                        "types": {"resourceTypeGeneral": "Preprint"},
                    }
                }
            }).encode("utf-8")
        if "api.crossref.org/works/10.1000%2F" in url:
            cr_cases = {
                "retracted.1": ("updated-by", "retraction", "Retraction"),
                "removed.1": ("updated-by", "removal", "Removal"),
                "eoc.1": ("updated-by", "expression_of_concern", "Expression of concern"),
                "corrected.1": ("updated-by", "correction", "Correction"),
                "ret-notice.1": ("update-to", "retraction", "Retraction notice"),
                "upd-notice.1": ("update-to", "correction", "Erratum"),
            }
            for suffix, (rel_key, u_type, u_lbl) in cr_cases.items():
                if url.endswith(suffix):
                    return json.dumps({
                        "message": {
                            "title": [f"Study {suffix}"],
                            "DOI": f"10.1000/{suffix}",
                            "author": [{"given": "Eve", "family": "Park"}],
                            "container-title": ["Demo Journal"],
                            "published-online": {"date-parts": [[2026, 12, 5]]},
                            rel_key: [{
                                "type": u_type,
                                "label": u_lbl,
                                "DOI": "10.1000/related.1",
                                "updated": {"date-parts": [[2026, 12, 15]]},
                            }],
                        }
                    }).encode("utf-8")
        if "api.crossref.org/works?" in url:
            return json.dumps({"message": {"items": []}}).encode("utf-8")
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    def _run_verify_cli(argv: list[str]) -> dict[str, Any]:
        buf = io.StringIO()
        v_args = sp_mod.build_parser().parse_args(["verify"] + argv)
        with contextlib.redirect_stdout(buf):
            sp_mod.cmd_verify(v_args)
        return json.loads(buf.getvalue())

    sp_mod.http_get_bytes = _fake_sp_get
    try:
        # OpenAlex per-page cap raised to 200
        captured_sp_urls.clear()
        sp_mod.search_openalex("planning", limit=500, from_date="2026-12-01")
        assert any("per-page=200" in u for u in captured_sp_urls), captured_sp_urls

        # arXiv: from_date overrides from_year, submittedDate pushdown, cat: stripping, is_preprint guard
        captured_sp_urls.clear()
        ax_hits = sp_mod.search_arxiv("", limit=10, from_year=2026, from_date="2025-12-20", to_date="2026-12-15", category="cat:cs.RO")
        assert captured_sp_urls and "submittedDate%3A%5B202512190000" in captured_sp_urls[0], captured_sp_urls
        assert "cat%3Acat%3A" not in captured_sp_urls[0] and "cat%3Acs.RO" in captured_sp_urls[0]
        ax_titles = {h["title"]: h for h in ax_hits}
        assert "Late December 2025 Paper" in ax_titles, ax_titles
        assert "Older Paper Outside Window" not in ax_titles
        assert ax_titles["Under Review Preprint Paper"]["is_preprint"] is True
        assert ax_titles["Recent Modular Planning Framework"]["is_preprint"] is False

        # Semantic Scholar: publicationDateOrYear & from_date overriding from_year
        captured_sp_urls.clear()
        s2_hits = sp_mod.search_semantic_scholar("planning", from_year=2026, from_date="2025-12-20", to_date="2026-01-05")
        assert any("publicationDateOrYear=2025-12-20%3A2026-01-05" in u for u in captured_sp_urls), captured_sp_urls
        assert [h["title"] for h in s2_hits] == ["S2 Late 2025 Hit"], s2_hits
        assert s2_hits[0].get("publication_date") == "2025-12-24"

        # scan_openalex_venues: normalized ISSN/category dedup, delay=0, no to_publication_date, OpenAlex is_retracted
        captured_sp_urls.clear()
        scan = sp_mod.scan_openalex_venues(
            issns=["07315090", "0731-5090", "9999-9999"],
            arxiv_categories=["cs.RO", "cs.RO"],
            from_date="2026-12-03",
            exclude_venues=["zenodo"],
            delay_openalex=0,
            delay_arxiv=0,
        )
        assert scan["venues_scanned"] == ["0731-5090"], scan
        assert scan["arxiv_categories_scanned"] == ["cs.RO"], scan
        assert "openalex:9999-9999" in scan["skipped_rate_limited"], scan
        assert scan["excluded_venue_count"] == 1, scan
        oa_calls = [u for u in captured_sp_urls if "0731-5090" in u]
        assert len(oa_calls) == 1 and "primary_location.source.issn%3A0731-5090" in oa_calls[0]
        assert "from_publication_date%3A2026-12-03" in oa_calls[0]
        assert "to_publication_date" not in oa_calls[0], "Must omit upper cutoff so next-year issues stay visible"
        by_title_scan = {p["title"]: p for p in scan["papers"]}
        assert "Pre-Assigned Next-Year Journal Paper" in by_title_scan
        assert by_title_scan["OpenAlex Flagged Retracted Work"].get("is_retracted") is True
        assert by_title_scan["Recent Modular Planning Framework"].get("journal_ref") == "IEEE Robotics Letters 2026"
        assert by_title_scan["Recent Modular Planning Framework"].get("publication_date") == "2026-12-10"

        # 100% failure -> status == "error"
        scan_err = sp_mod.scan_openalex_venues(issns=["8888-8888"], from_date="2026-12-03", delay_openalex=0, delay_arxiv=0)
        assert scan_err["status"] == "error", scan_err

        # scan-venues --config / --profile in-process (explicit-only, window_days)
        with tempfile.TemporaryDirectory() as sc_tmp:
            sc_cfg = pathlib.Path(sc_tmp) / "radar.json"
            sc_out = pathlib.Path(sc_tmp) / "scan_out.json"
            sc_cfg.write_text(json.dumps({
                "default_profile": "p1",
                "profiles": {
                    "p1": {
                        "venue_issns": ["0731-5090"],
                        "arxiv_categories": ["cs.RO"],
                        "window_days": 10,
                        "exclude_terms": ["Retracted"],
                        "exclude_venues": ["zenodo"],
                    }
                },
            }), encoding="utf-8")
            captured_sp_urls.clear()
            orig_scan_fn = sp_mod.scan_openalex_venues
            try:
                sp_mod.scan_openalex_venues = lambda *a, **kw: orig_scan_fn(*a, **{**kw, "delay_openalex": 0, "delay_arxiv": 0})
                s_buf = io.StringIO()
                s_args = sp_mod.build_parser().parse_args(["scan-venues", "--config", str(sc_cfg), "--profile", "p1", "--out", str(sc_out)])
                with contextlib.redirect_stdout(s_buf):
                    sp_mod.cmd_scan_venues(s_args)
            finally:
                sp_mod.scan_openalex_venues = orig_scan_fn
            s_payload = json.loads(s_buf.getvalue())
            assert s_payload["profile"] == "p1" and s_payload["from_date"], s_payload
            assert sc_out.exists()
            assert "OpenAlex Flagged Retracted Work" not in {p["title"] for p in s_payload["papers"]}

        # Verify arXiv DOI routes to DataCite + arXiv (never Crossref), plus old-style arXiv DOI, --arxiv-id, --no-datacite
        captured_sp_urls.clear()
        v_res = _run_verify_cli(["--doi", "10.48550/arXiv.2612.01001"])
        assert v_res["verdict"] == "VERIFIED"
        assert not any("api.crossref.org" in u for u in captured_sp_urls), captured_sp_urls
        assert any("api.datacite.org" in u for u in captured_sp_urls), captured_sp_urls
        assert any("export.arxiv.org" in u for u in captured_sp_urls), captured_sp_urls

        captured_sp_urls.clear()
        v_old = _run_verify_cli(["--doi", "10.48550/arXiv.math/0601001"])
        assert v_old["verdict"] == "VERIFIED"
        assert any("api.datacite.org" in u and "math%2f0601001" in u.lower() for u in captured_sp_urls), captured_sp_urls

        captured_sp_urls.clear()
        v_ax = _run_verify_cli(["--arxiv-id", "2612.01001", "--no-datacite"])
        assert v_ax["verdict"] == "VERIFIED"
        assert not any("api.datacite.org" in u for u in captured_sp_urls), captured_sp_urls

        # Crossref 404 -> DataCite fallback clears errors["crossref"]
        v_dc = _run_verify_cli(["--doi", "10.1000/dc-only"])
        assert v_dc["verdict"] == "VERIFIED" and "crossref" not in v_dc["errors"], v_dc

        # Crossref updated-by vs update-to semantics + UNVERIFIABLE -> unknown
        expected_cr = [
            ("10.1000/retracted.1", True, "retracted"),
            ("10.1000/removed.1", True, "retracted"),
            ("10.1000/eoc.1", False, "expression_of_concern"),
            ("10.1000/corrected.1", False, "updated"),
            ("10.1000/ret-notice.1", False, "retraction_notice"),
            ("10.1000/upd-notice.1", False, "update_notice"),
        ]
        for doi_val, exp_ret, exp_status in expected_cr:
            cr_res = _run_verify_cli(["--doi", doi_val])
            assert cr_res["is_retracted"] is exp_ret and cr_res["retraction_status"] == exp_status, (doi_val, cr_res)

        v_unk = _run_verify_cli(["--title", "Nonexistent Completely Missing Paper"])
        assert v_unk["verdict"] == "UNVERIFIABLE" and v_unk["retraction_status"] == "unknown", v_unk

        # --title sorting & scoping: clean exact match ranks #1 -> top-level is_retracted False, warning on lower retracted match
        v_title = _run_verify_cli(["--title", "Exact Title Query Benchmark Study"])
        assert v_title["verdict"] == "VERIFIED" and len(v_title["matches"]) == 2, v_title
        assert v_title["matches"][0]["title"] == "Exact Title Query Benchmark Study"
        assert v_title["is_retracted"] is False, v_title
        assert any("retract" in w.lower() for w in v_title["warnings"]), v_title
    finally:
        sp_mod.http_get_bytes = orig_sp_get

    # scan-venues CLI subprocess help & error checks
    _run_cli([PY, "scripts/search_papers.py", "scan-venues", "--help"])
    _run_cli([PY, "scripts/search_papers.py", "scan-venues"], expect_ok=False)
    _run_cli([PY, "scripts/search_papers.py", "scan-venues", "--profile", "p1"], expect_ok=False)
    with tempfile.TemporaryDirectory() as amb_tmp:
        amb_p = pathlib.Path(amb_tmp) / "amb.json"
        amb_p.write_text(json.dumps({"profiles": {"a": {"venue_issns": []}, "b": {"venue_issns": []}}}), encoding="utf-8")
        _run_cli([PY, "scripts/search_papers.py", "scan-venues", "--config", str(amb_p)], expect_ok=False)

    # 3. fetch_news.py: URLs, XML/HTML, Py3.9 dates, dedup chains, 304, redirects, config & CLI
    assert fn_mod.canonicalize_url("HTTPS://Example.ORG:443/post/1/?utm_source=x&a=2&fbclid=y&ref=r&s=1&source=s#top") == "https://example.org/post/1?a=2&ref=r&s=1&source=s"
    assert "xn--bcher-kva.example" in fn_mod.canonicalize_url("https://bücher.example/news")
    for bad_u in ("file:///etc/passwd", "https://example.org/a b", "https://example.org/\x07", "https://example.org:99999/x"):
        assert not fn_mod.is_safe_http_url(bad_u), bad_u

    # Redirect handler rejects ftp:// and https -> http downgrade
    redir = fn_mod._SafeHttpRedirectHandler()
    for orig_u, new_u in (("https://a.example/x", "ftp://a.example/x"), ("https://a.example/x", "http://a.example/x")):
        try:
            redir.redirect_request(urllib.request.Request(orig_u), None, 302, "Found", {}, new_u)
            raise AssertionError(f"Expected redirect block for {orig_u} -> {new_u}")
        except (urllib.error.HTTPError, ValueError):
            pass

    # clean_html_text preserves Vec<T> / 1 < 2 > 0 inside HTML and bare inequalities; strips double-escaped HTML
    cleaned_code = fn_mod.clean_html_text("<p>Generic Vec&lt;T&gt; and 1 &lt; 2 &gt; 0 check</p>")
    assert "Vec<T>" in cleaned_code and "1 < 2 > 0" in cleaned_code, cleaned_code
    assert fn_mod.clean_html_text("Check 1 &lt; 2 &gt; 0") == "Check 1 < 2 > 0"
    assert fn_mod.clean_html_text("&lt;p&gt;Hello&lt;/p&gt;") == "Hello"

    # Python 3.9 ISO dates & OverflowError
    assert fn_mod.parse_feed_datetime("2026-12-15T09:30:00Z") == ("2026-12-15", "2026-12-15T09:30:00Z")
    assert fn_mod.parse_feed_datetime("2026-12-15T01:00:00+0800")[0] == "2026-12-14"
    assert fn_mod.parse_feed_datetime("2026-12-15T09:30:00.5Z") == ("2026-12-15", "2026-12-15T09:30:00Z")
    assert fn_mod.parse_feed_datetime("2026-12-15 09:30:00 +0000") == ("2026-12-15", "2026-12-15T09:30:00Z")
    assert fn_mod.parse_feed_datetime("Tue, 15 Dec 2026 09:30:00 GMT")[0] == "2026-12-15"
    assert fn_mod.parse_feed_datetime("9999-12-31T23:59:59-12:00")[0] == "9999-12-31"  # OverflowError caught
    assert fn_mod.parse_feed_datetime("Fri, 31 Dec 9999 23:59:59 -1200") == ("", "")
    try:
        fn_mod._resolve_date_bounds(None, None, 10**9)
        raise AssertionError("Expected ValueError on days overflow")
    except ValueError:
        pass

    # parse_feed_cli_spec with `|` inside URL and title
    spec_pipe = fn_mod.parse_feed_cli_spec("Lab | News|https://example.org/rss?a=1|2|N1|policy")
    assert spec_pipe["name"] == "Lab | News" and spec_pipe["url"] == "https://example.org/rss?a=1|2"
    assert spec_pipe["tier"] == "N1" and spec_pipe["category"] == "policy", spec_pipe

    # <!ENTITY rejection, _child_text priority (<updated> before <published>), RSS guid isPermaLink="false" & atom:link
    try:
        fn_mod.parse_feed_xml(b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY x "y">]><rss><channel/></rss>', {"url": "https://e.org/r"})
        raise AssertionError("Expected ValueError on <!ENTITY>")
    except ValueError:
        pass
    atom_prio = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title type="text">Priority Date Vec&lt;T&gt; Entry</title><link href="https://e.org/p1"/>
        <updated>2026-12-16T00:00:00Z</updated><published>2026-12-10T00:00:00Z</published>
      </entry></feed>"""
    p_items = fn_mod.parse_feed_xml(atom_prio, {"name": "A", "url": "https://e.org/a", "tier": "BADTIER"})
    assert p_items[0]["published_date"] == "2026-12-10" and p_items[0]["source_tier"] == "N3", p_items
    assert p_items[0]["title"] == "Priority Date Vec<T> Entry", p_items
    rss_guid = b"""<?xml version="1.0"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>G</title>
      <item><title>Guid False With Atom Link</title><guid isPermaLink="false">https://bad.example/not-a-link</guid>
        <atom:link rel="alternate" href="https://good.example/post"/><pubDate>Tue, 15 Dec 2026 00:00:00 GMT</pubDate></item>
      <item><title>Guid False Only</title><guid isPermaLink="false">urn:uuid:1234</guid></item>
    </channel></rss>"""
    g_items = fn_mod.parse_feed_xml(rss_guid, {"name": "G", "url": "https://good.example/rss"})
    assert len(g_items) == 1 and g_items[0]["url"] == "https://good.example/post", g_items

    rss_bytes = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Official Lab</title>
      <item>
        <title>Benchmark v2.0 Released</title>
        <link>https://lab.example.org/bench-v2/?utm_campaign=launch</link>
        <pubDate>Tue, 15 Dec 2026 10:00:00 GMT</pubDate>
        <description>&lt;p&gt;Open-source benchmark code is live for AI.&lt;/p&gt;</description>
      </item>
      <item>
        <title>Already Seen Announcement</title>
        <link>https://lab.example.org/old-seen</link>
        <pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate>
        <description>Seen in previous issue.</description>
      </item>
      <item>
        <title>Undated Note About AI</title>
        <link>https://lab.example.org/undated</link>
        <description>No date here.</description>
      </item>
      <item>
        <title>Ancient 2025 Post</title>
        <link>https://lab.example.org/2025</link>
        <pubDate>Mon, 01 Dec 2025 10:00:00 GMT</pubDate>
        <description>Too old.</description>
      </item>
    </channel></rss>"""

    atom_bytes = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Community Aggregator</title>
      <entry>
        <title>Benchmark v2.0 Released</title>
        <link rel="alternate" type="text/html" href="https://lab.example.org/bench-v2#comments"/>
        <updated>2026-12-15T11:00:00Z</updated>
        <summary>Discussion thread on v2.0.</summary>
      </entry>
      <entry>
        <title>Distinctive Shared Milestone Breakthrough</title>
        <link href="https://forum.example.net/shared-1"/>
        <published>2026-12-16T08:00:00Z</published>
        <summary>Community chatter about a new robotics milestone.</summary>
      </entry>
    </feed>"""

    atom_chain_n2 = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Distinctive Shared Milestone Breakthrough</title><link href="https://press.example.org/shared-2"/>
        <published>2026-12-16T09:00:00Z</published></entry></feed>"""
    atom_chain_n1 = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Distinctive Shared Milestone Breakthrough</title><link href="https://official.example.org/shared-3"/>
        <published>2026-12-16T10:00:00Z</published></entry></feed>"""
    atom_chain_n3b = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Distinctive Shared Milestone Breakthrough</title><link href="https://otherforum.example.net/shared-4"/>
        <published>2026-12-16T11:00:00Z</published></entry></feed>"""
    atom_rel_a = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>v1.0.0</title><link href="https://github.com/org/a/releases/tag/v1.0.0"/><updated>2026-12-16T00:00:00Z</updated></entry></feed>"""
    atom_rel_b = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>v1.0.0</title><link href="https://github.com/org/b/releases/tag/v1.0.0"/><updated>2026-12-16T00:00:00Z</updated></entry></feed>"""
    atom_kw = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Someone said hello world</title><link href="https://kw.example/1"/><published>2026-12-16T00:00:00Z</published></entry>
      <entry><title>New AI Robotics Control</title><link href="https://kw.example/2"/><published>2026-12-16T00:00:00Z</published></entry>
      <entry><title>\xe8\xbd\xa8\xe9\x81\x93\xe5\x8a\xa8\xe5\x8a\x9b\xe5\xad\xa6\xe5\xae\x9e\xe9\xaa\x8c\xe8\xbf\x9b\xe5\xb1\x95</title><link href="https://kw.example/3"/><published>2026-12-16T00:00:00Z</published></entry>
    </feed>"""

    orig_fn_get = fn_mod.http_get_feed

    def _fake_fn_get(url: str, timeout: int = 15, etag: str | None = None, last_modified: str | None = None) -> dict[str, Any]:
        mapping = {
            "https://lab.example.org/rss": {"status": 200, "body": rss_bytes, "etag": '"v1"', "last_modified": ""},
            "https://forum.example.net/atom": {"status": 200, "body": atom_bytes, "etag": "", "last_modified": ""},
            "https://press.example.org/atom": {"status": 200, "body": atom_chain_n2, "etag": "", "last_modified": ""},
            "https://official.example.org/atom": {"status": 200, "body": atom_chain_n1, "etag": "", "last_modified": ""},
            "https://otherforum.example.net/atom": {"status": 200, "body": atom_chain_n3b, "etag": "", "last_modified": ""},
            "https://github.com/org/a/releases.atom": {"status": 200, "body": atom_rel_a, "etag": "", "last_modified": ""},
            "https://github.com/org/b/releases.atom": {"status": 200, "body": atom_rel_b, "etag": "", "last_modified": ""},
            "https://kw.example/atom": {"status": 200, "body": atom_kw, "etag": "", "last_modified": ""},
            "https://badxml.example/rss": {"status": 200, "body": b"<rss><broken>", "etag": "", "last_modified": ""},
        }
        if url in mapping:
            return mapping[url]
        if url == "https://cached.example.org/atom":
            assert etag == '"cached-etag"'
            return {"status": 304, "body": b"", "etag": '"rotated-etag"', "last_modified": "Wed, 16 Dec 2026 00:00:00 GMT"}
        if url == "https://nocacheitems.example.org/atom":
            assert etag is None, "Must not send If-None-Match when cache entry lacks valid items list"
            return {"status": 200, "body": atom_rel_a, "etag": '"fresh"', "last_modified": ""}
        if url == "https://blocked.example.org/rss":
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        if url == "https://rl.example.org/rss":
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", _headers({"Retry-After": "42"}), None)
        raise ValueError(f"Unexpected URL: {url}")

    fn_mod.http_get_feed = _fake_fn_get
    try:
        cache_in = {
            "https://cached.example.org/atom": {
                "etag": '"cached-etag"',
                "last_modified": "",
                "items": [{
                    "title": "Cached Release Version Three",
                    "url": "https://cached.example.org/v3",
                    "canonical_url": "https://cached.example.org/v3",
                    "published_date": "2026-12-16",
                    "published_at": "2026-12-16T00:00:00Z",
                    "source_name": "OldName",
                    "feed_url": "https://cached.example.org/atom",
                    "source_tier": "N1",
                    "category": "release",
                    "summary": "From 304 cache.",
                    "tags": [],
                    "requires_primary_verification": False,
                }],
            },
            "https://nocacheitems.example.org/atom": {"etag": '"stale-no-items"', "items": "not-a-list"},
        }
        # Mixed success/failure -> partial_error; duplicate feed URL dedup; 4-item by_title chain; 304 re-projection N1->N3; v1.0.0 distinct; 429 Retry-After; bad XML; workers=2
        payload, new_cache = fn_mod.fetch_news(
            [
                {"name": "Forum", "url": "https://forum.example.net/atom", "tier": "N3", "category": "milestone"},
                {"name": "Press", "url": "https://press.example.org/atom", "tier": "N2", "category": "milestone"},
                {"name": "Official", "url": "https://official.example.org/atom", "tier": "N1", "category": "milestone"},
                {"name": "OtherForum", "url": "https://otherforum.example.net/atom", "tier": "N3", "category": "milestone"},
                {"name": "OfficialLabLow", "url": "https://lab.example.org/rss", "tier": "N3", "category": "release"},
                {"name": "OfficialLab", "url": "https://lab.example.org/rss", "tier": "N1", "category": "release"},
                {"name": "CachedDowngraded", "url": "https://cached.example.org/atom", "tier": "N3", "category": "policy"},
                {"name": "NoCacheItems", "url": "https://nocacheitems.example.org/atom", "tier": "N1", "category": "release"},
                {"name": "RepoA", "url": "https://github.com/org/a/releases.atom", "tier": "N1", "category": "release"},
                {"name": "RepoB", "url": "https://github.com/org/b/releases.atom", "tier": "N1", "category": "release"},
                {"name": "Blocked", "url": "https://blocked.example.org/rss", "tier": "N2", "category": "policy"},
                {"name": "RateLtd", "url": "https://rl.example.org/rss", "tier": "N2", "category": "policy"},
                {"name": "BadXml", "url": "https://badxml.example/rss", "tier": "N2", "category": "policy"},
                {"name": "EvilLocal", "url": "file:///etc/passwd", "tier": "N1", "category": "policy"},
                {"name": "BadTierFeed", "url": "https://kw.example/atom", "tier": "INVALID_TIER", "category": "milestone"},
            ],
            from_date="2026-12-03",
            seen_urls={"https://lab.example.org/old-seen"},
            seen_titles={fn_mod.normalize_title("v1.0.0")},
            cache_state=cache_in,
            workers=2,
        )
        assert payload["status"] == "partial_error", payload
        assert payload["feeds_requested"] == 14, payload  # deduped duplicate lab.example.org/rss
        assert "42" in payload["source_errors"]["RateLtd"] and "429" in payload["source_errors"]["RateLtd"]
        assert "BadXml" in payload["source_errors"] and "Blocked" in payload["source_errors"] and "EvilLocal" in payload["source_errors"]
        assert payload["dropped_undated"] == 1 and payload["dropped_outside_window"] == 1 and payload["dropped_already_seen"] == 1
        assert any("INVALID_TIER" in w or "N3" in w for w in payload["warnings"]), payload["warnings"]

        by_url_it = {it["canonical_url"]: it for it in payload["items"]}
        assert "https://official.example.org/shared-3" in by_url_it
        shared = by_url_it["https://official.example.org/shared-3"]
        assert shared["source_tier"] == "N1"
        assert set(shared.get("also_seen_in") or []) >= {"Forum", "Press", "OtherForum"}, shared
        assert by_url_it["https://lab.example.org/bench-v2"]["source_tier"] == "N1"
        cached_it = by_url_it["https://cached.example.org/v3"]
        assert cached_it["source_tier"] == "N3" and cached_it["requires_primary_verification"] is True
        assert cached_it["category"] == "policy" and cached_it["source_name"] == "CachedDowngraded"
        assert new_cache["https://cached.example.org/atom"]["etag"] == '"rotated-etag"'
        # Short "v1.0.0" must NOT collide across two repos or against seen_titles
        assert "https://github.com/org/a/releases/tag/v1.0.0" in by_url_it
        assert "https://github.com/org/b/releases/tag/v1.0.0" in by_url_it

        # All-fail -> status == "error"
        err_only, _ = fn_mod.fetch_news([{"name": "Blocked", "url": "https://blocked.example.org/rss", "tier": "N2"}], workers=1)
        assert err_only["status"] == "error", err_only

        # keep_undated=True retains undated item; status == "ok" when 0 errors
        ok_keep, _ = fn_mod.fetch_news(
            [{"name": "Lab", "url": "https://lab.example.org/rss", "tier": "N1"}],
            from_date="2026-12-03",
            keep_undated=True,
            workers=1,
        )
        assert ok_keep["status"] == "ok" and ok_keep["dropped_undated"] == 0
        assert any(it["title"] == "Undated Note About AI" for it in ok_keep["items"])

        # ASCII word-boundary (ai vs said) + CJK substring
        kw_res, _ = fn_mod.fetch_news(
            [{"name": "KW", "url": "https://kw.example/atom", "tier": "N1"}],
            include_keywords=["ai", "动力学"],
            workers=1,
        )
        kw_urls = {it["url"] for it in kw_res["items"]}
        assert kw_urls == {"https://kw.example/2", "https://kw.example/3"}, kw_urls

        # In-process main(): --cache round-trip, missing vs present --ledger, malformed cache/ledger JSON, window_days
        with tempfile.TemporaryDirectory() as fn_tmp:
            ft = pathlib.Path(fn_tmp)
            cache_f = ft / "cache.json"
            cache_f.write_text("{not valid json", encoding="utf-8")
            bad_ledger = ft / "bad_ledger.json"
            bad_ledger.write_text("[]", encoding="utf-8")
            missing_ledger = ft / "does_not_exist.json"
            fn_cfg = ft / "radar.json"
            fn_cfg.write_text(json.dumps({
                "default_profile": "p",
                "profiles": {"p": {"window_days": 5, "news_feeds": [{"name": "Lab", "url": "https://lab.example.org/rss", "tier": "N1"}]}},
            }), encoding="utf-8")
            buf_m1 = io.StringIO()
            with contextlib.redirect_stdout(buf_m1):
                fn_mod.main(["--config", str(fn_cfg), "--cache", str(cache_f), "--ledger", str(missing_ledger), "--workers", "1"])
            m1 = json.loads(buf_m1.getvalue())
            assert m1["from_date"] and m1["status"] == "ok"
            assert json.loads(cache_f.read_text(encoding="utf-8"))["https://lab.example.org/rss"]["etag"] == '"v1"'

            # Malformed ledger warning + present ledger suppression (isolated from env config)
            orig_env_radar = os.environ.pop("RESEARCH_LETS_GO_RADAR_CONFIG", None)
            try:
                buf_m2 = io.StringIO()
                with contextlib.redirect_stdout(buf_m2):
                    fn_mod.main(["--no-config", "--feed", "Lab|https://lab.example.org/rss|N1", "--ledger", str(bad_ledger), "--workers", "1"])
                assert json.loads(buf_m2.getvalue())["warnings"]

                good_ledger = ft / "ledger.json"
                good_ledger.write_text(json.dumps({"news_seen": [{"url": "https://lab.example.org/bench-v2"}]}), encoding="utf-8")
                buf_m3 = io.StringIO()
                with contextlib.redirect_stdout(buf_m3):
                    fn_mod.main(["--no-config", "--feed", "Lab|https://lab.example.org/rss|N1", "--ledger", str(good_ledger), "--workers", "1"])
                assert json.loads(buf_m3.getvalue())["dropped_already_seen"] == 1
            finally:
                if orig_env_radar is not None:
                    os.environ["RESEARCH_LETS_GO_RADAR_CONFIG"] = orig_env_radar
    finally:
        fn_mod.http_get_feed = orig_fn_get

    # fetch_news.py CLI subprocess checks
    with tempfile.TemporaryDirectory() as fn_cli_tmp:
        fct = pathlib.Path(fn_cli_tmp)
        zero_cfg = fct / "zero.json"
        zero_cfg.write_text(json.dumps({
            "default_profile": "p",
            "profiles": {
                "p": {
                    "news_feeds": [{"name": "Off", "url": "https://off.example/rss", "tier": "N1", "enabled": False}],
                    "github_repos": [{"repo": "org/off", "enabled": False}, "org/.."],
                }
            },
        }), encoding="utf-8")
        z_out = json.loads(_run_cli([PY, "scripts/fetch_news.py", "--config", str(zero_cfg)]).stdout)
        assert z_out["status"] == "ok" and z_out["feeds_requested"] == 0 and z_out["items"] == [], z_out
        assert z_out["warnings"], z_out
        _run_cli([PY, "scripts/fetch_news.py", "--no-config"], expect_ok=False)
        _run_cli([PY, "scripts/fetch_news.py", "--feed", "https://e.org/r", "--timeout", "0"], expect_ok=False)
        _run_cli([PY, "scripts/fetch_news.py", "--feed", "https://e.org/r", "--limit", "0"], expect_ok=False)

    # 4. radar_brief.py: normalization, config/vault, dedup, validation, rendering, YAML parity & CLI
    assert rb_mod.norm_doi("N/A") == "" and rb_mod.norm_doi("null") == ""
    assert rb_mod.norm_doi("https://doi.org/10.1016/S0094-5765(02)00123-4.") == "10.1016/s0094-5765(02)00123-4"
    assert rb_mod.norm_doi("10.1000%2Fdemo%2E1?foo=bar#top") == "10.1000/demo.1"
    assert "10.1101/" in rb_mod.PREPRINT_DOI_PREFIXES
    assert rb_mod.is_publisher_doi("10.1101/2026.01.01.123456") is False
    assert rb_mod.norm_arxiv("math/0601001v2") == "math/0601001"
    assert rb_mod.extract_arxiv({"doi": "10.1000/pub.1", "url": "https://arxiv.org/html/2612.05555v1"}) == "2612.05555"
    assert rb_mod.safe_url("https://example.org/a\x07b") == "" and rb_mod.safe_url("https://example.org/a b") == ""
    assert "`" not in rb_mod.render_inline_md_to_html("Use `a**2` here")
    assert "<strong>" not in rb_mod.render_inline_md_to_html("Use `a**2` here") and "a**2" in rb_mod.render_inline_md_to_html("Use `a**2` here")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = pathlib.Path(tmp)
        brief_dir = tmp_p / "Briefs"
        data_dir = brief_dir / "_data"
        data_dir.mkdir(parents=True)
        notes_dir = tmp_p / "Notes"
        notes_dir.mkdir()
        pdf_dir = tmp_p / "PDFs"
        pdf_dir.mkdir()

        # obsidian.config.local.json folders.ai_briefs / ai_notes fallback
        fake_root = tmp_p / "fake_root"
        fake_root.mkdir()
        fake_vault = tmp_p / "Vault"
        obs_cfg_p = fake_root / "obsidian.config.local.json"
        orig_rb_root = rb_mod.SKILL_ROOT
        orig_env_vault = os.environ.pop("RESEARCH_LETS_GO_VAULT", None)
        try:
            rb_mod.SKILL_ROOT = fake_root
            obs_cfg_p.write_text(json.dumps({"vault_path": str(fake_vault), "folders": {"ai_briefs": "Custom/Briefs"}}), encoding="utf-8")
            assert rb_mod.resolve_brief_dir(None, {}) == fake_vault / "Custom" / "Briefs"
            obs_cfg_p.write_text(json.dumps({"vault_path": str(fake_vault), "folders": {"ai_notes": "Research/Notes"}}), encoding="utf-8")
            assert rb_mod.resolve_brief_dir(None, {}) == fake_vault / "Research" / "Briefs"
        finally:
            rb_mod.SKILL_ROOT = orig_rb_root
            if orig_env_vault is not None:
                os.environ["RESEARCH_LETS_GO_VAULT"] = orig_env_vault

        # Ambiguous multi-profile config raises ValueError
        amb_rb = tmp_p / "amb_rb.json"
        amb_rb.write_text(json.dumps({"profiles": {"p1": {}, "p2": {}}}), encoding="utf-8")
        try:
            rb_mod.load_radar_profile(str(amb_rb))
            raise AssertionError("Expected ValueError on ambiguous profiles")
        except ValueError:
            pass

        # Config with github_repos shortcut and disabled feed
        cfg_p = tmp_p / "radar.config.test.json"
        cfg_p.write_text(
            json.dumps({
                "default_profile": "demo",
                "profiles": {
                    "demo": {
                        "title": "Demo Radar",
                        "stem_prefix": "demo-radar",
                        "output_dir": str(brief_dir),
                        "vault_notes_dirs": [str(notes_dir)],
                        "pdf_dirs": [str(pdf_dir)],
                        "news_feeds": [
                            {"name": "Off", "url": "https://off.example/rss", "tier": "N1", "enabled": False},
                        ],
                        "github_repos": ["org/cool-bench"],
                    },
                    "badmode": {"mode": "invalid-mode"},
                },
            }),
            encoding="utf-8",
        )
        cfg_feeds, _, _ = fn_mod.load_feeds_from_config(cfg_p)
        assert len(cfg_feeds) == 1 and cfg_feeds[0]["url"] == "https://github.com/org/cool-bench/releases.atom"

        # Seed prior brief (incl. already-retracted paper, status_updates DOI in meta, short news title, published pair)
        (data_dir / "2026-12-01.json").write_text(
            json.dumps({
                "date": "2026-12-01",
                "title": "Prior",
                "tier_a": [
                    {"title": "Already Recommended Journal Paper", "doi": "10.1000/dup.1", "venue": "J. Demo"},
                    {"title": "Preprint That Got Published Later", "arxiv_id": "2611.12345", "venue": "arXiv preprint"},
                    {"title": "Already Retracted Earlier Study", "doi": "10.1000/oldret.1", "is_retracted": True},
                    {"title": "Adaptive Guidance Laws for Distinct DOI Pair", "doi": "10.1000/distinct.a"},
                    {"title": "Quantum Sensor Fusion for Separate Preprint Pair", "arxiv_id": "2610.11111"},
                    {"title": "Both Preprint And Published Exists", "arxiv_id": "2610.22222"},
                    {"title": "Both Preprint And Published Exists", "doi": "10.1000/both.pub", "arxiv_id": "2610.22222"},
                ],
                "status_updates": [
                    {"title": "Status Update With Meta DOI", "meta": "Published at 10.1000/meta.doi.9"},
                ],
                "news": [
                    {"title": "Old News Item", "url": "https://example.org/news/old?utm_source=rss", "source_tier": "N1", "category": "release", "event_date": "2026-12-01", "verified_facts": "Shipped."},
                    {"title": "v1.0.0", "url": "https://github.com/org/old/releases/tag/v1.0.0", "source_tier": "N1", "category": "release", "event_date": "2026-12-01", "verified_facts": "Old release."},
                ],
            }),
            encoding="utf-8",
        )
        # Sibling vault notes (_Brief + _Notes) merge + role suffix stripping
        (notes_dir / "2026-Read_Brief.md").write_text(
            '---\ntitle: "Already Read Vault Note — 论文简介"\narxiv_id: "2609.00001"\n---\n# Brief\n',
            encoding="utf-8",
        )
        (notes_dir / "2026-Read_Notes.md").write_text(
            '---\ntitle: "Already Read Vault Note — 精读"\ndoi: "10.1000/vault.1"\narxiv_id: "2609.00001"\n---\n# Notes\n',
            encoding="utf-8",
        )
        vault_extracted = rb_mod.extract_from_vault_notes(notes_dir)
        assert len(vault_extracted) == 1 and vault_extracted[0]["doi"] == "10.1000/vault.1" and vault_extracted[0]["is_preprint"] is False, vault_extracted

        (pdf_dir / "Owned Local Paper on Optimal Planning.pdf").write_bytes(b"%PDF-1.4\n")
        legacy_md = tmp_p / "legacy.md"
        legacy_md.write_text("**[1]** Smith. Legacy Paper Title[J]. 2025. DOI: 10.1000/legacy.1\n", encoding="utf-8")
        ref_md = tmp_p / "survey.md"
        ref_md.write_text("- **[1-1]** *Survey Reviewed Paper Title*, 2025, 10.1000/survey.1\n", encoding="utf-8")

        # Validate rejections: N3, CJK-adjacent L4记忆, unsafe URL, missing ID, tier_a non-list, bad status_updates, reported_date < event_date, event_date > date warning, bad doi/arxiv_id, conflicting arXiv DOI vs arxiv_id
        bad_brief = {
            "date": "2026-12-21",
            "mode": "light",
            "tier_a": [
                {"title": "No ID Paper", "read_basis": "L4记忆"},
                {"title": "Bad URL", "url": "javascript:alert(1)"},
                {"title": "Bad DOI", "doi": "not-a-doi"},
                {"title": "Bad arXiv", "arxiv_id": "invalid-ax"},
                {"title": "Conflict", "doi": "10.48550/arXiv.2612.00001", "arxiv_id": "2612.00002"},
            ],
            "tier_b": {},
            "tier_c": "",
            "status_updates": [{"title": "", "url": "javascript:x", "paragraphs": "not-a-list"}],
            "news": [
                {
                    "title": "Forum Post",
                    "url": "https://forum.example/1",
                    "source_tier": "N3",
                    "category": "milestone",
                    "event_date": "2026-12-20",
                    "reported_date": "2026-12-19",
                    "verified_facts": "Posted.",
                },
                {
                    "title": "Future Event",
                    "url": "https://example.org/fut",
                    "source_tier": "N1",
                    "category": "event",
                    "event_date": "2026-12-25",
                    "verified_facts": "Upcoming.",
                },
            ],
        }
        bad_res = rb_mod.validate_brief(bad_brief)
        assert not bad_res["ok"]
        joined_err = "\n".join(bad_res["errors"])
        for needle in ("N3", "L4", "unsafe", "verifiable identifier", "tier_b", "tier_c", "reported_date", "status_updates", "not-a-doi", "invalid-ax"):
            assert needle.lower() in joined_err.lower(), (needle, bad_res["errors"])
        assert any("tier_a[5]" in e or "conflict" in e.lower() for e in bad_res["errors"]), bad_res["errors"]
        assert not rb_mod.validate_brief({"date": "2026-12-21", "tier_a": {}})["ok"]
        assert not rb_mod.validate_brief({"date": "2026-12-21", "tier_a": ""})["ok"]
        assert rb_mod.extract_doi({"url": "https://doi.org/10.1000/url.doi.7", "meta": "Published 2026"}, include_meta=True) == "10.1000/url.doi.7"
        assert rb_mod.extract_doi({"meta": "Published at 10.1000/meta.doi.9"}, include_meta=True) == "10.1000/meta.doi.9"
        assert any("event_date" in w or "2026-12-25" in w for w in bad_res["warnings"]), bad_res["warnings"]

        # Valid brief saved inside _data/ to test self-exclusion + dedup statuses + render
        draft_p = data_dir / "2026-12-17.json"
        draft_obj = {
            "date": "2026-12-17",
            "mode": "light",
            "title": 'Demo Brief: A "Quoted" Edition',
            "window_summary": "Window: 2026-12-03 to 2026-12-17",
            "tags": ["  "],
            "status_updates": [
                {"title": "Status Without Meta", "url": "https://example.org/status-link", "doi": "10.1000/status.new"},
            ],
            "tier_a": [
                {
                    "title": "Brand New <script>alert(1)</script> Paper",
                    "authors": "Jane Doe",
                    "venue": "Journal of Testing",
                    "venue_tier": "Top Venue",
                    "pub_date": "2026-12-16",
                    "time_tag": "本周新作",
                    "doi": "10.1000/new.1",
                    "url": "https://example.org/paper_(v1).pdf",
                    "read_basis": "L2 据摘要",
                    "topics": ["Control, GNC", "TopicA"],
                    "summary": "Tests HTML escaping & optional framing.",
                    "citation": "@article{doe2026,\n  title={New}\n}",
                    "citation_style": "bibtex",
                },
                {
                    "title": "arXiv Only Paper Without Explicit URL",
                    "arxiv_id": "2612.07777",
                    "read_basis": "L2 据摘要",
                    "topics": ["TopicA"],
                },
            ],
            "tier_b": [
                {"title": "Already Recommended Journal Paper", "doi": "10.1000/dup.1", "pillar": "Pillar One"},
                {"title": "Preprint That Got Published Later", "doi": "10.1000/published.12345", "arxiv_id": "2611.12345", "pillar": "Pillar One"},
                {"title": "Preprint Upgrade Second Copy", "doi": "10.1000/published.12345", "arxiv_id": "2611.12345", "pillar": "Pillar Two"},
                {"title": "Already Read Vault Note", "doi": "10.1000/vault.1"},
                {"title": "Owned Local Paper on Optimal Planning", "doi": "10.1000/pdf.1"},
                {"title": "Owned Local Paper Second Copy", "title_zh": "重复", "doi": "10.1000/pdf.1"},
                {"title": "Survey Reviewed Paper Title", "doi": "10.1000/survey.1"},
                {"title": "Legacy Paper Title", "doi": "10.1000/legacy.1"},
                {"title": "Already Retracted Earlier Study", "doi": "10.1000/oldret.1", "is_retracted": True},
                {"title": "Adaptive Guidance Laws for Distinct DOI Pair", "doi": "10.1000/distinct.b"},
                {"title": "Quantum Sensor Fusion for Separate Preprint Pair", "arxiv_id": "2610.99999"},
                {"title": "Both Preprint And Published Exists", "doi": "10.1000/both.pub", "arxiv_id": "2610.22222"},
                {"title": "Matches Meta DOI From Status Update", "doi": "10.1000/meta.doi.9"},
                {"title": "Duplicate Inside Same Draft", "doi": "10.1000/new.1"},
            ],
            "news": [
                {
                    "title": "Cool Bench v2.0 <img src=x onerror=1>",
                    "source_name": "GitHub Releases",
                    "source_tier": "N1",
                    "category": "release",
                    "event_date": "2026-12-15",
                    "reported_date": "2026-12-16",
                    "url": "https://github.com/org/cool-bench/releases/tag/v2.0",
                    "topics": ["TopicA"],
                    "verified_facts": "Source code and eval suite published.",
                    "claims_or_roadmap": "Plans to add more benchmarks next year.",
                    "impact": "Useful baseline for TopicA.",
                },
                {
                    "title": "v1.0.0",
                    "source_tier": "N1",
                    "category": "release",
                    "event_date": "2026-12-16",
                    "url": "https://github.com/org/new/releases/tag/v1.0.0",
                    "verified_facts": "New repo v1.0.0.",
                },
                {
                    "title": "Old News Item",
                    "url": "https://example.org/news/old",
                    "source_tier": "N2",
                    "category": "release",
                    "event_date": "2026-12-01",
                    "verified_facts": "Duplicate news.",
                    "claims_or_roadmap": "",
                    "impact": "None.",
                },
            ],
        }
        draft_p.write_text(json.dumps(draft_obj, ensure_ascii=False, indent=2), encoding="utf-8")

        dedup_res = run_json_cmd([
            PY, "scripts/radar_brief.py", "check-dedup",
            "--input", str(draft_p),
            "--config", str(cfg_p),
            "--legacy-list", str(legacy_md),
            "--reference-list", str(ref_md),
        ])
        by_title_d = {r["title"]: r["status"] for r in dedup_res["papers"]}
        assert by_title_d["Brand New <script>alert(1)</script> Paper"] == "CLEAN"
        assert by_title_d["Already Recommended Journal Paper"] == "HARD_DUPLICATE"
        assert by_title_d["Preprint That Got Published Later"] == "STATUS_UPGRADE"
        assert by_title_d["Preprint Upgrade Second Copy"] == "INTERNAL_DUPLICATE"
        assert by_title_d["Already Read Vault Note"] == "IN_VAULT_NOTES"
        assert by_title_d["Owned Local Paper on Optimal Planning"] == "IN_LOCAL_LIBRARY"
        assert by_title_d["Owned Local Paper Second Copy"] == "INTERNAL_DUPLICATE"
        assert by_title_d["Survey Reviewed Paper Title"] == "IN_REFERENCE_LIST"
        assert by_title_d["Legacy Paper Title"] == "HARD_DUPLICATE"
        assert by_title_d["Already Retracted Earlier Study"] == "HARD_DUPLICATE"
        assert by_title_d["Adaptive Guidance Laws for Distinct DOI Pair"] == "CLEAN"
        assert by_title_d["Quantum Sensor Fusion for Separate Preprint Pair"] == "CLEAN"
        assert by_title_d["Both Preprint And Published Exists"] == "HARD_DUPLICATE"
        assert by_title_d["Matches Meta DOI From Status Update"] == "HARD_DUPLICATE"
        assert by_title_d["Duplicate Inside Same Draft"] == "INTERNAL_DUPLICATE"
        assert by_title_d["Status Without Meta"] == "CLEAN"

        news_by_t = {r["title"]: r["status"] for r in dedup_res["news"]}
        assert news_by_t["Old News Item"] == "HARD_DUPLICATE"
        assert news_by_t["v1.0.0"] == "CLEAN"
        assert news_by_t["Cool Bench v2.0 <img src=x onerror=1>"] == "CLEAN"

        # build-ledger CLI, check-dedup --ledger (missing + existing self-exclude), scan-venues -> check-dedup, fetch_news "items" -> check-dedup, --threshold 2.0 error
        led_p = data_dir / "ledger.json"
        bl_res = run_json_cmd([PY, "scripts/radar_brief.py", "build-ledger", "--config", str(cfg_p)])
        assert bl_res["ok"] is True and led_p.exists()
        miss_d = run_json_cmd([PY, "scripts/radar_brief.py", "check-dedup", "--input", str(draft_p), "--ledger", str(tmp_p / "missing_led.json"), "--no-config"])
        assert miss_d["ok"] is True and miss_d["warnings"], miss_d
        self_d = run_json_cmd([PY, "scripts/radar_brief.py", "check-dedup", "--input", str(draft_p), "--ledger", str(led_p), "--no-config"])
        assert next(r for r in self_d["papers"] if r["title"].startswith("Brand New"))["status"] == "CLEAN"

        scan_in = tmp_p / "scan_in.json"
        scan_in.write_text(json.dumps({"papers": [{"title": "Dup", "doi": "10.1000/dup.1"}]}), encoding="utf-8")
        assert run_json_cmd([PY, "scripts/radar_brief.py", "check-dedup", "--input", str(scan_in), "--ledger", str(led_p), "--no-config"])["papers"][0]["status"] == "HARD_DUPLICATE"

        fn_in = tmp_p / "fn_in.json"
        fn_in.write_text(json.dumps({"items": [{"title": "Old News Item", "url": "https://example.org/news/old"}]}), encoding="utf-8")
        assert run_json_cmd([PY, "scripts/radar_brief.py", "check-dedup", "--input", str(fn_in), "--ledger", str(led_p), "--no-config"])["summary"]["news_duplicate"] == 1

        _run_cli([PY, "scripts/radar_brief.py", "check-dedup", "--input", str(scan_in), "--threshold", "2.0", "--no-config"], expect_ok=False)

        # Pre-seed user notes (inner whitespace + trailing-to-EOF preservation)
        md_target = brief_dir / "demo-radar_2026-12-17.md"
        md_target.write_text(
            "old\n<!--   USER-NOTES-START   -->\n- My precious handwritten note!\n<!--  USER-NOTES-END  -->\nTrailing footer note.\n",
            encoding="utf-8",
        )
        ren_res = run_json_cmd([
            PY, "scripts/radar_brief.py", "render",
            "--input", str(draft_p),
            "--config", str(cfg_p),
            "--update-ledger",
        ])
        assert ren_res["ok"] is True and ren_res["saved_data"] is None and ren_res["ledger"] and pathlib.Path(ren_res["ledger"]).exists()
        html_txt = pathlib.Path(ren_res["html"]).read_text(encoding="utf-8")
        md_txt = md_target.read_text(encoding="utf-8")

        assert "<script>alert(1)</script>" not in html_txt
        assert "<img src=x onerror=1>" not in html_txt
        assert "N1 一手官方" in html_txt and "已落地事实" in html_txt and "宣称与蓝图" in html_txt
        assert "报道日期：2026-12-16" in html_txt
        assert "本期筛选优先级框架" not in html_txt
        assert "博士" not in html_txt and "private-local-vault" not in html_txt
        assert f'data-topics="{html_mod.escape(json.dumps(["Control, GNC", "TopicA"], ensure_ascii=False), quote=True)}"' in html_txt
        assert '<div class="sub-group">' in html_txt and 'id="filter-empty"' in html_txt
        assert "My precious handwritten note!" in md_txt and "Trailing footer note." in md_txt
        assert "demo-radar_2026-12-17.html" in md_txt
        assert "https://arxiv.org/abs/2612.07777" in md_txt
        assert "https://example.org/paper_%28v1%29.pdf" in md_txt or "<https://example.org/paper_(v1).pdf>" in md_txt
        assert "```bibtex" in md_txt
        assert "https://example.org/status-link" in md_txt
        assert "tags: []" in md_txt
        assert 'title: "Demo Brief: A \\"Quoted\\" Edition（2026-12-17）"' in md_txt
        fm_parsed = sto_mod.parse_frontmatter_strict(md_txt)
        assert fm_parsed["type"] == "weekly-radar" and fm_parsed["tags"] == []

        # External --input -> render --update-ledger writes saved_data snapshot; --stem "../../CON" stays inside brief_dir
        ext_in = tmp_p / "external_draft.json"
        ext_in.write_text(json.dumps({
            "date": "2026-12-18",
            "title": "External",
            "coverage_note": "Quiet week.",
        }), encoding="utf-8")
        ext_res = run_json_cmd([
            PY, "scripts/radar_brief.py", "render",
            "--input", str(ext_in),
            "--config", str(cfg_p),
            "--stem", "../../CON",
            "--update-ledger",
        ])
        assert pathlib.Path(ext_res["html"]).resolve().parent == brief_dir.resolve(), ext_res
        assert pathlib.Path(ext_res["md"]).resolve().parent == brief_dir.resolve(), ext_res
        assert ext_res["saved_data"] and pathlib.Path(ext_res["saved_data"]).resolve().parent == data_dir.resolve(), ext_res

        # --no-validate with non-ISO date still renders valid strict YAML frontmatter (quoted date)
        non_iso = tmp_p / "non_iso.json"
        non_iso.write_text(json.dumps({"date": "2026: Q4", "title": "NonISO", "coverage_note": "ok"}), encoding="utf-8")
        ni_res = run_json_cmd([PY, "scripts/radar_brief.py", "render", "--input", str(non_iso), "--out-dir", str(tmp_p / "ni_out"), "--no-config", "--no-validate"])
        ni_fm = sto_mod.parse_frontmatter_strict(pathlib.Path(ni_res["md"]).read_text(encoding="utf-8"))
        assert ni_fm["date"] == "2026: Q4", ni_fm

        # validate --config & render validating merged profile defaults (badmode fails)
        min_ok = tmp_p / "min_ok.json"
        min_ok.write_text(json.dumps({"date": "2026-12-19", "coverage_note": "ok"}), encoding="utf-8")
        run_json_cmd([PY, "scripts/radar_brief.py", "validate", "--input", str(min_ok), "--config", str(cfg_p), "--profile", "demo"])
        _run_cli([PY, "scripts/radar_brief.py", "validate", "--input", str(min_ok), "--config", str(cfg_p), "--profile", "badmode"], expect_ok=False)
        _run_cli([PY, "scripts/radar_brief.py", "render", "--input", str(min_ok), "--config", str(cfg_p), "--profile", "badmode", "--out-dir", str(tmp_p / "bm_out")], expect_ok=False)

        # references/weekly-radar.md minimal JSON validates & renders cleanly
        wr_text = (REPO_ROOT / "references/weekly-radar.md").read_text(encoding="utf-8")
        wr_m = re.search(r"```json\s*(\{.*?\})\s*```", wr_text, flags=re.DOTALL)
        assert wr_m, "references/weekly-radar.md missing JSON example"
        wr_obj = json.loads(wr_m.group(1))
        wr_val = rb_mod.validate_brief(wr_obj)
        assert wr_val["ok"] and not wr_val["warnings"], wr_val
        wr_md = rb_mod.render_md(wr_obj, stem="weekly-radar_2026-12-21")
        assert sto_mod.parse_frontmatter_strict(wr_md)["type"] == "weekly-radar"
        assert "<!DOCTYPE html>" in rb_mod.render_html(wr_obj)

        # Verify updated ledger now contains the newly rendered paper & news
        ledger_obj = json.loads(pathlib.Path(ren_res["ledger"]).read_text(encoding="utf-8"))
        assert ledger_obj["counts"]["hard_exclusions"] >= 3
        assert ledger_obj["counts"]["news_seen"] >= 2

        # Verify inline JS syntax when node (or optional RLG_NODE_BIN) is available
        node_exe = os.environ.get("RLG_NODE_BIN", "").strip() or shutil.which("node")
        if node_exe:
            js_m = re.search(r"<script>\s*(.*?)\s*</script>", html_txt, flags=re.DOTALL)
            assert js_m, "Rendered HTML missing inline script"
            js_file = tmp_p / "radar_inline.js"
            js_file.write_text(js_m.group(1), encoding="utf-8")
            run_ok([node_exe, "--check", str(js_file)])

        # Verify CLI `validate` and `render` exit non-zero on invalid brief
        bad_p = tmp_p / "bad.json"
        bad_p.write_text(json.dumps(bad_brief), encoding="utf-8")
        run_json_cmd([PY, "scripts/radar_brief.py", "validate", "--input", str(bad_p)], expect_ok=False)
        run_json_cmd([PY, "scripts/radar_brief.py", "render", "--input", str(bad_p), "--no-config"], expect_ok=False)


# ---------------------------------------------------------------------------
# Group 17: Stage 1R Phase 2 (lookup-venue, sync, vault/Zotero dedup, presets)
# ---------------------------------------------------------------------------

def test_17_weekly_radar_phase2_offline() -> None:
    import contextlib
    import hashlib
    import io
    import plistlib
    import sqlite3

    import fetch_news as fn_mod
    import radar_brief as rb_mod
    import search_papers as sp_mod
    import zotero_bridge as zb_mod

    env_keys_to_isolate = (
        "RESEARCH_LETS_GO_RADAR_CONFIG",
        "RESEARCH_LETS_GO_VAULT",
        "RLG_ZOTERO_DATA_DIR",
        "ZOTERO_DATA_DIR",
    )

    def _run_cli(
        args: list[str],
        *,
        expect_ok: bool = True,
        extra_env: dict[str, str | None] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for k in env_keys_to_isolate:
            env.pop(k, None)
        if extra_env:
            for k, v in extra_env.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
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
                f"Expected rc=0, got {proc.returncode}\nCMD: {args}\nOUT:\n{proc.stdout}\nERR:\n{proc.stderr}"
            )
        else:
            assert proc.returncode != 0, f"Expected rc!=0, succeeded\nCMD: {args}\nOUT:\n{proc.stdout}"
        return proc

    def _run_cli_json(
        args: list[str],
        *,
        extra_env: dict[str, str | None] | None = None,
    ) -> Any:
        proc = _run_cli(args, expect_ok=True, extra_env=extra_env)
        return json.loads(proc.stdout)

    def _snap_temp_entries() -> set[str]:
        troot = pathlib.Path(tempfile.gettempdir())
        found: set[str] = set()
        for pat in ("rlg_zotero_snap_*", "rlg_radar_sync_*"):
            for entry in troot.glob(pat):
                found.add(str(entry))
        return found

    leaked_before = _snap_temp_entries()
    saved_env = {k: os.environ.get(k) for k in env_keys_to_isolate}

    def _restore_env() -> None:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = pathlib.Path(tmp)

            # ------------------------------------------------------------------
            # 1. search_papers.py lookup-venue (OpenAlex Sources API, mocked)
            # ------------------------------------------------------------------
            assert sp_mod._normalize_openalex_source_id("s12345") == "S12345"
            assert sp_mod._normalize_openalex_source_id("https://openalex.org/S12345/") == "S12345"
            assert sp_mod._normalize_openalex_source_id("http://openalex.org/sources/s999/") == "S999"
            assert sp_mod._normalize_openalex_source_id("") == ""
            assert sp_mod._normalize_openalex_source_id(None) == ""
            assert sp_mod._normalize_openalex_source_id(True) == ""

            calls: list[dict[str, Any]] = []
            mock_state: dict[str, Any] = {"mode": "payload", "payload": b"{}"}

            def _fake_http_get_bytes(url: str, timeout: int = sp_mod.DEFAULT_TIMEOUT, mailto: str | None = None) -> bytes:
                calls.append({"url": url, "timeout": timeout, "mailto": mailto})
                if mock_state["mode"] == "raise":
                    raise RuntimeError("simulated network error")
                return mock_state["payload"]

            orig_http = sp_mod.http_get_bytes
            sp_mod.http_get_bytes = _fake_http_get_bytes
            try:
                expected_venue_keys = {
                    "openalex_id",
                    "name",
                    "abbreviated_title",
                    "issn_l",
                    "issns",
                    "type",
                    "publisher",
                    "country_code",
                    "is_oa",
                    "works_count",
                    "cited_by_count",
                    "homepage_url",
                    "alternate_titles",
                }
                mock_state["payload"] = json.dumps({
                    "results": [
                        {
                            "id": "https://openalex.org/sources/s42",
                            "display_name": "IEEE Transactions on Automatic Control",
                            "abbreviated_title": "IEEE Trans. Autom. Control",
                            "issn_l": "0018-9286",
                            "issn": ["1558-2523", "00189286", "not-an-issn", "1558-2523"],
                            "type": "journal",
                            "host_organization_name": "IEEE",
                            "country_code": "US",
                            "is_oa": False,
                            "works_count": 1234,
                            "cited_by_count": True,
                            "homepage_url": "https://example.org/tac",
                            "alternate_titles": [
                                " TAC ", "tac", "IEEE TAC", "Alt A", "Alt B", "Alt C", "Alt D", "  ",
                            ],
                        },
                        "non-dict-item",
                        {"id": "https://openalex.org/S77", "display_name": "   "},
                        {
                            "id": "https://openalex.org/S88",
                            "display_name": "Invalid ISSN Journal",
                            "issn_l": "bad-issn",
                            "issn": ["2162-237x", "invalid"],
                            "type": "journal",
                            "host_organization_name": "DemoPub",
                            "works_count": "not-an-int",
                            "cited_by_count": 50,
                        },
                    ]
                }).encode("utf-8")

                venues = sp_mod.lookup_openalex_venues(
                    "  IEEE TAC  ",
                    venue_type="Journal",
                    limit=120,
                    mailto=" test@example.org ",
                    timeout=12,
                    sort="relevance",
                )
                assert len(calls) == 1
                parsed_u = urllib.parse.urlsplit(calls[0]["url"])
                qs = urllib.parse.parse_qs(parsed_u.query)
                assert f"{parsed_u.scheme}://{parsed_u.netloc}{parsed_u.path}" == "https://api.openalex.org/sources"
                assert qs["search"] == ["IEEE TAC"]
                assert qs["per-page"] == ["50"]
                assert qs["filter"] == ["type:journal"]
                assert "sort" not in qs
                assert qs["mailto"] == ["test@example.org"]
                assert calls[0]["timeout"] == 12
                assert calls[0]["mailto"] == "test@example.org"

                assert len(venues) == 2
                v0, v1 = venues[0], venues[1]
                assert set(v0.keys()) == expected_venue_keys
                assert v0["openalex_id"] == "S42"
                assert v0["issn_l"] == "0018-9286"
                assert v0["issns"] == ["0018-9286", "1558-2523"]
                assert v0["works_count"] == 1234
                assert v0["cited_by_count"] is None
                assert v0["is_oa"] is False
                assert v0["alternate_titles"] == ["TAC", "IEEE TAC", "Alt A", "Alt B", "Alt C"]
                assert v1["issn_l"] == ""
                assert v1["issns"] == ["2162-237X"]
                assert v1["works_count"] is None
                assert v1["cited_by_count"] == 50

                # sort=citations, omitted type, limit slicing
                calls.clear()
                mock_state["payload"] = json.dumps({
                    "results": [{"display_name": f"Venue {i}"} for i in range(4)]
                }).encode("utf-8")
                v_cit = sp_mod.lookup_openalex_venues("robotics", limit=2, sort="citations")
                qs_cit = urllib.parse.parse_qs(urllib.parse.urlsplit(calls[0]["url"]).query)
                assert qs_cit["sort"] == ["cited_by_count:desc"]
                assert qs_cit["per-page"] == ["2"]
                assert "filter" not in qs_cit
                assert len(v_cit) == 2

                # results: null -> []
                mock_state["payload"] = b'{"results": null}'
                assert sp_mod.lookup_openalex_venues("empty") == []

                # Validation errors
                bad_kwargs_list: list[dict[str, Any]] = [
                    {"query": "   "},
                    {"query": "ok", "limit": 0},
                    {"query": "ok", "limit": -3},
                    {"query": "ok", "limit": True},
                    {"query": "ok", "timeout": 0},
                    {"query": "ok", "timeout": -1},
                    {"query": "ok", "timeout": False},
                    {"query": "ok", "sort": "newest"},
                    {"query": "ok", "venue_type": "journal,book"},
                    {"query": "ok", "venue_type": "type:journal"},
                ]
                for kw in bad_kwargs_list:
                    raised = False
                    try:
                        sp_mod.lookup_openalex_venues(**kw)
                    except ValueError:
                        raised = True
                    assert raised, f"Expected ValueError for {kw}"

                for bad_json in (b"[]", b'{"results": {}}'):
                    mock_state["payload"] = bad_json
                    raised = False
                    try:
                        sp_mod.lookup_openalex_venues("ok")
                    except ValueError:
                        raised = True
                    assert raised, f"Expected ValueError for payload {bad_json!r}"

                # cmd_lookup_venue success + --out
                out_ok = tmp_p / "venues_ok.json"
                mock_state["payload"] = json.dumps({
                    "results": [{"display_name": "JMLR", "issn_l": "1532-4435"}]
                }).encode("utf-8")
                buf = io.StringIO()
                ns_ok = argparse.Namespace(
                    query="JMLR", type="journal", sort="relevance", limit=8,
                    mailto=None, timeout=15, out=str(out_ok),
                )
                with contextlib.redirect_stdout(buf):
                    sp_mod.cmd_lookup_venue(ns_ok)
                cli_obj = json.loads(buf.getvalue())
                assert set(cli_obj.keys()) == {"status", "query", "venue_type", "returned_count", "venues", "hint"}
                assert cli_obj["status"] == "ok" and cli_obj["returned_count"] == 1
                assert cli_obj["venue_type"] == "journal"
                assert out_ok.is_file() and json.loads(out_ok.read_text(encoding="utf-8")) == cli_obj

                # cmd_lookup_venue HTTP & decode errors -> status=error JSON, SystemExit(1), no --out
                for mode, payload, out_name in (
                    ("raise", b"", "venues_err_http.json"),
                    ("payload", b"{not-json", "venues_err_decode.json"),
                ):
                    mock_state["mode"] = mode
                    mock_state["payload"] = payload
                    out_err = tmp_p / out_name
                    ebuf = io.StringIO()
                    ns_err = argparse.Namespace(
                        query="JMLR", type=None, sort="relevance", limit=8,
                        mailto=None, timeout=15, out=str(out_err),
                    )
                    exit_code: Any = None
                    try:
                        with contextlib.redirect_stdout(ebuf):
                            sp_mod.cmd_lookup_venue(ns_err)
                    except SystemExit as exc:
                        exit_code = exc.code
                    assert exit_code == 1, f"Expected SystemExit(1), got {exit_code!r}"
                    err_obj = json.loads(ebuf.getvalue())
                    assert err_obj["status"] == "error" and err_obj["returned_count"] == 0
                    assert err_obj["venues"] == [] and err_obj.get("error")
                    assert not out_err.exists(), f"--out must not be written on error: {out_err}"
            finally:
                sp_mod.http_get_bytes = orig_http

            # Subprocess --help & invalid args
            help_p = _run_cli([PY, "-B", "scripts/search_papers.py", "lookup-venue", "--help"])
            assert "--query" in help_p.stdout and "--sort" in help_p.stdout
            for bad_cli in (
                ["--query", "   "],
                ["--query", "ok", "--limit", "0"],
                ["--query", "ok", "--sort", "invalid"],
                ["--query", "ok", "--type", "a,b"],
            ):
                _run_cli([PY, "-B", "scripts/search_papers.py", "lookup-venue"] + bad_cli, expect_ok=False)

            # ------------------------------------------------------------------
            # 2. radar_brief.py extract_doi (publisher > preprint across fields)
            # ------------------------------------------------------------------
            assert rb_mod.extract_doi({
                "doi": "10.1109/TAC.2026.0001",
                "url": "https://doi.org/10.48550/arXiv.2601.00001",
            }) == "10.1109/tac.2026.0001"
            assert rb_mod.extract_doi({
                "doi": "10.48550/arXiv.2601.00001",
                "url": "https://doi.org/10.1016/j.automatica.2026.100001",
            }) == "10.1016/j.automatica.2026.100001"
            meta_entry = {
                "doi": "10.48550/arXiv.2601.00002",
                "url": "https://arxiv.org/abs/2601.00002",
                "meta": "Published at https://doi.org/10.1109/TRO.2026.0002",
            }
            assert rb_mod.extract_doi(meta_entry, include_meta=False) == "10.48550/arxiv.2601.00002"
            assert rb_mod.extract_doi(meta_entry, include_meta=True) == "10.1109/tro.2026.0002"
            assert rb_mod.extract_doi({
                "doi": "10.48550/arXiv.2601.00003",
                "url": "https://doi.org/10.48550/arXiv.2601.00004",
            }, include_meta=True) == "10.48550/arxiv.2601.00003"

            # ------------------------------------------------------------------
            # 3. radar_brief.py vault-notes auto-include & deduplication
            # ------------------------------------------------------------------
            vn_vault = init_test_vault(tmp_p, "VaultNotesP2")
            notes_dir = vn_vault / "01_AI_Papers" / "Notes"
            sample_note_dir = notes_dir / "2026-Demo-VaultOwned"
            sample_note_dir.mkdir(parents=True, exist_ok=True)
            (sample_note_dir / "2026-Demo-VaultOwned_Notes.md").write_text(
                "---\n"
                'title: "Vault Owned Study"\n'
                'doc_role: "notes"\n'
                'doi: "10.1000/vault.note.1"\n'
                "---\n# Body\n",
                encoding="utf-8",
            )
            vn_cand = tmp_p / "vn_cand.json"
            vn_cand.write_text(json.dumps([
                {"title": "Vault Owned Study", "doi": "10.1000/vault.note.1"},
            ]), encoding="utf-8")

            # --vault alone does NOT scan notes
            led_alone = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--vault", str(vn_vault), "--out-dir", str(tmp_p / "vn_b1"),
            ])
            assert led_alone["counts"]["vault_notes"] == 0 and isinstance(led_alone["warnings"], list)

            # --no-config with --vault + --include-vault-notes scans <vault>/01_AI_Papers/Notes
            led_inc = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--vault", str(vn_vault), "--include-vault-notes",
                "--out-dir", str(tmp_p / "vn_b2"),
            ])
            assert led_inc["counts"]["vault_notes"] == 1
            chk_vn = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "check-dedup",
                "--input", str(vn_cand), "--no-config", "--vault", str(vn_vault), "--include-vault-notes",
            ])
            assert chk_vn["papers"][0]["status"] == "IN_VAULT_NOTES"

            # profile.auto_include_vault_notes triggers scan
            vn_cfg = tmp_p / "vn_cfg.json"
            vn_cfg.write_text(json.dumps({
                "default_profile": "p1",
                "profiles": {"p1": {"auto_include_vault_notes": True}},
            }), encoding="utf-8")
            led_prof = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--config", str(vn_cfg), "--vault", str(vn_vault), "--out-dir", str(tmp_p / "vn_b3"),
            ])
            assert led_prof["counts"]["vault_notes"] == 1

            # --no-config without --vault skips with warning
            led_skip = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--include-vault-notes", "--out-dir", str(tmp_p / "vn_b4"),
            ])
            assert led_skip["counts"]["vault_notes"] == 0 and len(led_skip["warnings"]) >= 1

            # Deduplicate duplicate vault_notes_dirs (profile + CLI + auto-include)
            dup_ns = argparse.Namespace(
                no_config=True,
                vault=str(vn_vault),
                include_vault_notes=True,
                vault_notes_dir=[str(notes_dir / "."), str(notes_dir)],
                pdf_dir=[],
                legacy_list=[],
                reference_list=[],
                extra_exclusions=None,
                include_zotero=False,
                zotero_data_dir=None,
            )
            collected_dirs, *_ = rb_mod._collect_ledger_sources(
                dup_ns, {"vault_notes_dirs": [str(notes_dir)]}
            )
            assert len(collected_dirs) == 1, f"Expected deduped single dir, got {collected_dirs}"
            led_dup = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--vault", str(vn_vault), "--include-vault-notes",
                "--vault-notes-dir", str(notes_dir), "--out-dir", str(tmp_p / "vn_b5"),
            ])
            assert led_dup["counts"]["vault_notes"] == 1

            # ------------------------------------------------------------------
            # 4. radar_brief.py read-only Zotero dedup & precedence
            # ------------------------------------------------------------------
            z_arg = tmp_p / "z_arg"
            z_prof = tmp_p / "z_prof"
            z_rlg = tmp_p / "z_rlg"
            z_std = tmp_p / "z_std"

            # Priority order (no_config=True)
            for k in env_keys_to_isolate:
                os.environ.pop(k, None)
            os.environ["RLG_ZOTERO_DATA_DIR"] = str(z_rlg)
            os.environ["ZOTERO_DATA_DIR"] = str(z_std)
            assert rb_mod.resolve_zotero_data_dir(str(z_arg), {"zotero_data_dir": str(z_prof)}, no_config=True) == z_arg
            assert rb_mod.resolve_zotero_data_dir(None, {"zotero_data_dir": str(z_prof)}, no_config=True) == z_prof
            assert rb_mod.resolve_zotero_data_dir(None, {}, no_config=True) == z_rlg
            os.environ.pop("RLG_ZOTERO_DATA_DIR", None)
            assert rb_mod.resolve_zotero_data_dir(None, {}, no_config=True) == z_std
            os.environ.pop("ZOTERO_DATA_DIR", None)
            assert rb_mod.resolve_zotero_data_dir(None, {}, no_config=True) is None

            # Disabled by default: open_zotero_ro must never be called
            orig_open_zot = zb_mod.open_zotero_ro

            def _forbid_open_zot(*_a: Any, **_kw: Any) -> Any:
                raise AssertionError("open_zotero_ro must not be called when Zotero dedup is disabled")

            zb_mod.open_zotero_ro = _forbid_open_zot
            try:
                os.environ["RLG_ZOTERO_DATA_DIR"] = str(z_rlg)
                os.environ["ZOTERO_DATA_DIR"] = str(z_std)
                dis_led = rb_mod.build_ledger(tmp_p / "z_dis", include_zotero=False, zotero_data_dir=z_prof)
                assert dis_led["counts"]["zotero_library"] == 0
                dis_cfg = tmp_p / "z_dis_cfg.json"
                dis_cfg.write_text(json.dumps({
                    "default_profile": "p1",
                    "profiles": {"p1": {"zotero_data_dir": str(z_prof), "include_zotero": False}},
                }), encoding="utf-8")
                dis_ns = argparse.Namespace(
                    config=str(dis_cfg), profile="p1", no_config=False,
                    out_dir=str(tmp_p / "z_dis_cli"), out=None,
                    vault=None, include_vault_notes=False, vault_notes_dir=[],
                    pdf_dir=[], legacy_list=[], reference_list=[], extra_exclusions=None,
                    include_zotero=False, zotero_data_dir=None,
                )
                with contextlib.redirect_stdout(io.StringIO()):
                    rb_mod.cmd_build_ledger(dis_ns)
            finally:
                zb_mod.open_zotero_ro = orig_open_zot
                _restore_env()

            # Synthetic minimal Zotero SQLite DB
            zdir = tmp_p / "synth_zotero"
            zdir.mkdir(parents=True, exist_ok=True)
            zdb_path = zdir / "zotero.sqlite"
            zconn = sqlite3.connect(str(zdb_path))
            try:
                zconn.executescript(
                    """
                    CREATE TABLE libraries (libraryID INTEGER PRIMARY KEY, type TEXT);
                    CREATE TABLE itemTypes (itemTypeID INTEGER PRIMARY KEY, typeName TEXT);
                    CREATE TABLE items (itemID INTEGER PRIMARY KEY, itemTypeID INTEGER, libraryID INTEGER, key TEXT);
                    CREATE TABLE deletedItems (itemID INTEGER PRIMARY KEY);
                    CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
                    CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
                    CREATE TABLE itemData (itemID INTEGER, fieldID INTEGER, valueID INTEGER);

                    INSERT INTO libraries VALUES (1, 'user'), (2, 'group');
                    INSERT INTO itemTypes VALUES
                        (1, 'journalArticle'), (2, 'preprint'),
                        (3, 'attachment'), (4, 'note'), (5, 'annotation');
                    INSERT INTO fields VALUES
                        (1, 'title'), (2, 'DOI'), (3, 'extra'), (4, 'url'), (5, 'archiveID');

                    -- Kept 1: DOI in extra
                    INSERT INTO items VALUES (1, 1, 1, 'ZEXT0001');
                    INSERT INTO itemDataValues VALUES (1, 'Zotero Extra DOI Paper'), (2, 'DOI: 10.1000/zot.extra.1');
                    INSERT INTO itemData VALUES (1, 1, 1), (1, 3, 2);

                    -- Kept 2: preprint with arXiv in url
                    INSERT INTO items VALUES (2, 2, 1, 'ZPRE0002');
                    INSERT INTO itemDataValues VALUES (3, 'Zotero Preprint Paper'), (4, 'https://arxiv.org/abs/2605.00011v2');
                    INSERT INTO itemData VALUES (2, 1, 3), (2, 4, 4);

                    -- Kept 3: published journal article with DOI + arXiv in extra
                    INSERT INTO items VALUES (3, 1, 1, 'ZPUB0003');
                    INSERT INTO itemDataValues VALUES
                        (5, 'Zotero Published Paper'), (6, '10.1000/zot.pub.22'), (7, 'arXiv:2605.00022');
                    INSERT INTO itemData VALUES (3, 1, 5), (3, 2, 6), (3, 3, 7);

                    -- Filtered out: attachment, note, annotation, deleted, group
                    INSERT INTO items VALUES (4, 3, 1, 'ZATT0004');
                    INSERT INTO itemDataValues VALUES (8, 'Attachment Title'), (9, '10.1000/zot.att');
                    INSERT INTO itemData VALUES (4, 1, 8), (4, 2, 9);

                    INSERT INTO items VALUES (5, 4, 1, 'ZNOT0005');
                    INSERT INTO itemDataValues VALUES (10, 'Note Title');
                    INSERT INTO itemData VALUES (5, 1, 10);

                    INSERT INTO items VALUES (6, 5, 1, 'ZANN0006');
                    INSERT INTO itemDataValues VALUES (11, 'Annotation Title');
                    INSERT INTO itemData VALUES (6, 1, 11);

                    INSERT INTO items VALUES (7, 1, 1, 'ZDEL0007');
                    INSERT INTO deletedItems VALUES (7);
                    INSERT INTO itemDataValues VALUES (12, 'Deleted Paper'), (13, '10.1000/zot.del');
                    INSERT INTO itemData VALUES (7, 1, 12), (7, 2, 13);

                    INSERT INTO items VALUES (8, 1, 2, 'ZGRP0008');
                    INSERT INTO itemDataValues VALUES (14, 'Group Paper'), (15, '10.1000/zot.grp');
                    INSERT INTO itemData VALUES (8, 1, 14), (8, 2, 15);
                    """
                )
                zconn.commit()
            finally:
                zconn.close()

            sha_before = hashlib.sha256(zdb_path.read_bytes()).hexdigest()
            z_items, z_warns = rb_mod.extract_from_zotero(zdir)
            assert z_warns == [], z_warns
            z_by_key = {it["zotero_key"]: it for it in z_items}
            assert set(z_by_key.keys()) == {"ZEXT0001", "ZPRE0002", "ZPUB0003"}, z_by_key
            assert z_by_key["ZEXT0001"]["doi"] == "10.1000/zot.extra.1"
            assert z_by_key["ZPRE0002"]["arxiv"] == "2605.00011"
            assert z_by_key["ZPUB0003"]["doi"] == "10.1000/zot.pub.22"
            assert z_by_key["ZPUB0003"]["arxiv"] == "2605.00022"
            assert hashlib.sha256(zdb_path.read_bytes()).hexdigest() == sha_before

            # Locked DB (BEGIN EXCLUSIVE) triggers snapshot fallback without modifying DB
            lock_conn = sqlite3.connect(str(zdb_path), isolation_level=None)
            try:
                lock_conn.execute("BEGIN EXCLUSIVE")
                z_locked, z_locked_warns = rb_mod.extract_from_zotero(zdir)
                assert z_locked_warns == [], z_locked_warns
                assert {it["zotero_key"] for it in z_locked} == {"ZEXT0001", "ZPRE0002", "ZPUB0003"}
            finally:
                try:
                    lock_conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                lock_conn.close()
            assert hashlib.sha256(zdb_path.read_bytes()).hexdigest() == sha_before

            # Missing / unconfigured / corrupt DB -> [] + non-fatal warning
            z_corrupt = tmp_p / "z_corrupt"
            z_corrupt.mkdir(parents=True, exist_ok=True)
            (z_corrupt / "zotero.sqlite").write_bytes(b"not-a-valid-sqlite-database")
            for bad_target in (None, tmp_p / "z_missing", z_corrupt):
                its, ws = rb_mod.extract_from_zotero(bad_target)
                assert its == [] and len(ws) >= 1, (bad_target, its, ws)

            led_z_unconf = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--include-zotero", "--out-dir", str(tmp_p / "zb_unconf"),
            ])
            assert led_z_unconf["counts"]["zotero_library"] == 0 and len(led_z_unconf["warnings"]) >= 1
            led_z_corrupt = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "build-ledger",
                "--no-config", "--zotero-data-dir", str(z_corrupt), "--out-dir", str(tmp_p / "zb_corrupt"),
            ])
            assert led_z_corrupt["counts"]["zotero_library"] == 0 and len(led_z_corrupt["warnings"]) >= 1

            # Full dedup precedence:
            # HARD_DUPLICATE > INTERNAL_DUPLICATE > STATUS_UPGRADE > IN_REFERENCE_LIST
            # > IN_VAULT_NOTES > IN_ZOTERO > IN_LOCAL_LIBRARY > CLEAN
            prec_ledger = {
                "version": 1,
                "hard_exclusions": [
                    {"source": "2026-12-01.json", "doi": "10.1000/p.hard", "arxiv": "", "title": "Hard Paper", "is_preprint": False},
                    {"source": "2026-12-01.json", "doi": "10.1000/p.hardsup", "arxiv": "2606.00004", "title": "Hard Suppressed", "is_preprint": False},
                ],
                "reference_list": [
                    {"source": "ref.md", "doi": "10.1000/p.ref", "arxiv": "", "title": "Ref Paper", "is_preprint": False},
                    {"source": "ref.md", "doi": "10.1000/p.upg1", "arxiv": "", "title": "Upgrade vs Ref", "is_preprint": False},
                ],
                "vault_notes": [
                    {"source": "vault:r.md", "doi": "10.1000/p.ref", "arxiv": "", "title": "Ref Paper", "is_preprint": False},
                    {"source": "vault:v.md", "doi": "10.1000/p.vault", "arxiv": "", "title": "Vault Paper", "is_preprint": False},
                ],
                "zotero_library": [
                    {"source": "zotero:H1", "doi": "10.1000/p.hard", "arxiv": "", "title": "Hard Paper", "is_preprint": False},
                    {"source": "zotero:R1", "doi": "10.1000/p.ref", "arxiv": "", "title": "Ref Paper", "is_preprint": False},
                    {"source": "zotero:V1", "doi": "10.1000/p.vault", "arxiv": "", "title": "Vault Paper", "is_preprint": False},
                    {"source": "zotero:Z1", "doi": "10.1000/p.zot", "arxiv": "", "title": "Zotero Paper", "is_preprint": False},
                    {"source": "zotero:U1", "doi": "", "arxiv": "2606.00001", "title": "Upgrade vs Ref", "is_preprint": True},
                    {"source": "zotero:S1", "doi": "", "arxiv": "2606.00002", "title": "Suppressed Upgrade", "is_preprint": True},
                    {"source": "zotero:S2", "doi": "10.1000/p.suppressed", "arxiv": "2606.00002", "title": "Suppressed Upgrade", "is_preprint": False},
                    {"source": "zotero:U3", "doi": "", "arxiv": "2606.00003", "title": "Upgrade Dup", "is_preprint": True},
                    {"source": "zotero:H4", "doi": "", "arxiv": "2606.00004", "title": "Hard Suppressed", "is_preprint": True},
                ],
                "local_pdfs": [
                    {"source": "pdf:z.pdf", "doi": "10.1000/p.zot", "arxiv": "", "title": "Zotero Paper", "is_preprint": False},
                    {"source": "pdf:l.pdf", "doi": "10.1000/p.local", "arxiv": "", "title": "Local Paper", "is_preprint": False},
                ],
                "news_seen": [],
                "counts": {
                    "hard_exclusions": 2, "reference_list": 2, "vault_notes": 2,
                    "zotero_library": 9, "local_pdfs": 2, "news_seen": 0,
                },
            }
            prec_brief = {
                "tier_a": [
                    {"title": "Hard Paper", "doi": "10.1000/p.hard"},
                    {"title": "Hard Paper", "doi": "10.1000/p.hard"},
                    {"title": "Hard Suppressed", "doi": "10.1000/p.hardsup", "arxiv_id": "2606.00004"},
                    {"title": "Upgrade Dup", "doi": "10.1000/p.upg3", "arxiv_id": "2606.00003"},
                    {"title": "Upgrade Dup", "doi": "10.1000/p.upg3", "arxiv_id": "2606.00003"},
                    {"title": "Upgrade vs Ref", "doi": "10.1000/p.upg1", "arxiv_id": "2606.00001"},
                    {"title": "Ref Paper", "doi": "10.1000/p.ref"},
                    {"title": "Vault Paper", "doi": "10.1000/p.vault"},
                    {"title": "Zotero Paper", "doi": "10.1000/p.zot"},
                    {"title": "Suppressed Upgrade", "doi": "10.1000/p.suppressed", "arxiv_id": "2606.00002"},
                    {"title": "Local Paper", "doi": "10.1000/p.local"},
                    {"title": "Brand New Paper", "doi": "10.1000/p.clean"},
                ]
            }
            prec_rep = rb_mod.check_brief_dedup(prec_brief, prec_ledger)
            statuses = [r["status"] for r in prec_rep["papers"]]
            assert statuses == [
                "HARD_DUPLICATE",
                "HARD_DUPLICATE",
                "HARD_DUPLICATE",
                "STATUS_UPGRADE",
                "INTERNAL_DUPLICATE",
                "STATUS_UPGRADE",
                "IN_REFERENCE_LIST",
                "IN_VAULT_NOTES",
                "IN_ZOTERO",
                "IN_ZOTERO",
                "IN_LOCAL_LIBRARY",
                "CLEAN",
            ], statuses
            # Confirm hard_exclusions suppresses Zotero STATUS_UPGRADE hit to IN_ZOTERO
            assert all(h["severity"] != "STATUS_UPGRADE" for h in prec_rep["papers"][2]["hits"])
            assert prec_rep["summary"]["in_zotero"] == 2
            assert prec_rep["summary"]["status_upgrade"] == 2
            assert prec_rep["summary"]["hard_duplicate"] == 3
            assert prec_rep["summary"]["internal_duplicate"] == 1
            assert prec_rep["summary"]["clean"] == 1

            # Legacy Phase 1 ledger (no zotero_library key) remains compatible
            legacy_ledger = {
                "version": 1,
                "hard_exclusions": [{"source": "old.json", "doi": "10.1000/old.1", "arxiv": "", "title": "Old"}],
                "reference_list": [],
                "vault_notes": [],
                "local_pdfs": [],
                "news_seen": [],
                "counts": {"hard_exclusions": 1, "reference_list": 0, "vault_notes": 0, "local_pdfs": 0, "news_seen": 0},
            }
            leg_rep = rb_mod.check_brief_dedup([
                {"title": "Old", "doi": "10.1000/old.1"},
                {"title": "Fresh", "doi": "10.1000/fresh.1"},
            ], legacy_ledger)
            assert [r["status"] for r in leg_rep["papers"]] == ["HARD_DUPLICATE", "CLEAN"]
            assert leg_rep["summary"]["in_zotero"] == 0

            # ------------------------------------------------------------------
            # 5. radar_brief.py render --sync-candidates
            # ------------------------------------------------------------------
            sync_vault = init_test_vault(tmp_p, "SyncVaultP2")
            sync_brief = {
                "date": "2026-12-21",
                "title": "Phase 2 Sync Brief",
                "coverage_note": "Offline test window.",
                "tier_a": [
                    {
                        "title": "Verified Paper Alpha",
                        "authors": "Alice Chen, Bob Wang",
                        "venue": "IEEE TAC",
                        "pub_date": "2026-12-18",
                        "time_tag": "本周新作",
                        "doi": "10.1000/alpha.1",
                        "read_basis": "L2 据摘要",
                        "summary": "Alpha summary.",
                        "topics": ["Control"],
                    },
                    {
                        "title": "Retracted Paper Beta",
                        "authors": "Carol Li",
                        "venue": "Demo J",
                        "pub_date": "2026-12-17",
                        "time_tag": "本周新作",
                        "doi": "10.1000/beta.2",
                        "is_retracted": True,
                        "read_basis": "L2 据摘要",
                        "summary": "Retracted work.",
                    },
                ],
                "tier_b": [
                    {
                        "title": "Verified Paper Gamma",
                        "authors": ["Dan Xu"],
                        "venue": "arXiv",
                        "pub_date": "2026-12-16",
                        "time_tag": "本周新作",
                        "arxiv_id": "2612.01234",
                        "read_basis": "L2 据摘要",
                        "summary": "Gamma summary.",
                    },
                ],
                "tier_c": [],
                "news": [],
            }
            sb_path = tmp_p / "sync_brief.json"
            sb_path.write_text(json.dumps(sync_brief, ensure_ascii=False), encoding="utf-8")
            sync_cfg = tmp_p / "sync_cfg.json"
            sync_cfg.write_text(json.dumps({
                "default_profile": "p1",
                "profiles": {
                    "p1": {
                        "sync_to_obsidian_domain": "Radar-Profile-Domain",
                        "sync_tiers": ["A"],
                    }
                },
            }), encoding="utf-8")

            # Opt-in guard: omitted --sync-candidates -> sync_candidates is None, MOC untouched
            mocs_before = set(sync_vault.rglob("*Radar-Profile-Domain*.md"))
            r_opt = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--config", str(sync_cfg),
                "--vault", str(sync_vault), "--out-dir", str(tmp_p / "sync_out_1"),
            ])
            assert r_opt["sync_candidates"] is None
            assert isinstance(r_opt["warnings"], list)
            assert set(sync_vault.rglob("*Radar-Profile-Domain*.md")) == mocs_before

            # Default tier A + retracted skip + idempotent re-run
            r_def = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--no-config", "--vault", str(sync_vault),
                "--sync-candidates", "--sync-domain", "Radar-Default",
                "--out-dir", str(tmp_p / "sync_out_2"),
            ])
            sc_def = r_def["sync_candidates"]
            assert sc_def["status"] == "ok" and sc_def["count"] == 1 and sc_def["domain"] == "Radar-Default"
            assert any("retract" in w.lower() for w in r_def["warnings"]), r_def["warnings"]
            moc_def = pathlib.Path(sc_def["result"]["moc_path"])
            assert moc_def.is_file() and moc_def.resolve().is_relative_to(sync_vault.resolve())
            moc_txt = moc_def.read_text(encoding="utf-8")
            assert "10.1000/alpha.1" in moc_txt and "10.1000/beta.2" not in moc_txt and "2612.01234" not in moc_txt

            r_def_again = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--no-config", "--vault", str(sync_vault),
                "--sync-candidates", "--sync-domain", "Radar-Default",
                "--out-dir", str(tmp_p / "sync_out_2"),
            ])
            assert r_def_again["sync_candidates"]["status"] == "ok"
            assert r_def_again["sync_candidates"]["result"]["added_count"] == 0
            assert r_def_again["sync_candidates"]["result"]["skipped_duplicates"] == 1
            moc_txt_2 = moc_def.read_text(encoding="utf-8")
            assert moc_txt_2 == moc_txt
            assert sum(1 for ln in moc_txt_2.splitlines() if "10.1000/alpha.1" in ln) == 1

            # Explicit --sync-tiers A,B
            r_ab = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--no-config", "--vault", str(sync_vault),
                "--sync-candidates", "--sync-domain", "Radar-AB", "--sync-tiers", "A,B",
                "--out-dir", str(tmp_p / "sync_out_3"),
            ])
            assert r_ab["sync_candidates"]["status"] == "ok" and r_ab["sync_candidates"]["count"] == 2
            moc_ab_txt = pathlib.Path(r_ab["sync_candidates"]["result"]["moc_path"]).read_text(encoding="utf-8")
            assert "10.1000/alpha.1" in moc_ab_txt and "2612.01234" in moc_ab_txt and "10.1000/beta.2" not in moc_ab_txt

            # Profile sync_to_obsidian_domain (no --sync-domain)
            r_prof = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--config", str(sync_cfg),
                "--vault", str(sync_vault), "--sync-candidates",
                "--out-dir", str(tmp_p / "sync_out_4"),
            ])
            assert r_prof["sync_candidates"]["status"] == "ok"
            assert r_prof["sync_candidates"]["domain"] == "Radar-Profile-Domain"
            assert pathlib.Path(r_prof["sync_candidates"]["result"]["moc_path"]).is_file()

            # RESEARCH_LETS_GO_VAULT with --no-config (no --vault)
            r_env = _run_cli_json(
                [
                    PY, "-B", "scripts/radar_brief.py", "render",
                    "--input", str(sb_path), "--no-config",
                    "--sync-candidates", "--sync-domain", "Radar-Env-Vault",
                    "--out-dir", str(tmp_p / "sync_out_5"),
                ],
                extra_env={"RESEARCH_LETS_GO_VAULT": str(sync_vault)},
            )
            assert r_env["sync_candidates"]["status"] == "ok"
            moc_env = pathlib.Path(r_env["sync_candidates"]["result"]["moc_path"])
            assert moc_env.is_file() and moc_env.resolve().is_relative_to(sync_vault.resolve())

            # Empty tier & retracted-only -> skipped
            r_empty = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(sb_path), "--no-config", "--vault", str(sync_vault),
                "--sync-candidates", "--sync-domain", "Radar-Empty", "--sync-tiers", "C",
                "--out-dir", str(tmp_p / "sync_out_6"),
            ])
            assert r_empty["sync_candidates"] == {
                "status": "skipped", "reason": "no_matching_papers", "domain": "Radar-Empty", "count": 0,
            }
            ret_only_p = tmp_p / "ret_only.json"
            ret_only_p.write_text(json.dumps({
                "date": "2026-12-21",
                "title": "Retracted Only",
                "coverage_note": "Only retracted.",
                "tier_a": [sync_brief["tier_a"][1]],
            }, ensure_ascii=False), encoding="utf-8")
            r_ret = _run_cli_json([
                PY, "-B", "scripts/radar_brief.py", "render",
                "--input", str(ret_only_p), "--no-config", "--vault", str(sync_vault),
                "--sync-candidates", "--sync-domain", "Radar-Ret",
                "--out-dir", str(tmp_p / "sync_out_7"),
            ])
            assert r_ret["sync_candidates"] == {
                "status": "skipped", "reason": "no_matching_papers", "domain": "Radar-Ret", "count": 0,
            }

            # Up-front validation failures exit non-zero BEFORE writing HTML/MD
            bad_sync_cases = (
                ("bad_tier", ["--no-config", "--vault", str(sync_vault), "--sync-candidates", "--sync-domain", "D", "--sync-tiers", "Z"]),
                ("trailing_comma", ["--no-config", "--vault", str(sync_vault), "--sync-candidates", "--sync-domain", "D", "--sync-tiers", "A,"]),
                ("no_domain", ["--no-config", "--vault", str(sync_vault), "--sync-candidates"]),
                ("no_vault", ["--no-config", "--sync-candidates", "--sync-domain", "D"]),
            )
            for tag, extra_args in bad_sync_cases:
                bad_out = tmp_p / f"sync_fail_{tag}"
                _run_cli(
                    [PY, "-B", "scripts/radar_brief.py", "render", "--input", str(sb_path), "--out-dir", str(bad_out)]
                    + extra_args,
                    expect_ok=False,
                )
                if bad_out.exists():
                    written = [p for p in bad_out.iterdir() if p.suffix in (".html", ".md")]
                    assert not written, f"Case {tag} wrote files before failing: {written}"

            # ------------------------------------------------------------------
            # 6. radar.config.example.json, presets & automation templates
            # ------------------------------------------------------------------
            phase2_keys = (
                "sync_to_obsidian_domain",
                "sync_tiers",
                "auto_include_vault_notes",
                "include_zotero",
                "zotero_data_dir",
            )
            ex_cfg = json.loads((REPO_ROOT / "radar.config.example.json").read_text(encoding="utf-8"))
            ex_prof = ex_cfg["profiles"][ex_cfg["default_profile"]]
            for k in phase2_keys:
                assert k in ex_prof, f"radar.config.example.json missing {k}"

            preset_dir = REPO_ROOT / "extras" / "radar-presets"
            preset_names = ("ai-ml.json", "robotics-control.json", "biomed-life-sciences.json")
            repo_slug_re = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
            merged_profiles: dict[str, Any] = {}
            for pname in preset_names:
                pp = preset_dir / pname
                assert pp.is_file(), f"Missing preset: {pp}"
                pdata = json.loads(pp.read_text(encoding="utf-8"))
                dp = pdata.get("default_profile")
                assert isinstance(dp, str) and dp and dp in pdata.get("profiles", {}), pname
                prof = pdata["profiles"][dp]
                for k in phase2_keys:
                    assert k in prof, f"{pname} missing {k}"
                assert prof["output_dir"] == "" and prof["mode"] == "light", pname
                issns = prof.get("venue_issns")
                assert isinstance(issns, list) and len(issns) > 0, pname
                for raw_issn in issns:
                    assert sp_mod.normalize_issn(raw_issn) == raw_issn, (pname, raw_issn)
                feeds = prof.get("news_feeds")
                assert isinstance(feeds, list) and len(feeds) > 0, pname
                for fd in feeds:
                    assert isinstance(fd.get("url"), str) and fd["url"].startswith(("http://", "https://")), (pname, fd)
                    assert fd.get("tier") in ("N1", "N2", "N3"), (pname, fd)
                    assert fd.get("category") in fn_mod.VALID_CATEGORIES, (pname, fd)
                repos = prof.get("github_repos")
                assert isinstance(repos, list) and len(repos) > 0, pname
                for rp in repos:
                    assert isinstance(rp, str) and repo_slug_re.fullmatch(rp), (pname, rp)

                b_feeds, _inc, _exc, _wd, b_warns = fn_mod._load_config_bundle(pp)
                assert b_warns == [] and len(b_feeds) > 0, (pname, b_warns)
                s_prof, s_id = sp_mod._load_scan_config(str(pp))
                assert s_id == dp and s_prof["venue_issns"] == issns
                r_p, r_id = rb_mod.load_radar_profile(str(pp))
                assert r_id == dp and r_p["mode"] == "light"
                merged_profiles[dp] = prof

            merged_p = tmp_p / "merged_presets.json"
            merged_p.write_text(json.dumps({
                "default_profile": "ai-ml",
                "profiles": merged_profiles,
            }, ensure_ascii=False), encoding="utf-8")
            for pid in merged_profiles:
                _, _, _, _, m_warns = fn_mod._load_config_bundle(merged_p, pid)
                assert m_warns == [], (pid, m_warns)
                _, sid = sp_mod._load_scan_config(str(merged_p), pid)
                _, rid = rb_mod.load_radar_profile(str(merged_p), pid)
                assert sid == pid and rid == pid

            presets_readme = preset_dir / "README.md"
            auto_readme = REPO_ROOT / "extras" / "weekly-radar" / "README.md"
            assert presets_readme.is_file() and auto_readme.is_file()
            auto_txt = auto_readme.read_text(encoding="utf-8")
            assert "chat_reply" in auto_txt and "attachments" in auto_txt and "mentions" in auto_txt
            ps_blocks = re.findall(r"```powershell\s*\n(.*?)```", auto_txt, flags=re.DOTALL)
            assert ps_blocks and any("scan-venues" in b and "fetch_news.py" in b for b in ps_blocks)
            assert "schtasks" in auto_txt
            xml_m = re.search(r"```xml\s*\n(.*?)```", auto_txt, flags=re.DOTALL)
            assert xml_m, "Missing embedded launchd XML block in extras/weekly-radar/README.md"
            plist_obj = plistlib.loads(xml_m.group(1).encode("utf-8"))
            assert "Label" in plist_obj and "ProgramArguments" in plist_obj and "StartCalendarInterval" in plist_obj

            # Relative Markdown links inside extras READMEs + extras/ refs from main docs
            md_link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
            for doc_p in (presets_readme, auto_readme):
                dtxt = doc_p.read_text(encoding="utf-8")
                for m in md_link_re.finditer(dtxt):
                    raw_tgt = m.group(1).strip().split("#", 1)[0].strip()
                    if not raw_tgt or raw_tgt.startswith(("http://", "https://", "mailto:", "mirasim:")):
                        continue
                    assert (doc_p.parent / raw_tgt).resolve().exists(), f"Broken link in {doc_p}: {raw_tgt}"

            bt_extras_re = re.compile(r"`(extras/[^`\s]+)`")
            for rel_doc in ("README.md", "README_EN.md", "references/weekly-radar.md"):
                dp = REPO_ROOT / rel_doc
                dtxt = dp.read_text(encoding="utf-8")
                for m in md_link_re.finditer(dtxt):
                    raw_tgt = m.group(1).strip().split("#", 1)[0].strip()
                    if "extras/" in raw_tgt and not raw_tgt.startswith(("http://", "https://")):
                        assert (dp.parent / raw_tgt).resolve().exists(), f"Broken extras link in {rel_doc}: {raw_tgt}"
                for m in bt_extras_re.finditer(dtxt):
                    raw_ref = m.group(1).strip().rstrip(".,;:")
                    if "<" in raw_ref or "*" in raw_ref:
                        continue
                    assert (REPO_ROOT / raw_ref).resolve().exists(), f"Broken extras ref in {rel_doc}: {raw_ref}"

            # Personal path lint across all 5 extras files
            personal_path_re = re.compile(
                r"(?:"
                r"(?<![A-Za-z0-9_])(?:/Users/|/home/)[A-Za-z0-9._-]+"
                r"|(?<![A-Za-z0-9_])[A-Za-z]:[/\\]{1,2}Users[/\\]{1,2}[A-Za-z0-9._-]+"
                r"|(?<![A-Za-z0-9_\\])[D-Z]:[/\\]{1,2}[A-Za-z0-9_\u4e00-\u9fff][A-Za-z0-9._\u4e00-\u9fff-]*"
                r")",
                flags=re.IGNORECASE,
            )
            for ep in (presets_readme, auto_readme) + tuple(preset_dir / n for n in preset_names):
                etxt = ep.read_text(encoding="utf-8")
                assert not personal_path_re.search(etxt), f"Personal path detected in {ep}"
    finally:
        _restore_env()

    leaked_after = _snap_temp_entries()
    assert leaked_after - leaked_before == set(), f"Leaked temp dirs: {sorted(leaked_after - leaked_before)}"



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
    ("14_optional_paper_console", "Optional DataviewJS Paper Console, entity-safe highlight & live Customize Drawer", test_14_optional_paper_console),
    ("15_optional_departure_home", "Optional DataviewJS Departure Home 8-animal scenic launchpad & Inbox capture", test_15_optional_departure_home),
    ("16_weekly_radar_offline", "Stage 1R Weekly Radar (scan-venues, DataCite/retraction, RSS/Atom news, dedup & dual renderer)", test_16_weekly_radar_offline),
    ("17_weekly_radar_phase2_offline", "Stage 1R Phase 2 (lookup-venue, candidate sync, vault-notes & Zotero dedup, presets & automation templates)", test_17_weekly_radar_phase2_offline),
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
