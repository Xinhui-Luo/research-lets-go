#!/usr/bin/env python3
"""Guarded MinerU PDF processor & artifact archiver for Research, Let's Go!

Capabilities:
  1. `check`      Detect local MinerU executable & staging root from config / env / PATH.
  2. `run`        Run MinerU on a single read-only source PDF via an ASCII-safe staging copy
                  with SHA-256 verification, process-tree timeout cleanup, and status logs.
  3. `archive`    Archive original PDF + MinerU fulltext Markdown + images + optional Chinese
                  translation into the canonical Obsidian paper folder (`<Stem>/`), rewriting
                  image links to clean local `images/<file>`, verifying every image & SHA-256,
                  and syncing provenance metadata into sibling `_Brief`/`_Notes`/`_AdvisorQA`.
  4. `ingest-pdf` End-to-end pipeline: read Zotero metadata (optional) -> run MinerU -> archive.

Zero external dependencies (Python 3.9+ stdlib only). NEVER modifies Zotero's original PDF.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import save_to_obsidian as sto  # noqa: E402
import zotero_bridge as zb  # noqa: E402

MD_IMAGE_RE = re.compile(
    r"(!\[[^\]]*\]\()(<([^>]+)>|([^)\s]+))(\s+(?:\"[^\"]*\"|'[^']*'))?(\))"
)
MINERU_BACKENDS = [
    "pipeline",
    "vlm-engine",
    "hybrid-engine",
    "vlm-http-client",
    "hybrid-http-client",
    "vlm-auto-engine",
    "hybrid-auto-engine",
]


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def resolve_mineru_settings(
    cfg: dict[str, Any],
    *,
    cli_mineru: str | None = None,
    cli_staging: str | None = None,
) -> dict[str, Any]:
    m_cfg = cfg.get("mineru") if isinstance(cfg.get("mineru"), dict) else {}
    exe_str = (
        cli_mineru
        or os.environ.get("RLG_MINERU_EXECUTABLE")
        or os.environ.get("MINERU_EXECUTABLE")
        or str(m_cfg.get("executable") or "")
        or (shutil.which("mineru") or "")
    )
    staging_str = (
        cli_staging
        or os.environ.get("RLG_MINERU_STAGING_ROOT")
        or str(m_cfg.get("staging_root") or "")
        or str(Path(tempfile.gettempdir()) / "RLG_MinerURuns")
    )
    exe_path = Path(exe_str).expanduser().resolve() if exe_str else None
    staging_path = Path(staging_str).expanduser().resolve()
    env_extra = m_cfg.get("env") if isinstance(m_cfg.get("env"), dict) else {}
    return {
        "executable": exe_path,
        "staging_root": staging_path,
        "backend": str(m_cfg.get("backend") or "pipeline"),
        "method": str(m_cfg.get("method") or "auto"),
        "lang": str(m_cfg.get("lang") or "ch"),
        "timeout_sec": int(m_cfg.get("timeout_sec") or 3600),
        "env": {str(k): str(v) for k, v in env_extra.items()},
    }


def run_mineru_single_pdf(
    *,
    source_pdf: Path,
    executable: Path,
    output_dir: Path,
    backend: str = "pipeline",
    method: str = "auto",
    lang: str = "ch",
    timeout_sec: int = 3600,
    start_page: int | None = None,
    end_page: int | None = None,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    source = source_pdf.expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        raise ValueError(f"Source input must be an existing PDF file: {source}")
    if not executable.is_file():
        raise FileNotFoundError(f"MinerU executable not found: {executable}")
    if output_dir.exists():
        raise FileExistsError(f"Staging output directory already exists; refusing to overwrite: {output_dir}")
    if timeout_sec <= 0:
        raise ValueError("timeout_sec must be positive")

    output_dir.mkdir(parents=True)
    input_dir = output_dir / "input"
    raw_dir = output_dir / "raw"
    input_dir.mkdir()
    raw_dir.mkdir()

    work_pdf = input_dir / "input.pdf"
    shutil.copyfile(source, work_pdf)
    src_sha = sha256_file(source)
    wrk_sha = sha256_file(work_pdf)
    if src_sha != wrk_sha:
        raise RuntimeError("Read-only source PDF and working staging copy SHA-256 mismatch.")

    cmd = [
        str(executable),
        "-p",
        str(work_pdf),
        "-o",
        str(raw_dir),
        "-b",
        backend,
        "-m",
        method,
        "-l",
        lang,
    ]
    if start_page is not None:
        cmd.extend(["-s", str(start_page)])
    if end_page is not None:
        cmd.extend(["-e", str(end_page)])
    run_env = dict(os.environ)
    if extra_env:
        run_env.update(extra_env)

    status_obj: dict[str, Any] = {
        "started_at": now_iso(),
        "source_pdf": str(source),
        "working_pdf": str(work_pdf),
        "source_read_only": True,
        "source_pdf_sha256": src_sha,
        "command": cmd,
        "returncode": None,
        "final_status": "RUNNING",
    }
    status_path = output_dir / "production-status.json"
    status_path.write_text(json.dumps(status_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    timed_out = False
    with (output_dir / "mineru.stdout.log").open("w", encoding="utf-8") as stdout_f, (
        output_dir / "mineru.stderr.log"
    ).open("w", encoding="utf-8") as stderr_f:
        popen_kwargs: dict[str, Any] = (
            {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
            if os.name == "nt"
            else {"start_new_session": True}
        )
        proc = subprocess.Popen(cmd, stdout=stdout_f, stderr=stderr_f, env=run_env, **popen_kwargs)
        try:
            rc = proc.wait(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            timed_out = True
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            else:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.wait()
            rc = 124

    md_files = sorted(
        (p for p in raw_dir.rglob("*.md") if p.is_file() and p.stat().st_size > 0),
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    primary_md = md_files[0] if md_files else None
    images_dir = (primary_md.parent / "images") if primary_md and (primary_md.parent / "images").is_dir() else None
    final_status = (
        "MINERU_TIMEOUT"
        if timed_out
        else ("MINERU_COMPLETED_CLEAN" if rc == 0 and primary_md is not None else "MINERU_FAILED")
    )
    status_obj.update(
        {
            "finished_at": now_iso(),
            "returncode": rc,
            "output_markdown_files": len(md_files),
            "primary_markdown": str(primary_md) if primary_md else "",
            "images_dir": str(images_dir) if images_dir else "",
            "final_status": final_status,
        }
    )
    status_path.write_text(json.dumps(status_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return status_obj


def strip_frontmatter_and_top_links(md_text: str) -> tuple[dict[str, Any], str]:
    normalized = md_text.lstrip("\ufeff").replace("\r\n", "\n")
    fm: dict[str, Any] = {}
    body = normalized
    if normalized.startswith("---\n"):
        end_idx = normalized.find("\n---\n", 4)
        if end_idx != -1:
            try:
                fm = sto.parse_frontmatter_strict(normalized)
            except Exception:
                fm = {}
            body = normalized[end_idx + 5 :].lstrip("\n")
    return fm, body


def rewrite_and_copy_images(
    body_text: str,
    *,
    source_md_dir: Path,
    dest_images_dir: Path,
    extra_search_dirs: list[Path] | None = None,
) -> tuple[str, list[str], list[str]]:
    """Copy all local images referenced in Markdown into `dest_images_dir` and rewrite links to `images/<name>`."""
    copied_files: list[str] = []
    missing_refs: list[str] = []
    search_dirs = [source_md_dir] + list(extra_search_dirs or [])

    def _resolve_img(raw_ref: str) -> Path | None:
        candidates_ref = [raw_ref]
        decoded = unquote(raw_ref)
        if decoded != raw_ref:
            candidates_ref.append(decoded)
        for ref_str in candidates_ref:
            cand = (source_md_dir / ref_str).resolve()
            if cand.is_file():
                return cand
        for ref_str in candidates_ref:
            base_name = Path(ref_str).name
            for sdir in search_dirs:
                if not sdir or not sdir.is_dir():
                    continue
                c1 = sdir / ref_str
                if c1.is_file():
                    return c1.resolve()
                c2 = sdir / base_name
                if c2.is_file():
                    return c2.resolve()
        return None

    def _repl(match: re.Match[str]) -> str:
        prefix = match.group(1)
        raw_target = (match.group(3) or match.group(4) or "").strip()
        title_part = match.group(5) or ""
        suffix = match.group(6)
        if not raw_target or raw_target.startswith(("http://", "https://", "data:")):
            return match.group(0)

        resolved = _resolve_img(raw_target)
        if resolved is None:
            missing_refs.append(raw_target)
            return match.group(0)

        dest_images_dir.mkdir(parents=True, exist_ok=True)
        dest_name = resolved.name
        dest_path = dest_images_dir / dest_name
        if dest_path.exists():
            # Avoid silently clobbering a different file with the same filename
            if sha256_file(dest_path) != sha256_file(resolved):
                stem_n = resolved.stem
                ext_n = resolved.suffix
                short_h = sha256_file(resolved)[:8]
                dest_name = f"{stem_n}_{short_h}{ext_n}"
                dest_path = dest_images_dir / dest_name
        if not dest_path.exists():
            shutil.copy2(resolved, dest_path)
        if dest_name not in copied_files:
            copied_files.append(dest_name)

        new_ref = f"images/{dest_name}"
        if " " in new_ref:
            return f"{prefix}<{new_ref}>{title_part}{suffix}"
        return f"{prefix}{new_ref}{title_part}{suffix}"

    rewritten = MD_IMAGE_RE.sub(_repl, body_text)
    return rewritten, copied_files, missing_refs


def _yaml_quote(val: str) -> str:
    escaped = str(val).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()
    return f'"{escaped}"'


def _build_artifact_frontmatter(
    *,
    doc_role: str,
    title: str,
    stem: str,
    year: int,
    domain: str,
    secondary_domains: list[str],
    material_type: str,
    counted_as_academic_evidence: bool,
    zotero_key: str,
    pdf_key: str,
    doi: str,
    arxiv_id: str,
    zotero_collection: str,
    zotero_sync_status: str,
    language: str,
    pdf_file: str,
    fulltext_file: str,
    translation_file: str,
    translation_status: str,
    source_pdf_sha256: str,
    source_fulltext_sha256: str,
    mineru_status: str,
    notes_link: str,
    source_url: str,
    date_iso: str,
) -> str:
    lines = [
        "---",
        f"title: {_yaml_quote(title)}",
        f"paper_id: {_yaml_quote(stem)}",
        f"doc_role: {_yaml_quote(doc_role)}",
        f"year: {year}",
        f"date_read: {date_iso}",
        f"domain: {_yaml_quote(f'[[{sto.strip_wikilink(domain)}]]' if domain else '')}",
    ]
    if secondary_domains:
        lines.append("secondary_domains:")
        for sd in secondary_domains:
            lines.append(f"  - {_yaml_quote(f'[[{sto.strip_wikilink(sd)}]]')}")
    else:
        lines.append("secondary_domains: []")
    lines.extend(
        [
            f"material_type: {_yaml_quote(material_type)}",
            f"counted_as_academic_evidence: {'true' if counted_as_academic_evidence else 'false'}",
            f"zotero_key: {_yaml_quote(zotero_key)}",
            f"pdf_key: {_yaml_quote(pdf_key)}",
            f"zotero_uri: {_yaml_quote(f'zotero://select/library/items/{zotero_key}' if zotero_key else '')}",
            f"zotero_pdf_uri: {_yaml_quote(f'zotero://open-pdf/library/items/{pdf_key}' if pdf_key else '')}",
            f"zotero_collection: {_yaml_quote(zotero_collection)}",
            f"zotero_sync_status: {_yaml_quote(zotero_sync_status)}",
            f"doi: {_yaml_quote(doi)}",
            f"arxiv_id: {_yaml_quote(arxiv_id)}",
            f"input_scope: \"full-text\"",
            f"language: {_yaml_quote(language)}",
            f"pdf_file: {_yaml_quote(pdf_file)}",
            f"fulltext_file: {_yaml_quote(fulltext_file)}",
            f"translation_file: {_yaml_quote(translation_file)}",
            f"translation_status: {_yaml_quote(translation_status)}",
            f"source_pdf_sha256: {_yaml_quote(source_pdf_sha256)}",
            f"source_fulltext_sha256: {_yaml_quote(source_fulltext_sha256)}",
            f"mineru_status: {_yaml_quote(mineru_status)}",
            f"source: {_yaml_quote(source_url)}",
            f"notes_link: {_yaml_quote(notes_link)}",
            "tags:",
            f"  - paper/{doc_role}",
            f"  - material/{material_type}",
            "---",
        ]
    )
    return "\n".join(lines) + "\n"


def archive_artifacts(
    *,
    vault_path: Path,
    folders: dict[str, str],
    stem: str,
    title: str,
    domain: str,
    material_type: str = "academic-paper",
    secondary_domains: list[str] | None = None,
    year: int = 0,
    zotero_key: str = "",
    pdf_key: str = "",
    doi: str = "",
    arxiv_id: str = "",
    zotero_collection: str = "",
    zotero_sync_status: str = "",
    source_url: str = "",
    language: str = "en",
    pdf_src: Path | None = None,
    mineru_dir: Path | None = None,
    fulltext_md: Path | None = None,
    images_dir: Path | None = None,
    translation_md: Path | None = None,
    translation_title: str = "",
    translation_status: str = "",
    extra_image_dirs: list[Path] | None = None,
    force_pdf: bool = False,
    overwrite_translation: bool = False,
    update_moc: bool = True,
) -> dict[str, Any]:
    notes_root = vault_path / folders["ai_notes"]
    zk_clean = sto.normalize_zotero_key(zotero_key)
    pk_clean = sto.normalize_zotero_key(pdf_key)
    mat_type = material_type or "academic-paper"
    if mat_type not in sto.MATERIAL_FOLDER_MAP:
        raise ValueError(f"Invalid material_type: {mat_type!r}")
    counted_academic = mat_type == "academic-paper"

    existing_hit = sto.find_existing_paper_dir_by_zotero_key(notes_root, zk_clean) if zk_clean else None
    if existing_hit is not None:
        paper_dir, final_stem = existing_hit
    else:
        target_base = sto.resolve_target_notes_base(notes_root, domain, mat_type)
        final_stem = sto.sanitize_slug(stem)
        paper_dir = target_base / final_stem

    paper_dir.mkdir(parents=True, exist_ok=True)
    dest_images_dir = paper_dir / "images"
    today_iso = dt.date.today().isoformat()

    # 1. Original PDF archival + SHA-256 check
    archived_pdf: Path | None = None
    pdf_sha = ""
    if pdf_src is not None:
        pdf_src_res = pdf_src.expanduser().resolve()
        if not pdf_src_res.is_file():
            raise FileNotFoundError(f"Source PDF not found: {pdf_src_res}")
        src_sha = sha256_file(pdf_src_res)
        dest_pdf = paper_dir / f"{final_stem}.pdf"
        if dest_pdf.exists():
            ex_sha = sha256_file(dest_pdf)
            if ex_sha != src_sha and not force_pdf:
                raise FileExistsError(
                    f"Existing PDF at {dest_pdf} has different SHA-256 ({ex_sha[:12]} vs {src_sha[:12]}); pass --force-pdf to overwrite."
                )
            if ex_sha != src_sha:
                shutil.copy2(pdf_src_res, dest_pdf)
        else:
            shutil.copy2(pdf_src_res, dest_pdf)
        copied_sha = sha256_file(dest_pdf)
        if copied_sha != src_sha:
            raise RuntimeError("Archived PDF SHA-256 verification failed after copy.")
        archived_pdf = dest_pdf
        pdf_sha = copied_sha
    elif (paper_dir / f"{final_stem}.pdf").is_file():
        archived_pdf = paper_dir / f"{final_stem}.pdf"
        pdf_sha = sha256_file(archived_pdf)

    # 2. Resolve MinerU fulltext source
    ft_src_path: Path | None = None
    inferred_img_dir: Path | None = images_dir.expanduser().resolve() if images_dir else None
    if fulltext_md is not None:
        ft_src_path = fulltext_md.expanduser().resolve()
    elif mineru_dir is not None:
        mdir = mineru_dir.expanduser().resolve()
        cands = sorted(
            (p for p in mdir.rglob("*.md") if p.is_file() and p.stat().st_size > 0),
            key=lambda p: p.stat().st_size,
            reverse=True,
        )
        if not cands:
            raise FileNotFoundError(f"No non-empty Markdown file found inside MinerU directory: {mdir}")
        ft_src_path = cands[0]
        if inferred_img_dir is None and (ft_src_path.parent / "images").is_dir():
            inferred_img_dir = ft_src_path.parent / "images"

    existing_ft_path = paper_dir / f"{final_stem}_Fulltext.md"
    ft_exists_already = existing_ft_path.is_file()
    pdf_wikilink = f"[[{final_stem}.pdf]]" if archived_pdf else ""
    ft_wikilink = f"[[{final_stem}_Fulltext]]" if (ft_src_path or ft_exists_already) else ""
    tr_exists_already = (paper_dir / f"{final_stem}_Translation.md").is_file()
    tr_wikilink = f"[[{final_stem}_Translation]]" if (translation_md or tr_exists_already) else ""
    notes_wikilink = f"[[{final_stem}_Notes]]"
    eff_tr_status = translation_status
    if not eff_tr_status:
        if translation_md or tr_exists_already:
            eff_tr_status = "draft-unproofread"
        elif language.lower().startswith("zh"):
            eff_tr_status = "chinese-original"
        elif mat_type == "pending-fulltext":
            eff_tr_status = "not_applicable"
        else:
            eff_tr_status = "pending"

    archived_fulltext: Path | None = existing_ft_path if ft_exists_already else None
    ft_sha = ""
    copied_images: list[str] = []
    if ft_src_path is not None:
        mineru_status = "MINERU_COMPLETED_CLEAN"
    elif ft_exists_already:
        existing_ft_fm, existing_ft_body = strip_frontmatter_and_top_links(
            existing_ft_path.read_text(encoding="utf-8-sig")
        )
        ft_sha = str(existing_ft_fm.get("source_fulltext_sha256") or "") or sha256_text(existing_ft_body)
        mineru_status = str(existing_ft_fm.get("mineru_status") or "MINERU_COMPLETED_CLEAN")
    elif archived_pdf:
        mineru_status = "MINERU_PENDING"
    else:
        mineru_status = "not_applicable"

    if ft_src_path is not None:
        if not ft_src_path.is_file():
            raise FileNotFoundError(f"Fulltext Markdown not found: {ft_src_path}")
        raw_ft = ft_src_path.read_text(encoding="utf-8-sig")
        _, ft_body = strip_frontmatter_and_top_links(raw_ft)
        search_dirs = [d for d in [inferred_img_dir, ft_src_path.parent / "images"] + list(extra_image_dirs or []) if d]
        ft_body_rewritten, ft_imgs, ft_missing = rewrite_and_copy_images(
            ft_body,
            source_md_dir=ft_src_path.parent,
            dest_images_dir=dest_images_dir,
            extra_search_dirs=search_dirs,
        )
        if ft_missing:
            raise FileNotFoundError(
                f"Missing image file(s) referenced by fulltext {ft_src_path.name}: {ft_missing[:10]}"
            )
        copied_images.extend(img for img in ft_imgs if img not in copied_images)
        ft_sha = sha256_text(ft_body_rewritten)

        nav_parts: list[str] = []
        if (paper_dir / f"{final_stem}_Notes.md").is_file():
            nav_parts.append(f"[[{final_stem}_Notes|精读笔记]]")
        elif (paper_dir / f"{final_stem}_Brief.md").is_file():
            nav_parts.append(f"[[{final_stem}_Brief|简介]]")
        if tr_wikilink:
            nav_parts.append(f"[[{final_stem}_Translation|中文译文]]")
        if archived_pdf:
            nav_parts.append(f"[[{final_stem}.pdf|原版PDF]]")
        if pk_clean:
            nav_parts.append(f"[Zotero PDF](zotero://open-pdf/library/items/{pk_clean})")
        nav_bar = (
            ("> [!info] 原文证据归档（MinerU）\n> " + " · ".join(nav_parts) + "\n\n")
            if nav_parts
            else ""
        )

        fm_str = _build_artifact_frontmatter(
            doc_role="fulltext",
            title=title or final_stem,
            stem=final_stem,
            year=year,
            domain=domain,
            secondary_domains=secondary_domains or [],
            material_type=mat_type,
            counted_as_academic_evidence=counted_academic,
            zotero_key=zk_clean,
            pdf_key=pk_clean,
            doi=sto.normalize_doi(doi),
            arxiv_id=sto.normalize_arxiv(arxiv_id)[1],
            zotero_collection=zotero_collection,
            zotero_sync_status=zotero_sync_status,
            language=language,
            pdf_file=pdf_wikilink,
            fulltext_file=ft_wikilink,
            translation_file=tr_wikilink,
            translation_status=eff_tr_status,
            source_pdf_sha256=pdf_sha,
            source_fulltext_sha256=ft_sha,
            mineru_status=mineru_status,
            notes_link=notes_wikilink,
            source_url=source_url,
            date_iso=today_iso,
        )
        full_doc = fm_str + "\n" + nav_bar + ft_body_rewritten.strip() + "\n"
        _, errs = sto.validate_paper_frontmatter(full_doc, expected_role="fulltext")
        if errs:
            raise ValueError(f"Fulltext frontmatter validation failed: {errs}")
        archived_fulltext = paper_dir / f"{final_stem}_Fulltext.md"
        archived_fulltext.write_text(full_doc, encoding="utf-8")

    # 3. Optional Chinese translation archival (never overwrites existing unless --overwrite-translation)
    archived_translation: Path | None = None
    translation_action = "none"
    if translation_md is not None:
        tr_src = translation_md.expanduser().resolve()
        if not tr_src.is_file():
            raise FileNotFoundError(f"Translation Markdown not found: {tr_src}")
        dest_tr = paper_dir / f"{final_stem}_Translation.md"
        if dest_tr.exists() and not overwrite_translation:
            archived_translation = dest_tr
            translation_action = "skipped_existing"
        else:
            raw_tr = tr_src.read_text(encoding="utf-8-sig")
            tr_old_fm, tr_body = strip_frontmatter_and_top_links(raw_tr)
            # Drop old first-line inter-vault nav links from legacy 04translation files
            tr_lines = tr_body.splitlines()
            cleaned_tr_lines: list[str] = []
            dropped_legacy_nav = False
            for idx, ln in enumerate(tr_lines):
                if idx < 6 and not dropped_legacy_nav and ("[[02vault/" in ln or "[[03fulltext/" in ln):
                    dropped_legacy_nav = True
                    continue
                cleaned_tr_lines.append(ln)
            tr_body = "\n".join(cleaned_tr_lines).lstrip("\n")

            search_dirs = [d for d in [inferred_img_dir, dest_images_dir] + list(extra_image_dirs or []) if d]
            tr_body_rewritten, tr_imgs, tr_missing = rewrite_and_copy_images(
                tr_body,
                source_md_dir=tr_src.parent,
                dest_images_dir=dest_images_dir,
                extra_search_dirs=search_dirs,
            )
            if tr_missing:
                raise FileNotFoundError(
                    f"Missing image file(s) referenced by translation {tr_src.name}: {tr_missing[:10]}"
                )
            copied_images.extend(img for img in tr_imgs if img not in copied_images)

            tr_nav_parts: list[str] = []
            if (paper_dir / f"{final_stem}_Notes.md").is_file():
                tr_nav_parts.append(f"[[{final_stem}_Notes|精读笔记]]")
            elif (paper_dir / f"{final_stem}_Brief.md").is_file():
                tr_nav_parts.append(f"[[{final_stem}_Brief|简介]]")
            if ft_wikilink:
                tr_nav_parts.append(f"[[{final_stem}_Fulltext|英文原文]]")
            if archived_pdf:
                tr_nav_parts.append(f"[[{final_stem}.pdf|原版PDF]]")
            if pk_clean:
                tr_nav_parts.append(f"[Zotero PDF](zotero://open-pdf/library/items/{pk_clean})")
            tr_nav = (
                ("> [!info] 中文全文译文（不替代原 PDF 作为精确引文最终证据）\n> " + " · ".join(tr_nav_parts) + "\n\n")
                if tr_nav_parts
                else ""
            )

            tr_t = translation_title or str(tr_old_fm.get("title") or f"{title}（中文翻译）")
            tr_fm = _build_artifact_frontmatter(
                doc_role="translation",
                title=tr_t,
                stem=final_stem,
                year=year,
                domain=domain,
                secondary_domains=secondary_domains or [],
                material_type=mat_type,
                counted_as_academic_evidence=counted_academic,
                zotero_key=zk_clean,
                pdf_key=pk_clean,
                doi=sto.normalize_doi(doi),
                arxiv_id=sto.normalize_arxiv(arxiv_id)[1],
                zotero_collection=zotero_collection,
                zotero_sync_status=zotero_sync_status,
                language="zh-CN",
                pdf_file=pdf_wikilink,
                fulltext_file=ft_wikilink,
                translation_file=tr_wikilink,
                translation_status=eff_tr_status,
                source_pdf_sha256=pdf_sha,
                source_fulltext_sha256=ft_sha,
                mineru_status=mineru_status,
                notes_link=notes_wikilink,
                source_url=source_url,
                date_iso=today_iso,
            )
            tr_doc = tr_fm + "\n" + tr_nav + tr_body_rewritten.strip() + "\n"
            _, errs = sto.validate_paper_frontmatter(tr_doc, expected_role="translation")
            if errs:
                raise ValueError(f"Translation frontmatter validation failed: {errs}")
            dest_tr.write_text(tr_doc, encoding="utf-8")
            archived_translation = dest_tr
            translation_action = "written"

    # 4. Sync provenance metadata into all sibling files (_Brief / _Notes / _AdvisorQA / _Fulltext / _Translation)
    sync_fields: dict[str, str] = {}
    if pdf_wikilink:
        sync_fields["pdf_file"] = pdf_wikilink
    if ft_wikilink:
        sync_fields["fulltext_file"] = ft_wikilink
    if tr_wikilink:
        sync_fields["translation_file"] = tr_wikilink
    if eff_tr_status:
        sync_fields["translation_status"] = eff_tr_status
    if pdf_sha:
        sync_fields["source_pdf_sha256"] = pdf_sha
    if ft_sha:
        sync_fields["source_fulltext_sha256"] = ft_sha
    if mineru_status:
        sync_fields["mineru_status"] = mineru_status
    if zk_clean:
        sync_fields["zotero_key"] = zk_clean
        sync_fields["zotero_uri"] = f"zotero://select/library/items/{zk_clean}"
    if pk_clean:
        sync_fields["pdf_key"] = pk_clean
        sync_fields["zotero_pdf_uri"] = f"zotero://open-pdf/library/items/{pk_clean}"
    if zotero_collection:
        sync_fields["zotero_collection"] = zotero_collection
    if zotero_sync_status:
        sync_fields["zotero_sync_status"] = zotero_sync_status

    sto._sync_sibling_metadata(paper_dir, final_stem, sync_fields)

    # Also keep existing _Fulltext.md top navigation bar linked to _Translation when translation is added later
    if tr_wikilink and ft_src_path is None and existing_ft_path.is_file():
        ft_txt = existing_ft_path.read_text(encoding="utf-8")
        tr_nav_item = f"[[{final_stem}_Translation|中文译文]]"
        notes_nav_item = f"[[{final_stem}_Notes|精读笔记]]"
        if tr_nav_item not in ft_txt:
            if f"> {notes_nav_item}" in ft_txt:
                ft_txt = ft_txt.replace(
                    f"> {notes_nav_item}",
                    f"> {notes_nav_item} · {tr_nav_item}",
                    1,
                )
            elif "> [!info] 原文证据归档（MinerU）\n> " in ft_txt:
                ft_txt = ft_txt.replace(
                    "> [!info] 原文证据归档（MinerU）\n> ",
                    f"> [!info] 原文证据归档（MinerU）\n> {tr_nav_item} · ",
                    1,
                )
            existing_ft_path.write_text(ft_txt, encoding="utf-8")

    moc_info = None
    if update_moc and domain and any((paper_dir / f"{final_stem}{suf}.md").exists() for suf in sto.ROLE_SUFFIX.values()):
        ident = sto.PaperIdentity(
            zotero_key=zk_clean,
            pdf_key=pk_clean,
            doi=sto.normalize_doi(doi),
            arxiv_base=sto.normalize_arxiv(arxiv_id)[0],
            arxiv_raw=sto.normalize_arxiv(arxiv_id)[1],
            norm_title=sto.normalize_title(title),
        )
        moc_path, moc_action, cleared = sto.update_domain_moc(
            vault_path=vault_path,
            folders=folders,
            domain_name=sto.strip_wikilink(domain),
            year=str(year or "-"),
            stem=final_stem,
            paper_dir=paper_dir,
            summary="",
            reviewer_decision="",
            status="deep-read" if (paper_dir / f"{final_stem}_Notes.md").exists() else "skimmed",
            identity=ident,
            material_type=mat_type,
        )
        moc_info = {"path": str(moc_path), "action": moc_action, "cleared_candidates": cleared}

    return {
        "status": "ok",
        "stem": final_stem,
        "paper_dir": str(paper_dir),
        "material_type": mat_type,
        "zotero_key": zk_clean,
        "pdf_key": pk_clean,
        "archived_pdf": str(archived_pdf) if archived_pdf else "",
        "source_pdf_sha256": pdf_sha,
        "archived_fulltext": str(archived_fulltext) if archived_fulltext else "",
        "source_fulltext_sha256": ft_sha,
        "archived_translation": str(archived_translation) if archived_translation else "",
        "translation_action": translation_action,
        "copied_image_count": len(copied_images),
        "mineru_status": mineru_status,
        "moc": moc_info,
    }


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------


def cmd_check(args: argparse.Namespace) -> None:
    cfg = zb.load_local_config(args.config)
    settings = resolve_mineru_settings(cfg, cli_mineru=args.mineru, cli_staging=args.staging)
    exe = settings["executable"]
    ready = bool(exe and exe.is_file())
    version = ""
    if ready:
        try:
            proc = subprocess.run(
                [str(exe), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            version = (proc.stdout or proc.stderr or "").strip().splitlines()[0] if (proc.stdout or proc.stderr) else ""
        except Exception as exc:
            version = f"version-check-error: {exc}"
    print(
        json.dumps(
            {
                "status": "ok",
                "ready": ready,
                "executable": str(exe) if exe else "",
                "version": version,
                "staging_root": str(settings["staging_root"]),
                "backend": settings["backend"],
                "method": settings["method"],
                "lang": settings["lang"],
                "timeout_sec": settings["timeout_sec"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _make_unique_staging_dir(staging_root: Path, safe_tag: str) -> Path:
    base = staging_root / f"{safe_tag}-{time.strftime('%Y%m%d-%H%M%S')}"
    if not base.exists():
        return base
    for idx in range(1, 1000):
        cand = staging_root / f"{safe_tag}-{time.strftime('%Y%m%d-%H%M%S')}-{idx:03d}"
        if not cand.exists():
            return cand
    raise FileExistsError(f"Could not allocate unique staging directory under {staging_root}")


def cmd_run(args: argparse.Namespace) -> None:
    cfg = zb.load_local_config(args.config)
    settings = resolve_mineru_settings(cfg, cli_mineru=args.mineru, cli_staging=args.staging)
    exe = settings["executable"]
    if not exe or not exe.is_file():
        raise SystemExit(
            "Error: MinerU executable not found. Pass --mineru, set RLG_MINERU_EXECUTABLE, "
            "or configure mineru.executable in obsidian.config.local.json."
        )
    src = Path(args.input).expanduser().resolve()
    if args.output:
        out_dir = Path(args.output).expanduser().resolve()
    else:
        safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", src.stem)[:32] or "paper"
        out_dir = _make_unique_staging_dir(settings["staging_root"], safe_tag)

    res = run_mineru_single_pdf(
        source_pdf=src,
        executable=exe,
        output_dir=out_dir,
        backend=args.backend or settings["backend"],
        method=args.method or settings["method"],
        lang=args.lang or settings["lang"],
        timeout_sec=args.timeout or settings["timeout_sec"],
        start_page=args.start_page,
        end_page=args.end_page,
        extra_env=settings["env"],
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res["final_status"] != "MINERU_COMPLETED_CLEAN":
        raise SystemExit(2)


def cmd_archive(args: argparse.Namespace) -> None:
    vault_path, folders = sto.load_config(args.vault)
    res = archive_artifacts(
        vault_path=vault_path,
        folders=folders,
        stem=args.stem,
        title=args.title or args.stem,
        domain=args.domain or "",
        material_type=args.material_type or "academic-paper",
        secondary_domains=args.secondary_domains or [],
        year=int(args.year or 0),
        zotero_key=args.zotero_key or "",
        pdf_key=args.pdf_key or "",
        doi=args.doi or "",
        arxiv_id=args.arxiv_id or "",
        zotero_collection=args.zotero_collection or "",
        zotero_sync_status=args.zotero_sync_status or "",
        source_url=args.source_url or "",
        language=args.language or "en",
        pdf_src=Path(args.pdf) if args.pdf else None,
        mineru_dir=Path(args.mineru_dir) if args.mineru_dir else None,
        fulltext_md=Path(args.fulltext_md) if args.fulltext_md else None,
        images_dir=Path(args.images_dir) if args.images_dir else None,
        translation_md=Path(args.translation_md) if args.translation_md else None,
        translation_title=args.translation_title or "",
        translation_status=args.translation_status or "",
        extra_image_dirs=[Path(p) for p in (args.extra_images_dir or [])],
        force_pdf=bool(args.force_pdf),
        overwrite_translation=bool(args.overwrite_translation),
        update_moc=not bool(args.no_moc),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_ingest_pdf(args: argparse.Namespace) -> None:
    cfg = zb.load_local_config(args.config)
    vault_path, folders = sto.load_config(args.vault)
    settings = resolve_mineru_settings(cfg, cli_mineru=args.mineru, cli_staging=args.staging)
    exe = settings["executable"]
    if not exe or not exe.is_file():
        raise SystemExit("Error: MinerU executable not found; configure mineru.executable or pass --mineru.")

    meta: dict[str, Any] = {}
    if args.zotero_key:
        data_dir = zb.discover_zotero_data_dir(args.data_dir, cfg)
        if data_dir is None:
            raise SystemExit("Error: zotero.sqlite not found for --zotero-key.")
        with zb.open_zotero_ro(data_dir) as (db, _):
            col_tree = zb.build_collection_tree(db)
            try:
                row = zb.fetch_regular_item_row(db, args.zotero_key.strip().upper())
            except (LookupError, ValueError) as exc:
                raise SystemExit(f"Error: {exc}")
            meta = zb.fetch_item_record(db, data_dir, row["itemID"], row["key"], row["typeName"], col_tree)

    pdf_path_str = args.pdf or meta.get("pdf_path")
    if not pdf_path_str:
        raise SystemExit("Error: No PDF path provided or found in Zotero attachment.")
    pdf_path = Path(pdf_path_str).expanduser().resolve()

    safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", args.zotero_key or args.stem or pdf_path.stem)[:32] or "paper"
    out_dir = _make_unique_staging_dir(settings["staging_root"], safe_tag)
    run_res = run_mineru_single_pdf(
        source_pdf=pdf_path,
        executable=exe,
        output_dir=out_dir,
        backend=args.backend or settings["backend"],
        method=args.method or settings["method"],
        lang=args.lang or settings["lang"],
        timeout_sec=args.timeout or settings["timeout_sec"],
        start_page=args.start_page,
        end_page=args.end_page,
        extra_env=settings["env"],
    )
    if run_res["final_status"] != "MINERU_COMPLETED_CLEAN":
        print(json.dumps({"status": "error", "mineru": run_res}, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(2)

    if args.material_type:
        eff_mat_type = args.material_type
    elif meta:
        inferred_meta = dict(meta)
        inferred_meta["fulltext_verified"] = True
        eff_mat_type, _ = zb.infer_material_type(inferred_meta)
    else:
        eff_mat_type = "academic-paper"

    best_zcol = zb.pick_best_zotero_collection(meta.get("collection_paths") or [], args.domain)
    if meta:
        dom_clean = sto.strip_wikilink(args.domain)
        col_names = {c.get("name", "") for c in (meta.get("collections") or [])}
        z_sync_status = "verified" if dom_clean in col_names else "ZOTERO_CLASSIFICATION_PENDING"
    else:
        z_sync_status = ""

    arch_res = archive_artifacts(
        vault_path=vault_path,
        folders=folders,
        stem=args.stem,
        title=args.title or meta.get("title") or args.stem,
        domain=args.domain,
        secondary_domains=args.secondary_domains or [],
        material_type=eff_mat_type,
        year=int(args.year or meta.get("year") or 0),
        zotero_key=args.zotero_key or meta.get("zotero_key") or "",
        pdf_key=args.pdf_key or meta.get("pdf_key") or "",
        doi=args.doi or meta.get("doi") or "",
        arxiv_id=args.arxiv_id or meta.get("arxiv_id") or "",
        zotero_collection=best_zcol,
        zotero_sync_status=z_sync_status,
        source_url=meta.get("url") or "",
        language=args.language or meta.get("language") or "en",
        pdf_src=pdf_path,
        fulltext_md=Path(run_res["primary_markdown"]),
        images_dir=Path(run_res["images_dir"]) if run_res.get("images_dir") else None,
        update_moc=not bool(args.no_moc),
    )
    print(json.dumps({"status": "ok", "mineru": run_res, "archive": arch_res}, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MinerU PDF processor & artifact archiver for Research, Let's Go!")
    parser.add_argument("--config", help="Optional path to obsidian.config.local.json.")
    parser.add_argument("--vault", help="Override Obsidian vault path.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_chk = sub.add_parser("check", help="Check MinerU executable and staging configuration.")
    p_chk.add_argument("--mineru", help="Override MinerU executable path.")
    p_chk.add_argument("--staging", help="Override MinerU staging directory.")
    p_chk.set_defaults(func=cmd_check)

    p_run = sub.add_parser("run", help="Run guarded MinerU conversion on a single read-only PDF.")
    p_run.add_argument("--input", required=True, help="Source PDF path (treated strictly read-only).")
    p_run.add_argument("--output", help="Unique staging output directory (defaults under staging_root).")
    p_run.add_argument("--mineru", help="Override MinerU executable path.")
    p_run.add_argument("--staging", help="Override MinerU staging directory.")
    p_run.add_argument("--backend", choices=MINERU_BACKENDS, help="MinerU backend (MinerU 3.x & 2.x compatible).")
    p_run.add_argument("--method", choices=["auto", "txt", "ocr"], help="MinerU parsing method.")
    p_run.add_argument("--lang", help="MinerU language code (default: ch).")
    p_run.add_argument("--start-page", type=int, help="Optional 0-indexed start page (-s).")
    p_run.add_argument("--end-page", type=int, help="Optional 0-indexed end page (-e).")
    p_run.add_argument("--timeout", type=int, help="Hard timeout in seconds.")
    p_run.set_defaults(func=cmd_run)

    p_arch = sub.add_parser("archive", help="Archive PDF, MinerU fulltext, images, and optional translation into vault.")
    p_arch.add_argument("--stem", required=True, help="Paper stem (e.g. 2026-Wu-SpaceMind).")
    p_arch.add_argument("--title", help="Original paper/document title.")
    p_arch.add_argument("--domain", required=True, help="Primary research direction / domain.")
    p_arch.add_argument("--secondary-domains", nargs="*", help="Secondary research directions.")
    p_arch.add_argument("--material-type", choices=["academic-paper", "pending-fulltext", "engineering-doc"], default="academic-paper")
    p_arch.add_argument("--year", type=int, default=0)
    p_arch.add_argument("--zotero-key", help="8-char Zotero parent key.")
    p_arch.add_argument("--pdf-key", help="8-char Zotero PDF attachment key.")
    p_arch.add_argument("--doi", help="Paper DOI.")
    p_arch.add_argument("--arxiv-id", help="arXiv ID.")
    p_arch.add_argument("--zotero-collection", help="Real Zotero collection path.")
    p_arch.add_argument("--zotero-sync-status", choices=["", "verified", "ZOTERO_CLASSIFICATION_PENDING", "not_applicable"], default="")
    p_arch.add_argument("--source-url", help="Source URL.")
    p_arch.add_argument("--language", default="en")
    p_arch.add_argument("--pdf", help="Path to original PDF to copy & SHA-256 verify.")
    p_arch.add_argument("--mineru-dir", help="Path to MinerU raw output directory.")
    p_arch.add_argument("--fulltext-md", help="Direct path to an existing MinerU Markdown file.")
    p_arch.add_argument("--images-dir", help="Optional explicit directory containing MinerU images.")
    p_arch.add_argument("--extra-images-dir", action="append", help="Additional directory to search for image assets.")
    p_arch.add_argument("--translation-md", help="Optional path to existing Chinese fulltext translation Markdown.")
    p_arch.add_argument("--translation-title", help="Chinese title for translation frontmatter.")
    p_arch.add_argument("--translation-status", choices=["", "completed", "draft-unproofread", "chinese-original", "pending", "not_applicable"], default="")
    p_arch.add_argument("--force-pdf", action="store_true", help="Allow overwriting existing PDF if SHA-256 differs.")
    p_arch.add_argument("--overwrite-translation", action="store_true", help="Allow overwriting existing translation file.")
    p_arch.add_argument("--no-moc", action="store_true", help="Skip updating Domain MOC.")
    p_arch.set_defaults(func=cmd_archive)

    p_ing = sub.add_parser("ingest-pdf", help="End-to-end: fetch Zotero metadata (optional) -> run MinerU -> archive into vault.")
    p_ing.add_argument("--stem", required=True, help="Paper stem.")
    p_ing.add_argument("--domain", required=True, help="Primary research direction / domain.")
    p_ing.add_argument("--secondary-domains", nargs="*", help="Optional secondary research directions.")
    p_ing.add_argument(
        "--material-type",
        choices=["academic-paper", "pending-fulltext", "engineering-doc"],
        default=None,
        help="Dimension-2 material nature (auto-inferred from Zotero itemType if omitted).",
    )
    p_ing.add_argument("--zotero-key", help="8-char Zotero parent key.")
    p_ing.add_argument("--pdf-key", help="Optional 8-char Zotero PDF key.")
    p_ing.add_argument("--data-dir", help="Override Zotero data directory.")
    p_ing.add_argument("--pdf", help="Override PDF path (auto-discovered from Zotero if --zotero-key given).")
    p_ing.add_argument("--title", help="Override title.")
    p_ing.add_argument("--year", type=int, default=0)
    p_ing.add_argument("--doi", help="Override DOI.")
    p_ing.add_argument("--arxiv-id", help="Override arXiv ID.")
    p_ing.add_argument("--language", help="Language code.")
    p_ing.add_argument("--mineru", help="Override MinerU executable path.")
    p_ing.add_argument("--staging", help="Override MinerU staging directory.")
    p_ing.add_argument("--backend", choices=MINERU_BACKENDS)
    p_ing.add_argument("--method", choices=["auto", "txt", "ocr"])
    p_ing.add_argument("--lang")
    p_ing.add_argument("--start-page", type=int, help="Optional 0-indexed start page (-s).")
    p_ing.add_argument("--end-page", type=int, help="Optional 0-indexed end page (-e).")
    p_ing.add_argument("--timeout", type=int)
    p_ing.add_argument("--no-moc", action="store_true")
    p_ing.set_defaults(func=cmd_ingest_pdf)

    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
