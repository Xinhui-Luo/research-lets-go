#!/usr/bin/env python3
"""Standalone, cross-platform offline regression suite for Research, Let's Go! (科研-现在就出发).

Runs identically on Windows, macOS, and Linux with Python 3.9+ stdlib only (zero network access).

Usage:
  python tests/run_regression.py                  # Run all 13 self-contained test groups
  python tests/run_regression.py --list           # List all group IDs and descriptions
  python tests/run_regression.py --group 05 11    # Run specific groups by prefix/ID
  python tests/run_regression.py --filter pdf     # Run groups whose name matches substring
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import py_compile
import re
import subprocess
import sys
import tempfile
import time
import traceback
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
    # 1. Byte-compile all Python scripts & tests
    for py_file in sorted(SCRIPTS_DIR.glob("*.py")) + sorted((REPO_ROOT / "tests").glob("*.py")):
        py_compile.compile(str(py_file), doraise=True)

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
        assert "[[2026-Wu-Agent_Brief|简介]]" in moc_path.read_text(encoding="utf-8")
        assert "[[2026-Wu-Agent_Notes|精读]]" not in moc_path.read_text(encoding="utf-8")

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
        assert "[[2026-Wu-Agent_Brief|简介]] · [[2026-Wu-Agent_Notes|精读]]" in moc_path.read_text(encoding="utf-8")

        alpha_notes_path = pathlib.Path(r_a2["file"])
        alpha_notes_path.write_text(
            alpha_notes_path.read_text(encoding="utf-8") + "\n- KEEP_ALPHA_HUMAN_NOTE\n",
            encoding="utf-8",
        )

        # OpenAlex 10.48550/arXiv.2601.11111 matches arxiv_id 2601.11111v1 without collision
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

        # 6. POSIX `scripts/install.sh` parity test
        if os.name != "nt":
            sh_proj = tmp_path / "sh_project"
            sh_proj.mkdir()
            for tgt in ("deepseek-harness", "kimi", "zcode"):
                run_ok(["bash", "scripts/install.sh", "--target", tgt, "--scope", "project", "--project-dir", str(sh_proj)])
            assert (sh_proj / ".dsh/skills/research-lets-go/SKILL.md").exists()
            assert (sh_proj / ".kimi-code/agents/rlg-blind-peer-reviewer.md").exists()
            assert (sh_proj / ".zcode/agents/rlg-attribution-auditor.md").exists()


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
    ("13_zotero_ssot_and_classification", "Zotero read-only SSOT, dual-dimension classification, MOC/evidence isolation & sync JS", test_13_zotero_ssot_and_classification),
    ("14_mineru_archive_and_artifacts", "Guarded MinerU run, PDF/fulltext/images/translation archival, SHA-256 & health lint", test_14_mineru_archive_and_artifacts),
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
