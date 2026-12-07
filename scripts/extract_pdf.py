#!/usr/bin/env python3
"""Lightweight, token-saving local PDF extractor for Research, Let's Go! (科研-现在就出发).

Why this script saves 60%-85% tokens (and why heavy ~1GB LibreOffice is NOT needed):
  - Feeding raw PDFs or converting every page to multimodal images burns 25k-40k+ visual tokens
    on a single 20-page paper.
  - Extracting clean, page-anchored `[p.X]` text locally via lightweight engines (`pymupdf` ~15MB,
    Poppler `pdftotext`, or `pypdf`), stripping bibliography `References` (while preserving
    `Appendix A/B` parameter tables!), and rendering ONLY 1-3 key figure pages on demand cuts
    token consumption dramatically while giving deterministic `[p.X]` page citations.

Zero mandatory dependencies: auto-selects best installed backend:
  1. PyMuPDF (`fitz`)     — fast natural-order text + selective PNG rendering (Windows/macOS/Linux)
  2. Poppler (`pdftotext` / `pdftoppm`) — fast native CLI text + PNG rendering
  3. `pypdf` / `pdfplumber` — pure-Python text fallback

Subcommands:
  check    Report available local PDF text & figure-render backends.
  outline  Extract ultra-compact skeleton (page count, page-1 preview, headings, Fig/Tab captions).
  brief    Extract Stage 2A low-token slice (pages 1-2 + Conclusion + Fig/Tab captions; ~70% fewer tokens).
  text     Extract page-anchored `[p.X]` text (supports `--pages 1-4,9`, `--strip-references`).
  render   Render ONLY specific figure/plot pages to PNG (`--pages 4,9 --out-dir /tmp/figs`).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SECTION_HEADING_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)?\.?\s+|[IVX]+\.\s+)[A-Z][A-Za-z0-9 ,:/()\-]{2,90}|"
    r"(?:Abstract|Introduction|Related\s+Work|Background|Preliminaries|Methodology|Method|Methods|"
    r"Experiments?|Experimental\s+Results?|Evaluation|Ablation(?:\s+Study)?|Discussion|Limitations?|"
    r"Conclusions?(?:\s+and\s+Future\s+Work)?|Appendix(?:\s+[A-Z0-9](?:\.\d+)?)?(?:[:.\-]?\s+[A-Za-z0-9 ,:()&/.'\-]{2,80})?|"
    r"References|Bibliography))\s*$"
)
CAPTION_RE = re.compile(
    r"^\s*((?:Fig(?:ure)?\.?|Table|Tab\.?|Algorithm|Alg\.?)\s*[A-Z]?\d+(?:\.\d+)?(?:[.:]\s+|\s+(?!(?:illustrates?|shows?|presents?|compares?|lists?|depicts?|demonstrates?|summarizes?|reports?|indicates?|provides?|gives?|is|are|was|were|can|also|and|in|of|to)\b)[A-Z]).{6,220})"
)
REF_HEADING_RE = re.compile(
    r"^\s*(?:(?:\d+|[IVX]+)\.?\s+)?"
    r"(?:r ?e ?f ?e ?r ?e ?n ?c ?e ?s|b ?i ?b ?l ?i ?o ?g ?r ?a ?p ?h ?y|参考文献)\s*$",
    re.IGNORECASE,
)
APPENDIX_HEADING_RE = re.compile(
    r"^\s*(?:"
    r"appendi(?:x|ces)(?:(?:\s+[A-Z0-9](?:\.\d+)?)?(?:\s*[:.\-\u2013\u2014]\s*|\s+)[A-Za-z0-9 ,:()&/.'\-\u2013\u2014]{1,90}|\s+[A-Z0-9](?:\.\d+)?\.?)?"
    r"|supplementary\s+(?:material|materials|information|appendix|results|methods)(?:[\s:.\-\u2013\u2014].{0,90})?"
    r"|附录(?:[\s:：A-Z0-9一二三四五六七八九十].{0,80})?"
    r")\s*$",
    re.IGNORECASE,
)
LETTERED_APPENDIX_HEADING_RE = re.compile(
    r"^\s*([A-F](?:\.\d+)?)[.:]?\s+([A-Z][A-Za-z0-9 ,:()&/.'\-\u2013\u2014]{3,80})\s*$"
)
_CITATION_TEXT_RE = re.compile(
    r"(?:\bet\s+al\.?\b"
    r"|\b(?:19|20)\d{2}[a-z]?\b"
    r"|\b(?:pp\.|vol\.|no\.|proc\.|conf\.|trans\.|arxiv|doi:|https?://|isbn|issn)\b"
    r"|[\"“”])",
    re.IGNORECASE,
)
_CITATION_INITIAL_RE = re.compile(r"(?:^|[\s,(])[A-Z]\.(?:\s|$)")
_CITATION_MID_SENTENCE_RE = re.compile(r"\.\s+[A-Z]")
CONCLUSION_HEADING_RE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)?\.?\s+|[IVX]+\.\s+|第[一二三四五六七八九十]+章\s*)?"
    r"(?:conclusions?(?:\s*(?:&|and)\s*(?:future\s+work|discussion|limitations?|outlook))?"
    r"|concluding\s+remarks"
    r"|discussion\s*(?:&|and)\s*conclusions?"
    r"|summary\s*(?:&|and)\s*conclusions?"
    r"|结论(?:与展望)?|总结与展望|结语)\s*$",
    re.IGNORECASE,
)


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _import_pymupdf() -> Any:
    """Import PyMuPDF without triggering deprecated `fitz` stdout warnings on newer releases."""
    try:
        import pymupdf  # type: ignore

        return pymupdf
    except ImportError:
        import fitz  # type: ignore

        return fitz


def detect_backends() -> dict[str, Any]:
    mods: dict[str, bool] = {}
    try:
        _import_pymupdf()
        mods["fitz"] = True
    except ImportError:
        mods["fitz"] = False
    for mod in ("pypdf", "pdfplumber"):
        try:
            __import__(mod)
            mods[mod] = True
        except ImportError:
            mods[mod] = False
    bins = {
        "pdftotext": shutil.which("pdftotext") or "",
        "pdfinfo": shutil.which("pdfinfo") or "",
        "pdftoppm": shutil.which("pdftoppm") or "",
        "mineru": shutil.which("mineru") or "",
    }
    if mods["fitz"]:
        text_backend = "pymupdf"
    elif bins["pdftotext"]:
        text_backend = "pdftotext"
    elif mods["pypdf"]:
        text_backend = "pypdf"
    elif mods["pdfplumber"]:
        text_backend = "pdfplumber"
    else:
        text_backend = "none"

    if mods["fitz"]:
        render_backend = "pymupdf"
    elif bins["pdftoppm"]:
        render_backend = "pdftoppm"
    else:
        render_backend = "none"

    return {
        "python_modules": mods,
        "cli_binaries": bins,
        "recommended_text_backend": text_backend,
        "recommended_render_backend": render_backend,
        "ready_for_text": text_backend != "none",
        "ready_for_render": render_backend != "none",
    }


def parse_page_spec(spec: str | None, total_pages: int) -> list[int]:
    """Parse 1-indexed page spec like '1-3,7,10-12' into sorted unique page numbers within [1, total_pages]."""
    if not spec or not spec.strip():
        return list(range(1, total_pages + 1))
    pages: set[int] = set()
    for part in re.split(r"[,;\s]+", spec.strip()):
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo = int(lo_s) if lo_s.strip().isdigit() else 1
            hi = int(hi_s) if hi_s.strip().isdigit() else total_pages
            if lo > hi:
                lo, hi = hi, lo
            for p in range(max(1, lo), min(total_pages, hi) + 1):
                pages.add(p)
        elif part.isdigit():
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p)
        else:
            raise ValueError(f"Invalid page selector token: {part!r}")
    return sorted(pages)


def clean_page_text(raw: str) -> str:
    """Repair PDF soft-hyphen line breaks and collapse redundant whitespace while preserving numbers/formulas."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)
    lines = [ln.rstrip() for ln in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_all_pages(pdf_path: Path, preferred_backend: str = "auto") -> tuple[str, list[tuple[int, str]]]:
    """Extract cleaned text for every page as [(1, text1), (2, text2), ...]."""
    if not pdf_path.exists():
        raise SystemExit(f"Error: PDF file not found: {pdf_path}")

    backends = detect_backends()
    backend = backends["recommended_text_backend"] if preferred_backend == "auto" else preferred_backend
    if backend == "none":
        raise SystemExit(
            "Error: No local PDF extractor found. Run `python scripts/install.py --with-pdf-tools` "
            "(installs lightweight ~15MB `pymupdf`) or install Poppler (`pdftotext`)."
        )

    pages: list[tuple[int, str]] = []
    if backend == "pymupdf":
        fitz = _import_pymupdf()

        with fitz.open(str(pdf_path)) as doc:
            for idx, page in enumerate(doc, start=1):
                # Use default sort=False to preserve natural PDF block/column reading order in 2-column papers
                pages.append((idx, clean_page_text(page.get_text("text"))))
        return "pymupdf", pages

    if backend == "pdftotext":
        proc = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        raw_pages = proc.stdout.split("\f")
        if raw_pages and not raw_pages[-1].strip():
            raw_pages.pop()
        for idx, raw in enumerate(raw_pages, start=1):
            pages.append((idx, clean_page_text(raw)))
        return "pdftotext", pages

    if backend == "pypdf":
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf_path))
        for idx, page in enumerate(reader.pages, start=1):
            pages.append((idx, clean_page_text(page.extract_text() or "")))
        return "pypdf", pages

    if backend == "pdfplumber":
        import pdfplumber  # type: ignore

        with pdfplumber.open(str(pdf_path)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                pages.append((idx, clean_page_text(page.extract_text() or "")))
        return "pdfplumber", pages

    raise SystemExit(f"Error: Unsupported backend {backend!r}")


def _is_appendix_resume_heading(line: str) -> bool:
    """Return True if `line` starts an Appendix / Supplementary section after References."""
    s = line.strip()
    if not s or len(s) > 120:
        return False
    if APPENDIX_HEADING_RE.match(s):
        if s[0].islower() and _CITATION_TEXT_RE.search(s):
            return False
        if re.search(r"\b(?:et\s+al\.?|pp\.|vol\.|proc\.|doi:|https?://)\b", s, re.IGNORECASE):
            return False
        return True
    m_let = LETTERED_APPENDIX_HEADING_RE.match(s)
    if m_let:
        title_part = m_let.group(2).strip()
        if (
            title_part.endswith((",", ";", "."))
            or _CITATION_MID_SENTENCE_RE.search(title_part)
            or _CITATION_TEXT_RE.search(title_part)
            or _CITATION_INITIAL_RE.search(title_part)
        ):
            return False
        return True
    return False


def strip_references_from_pages(
    pages: list[tuple[int, str]],
) -> tuple[list[tuple[int, str]], dict[str, Any]]:
    """Strip the bibliography References section to save 20-35% tokens while PRESERVING any Appendix A/B after it."""
    if not pages:
        return [], {"stripped": False, "references_start_page": None, "appendix_resumed_page": None}

    min_ref_page = min(max(2, int(len(pages) * 0.20)), 5)
    in_references = False
    ref_start_page: int | None = None
    appendix_resumed_page: int | None = None
    out: list[tuple[int, str]] = []

    for pnum, text in pages:
        lines = text.split("\n")
        kept_lines: list[str] = []
        for ln in lines:
            stripped_ln = ln.strip()
            if not in_references and pnum >= min_ref_page and REF_HEADING_RE.match(stripped_ln):
                in_references = True
                if ref_start_page is None:
                    ref_start_page = pnum
                kept_lines.append("[References bibliography omitted via --strip-references to save tokens]")
                continue
            if in_references and _is_appendix_resume_heading(stripped_ln):
                in_references = False
                if appendix_resumed_page is None:
                    appendix_resumed_page = pnum
                kept_lines.append(ln)
                continue
            if not in_references:
                kept_lines.append(ln)
        joined = "\n".join(kept_lines).strip()
        if joined:
            out.append((pnum, joined))

    return out, {
        "stripped": ref_start_page is not None,
        "references_start_page": ref_start_page,
        "appendix_resumed_page": appendix_resumed_page,
    }


def extract_outline_info(pages: list[tuple[int, str]]) -> dict[str, Any]:
    """Extract ultra-compact structural outline (headings, captions, page sizes) for selective reading."""
    headings: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    seen_captions: set[str] = set()
    page_chars: list[dict[str, int]] = []

    for pnum, text in pages:
        page_chars.append({"page": pnum, "chars": len(text)})
        for ln in text.split("\n"):
            s = ln.strip()
            if not s:
                continue
            if len(s) <= 110 and SECTION_HEADING_RE.match(s):
                headings.append({"page": pnum, "heading": s})
            m_cap = CAPTION_RE.match(s)
            if m_cap:
                cap_txt = re.sub(r"\s+", " ", m_cap.group(1)).strip()
                cap_key = cap_txt[:40].lower()
                if cap_key not in seen_captions:
                    seen_captions.add(cap_key)
                    captions.append({"page": pnum, "caption": cap_txt[:180]})

    total_chars = sum(len(t) for _, t in pages)
    first_page_preview = pages[0][1][:2200] if pages else ""
    return {
        "page_count": len(pages),
        "total_chars": total_chars,
        "est_full_tokens": max(1, total_chars // 4),
        "first_page_preview": first_page_preview,
        "headings": headings[:40],
        "captions": captions[:40],
        "page_chars": page_chars,
    }


def build_brief_slice(pages: list[tuple[int, str]], max_chars: int = 12000) -> dict[str, Any]:
    """Build Stage 2A low-token slice: pages 1-2 + Conclusion section + Figure/Table caption index."""
    raw_total = sum(len(t) for _, t in pages)
    no_ref_pages, ref_meta = strip_references_from_pages(pages)
    outline = extract_outline_info(no_ref_pages)

    selected_pages: list[int] = [p for p, _ in no_ref_pages if p <= 2]
    # Find Conclusion heading page (if after page 2)
    concl_pages: list[int] = []
    for pnum, text in no_ref_pages:
        if pnum <= 2:
            continue
        if any(CONCLUSION_HEADING_RE.match(ln.strip()) for ln in text.split("\n")):
            concl_pages.append(pnum)
            if pnum + 1 <= len(pages):
                concl_pages.append(pnum + 1)
            break
    if not concl_pages and len(no_ref_pages) >= 3:
        # Fallback: include last non-reference body page
        concl_pages.append(no_ref_pages[-1][0])

    for p in concl_pages:
        if p not in selected_pages:
            selected_pages.append(p)
    selected_pages.sort()

    page_map = dict(no_ref_pages)
    parts: list[str] = []
    for p in selected_pages:
        txt = page_map.get(p, "")
        if txt:
            parts.append(f"=== [p.{p}] ===\n{txt}")

    if outline["captions"]:
        cap_lines = [f"- [p.{c['page']}] {c['caption']}" for c in outline["captions"][:25]]
        parts.append("=== [Figure & Table Captions Index] ===\n" + "\n".join(cap_lines))

    combined = "\n\n".join(parts)
    if len(combined) > max_chars:
        combined = combined[:max_chars].rstrip() + "\n\n[Truncated at --max-chars budget]"

    saved_pct = round(max(0.0, (1.0 - len(combined) / max(1, raw_total)) * 100.0), 1)
    return {
        "page_count": len(pages),
        "selected_pages": selected_pages,
        "references_stripped": ref_meta["stripped"],
        "raw_chars": raw_total,
        "output_chars": len(combined),
        "est_tokens_saved_pct": saved_pct,
        "headings": outline["headings"],
        "text": combined,
    }


def _write_out_file(out_arg: str | None, content: str) -> None:
    """Write output file, automatically creating missing parent directories."""
    if not out_arg:
        return
    out_path = Path(out_arg).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")


def get_pdf_page_count(pdf_path: Path) -> int:
    """Return exact PDF page count without full text extraction (works on scanned image-only PDFs)."""
    if not pdf_path.exists():
        raise SystemExit(f"Error: PDF file not found: {pdf_path}")

    backends = detect_backends()
    if backends["python_modules"]["fitz"]:
        import fitz  # type: ignore

        with fitz.open(str(pdf_path)) as doc:
            return len(doc)

    pdfinfo_bin = backends["cli_binaries"].get("pdfinfo") or shutil.which("pdfinfo")
    if pdfinfo_bin:
        proc = subprocess.run(
            [pdfinfo_bin, str(pdf_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        m = re.search(r"^Pages:\s*(\d+)\s*$", proc.stdout, flags=re.MULTILINE)
        if m:
            return int(m.group(1))

    if backends["python_modules"]["pypdf"]:
        import pypdf  # type: ignore

        return len(pypdf.PdfReader(str(pdf_path)).pages)

    if backends["python_modules"]["pdfplumber"]:
        import pdfplumber  # type: ignore

        with pdfplumber.open(str(pdf_path)) as pdf:
            return len(pdf.pages)

    if backends["cli_binaries"].get("pdftotext"):
        proc = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        ff_count = proc.stdout.count("\f")
        if ff_count > 0:
            return ff_count

    raise SystemExit(
        "Error: Unable to determine PDF page count. Install `pymupdf` (`python scripts/install.py --with-pdf-tools`), "
        "Poppler (`pdfinfo`), or `pypdf`."
    )


def render_pages_to_png(
    pdf_path: Path,
    pages: list[int],
    out_dir: Path,
    dpi: int = 150,
    preferred_backend: str = "auto",
) -> tuple[str, list[str]]:
    backends = detect_backends()
    backend = backends["recommended_render_backend"] if preferred_backend == "auto" else preferred_backend
    if backend == "none":
        raise SystemExit(
            "Error: No local PDF page renderer found. Run `python scripts/install.py --with-pdf-tools` "
            "(installs lightweight `pymupdf`) or install Poppler (`pdftoppm`)."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", pdf_path.stem)[:48] or "paper"
    written: list[str] = []

    if backend == "pymupdf":
        fitz = _import_pymupdf()

        with fitz.open(str(pdf_path)) as doc:
            for pnum in pages:
                if 1 <= pnum <= len(doc):
                    pix = doc[pnum - 1].get_pixmap(dpi=dpi)
                    dest = out_dir / f"{stem}_p{pnum:03d}.png"
                    pix.save(str(dest))
                    written.append(str(dest))
        return "pymupdf", written

    if backend == "pdftoppm":
        for pnum in pages:
            prefix = out_dir / f"{stem}_p{pnum:03d}"
            subprocess.run(
                ["pdftoppm", "-png", "-r", str(dpi), "-f", str(pnum), "-l", str(pnum), "-singlefile", str(pdf_path), str(prefix)],
                check=True,
                capture_output=True,
            )
            dest = Path(f"{prefix}.png")
            if dest.exists():
                written.append(str(dest))
        return "pdftoppm", written

    raise SystemExit(f"Error: Unsupported render backend {backend!r}")


def cmd_check(_args: argparse.Namespace) -> None:
    print(json.dumps({"status": "ok", **detect_backends()}, ensure_ascii=False, indent=2))


def cmd_outline(args: argparse.Namespace) -> None:
    backend, pages = extract_all_pages(Path(args.pdf).expanduser().resolve(), args.backend)
    info = extract_outline_info(pages)
    payload = {"status": "ok", "pdf": str(Path(args.pdf).expanduser().resolve()), "backend": backend, **info}
    out_str = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, out_str + "\n")
    print(out_str)


def cmd_brief(args: argparse.Namespace) -> None:
    backend, pages = extract_all_pages(Path(args.pdf).expanduser().resolve(), args.backend)
    brief_data = build_brief_slice(pages, max_chars=args.max_chars)
    _write_out_file(args.out, brief_data["text"] + "\n")
    if args.json:
        payload = {"status": "ok", "pdf": str(Path(args.pdf).expanduser().resolve()), "backend": backend, **brief_data}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            f"# Brief Slice ({backend} | pages {brief_data['selected_pages']} of {brief_data['page_count']} | "
            f"saved ~{brief_data['est_tokens_saved_pct']}% chars)\n"
        )
        print(brief_data["text"])


def cmd_text(args: argparse.Namespace) -> None:
    pdf_path = Path(args.pdf).expanduser().resolve()
    backend, pages = extract_all_pages(pdf_path, args.backend)
    raw_chars = sum(len(t) for _, t in pages)
    total_pages = len(pages)

    selected_nums = set(parse_page_spec(args.pages, total_pages))
    filtered = [(p, t) for p, t in pages if p in selected_nums]
    ref_meta = {"stripped": False, "references_start_page": None, "appendix_resumed_page": None}
    if args.strip_references:
        filtered, ref_meta = strip_references_from_pages(filtered)

    combined = "\n\n".join(f"=== [p.{p}] ===\n{t}" for p, t in filtered if t)
    saved_pct = round(max(0.0, (1.0 - len(combined) / max(1, raw_chars)) * 100.0), 1)
    _write_out_file(args.out, combined + "\n")

    if args.json:
        payload = {
            "status": "ok",
            "pdf": str(pdf_path),
            "backend": backend,
            "page_count": total_pages,
            "selected_pages": sorted(selected_nums),
            "references_meta": ref_meta,
            "raw_chars": raw_chars,
            "output_chars": len(combined),
            "est_tokens_saved_pct": saved_pct,
            "text": combined,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(combined)


def cmd_render(args: argparse.Namespace) -> None:
    pdf_path = Path(args.pdf).expanduser().resolve()
    total_pages = get_pdf_page_count(pdf_path)
    selected = parse_page_spec(args.pages, total_pages)
    if not selected:
        raise SystemExit("Error: No valid pages selected to render.")
    if len(selected) > 6 and not args.allow_many:
        raise SystemExit(
            f"Error: Rendering {len(selected)} pages to images burns excessive multimodal tokens. "
            "Pick <=6 specific figure/plot pages (or pass --allow-many to override)."
        )
    backend, files = render_pages_to_png(pdf_path, selected, Path(args.out_dir).expanduser().resolve(), dpi=args.dpi)
    print(
        json.dumps(
            {
                "status": "ok",
                "pdf": str(pdf_path),
                "backend": backend,
                "rendered_pages": selected,
                "dpi": args.dpi,
                "files": files,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lightweight, token-saving local PDF extractor (`pymupdf` / Poppler `pdftotext` / `pypdf`)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_chk = sub.add_parser("check", help="Check available local PDF text and figure-render backends.")
    p_chk.set_defaults(func=cmd_check)

    p_out = sub.add_parser("outline", help="Extract compact structural skeleton (headings + Fig/Tab captions + page sizes).")
    p_out.add_argument("pdf", help="Path to local PDF file.")
    p_out.add_argument("--backend", default="auto", choices=["auto", "pymupdf", "pdftotext", "pypdf", "pdfplumber"])
    p_out.add_argument("--out", help="Optional path to write JSON outline.")
    p_out.set_defaults(func=cmd_outline)

    p_br = sub.add_parser("brief", help="Extract Stage 2A low-token slice (pages 1-2 + Conclusion + Fig/Tab captions).")
    p_br.add_argument("pdf", help="Path to local PDF file.")
    p_br.add_argument("--max-chars", type=int, default=14000, help="Character budget cap (default: 14000).")
    p_br.add_argument("--backend", default="auto", choices=["auto", "pymupdf", "pdftotext", "pypdf", "pdfplumber"])
    p_br.add_argument("--out", help="Optional path to save extracted text.")
    p_br.add_argument("--json", action="store_true", help="Output structured JSON with token-saving metrics.")
    p_br.set_defaults(func=cmd_brief)

    p_txt = sub.add_parser("text", help="Extract page-anchored `[p.X]` text with optional `--pages` and `--strip-references`.")
    p_txt.add_argument("pdf", help="Path to local PDF file.")
    p_txt.add_argument("--pages", help="1-indexed page selector, e.g. '1-4,8,12'.")
    p_txt.add_argument(
        "--strip-references",
        action="store_true",
        help="Omit bibliography References section while preserving Appendix A/B tables.",
    )
    p_txt.add_argument("--backend", default="auto", choices=["auto", "pymupdf", "pdftotext", "pypdf", "pdfplumber"])
    p_txt.add_argument("--out", help="Optional path to save extracted text.")
    p_txt.add_argument("--json", action="store_true", help="Output structured JSON with stats.")
    p_txt.set_defaults(func=cmd_text)

    p_ren = sub.add_parser("render", help="Render ONLY 1-6 specific figure/plot pages to PNG for visual verification.")
    p_ren.add_argument("pdf", help="Path to local PDF file.")
    p_ren.add_argument("--pages", required=True, help="Specific figure pages to render, e.g. '4,10'.")
    p_ren.add_argument("--out-dir", required=True, help="Output directory for PNG images.")
    p_ren.add_argument("--dpi", type=int, default=150, help="Render DPI (default: 150).")
    p_ren.add_argument("--allow-many", action="store_true", help="Override the 6-page multimodal token safety guard.")
    p_ren.set_defaults(func=cmd_render)

    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
