#!/usr/bin/env python3
"""Cross-platform installer (Windows / macOS / Linux) for Research, Let's Go! (科研-现在就出发).

Zero external dependencies (Python 3.9+ stdlib only).

Why Python instead of Bash-only:
  - On macOS / Linux: creates clean symlinks identical to `scripts/install.sh`.
  - On Windows: uses NTFS Directory Junctions (`mklink /J`) for skill directories and
    NTFS hard links (with graceful copy fallback across drives) for `rlg-*.md` / `rlg-*.toml` subagent files,
    so standard Windows users do NOT need Administrator privileges or Developer Mode!

Supported targets:
  - all (default): antigravity, claude-code, codex, deepseek-harness, kimi, zcode
  - Individual targets & aliases:
      antigravity | claude-code (claude) | codex (gpt) |
      deepseek-harness (dsh, deepseek) | kimi (kimi-code, kimi-cli) | zcode (glm, zai)

Optional lightweight token-saving PDF tooling:
  - Pass `--with-pdf-tools` to install lightweight `pymupdf` (~15 MB wheel) so `scripts/extract_pdf.py`
    can extract page-anchored text/outlines and strip reference sections locally (saving 60-85% PDF
    tokens compared to feeding raw PDF pages as images). Note: LibreOffice is NOT needed for PDF reading.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
SKILL_NAME = "research-lets-go"
SUITE_SIBLINGS = ("journal-presets", "cite-guard", "eq2word", "tab2word")
IS_WINDOWS = os.name == "nt"

TARGET_ALIASES = {
    "all": "all",
    "antigravity": "antigravity",
    "claude-code": "claude-code",
    "claude": "claude-code",
    "codex": "codex",
    "gpt": "codex",
    "deepseek-harness": "deepseek-harness",
    "dsh": "deepseek-harness",
    "deepseek": "deepseek-harness",
    "kimi": "kimi",
    "kimi-code": "kimi",
    "kimi-cli": "kimi",
    "zcode": "zcode",
    "glm": "zcode",
    "zai": "zcode",
}

ALL_TARGETS = ("antigravity", "claude-code", "codex", "deepseek-harness", "kimi", "zcode")
COPY_IGNORE_NAMES = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    "obsidian.config.local.json",
    "radar.config.local.json",
    ".DS_Store",
    ".venv",
    "venv",
    ".bin",
}


def discover_suite_skills(suite_root: Path) -> tuple[list[tuple[str, Path]], list[str]]:
    """Discover sibling Research Skill Suite repos containing SKILL.md under suite_root."""
    found: list[tuple[str, Path]] = []
    missing: list[str] = []
    for name in SUITE_SIBLINGS:
        cand = suite_root / name
        if (cand / "SKILL.md").is_file():
            found.append((name, cand.resolve()))
        else:
            missing.append(name)
    return found, missing


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


def is_windows_junction(path: Path) -> bool:
    """Detect NTFS directory junctions safely on Windows without following them.

    Uses `os.path.isjunction` (Python 3.12+) or checks `st_reparse_tag == IO_REPARSE_TAG_MOUNT_POINT`
    so OneDrive / cloud-files reparse points are never misidentified as junctions.
    """
    if not IS_WINDOWS:
        return False
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return False
    try:
        st = os.lstat(path)
        return getattr(st, "st_reparse_tag", 0) == IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def is_link_or_junction(path: Path) -> bool:
    return path.is_symlink() or is_windows_junction(path)


def same_file_or_target(a: Path, b: Path) -> bool:
    """Check whether `a` resolves to or shares the same inode/file-id as `b`."""
    try:
        if a.resolve() == b.resolve():
            return True
    except OSError:
        pass
    try:
        if a.exists() and b.exists() and os.path.samefile(a, b):
            return True
    except OSError:
        pass
    return False


def safe_remove_installed_dir(dest: Path, *, src_dir: Path = SKILL_DIR) -> bool:
    """Remove an installed skill link, Windows junction, or standalone copy WITHOUT touching src_dir."""
    if not (dest.exists() or dest.is_symlink() or is_windows_junction(dest)):
        return False
    if dest.is_symlink():
        dest.unlink()
        return True
    if is_windows_junction(dest):
        # On Windows, `os.rmdir` removes ONLY the junction entry and never deletes target contents.
        os.rmdir(dest)
        return True
    # Safety guard: NEVER delete the real source repository!
    if same_file_or_target(dest, src_dir):
        raise RuntimeError(f"Refusing to remove source repository itself: {dest}")
    if dest.is_dir():
        shutil.rmtree(dest)
        return True
    dest.unlink()
    return True


def _copy_skill_tree(src: Path, dest: Path) -> None:
    def _ignore(_cur: str, names: list[str]) -> set[str]:
        return {n for n in names if n in COPY_IGNORE_NAMES or n.endswith(".pyc")}

    shutil.copytree(src, dest, ignore=_ignore)


def link_skill_dir(
    dest_parent: Path,
    label: str,
    *,
    src_dir: Path = SKILL_DIR,
    skill_name: str = SKILL_NAME,
    mode: str = "auto",
    force: bool = False,
) -> dict[str, str]:
    dest = dest_parent / skill_name
    dest_parent.mkdir(parents=True, exist_ok=True)

    exists_any = dest.exists() or dest.is_symlink() or is_windows_junction(dest)
    if exists_any:
        if is_link_or_junction(dest) and same_file_or_target(dest, src_dir) and mode != "copy":
            return {"status": "ok", "label": label, "dest": str(dest), "method": "existing-link"}
        if not force:
            return {
                "status": "skip",
                "label": label,
                "dest": str(dest),
                "method": "exists",
                "detail": "already exists (pass --force to replace)",
            }
        safe_remove_installed_dir(dest, src_dir=src_dir)

    if mode == "copy":
        _copy_skill_tree(src_dir, dest)
        return {"status": "copied", "label": label, "dest": str(dest), "method": "copy"}

    if IS_WINDOWS:
        # 1. Try NTFS Directory Junction (works without Admin or Developer Mode)
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(dest), str(src_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0 and (dest.exists() or is_windows_junction(dest)):
            return {"status": "linked", "label": label, "dest": str(dest), "method": "junction"}
        # 2. Try native symlink (works when Developer Mode or Admin is enabled)
        try:
            os.symlink(src_dir, dest, target_is_directory=True)
            return {"status": "linked", "label": label, "dest": str(dest), "method": "symlink"}
        except OSError:
            pass
        # 3. Clean fallback copy (e.g., non-NTFS / network drives)
        _copy_skill_tree(src_dir, dest)
        return {"status": "copied", "label": label, "dest": str(dest), "method": "copy-fallback"}

    os.symlink(src_dir, dest, target_is_directory=True)
    return {"status": "linked", "label": label, "dest": str(dest), "method": "symlink"}


def link_subagent_file(
    src: Path,
    agents_dest: Path,
    label: str,
    *,
    mode: str = "auto",
    force: bool = False,
) -> dict[str, str]:
    agents_dest.mkdir(parents=True, exist_ok=True)
    dest = agents_dest / src.name
    exists_any = dest.exists() or dest.is_symlink()

    if exists_any:
        if same_file_or_target(dest, src) and mode != "copy":
            return {"status": "ok", "label": f"{label} ({src.name})", "dest": str(dest), "method": "existing-link"}
        if not force:
            return {
                "status": "skip",
                "label": f"{label} ({src.name})",
                "dest": str(dest),
                "method": "exists",
                "detail": "already exists (pass --force to replace)",
            }
        dest.unlink()

    if mode == "copy":
        shutil.copy2(src, dest)
        return {"status": "copied", "label": f"{label} ({src.name})", "dest": str(dest), "method": "copy"}

    if IS_WINDOWS:
        # 1. Symlink (if Developer Mode enabled)
        try:
            os.symlink(src, dest)
            return {"status": "linked", "label": f"{label} ({src.name})", "dest": str(dest), "method": "symlink"}
        except OSError:
            pass
        # 2. NTFS Hard Link (requires NO Admin rights and stays 100% live-synced on same drive)
        try:
            os.link(src, dest)
            return {"status": "linked", "label": f"{label} ({src.name})", "dest": str(dest), "method": "hardlink"}
        except OSError:
            pass
        # 3. Cross-drive fallback copy
        shutil.copy2(src, dest)
        return {"status": "copied", "label": f"{label} ({src.name})", "dest": str(dest), "method": "copy-fallback"}

    os.symlink(src, dest)
    return {"status": "linked", "label": f"{label} ({src.name})", "dest": str(dest), "method": "symlink"}


def collect_target_plan(
    target: str,
    scope: str,
    project_dir: Path,
    home_dir: Path | None = None,
) -> tuple[list[tuple[Path, str]], list[tuple[Path, Path, str]]]:
    """Return (skill_dir_destinations, subagent_file_destinations) for chosen target(s)."""
    home = home_dir or Path.home()
    root = home if scope == "global" else project_dir.resolve()
    chosen = list(ALL_TARGETS) if target == "all" else [target]

    skill_dests: list[tuple[Path, str]] = []
    seen_skill_dirs: set[Path] = set()
    agent_dests: list[tuple[Path, Path, str]] = []
    seen_agent_pairs: set[tuple[Path, Path]] = set()

    def add_skill(parent: Path, label: str) -> None:
        key = parent.resolve() if parent.exists() else parent
        if key not in seen_skill_dirs:
            seen_skill_dirs.add(key)
            skill_dests.append((parent, label))

    def add_agents(src_dir: Path, dest_dir: Path, label: str, pattern: str = "rlg-*.md") -> None:
        if not src_dir.exists():
            return
        for src in sorted(src_dir.glob(pattern)):
            pair = (src.resolve(), dest_dir)
            if pair not in seen_agent_pairs:
                seen_agent_pairs.add(pair)
                agent_dests.append((src, dest_dir, label))

    for t in chosen:
        if t == "antigravity":
            if scope == "global":
                add_skill(root / ".agents" / "skills", "Antigravity (global ~/.agents/skills)")
                add_skill(root / ".gemini" / "config" / "skills", "Antigravity (global ~/.gemini/config/skills)")
            else:
                add_skill(root / ".agents" / "skills", "Antigravity (project .agents/skills)")
        elif t == "claude-code":
            add_skill(root / ".claude" / "skills", f"Claude Code ({scope} .claude/skills)")
            add_agents(
                SKILL_DIR / "adapters" / "claude-code" / "agents",
                root / ".claude" / "agents",
                f"Claude Code ({scope} .claude/agents)",
            )
        elif t == "codex":
            if scope == "global":
                add_skill(root / ".codex" / "skills", "Codex CLI (global ~/.codex/skills)")
                add_skill(root / ".agents" / "skills", "Codex CLI (global ~/.agents/skills)")
            else:
                add_skill(root / ".agents" / "skills", "Codex CLI (project .agents/skills)")
            add_agents(
                SKILL_DIR / "adapters" / "gpt" / "agents",
                root / ".codex" / "agents",
                f"Codex CLI ({scope} .codex/agents)",
                pattern="rlg-*.toml",
            )
        elif t == "deepseek-harness":
            add_skill(root / ".dsh" / "skills", f"DeepSeek Harness ({scope} .dsh/skills)")
            add_skill(root / ".agents" / "skills", f"DeepSeek Harness ({scope} .agents/skills)")
        elif t == "kimi":
            add_skill(root / ".kimi" / "skills", f"Kimi CLI ({scope} .kimi/skills)")
            add_skill(root / ".kimi-code" / "skills", f"Kimi Code ({scope} .kimi-code/skills)")
            add_skill(root / ".agents" / "skills", f"Kimi Code ({scope} .agents/skills)")
            add_agents(
                SKILL_DIR / "adapters" / "kimi" / "agents",
                root / ".kimi" / "agents",
                f"Kimi CLI ({scope} .kimi/agents)",
            )
            add_agents(
                SKILL_DIR / "adapters" / "kimi" / "agents",
                root / ".kimi-code" / "agents",
                f"Kimi Code ({scope} .kimi-code/agents)",
            )
        elif t == "zcode":
            add_skill(root / ".zcode" / "skills", f"ZCode ({scope} .zcode/skills)")
            add_skill(root / ".agents" / "skills", f"ZCode ({scope} .agents/skills)")
            add_agents(
                SKILL_DIR / "adapters" / "zcode" / "agents",
                root / ".zcode" / "agents",
                f"ZCode ({scope} .zcode/agents)",
            )

    return skill_dests, agent_dests


def detect_pdf_environment() -> dict[str, Any]:
    """Detect lightweight local PDF text/render backends (no heavy 1GB LibreOffice needed)."""
    py_mods: dict[str, bool] = {}
    try:
        __import__("pymupdf")
        py_mods["fitz"] = True
    except ImportError:
        try:
            __import__("fitz")
            py_mods["fitz"] = True
        except ImportError:
            py_mods["fitz"] = False
    for mod in ("pypdf", "pdfplumber"):
        try:
            __import__(mod)
            py_mods[mod] = True
        except ImportError:
            py_mods[mod] = False

    cli_bins = {
        "pdftotext": shutil.which("pdftotext") or "",
        "pdfinfo": shutil.which("pdfinfo") or "",
        "pdftoppm": shutil.which("pdftoppm") or "",
    }
    text_ready = py_mods["fitz"] or bool(cli_bins["pdftotext"]) or py_mods["pypdf"] or py_mods["pdfplumber"]
    render_ready = py_mods["fitz"] or bool(cli_bins["pdftoppm"])

    recommended_backend = (
        "pymupdf (fitz)"
        if py_mods["fitz"]
        else (
            "poppler (pdftotext)"
            if cli_bins["pdftotext"]
            else (
                "pypdf"
                if py_mods["pypdf"]
                else ("pdfplumber" if py_mods["pdfplumber"] else "none")
            )
        )
    )
    hint = (
        "Fast local PDF extraction is ready! Use `python scripts/extract_pdf.py brief <paper.pdf>` to save 65-85% tokens."
        if text_ready
        else (
            "No local PDF text extractor detected. Run `python scripts/install.py --with-pdf-tools` "
            "(installs lightweight ~15MB `pymupdf`) to enable token-saving local PDF reading."
        )
    )
    return {
        "platform": platform.system(),
        "python": sys.version.split()[0],
        "python_modules": py_mods,
        "cli_binaries": cli_bins,
        "text_extraction_ready": text_ready,
        "figure_render_ready": render_ready,
        "recommended_backend": recommended_backend,
        "libreoffice_needed_for_pdf": False,
        "hint": hint,
    }


def _build_pdf_pip_attempts(in_venv: bool, python_exe: str | None = None) -> list[list[str]]:
    """Build ordered pip install fallback commands (never passing `--user` inside virtualenvs)."""
    py = python_exe or sys.executable
    if in_venv:
        return [
            [py, "-m", "pip", "install", "--upgrade", "pymupdf"],
            [py, "-m", "pip", "install", "pypdf"],
        ]
    return [
        [py, "-m", "pip", "install", "--user", "--upgrade", "pymupdf"],
        [py, "-m", "pip", "install", "--user", "--break-system-packages", "pymupdf"],
        [py, "-m", "pip", "install", "--user", "pypdf"],
        [py, "-m", "pip", "install", "--user", "--break-system-packages", "pypdf"],
    ]


def install_lightweight_pdf_tools(force: bool = False) -> dict[str, Any]:
    """Install lightweight `pymupdf` (~15MB wheel) for fast, token-saving PDF text extraction & selective figure rendering."""
    env_before = detect_pdf_environment()
    if env_before["python_modules"]["fitz"] and not force:
        return {
            "status": "already_installed",
            "package": "pymupdf",
            "message": "pymupdf (fitz) is already installed.",
        }

    in_venv = (
        getattr(sys, "base_prefix", sys.prefix) != sys.prefix
        or hasattr(sys, "real_prefix")
        or bool(os.environ.get("CONDA_PREFIX"))
    )
    attempts = _build_pdf_pip_attempts(in_venv)
    last_err = ""
    for cmd in attempts:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode == 0:
            pkg = cmd[-1]
            return {
                "status": "installed",
                "package": pkg,
                "command": " ".join(cmd),
            }
        last_err = (proc.stderr or proc.stdout or "").strip()[-400:]

    return {
        "status": "failed",
        "package": "pymupdf",
        "error": last_err or "pip install failed",
        "manual_hint": (
            "Install manually with `pip install pymupdf` (lightweight ~15MB wheel) "
            "or install Poppler (`brew install poppler` on macOS, `winget install oschwartz10612.Poppler` on Windows)."
        ),
    }


def run_uninstall(
    skill_dests: list[tuple[Path, str]],
    agent_dests: list[tuple[Path, Path, str]],
    *,
    extra_skills: list[tuple[str, Path]] | None = None,
) -> list[dict[str, str]]:
    actions: list[dict[str, str]] = []
    skill_entries: list[tuple[str, Path]] = [(SKILL_NAME, SKILL_DIR)] + list(extra_skills or [])
    for s_name, s_dir in skill_entries:
        for parent, label in skill_dests:
            dest = parent / s_name
            item_label = label if s_name == SKILL_NAME else f"{label} [{s_name}]"
            if dest.exists() or dest.is_symlink() or is_windows_junction(dest):
                safe_remove_installed_dir(dest, src_dir=s_dir)
                actions.append({"status": "removed", "label": item_label, "dest": str(dest)})
            else:
                actions.append({"status": "absent", "label": item_label, "dest": str(dest)})

    for src, dest_dir, label in agent_dests:
        dest = dest_dir / src.name
        if dest.exists() or dest.is_symlink():
            if dest.is_symlink() or same_file_or_target(dest, src) or dest.is_file():
                dest.unlink()
                actions.append({"status": "removed", "label": f"{label} ({src.name})", "dest": str(dest)})
        else:
            actions.append({"status": "absent", "label": f"{label} ({src.name})", "dest": str(dest)})
    return actions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Cross-platform installer (Windows / macOS / Linux) for Research, Let's Go! "
            "Supports Windows Directory Junctions (no Admin required), optional `--with-pdf-tools`, and `--check-env`."
        )
    )
    parser.add_argument(
        "--target",
        default="all",
        help="Target client: all (default) | deepseek-harness (dsh) | kimi | zcode (glm) | antigravity | claude-code | codex",
    )
    parser.add_argument("--scope", choices=["global", "project"], default="global", help="Install scope (default: global).")
    parser.add_argument("--project-dir", default=".", help="Target project directory when --scope project is used.")
    parser.add_argument(
        "--mode",
        choices=["auto", "copy"],
        default="auto",
        help="Link mode: auto (symlink on macOS/Linux; NTFS junction + hardlink on Windows) or copy.",
    )
    parser.add_argument("--force", action="store_true", help="Replace existing installed links/copies.")
    parser.add_argument("--uninstall", action="store_true", help="Remove installed links/copies for the selected target/scope.")
    parser.add_argument(
        "--with-pdf-tools",
        action="store_true",
        help="Optionally install lightweight `pymupdf` (~15MB) for token-saving local PDF reading via `scripts/extract_pdf.py`.",
    )
    parser.add_argument(
        "--with-suite",
        action="store_true",
        help=(
            "Also install/uninstall/check sibling Research Skill Suite repos "
            "(journal-presets, cite-guard, eq2word, tab2word) found under --suite-root."
        ),
    )
    parser.add_argument(
        "--suite-root",
        default="",
        help="Parent directory containing sibling suite repos when --with-suite is passed (default: parent of research-lets-go).",
    )
    parser.add_argument(
        "--check-env",
        action="store_true",
        help="Diagnose local PDF extraction tools, Obsidian/Radar config, and installed links without modifying files.",
    )
    parser.add_argument("--json", action="store_true", help="Print structured JSON output.")
    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    raw_target = args.target.strip().lower()
    if raw_target not in TARGET_ALIASES:
        raise SystemExit(
            f"Error: Unknown --target {args.target!r}. Supported: {', '.join(sorted(TARGET_ALIASES))}"
        )
    canonical_target = TARGET_ALIASES[raw_target]
    project_dir = Path(args.project_dir).expanduser().resolve()
    skill_dests, agent_dests = collect_target_plan(canonical_target, args.scope, project_dir)

    suite_root = Path(args.suite_root).expanduser().resolve() if args.suite_root else SKILL_DIR.parent
    found_suite: list[tuple[str, Path]] = []
    missing_suite: list[str] = []
    if args.with_suite:
        found_suite, missing_suite = discover_suite_skills(suite_root)

    if args.check_env:
        local_cfg = SKILL_DIR / "obsidian.config.local.json"
        radar_cfg = SKILL_DIR / "radar.config.local.json"
        link_states = []
        for s_name, s_dir in [(SKILL_NAME, SKILL_DIR)] + found_suite:
            for parent, label in skill_dests:
                dest = parent / s_name
                linked = (dest.exists() or is_link_or_junction(dest)) and same_file_or_target(dest, s_dir)
                item_label = label if s_name == SKILL_NAME else f"{label} [{s_name}]"
                link_states.append({"label": item_label, "dest": str(dest), "installed": linked or dest.exists()})
        report: dict[str, Any] = {
            "status": "ok",
            "skill_dir": str(SKILL_DIR),
            "obsidian_config_exists": local_cfg.exists(),
            "radar_config_exists": radar_cfg.exists(),
            "pdf_environment": detect_pdf_environment(),
            "targets": link_states,
        }
        if args.with_suite:
            report["suite"] = {
                "suite_root": str(suite_root),
                "found": [n for n, _ in found_suite],
                "missing": missing_suite,
            }
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"Skill root       : {SKILL_DIR}")
            print(f"Platform         : {report['pdf_environment']['platform']} (Python {report['pdf_environment']['python']})")
            print(f"Obsidian config  : {'OK' if local_cfg.exists() else 'Not configured yet (run init_obsidian_vault.py --save-config)'}")
            print(f"Radar config     : {'OK' if radar_cfg.exists() else 'Not configured yet (optional; copy radar.config.example.json to radar.config.local.json)'}")
            print(f"PDF text backend : {report['pdf_environment']['recommended_backend']}")
            print(f"PDF figure render: {'ready' if report['pdf_environment']['figure_render_ready'] else 'not installed'}")
            print(f"PDF tip          : {report['pdf_environment']['hint']}")
            if args.with_suite:
                print(f"Suite siblings   : found={[n for n, _ in found_suite]}, missing={missing_suite}")
            for item in link_states:
                flag = "OK" if item["installed"] else "NOT LINKED"
                print(f"  [{flag:10s}] {item['label']} -> {item['dest']}")
        return

    if args.uninstall:
        actions = run_uninstall(skill_dests, agent_dests, extra_skills=found_suite)
        payload: dict[str, Any] = {
            "status": "ok",
            "action": "uninstall",
            "target": canonical_target,
            "scope": args.scope,
            "results": actions,
        }
        if args.with_suite:
            payload["suite"] = {
                "suite_root": str(suite_root),
                "found": [n for n, _ in found_suite],
                "missing": missing_suite,
            }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            for a in actions:
                print(f"[{a['status'].upper()}] {a['label']}: {a['dest']}")
        return

    results: list[dict[str, str]] = []
    for parent, label in skill_dests:
        results.append(link_skill_dir(parent, label, mode=args.mode, force=args.force))
    for s_name, s_dir in found_suite:
        for parent, label in skill_dests:
            results.append(
                link_skill_dir(
                    parent,
                    f"{label} [{s_name}]",
                    src_dir=s_dir,
                    skill_name=s_name,
                    mode=args.mode,
                    force=args.force,
                )
            )
    for src, dest_dir, label in agent_dests:
        results.append(link_subagent_file(src, dest_dir, label, mode=args.mode, force=args.force))

    pdf_install_res: dict[str, Any] | None = None
    if args.with_pdf_tools:
        pdf_install_res = install_lightweight_pdf_tools(force=args.force)

    pdf_env = detect_pdf_environment()
    payload = {
        "status": "ok",
        "action": "install",
        "platform": platform.system(),
        "target": canonical_target,
        "scope": args.scope,
        "skill_dir": str(SKILL_DIR),
        "results": results,
        "pdf_tools_install": pdf_install_res,
        "pdf_environment": pdf_env,
    }
    if args.with_suite:
        payload["suite"] = {
            "suite_root": str(suite_root),
            "found": [n for n, _ in found_suite],
            "missing": missing_suite,
        }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for r in results:
            tag = r["status"].upper()
            extra = f" ({r['method']})" if r.get("method") else ""
            detail = f" — {r['detail']}" if r.get("detail") else ""
            print(f"[{tag}] {r['label']}: {r['dest']}{extra}{detail}")
        if args.with_suite:
            print(f"\n[SUITE] root={suite_root} | found={[n for n, _ in found_suite]} | missing={missing_suite}")
        if pdf_install_res:
            print(f"\n[PDF-TOOLS] {pdf_install_res['status']}: {pdf_install_res.get('package', '')}")
            if pdf_install_res.get("manual_hint"):
                print(f"  Hint: {pdf_install_res['manual_hint']}")
        print(f"\nDone! Platform={platform.system()} | Source={SKILL_DIR}")
        print(f"PDF extraction backend: {pdf_env['recommended_backend']} ({pdf_env['hint']})")


if __name__ == "__main__":
    main()
