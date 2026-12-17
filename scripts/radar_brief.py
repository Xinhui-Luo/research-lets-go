#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generic, config-driven Weekly Radar deduplication, validation & dual-format renderer.

Turns a structured Weekly Radar JSON (papers + status updates + academic news) into:
  1. Standalone editorial HTML (clean white aesthetic, interactive section/topic filters,
     copyable citations, A-tier deep-dive panels, and anti-hype academic news cards).
  2. Concise Obsidian-friendly Markdown index with strict YAML frontmatter and
     `<!-- USER-NOTES-START -->` ... `<!-- USER-NOTES-END -->` preservation.

Also builds and checks a cross-issue deduplication ledger across:
  - Prior brief JSONs (`<brief_dir>/_data/*.json`, excluding the file being checked)
  - Optional Obsidian vault notes (`doi` / `arxiv_id` / `title` from YAML frontmatter)
  - Optional read-only Zotero library (`zotero.sqlite` via `zotero_bridge.py`)
  - Optional local PDF directories (`*.pdf`)
  - Optional legacy Markdown lists (hard exclusions) and reference lists (soft exclusions)
  - Optional inline/file extra exclusions

Zero external dependencies (Python 3.9+ stdlib only). No hardcoded personal paths or topics.

Usage:
  python scripts/radar_brief.py validate --input _data/2026-12-21.json
  python scripts/radar_brief.py check-dedup --input _data/2026-12-21.json [--config radar.config.local.json]
  python scripts/radar_brief.py build-ledger --out-dir 01_AI_Papers/Briefs [--config radar.config.local.json]
  python scripts/radar_brief.py render --input _data/2026-12-21.json [--out-dir ...] [--update-ledger]
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from fetch_news import VALID_CATEGORIES, canonicalize_url, is_safe_http_url  # noqa: E402

try:
    from save_to_obsidian import (  # noqa: E402
        parse_frontmatter_strict as _obs_parse_frontmatter_strict,
        sanitize_human_filename as _obs_sanitize_human_filename,
    )
except Exception:  # pragma: no cover
    _obs_parse_frontmatter_strict = None
    _obs_sanitize_human_filename = None

DOI_RE = re.compile(
    r"(10\.\d{4,9}/[^\s\]>,;*\"'`<>?#|\\\x00-\x1f\x7f\u3000-\u303f\uff00-\uffef]+)",
    re.IGNORECASE,
)
_ARXIV_ID_CORE = r"(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z-]+)?/\d{7})"
ARXIV_RE = re.compile(
    rf"(?:arxiv\.org/(?:abs|pdf|html)/|(?<![a-z0-9])arxiv[:/\s]+|10\.48550/arxiv\.)({_ARXIV_ID_CORE})(?:v\d+)?(?![0-9])",
    re.IGNORECASE,
)
_ARXIV_FULL_RE = re.compile(
    rf"^(?:arxiv[:/\s]+)?({_ARXIV_ID_CORE})(?:v\d+)?(?:\.pdf)?$",
    re.IGNORECASE,
)
_ARXIV_STEM_RE = re.compile(
    r"(?<![a-z0-9./])(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?(?![0-9])",
    re.IGNORECASE,
)
PREPRINT_DOI_PREFIXES = (
    "10.48550/arxiv.",
    "10.1101/",
    "10.36227/techrxiv.",
    "10.2139/ssrn.",
    "10.21203/rs.3.rs-",
    "10.31219/osf.io/",
    "10.26434/chemrxiv",
    "10.20944/preprints",
)
_ROLE_TITLE_SUFFIX_RE = re.compile(
    r"\s*[—–-]\s*(?:精读[^—–-]*|导师[^—–-]*|组会[^—–-]*|论文简介[^—–-]*|仅摘要[^—–-]*|1\s*分钟[^—–-]*|brief|notes|advisor\s*q&?a)\s*$",
    re.IGNORECASE,
)
_BARE_VERSION_TITLE_RE = re.compile(
    r"^(?:(?:release|rel|version|ver|tag|build|update|hotfix|patch|v)\s*)*\d+(?:[\s._-]\d+)*(?:\s*(?:alpha|beta|rc|dev|pre|final|lts)\s*\d*)?$",
    re.IGNORECASE,
)
_GENERIC_NEWS_TITLES = frozenset({
    "release",
    "release notes",
    "initial release",
    "update",
    "weekly update",
    "monthly update",
    "changelog",
    "announcement",
    "call for papers",
    "newsletter",
    "news",
    "latest release",
    "new release",
    "pre release",
})
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)

USER_NOTES_START = "<!-- USER-NOTES-START -->"
USER_NOTES_END = "<!-- USER-NOTES-END -->"
_USER_NOTES_START_RE = re.compile(r"<!--\s*USER-NOTES-START\s*-->")
_USER_NOTES_END_RE = re.compile(r"<!--\s*USER-NOTES-END\s*-->")
VALID_MODES = ("light", "deep")
PUBLISHABLE_NEWS_TIERS = ("N1", "N2")

CATEGORY_LABELS = {
    "status": "论文状态变更",
    "milestone": "重大进展",
    "release": "开源发布",
    "event": "会议与征稿",
    "policy": "基金与政策",
}

NEWS_TIER_LABELS = {
    "N1": "N1 一手官方",
    "N2": "N2 权威媒体",
}

CN_NUMERALS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二")


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Normalization & Config Helpers
# ---------------------------------------------------------------------------

def _as_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes")
    return bool(val)


def _clean_doi_suffix(s: str) -> str:
    out = s.strip()
    while out:
        last = out[-1]
        if last in ".,;:*`'\"/":
            out = out[:-1]
        elif last == ")" and out.count(")") > out.count("("):
            out = out[:-1]
        elif last == "]" and out.count("]") > out.count("["):
            out = out[:-1]
        elif last == "}" and out.count("}") > out.count("{"):
            out = out[:-1]
        else:
            break
    return out


def norm_doi(doi: Any) -> str:
    if not doi or isinstance(doi, (bool, dict, list)):
        return ""
    s = str(doi).strip()
    if not s:
        return ""
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    s = s.split("?", 1)[0].split("#", 1)[0]
    s = urllib.parse.unquote(s).strip()
    m = DOI_RE.search(s)
    if not m:
        return ""
    cleaned = _clean_doi_suffix(m.group(1)).lower()
    if "/" not in cleaned or not cleaned.split("/", 1)[1]:
        return ""
    return cleaned


def is_publisher_doi(doi: Any) -> bool:
    nd = norm_doi(doi)
    return bool(nd) and not nd.startswith(PREPRINT_DOI_PREFIXES)


def _best_doi_in_text(text: Any) -> str:
    if not text or isinstance(text, (bool, dict, list)):
        return ""
    s = urllib.parse.unquote(str(text))
    found = [d for d in (norm_doi(m.group(1)) for m in DOI_RE.finditer(s)) if d]
    if not found:
        return ""
    return next((d for d in found if is_publisher_doi(d)), found[0])


def norm_arxiv(val: Any, *, allow_embedded: bool = False) -> str:
    if not val or isinstance(val, (bool, dict, list)):
        return ""
    s = str(val).strip()
    if not s:
        return ""
    m = ARXIV_RE.search(s)
    if m:
        return m.group(1).lower()
    s_no_q = s.split("?", 1)[0].split("#", 1)[0].strip()
    m2 = _ARXIV_FULL_RE.fullmatch(s_no_q)
    if m2:
        return m2.group(1).lower()
    if allow_embedded:
        m3 = _ARXIV_STEM_RE.search(s_no_q)
        if m3:
            return m3.group(1).lower()
    return ""


def extract_doi(entry: dict[str, Any], *, include_meta: bool = False) -> str:
    candidates: list[str] = []
    for val in (entry.get("doi"), entry.get("url")):
        nd = norm_doi(val)
        if nd:
            if is_publisher_doi(nd):
                return nd
            candidates.append(nd)
    if include_meta:
        nd = _best_doi_in_text(entry.get("meta"))
        if nd:
            if is_publisher_doi(nd):
                return nd
            candidates.append(nd)
    return candidates[0] if candidates else ""


def extract_arxiv(entry: dict[str, Any], *, include_meta: bool = False) -> str:
    fields: list[Any] = [entry.get("arxiv_id"), entry.get("arxiv"), entry.get("doi"), entry.get("url")]
    if include_meta:
        fields.append(entry.get("meta"))
    for val in fields:
        na = norm_arxiv(val)
        if na:
            return na
    return ""


def _strip_role_suffix(title: str) -> str:
    return _ROLE_TITLE_SUFFIX_RE.sub("", title).strip()


def norm_title(title: Any) -> str:
    if not title or isinstance(title, (bool, dict, list)):
        return ""
    t = html.unescape(str(title)).lower()
    t = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _is_distinctive_news_title(norm_t: str) -> bool:
    if not norm_t:
        return False
    if norm_t in _GENERIC_NEWS_TITLES or _BARE_VERSION_TITLE_RE.fullmatch(norm_t):
        return False
    if len(_CJK_CHAR_RE.findall(norm_t)) >= 6:
        return True
    return len(norm_t) >= 16 and len(norm_t.split()) >= 3


def _is_valid_iso_date(val: str | None) -> bool:
    if not val:
        return False
    s = str(val).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def _yaml_str(val: Any) -> str:
    """Escape a scalar as a strict double-quoted YAML 1.2 string."""
    raw = str(val if val is not None else "")
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", "", raw)
    s = re.sub(r"\s+", " ", raw).strip()
    return json.dumps(s, ensure_ascii=False)


def esc(val: Any) -> str:
    if val is None:
        return ""
    return html.escape(str(val), quote=True)


def _has_unsafe_url_chars(u: str) -> bool:
    return any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in u)


def safe_url(url: Any) -> str:
    if not url or isinstance(url, (bool, dict, list)):
        return ""
    u = str(url).strip()
    if not u or _has_unsafe_url_chars(u):
        return ""
    if is_safe_http_url(u):
        return u
    if u.startswith("10."):
        head = u.split("?", 1)[0].split("#", 1)[0]
        if DOI_RE.fullmatch(head) and norm_doi(head):
            return f"https://doi.org/{u}"
    return ""


def _md_link(label: str, url: str) -> str:
    safe_u = url.replace("(", "%28").replace(")", "%29")
    safe_lbl = label.replace("\r", " ").replace("\n", " ").replace("[", "\\[").replace("]", "\\]")
    return f"[{safe_lbl}]({safe_u})"


def _sanitize_stem(raw: str, max_len: int = 120) -> str:
    s = re.sub(r"[\x00-\x1f\x7f]+", "", str(raw or "")).strip()
    s = re.sub(r"[\\/]+", "-", s)
    s = re.sub(r"\.{2,}", ".", s)
    if _obs_sanitize_human_filename is not None:
        cleaned = _obs_sanitize_human_filename(s, max_len=max_len)
    else:
        cleaned = re.sub(r'[\\/:*?"<>|]+', "-", s)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
        cleaned = (cleaned or "weekly-radar")[:max_len].rstrip(" .")
    cleaned = cleaned.strip(" .-") or "weekly-radar"
    base = cleaned.split(".", 1)[0].strip().upper()
    if base in _WINDOWS_RESERVED_NAMES:
        cleaned = f"brief-{cleaned}"[:max_len].rstrip(" .-")
    return cleaned or "weekly-radar"


def render_inline_md_to_html(text: str) -> str:
    """Safely convert minimal inline markdown (`**bold**`, `` `code` ``) to HTML."""
    s = esc(text).replace("\x00", "")
    code_spans: list[str] = []

    def _stash_code(m: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f'<code class="inline-code">{m.group(1)}</code>')
        return f"\x00C{idx}\x00"

    s = re.sub(r"`([^`]+?)`", _stash_code, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    for idx, snippet in enumerate(code_spans):
        s = s.replace(f"\x00C{idx}\x00", snippet)
    return s


def _normalize_pairs(raw: Any) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if not raw or not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            k, v = str(item[0]).strip(), str(item[1]).strip()
            if k or v:
                out.append((k, v))
        elif isinstance(item, dict):
            k = str(item.get("label") or item.get("name") or item.get("term") or "").strip()
            v = str(item.get("description") or item.get("desc") or item.get("definition") or "").strip()
            if k or v:
                out.append((k, v))
    return out


def load_radar_profile(
    config_arg: str | None = None,
    profile_id: str = "",
    *,
    no_config: bool = False,
) -> tuple[dict[str, Any], str]:
    """Load a radar profile dict and resolved profile ID (returns `({}, '')` if none configured)."""
    if no_config:
        return {}, profile_id
    req_profile = str(profile_id or "").strip()
    cfg_path: Path | None = None
    if config_arg:
        cfg_path = Path(config_arg).expanduser()
        if not cfg_path.is_file():
            raise ValueError(f"Radar config not found: {cfg_path}")
    else:
        env_cfg = os.environ.get("RESEARCH_LETS_GO_RADAR_CONFIG", "").strip()
        if env_cfg:
            cfg_path = Path(env_cfg).expanduser()
            if not cfg_path.is_file():
                raise ValueError(f"Radar config from RESEARCH_LETS_GO_RADAR_CONFIG not found: {cfg_path}")
        else:
            default_local = SKILL_ROOT / "radar.config.local.json"
            if default_local.is_file():
                cfg_path = default_local

    if not cfg_path:
        if req_profile:
            raise ValueError(f"Profile {req_profile!r} requested, but no radar config file was found.")
        return {}, ""

    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict):
        raise ValueError(f"Radar config root must be a JSON object: {cfg_path}")
    profiles = cfg.get("profiles")
    if profiles is None:
        prof_map: dict[str, Any] = {}
    elif isinstance(profiles, list):
        prof_map = {
            str(p.get("id") or "").strip(): p
            for p in profiles
            if isinstance(p, dict) and str(p.get("id") or "").strip()
        }
    elif isinstance(profiles, dict):
        prof_map = profiles
    else:
        raise ValueError(f"`profiles` in {cfg_path} must be an object or list.")

    chosen = req_profile or str(cfg.get("default_profile") or "").strip()
    if not chosen and len(prof_map) == 1:
        chosen = next(iter(prof_map))
    if not chosen and len(prof_map) >= 2:
        raise ValueError(
            f"Multiple profiles in {cfg_path} ({sorted(prof_map)}); pass --profile or set `default_profile`."
        )
    if not chosen:
        return {}, ""
    prof = prof_map.get(chosen)
    if not isinstance(prof, dict):
        raise ValueError(f"Profile {chosen!r} not found in {cfg_path}.")
    return dict(prof), chosen


def _load_obsidian_local_config() -> dict[str, Any]:
    obs_cfg = SKILL_ROOT / "obsidian.config.local.json"
    if obs_cfg.is_file():
        try:
            obj = json.loads(obs_cfg.read_text(encoding="utf-8-sig"))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _detect_obsidian_folders() -> dict[str, str]:
    obj = _load_obsidian_local_config()
    if isinstance(obj.get("folders"), dict):
        return {str(k): str(v).strip() for k, v in obj["folders"].items() if str(v).strip()}
    return {}


def _detect_obsidian_vault() -> Path | None:
    env_v = os.environ.get("RESEARCH_LETS_GO_VAULT", "").strip()
    if env_v:
        return Path(env_v).expanduser()
    obj = _load_obsidian_local_config()
    vp = str(obj.get("vault_path") or "").strip()
    if vp:
        return Path(vp).expanduser()
    return None


def _resolve_vault_notes_dir(
    vault_arg: str | None = None,
    *,
    no_config: bool = False,
) -> Path | None:
    cli_vault = str(vault_arg or "").strip()
    if cli_vault:
        vault = Path(cli_vault).expanduser()
        folders = {} if no_config else _detect_obsidian_folders()
    elif not no_config:
        vault_opt = _detect_obsidian_vault()
        if vault_opt is None:
            return None
        vault = vault_opt
        folders = _detect_obsidian_folders()
    else:
        return None
    ai_notes = folders.get("ai_notes", "").strip() or "01_AI_Papers/Notes"
    return vault / Path(ai_notes)


def resolve_zotero_data_dir(
    zotero_dir_arg: str | None = None,
    profile: dict[str, Any] | None = None,
    *,
    no_config: bool = False,
) -> Path | None:
    cli_val = str(zotero_dir_arg or "").strip()
    if cli_val:
        return Path(cli_val).expanduser()
    if isinstance(profile, dict):
        prof_val = str(profile.get("zotero_data_dir") or "").strip()
        if prof_val:
            return Path(prof_val).expanduser()
    for env_key in ("RLG_ZOTERO_DATA_DIR", "ZOTERO_DATA_DIR"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            return Path(env_val).expanduser()
    if not no_config:
        obs = _load_obsidian_local_config()
        z_cfg = obs.get("zotero")
        if isinstance(z_cfg, dict):
            cfg_val = str(z_cfg.get("data_dir") or "").strip()
            if cfg_val:
                return Path(cfg_val).expanduser()
    return None


def resolve_brief_dir(
    out_dir_arg: str | None,
    profile: dict[str, Any],
    input_path: Path | None = None,
    *,
    no_config: bool = False,
    vault_arg: str | None = None,
) -> Path:
    if out_dir_arg:
        return Path(out_dir_arg).expanduser()
    prof_out = str(profile.get("output_dir") or "").strip()
    if prof_out:
        return Path(prof_out).expanduser()
    if not no_config:
        cli_vault = str(vault_arg or "").strip()
        vault = Path(cli_vault).expanduser() if cli_vault else _detect_obsidian_vault()
        if vault:
            folders = _detect_obsidian_folders()
            ai_briefs = folders.get("ai_briefs", "").strip()
            if ai_briefs:
                return vault / Path(ai_briefs)
            ai_notes = folders.get("ai_notes", "").strip()
            if ai_notes:
                parent_rel = Path(ai_notes).parent
                if str(parent_rel) not in ("", "."):
                    return vault / parent_rel / "Briefs"
                return vault / "Briefs"
            return vault / "01_AI_Papers" / "Briefs"
    if input_path is not None:
        parent = input_path.expanduser().resolve().parent
        return parent.parent if parent.name == "_data" else parent
    return Path.cwd()


def _infer_is_preprint(entry: dict[str, Any], *, doi: str | None = None, arxiv: str | None = None) -> bool:
    if "is_preprint" in entry and entry["is_preprint"] is not None:
        return _as_bool(entry["is_preprint"])
    nd = norm_doi(doi) if doi is not None else extract_doi(entry, include_meta=True)
    na = norm_arxiv(arxiv) if arxiv is not None else extract_arxiv(entry, include_meta=True)
    if nd and is_publisher_doi(nd):
        return False
    if nd and nd.startswith(PREPRINT_DOI_PREFIXES):
        return True
    venue = str(entry.get("venue") or "").lower()
    if na and not nd:
        return True
    return any(k in venue for k in ("arxiv", "biorxiv", "medrxiv", "techrxiv", "chemrxiv", "ssrn", "preprint"))


def _cn_num(n: int) -> str:
    if 1 <= n <= len(CN_NUMERALS):
        return CN_NUMERALS[n - 1]
    return str(n)


# ---------------------------------------------------------------------------
# Ledger Extraction & Cross-Issue Deduplication
# ---------------------------------------------------------------------------

def extract_from_data_jsons(
    data_dir: Path,
    exclude_path: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    papers: list[dict[str, Any]] = []
    news_seen: list[dict[str, str]] = []
    if not data_dir.exists():
        return papers, news_seen
    ex_resolved = exclude_path.expanduser().resolve() if exclude_path else None
    for p in sorted(data_dir.glob("*.json")):
        if p.name == "ledger.json":
            continue
        if ex_resolved and p.resolve() == ex_resolved:
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        for sec_key in ("tier_a", "tier_b", "tier_c", "status_updates"):
            raw_items = obj.get(sec_key)
            if isinstance(raw_items, dict):
                items = [raw_items]
            elif isinstance(raw_items, list):
                items = raw_items
            else:
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                nd = extract_doi(it, include_meta=True)
                na = extract_arxiv(it, include_meta=True)
                title = str(it.get("title") or "").strip()
                if not (nd or na or title):
                    continue
                papers.append({
                    "source": p.name,
                    "doi": nd,
                    "arxiv": na,
                    "title": title,
                    "venue": str(it.get("venue") or "").strip(),
                    "is_preprint": _infer_is_preprint(it, doi=nd, arxiv=na),
                    "is_retracted": _as_bool(it.get("is_retracted")),
                })
        raw_news = obj.get("news")
        if isinstance(raw_news, list):
            for n_it in raw_news:
                if not isinstance(n_it, dict):
                    continue
                cu = canonicalize_url(n_it.get("canonical_url") or n_it.get("url"))
                nt = str(n_it.get("title") or "").strip()
                if cu or nt:
                    news_seen.append({
                        "source": p.name,
                        "canonical_url": cu,
                        "url": str(n_it.get("url") or "").strip(),
                        "title": nt,
                        "event_date": str(n_it.get("event_date") or n_it.get("date") or "").strip(),
                    })
    return papers, news_seen


def extract_from_markdown_list(path: Path) -> list[dict[str, Any]]:
    """Extract paper identifiers (DOI / arXiv / title) from a generic Markdown paper list."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    entries: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    lines = text.splitlines()
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        is_entry_start = bool(
            re.match(r"^(?:\*\*\[\d+\]|#{2,4}\s+\[\d+\]|-\s+\*\*`?\[\d+)", stripped)
            or re.match(r"^[-*]\s+\*\*[^*]{8,}\*\*", stripped)
        )
        if not is_entry_start:
            continue
        chunk = [stripped]
        for j in range(1, 5):
            if i + j >= len(lines):
                break
            nxt = lines[i + j].strip()
            if not nxt or nxt.startswith("#") or re.match(r"^(?:\*\*\[\d+\]|[-*]\s+\*\*)", nxt):
                break
            chunk.append(nxt)
        block = " ".join(chunk)
        dois = [d for d in (norm_doi(m.group(1)) for m in DOI_RE.finditer(block)) if d]
        arxivs = [m.group(1).lower() for m in ARXIV_RE.finditer(block)]
        title = ""
        tm_gbt = re.search(r"\.\s+([^.\[\]]{10,260}?)\[(?:J|C|EB/OL|J/OL|M|D|R)", block)
        tm_head = re.match(r"^#{2,4}\s+\[\d+\]\s+(.+)$", stripped)
        tm_ital = re.search(r"(?<!\*)\*([^*]{10,260})\*(?!\*)", stripped)
        tm_bold = re.match(r"^[-*]\s+\*\*([^*]{8,260})\*\*", stripped)
        if tm_head:
            title = tm_head.group(1).strip()
        elif tm_gbt:
            title = tm_gbt.group(1).strip()
        elif tm_ital:
            title = tm_ital.group(1).strip()
        elif tm_bold:
            title = tm_bold.group(1).strip()
        doi = next((d for d in dois if is_publisher_doi(d)), dois[0] if dois else "")
        arx = arxivs[0] if arxivs else next((norm_arxiv(d) for d in dois if norm_arxiv(d)), "")
        key = doi or arx or norm_title(title)
        if key and key not in seen_keys:
            seen_keys.add(key)
            entries.append({
                "source": path.name,
                "doi": doi,
                "arxiv": arx,
                "title": title,
                "is_preprint": _infer_is_preprint({"doi": doi, "arxiv": arx}),
            })
    return entries


def _read_frontmatter_prefix(path: Path, max_bytes: int = 32768) -> str:
    """Stream YAML frontmatter lines until the closing `---` (capped at `max_bytes`)."""
    buf: list[str] = []
    total = 0
    with path.open("r", encoding="utf-8-sig", errors="replace") as fh:
        first = fh.readline()
        if first.strip() != "---":
            return ""
        buf.append(first)
        total += len(first.encode("utf-8", errors="ignore"))
        while total <= max_bytes:
            line = fh.readline()
            if not line:
                return ""
            buf.append(line)
            if line.strip() == "---":
                return "".join(buf)
            total += len(line.encode("utf-8", errors="ignore"))
    return ""


def _parse_vault_frontmatter(prefix: str) -> dict[str, Any]:
    if _obs_parse_frontmatter_strict is not None:
        try:
            parsed = _obs_parse_frontmatter_strict(prefix)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    lines = prefix.splitlines()[1:]
    if lines and lines[-1].strip() == "---":
        lines = lines[:-1]
    out: dict[str, Any] = {}
    for line in lines:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", line)
        if not m:
            continue
        k, raw_v = m.group(1), m.group(2).strip()
        if not raw_v:
            out[k] = ""
            continue
        if raw_v[0] in ('"', "'"):
            q = raw_v[0]
            chars: list[str] = []
            i = 1
            while i < len(raw_v):
                ch = raw_v[i]
                if q == '"' and ch == "\\" and i + 1 < len(raw_v):
                    nxt = raw_v[i + 1]
                    chars.append({'n': '\n', 't': '\t', 'r': '\r'}.get(nxt, nxt))
                    i += 2
                    continue
                if q == "'" and ch == "'" and i + 1 < len(raw_v) and raw_v[i + 1] == "'":
                    chars.append("'")
                    i += 2
                    continue
                if ch == q:
                    break
                chars.append(ch)
                i += 1
            out[k] = "".join(chars)
        else:
            cleaned = re.sub(r"\s+#.*$", "", raw_v).strip()
            out[k] = "" if cleaned.lower() in ("null", "~") else cleaned
    return out


def _vault_role_priority(source_name: str, doc_role: str = "") -> int:
    role = doc_role.strip().lower()
    low = source_name.lower()
    if role == "notes" or low.endswith("_notes.md"):
        return 4
    if role == "brief" or low.endswith("_brief.md"):
        return 3
    if role == "advisor-qa" or low.endswith("_advisorqa.md"):
        return 1
    return 2


def _entries_conflict_on_id(a: dict[str, Any], b: dict[str, Any]) -> bool:
    da, db = a.get("doi") or "", b.get("doi") or ""
    if is_publisher_doi(da) and is_publisher_doi(db) and da != db:
        return True
    aa, ab = a.get("arxiv") or "", b.get("arxiv") or ""
    if aa and ab and aa != ab:
        return True
    return False


def _merge_vault_entries(raw_entries: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Merge sibling vault notes (e.g. _Brief/_Notes/_AdvisorQA) sharing DOI, arXiv, or title."""
    merged: list[dict[str, Any] | None] = []
    prios: list[int] = []
    by_doi: dict[str, int] = {}
    by_arx: dict[str, int] = {}
    by_title: dict[str, int] = {}

    def _index_entry(idx: int, rec: dict[str, Any]) -> None:
        if rec["doi"]:
            by_doi[rec["doi"]] = idx
        if rec["arxiv"]:
            by_arx[rec["arxiv"]] = idx
        nt = norm_title(rec["title"])
        if nt and len(nt) >= 8:
            by_title[nt] = idx

    def _combine_into(dst_idx: int, src_prio: int, src: dict[str, Any]) -> None:
        dst = merged[dst_idx]
        assert dst is not None
        if is_publisher_doi(src["doi"]) and not is_publisher_doi(dst["doi"]):
            dst["doi"] = src["doi"]
        elif not dst["doi"] and src["doi"]:
            dst["doi"] = src["doi"]
        if not dst["arxiv"] and src["arxiv"]:
            dst["arxiv"] = src["arxiv"]
        if src_prio > prios[dst_idx]:
            if src["title"]:
                dst["title"] = src["title"]
            dst["source"] = src["source"]
            prios[dst_idx] = src_prio
        elif not dst["title"] and src["title"]:
            dst["title"] = src["title"]
        if is_publisher_doi(dst["doi"]):
            dst["is_preprint"] = False
        elif dst["doi"] and dst["doi"].startswith(PREPRINT_DOI_PREFIXES):
            dst["is_preprint"] = True
        elif dst["arxiv"]:
            dst["is_preprint"] = bool(dst["is_preprint"]) or bool(src["is_preprint"])
        else:
            dst["is_preprint"] = bool(dst["is_preprint"]) and bool(src["is_preprint"])
        dst["is_retracted"] = bool(dst.get("is_retracted")) or bool(src.get("is_retracted"))
        _index_entry(dst_idx, dst)

    for prio, rec in raw_entries:
        rec_copy = dict(rec)
        hits: list[int] = []
        if rec_copy["doi"] and rec_copy["doi"] in by_doi:
            hits.append(by_doi[rec_copy["doi"]])
        if rec_copy["arxiv"] and rec_copy["arxiv"] in by_arx:
            hits.append(by_arx[rec_copy["arxiv"]])
        nt = norm_title(rec_copy["title"])
        if nt and len(nt) >= 8 and nt in by_title:
            cand_idx = by_title[nt]
            cand_rec = merged[cand_idx]
            if cand_rec is not None and not _entries_conflict_on_id(cand_rec, rec_copy):
                hits.append(cand_idx)
        uniq = sorted({h for h in hits if merged[h] is not None})
        if not uniq:
            idx = len(merged)
            merged.append(rec_copy)
            prios.append(prio)
            _index_entry(idx, rec_copy)
        else:
            keep = uniq[0]
            _combine_into(keep, prio, rec_copy)
            for other in uniq[1:]:
                other_rec = merged[other]
                if other_rec is not None:
                    _combine_into(keep, prios[other], other_rec)
                    merged[other] = None
                    # Re-point any keys referencing `other`
                    for tbl in (by_doi, by_arx, by_title):
                        for tk, tv in list(tbl.items()):
                            if tv == other:
                                tbl[tk] = keep

    return [r for r in merged if r is not None]


def extract_from_vault_notes(notes_dir: Path) -> list[dict[str, Any]]:
    """Extract `doi`, `arxiv_id`, and `title` from Obsidian Markdown YAML frontmatter."""
    if not notes_dir.exists():
        return []
    raw_entries: list[tuple[int, dict[str, Any]]] = []
    for p in sorted(notes_dir.rglob("*.md")):
        try:
            if not p.is_file():
                continue
            prefix = _read_frontmatter_prefix(p, max_bytes=32768)
        except OSError:
            continue
        if not prefix:
            continue
        fm = _parse_vault_frontmatter(prefix)
        nd = next((d for d in (norm_doi(x) for x in (fm.get("doi"), fm.get("url"), fm.get("source"))) if d), "")
        na = next(
            (
                a
                for a in (
                    norm_arxiv(x)
                    for x in (fm.get("arxiv_id"), fm.get("arxiv"), fm.get("doi"), fm.get("url"), fm.get("source"))
                )
                if a
            ),
            "",
        )
        raw_title = fm.get("title")
        title = _strip_role_suffix(str(raw_title or "").strip()) if not isinstance(raw_title, (list, dict)) else ""
        if not (nd or na or title):
            continue
        prio = _vault_role_priority(p.name, str(fm.get("doc_role") or ""))
        raw_entries.append((
            prio,
            {
                "source": f"vault-note:{p.name}",
                "doi": nd,
                "arxiv": na,
                "title": title,
                "is_preprint": _infer_is_preprint(fm, doi=nd, arxiv=na),
                "is_retracted": _as_bool(fm.get("is_retracted")),
            },
        ))
    return _merge_vault_entries(raw_entries)


def extract_local_pdfs(pdf_dir: Path, exclude_dir: Path | None = None) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if not pdf_dir.exists():
        return entries
    ex_res = exclude_dir.expanduser().resolve() if exclude_dir else None
    for p in sorted(pdf_dir.rglob("*")):
        try:
            if not p.is_file() or p.suffix.lower() != ".pdf":
                continue
        except OSError:
            continue
        if ex_res is not None:
            try:
                p.resolve().relative_to(ex_res)
                continue
            except ValueError:
                pass
            except (OSError, RuntimeError):
                continue
        stem = p.stem
        clean = re.sub(r"[_-]+", " ", stem).strip()
        na = norm_arxiv(stem, allow_embedded=True)
        entries.append({
            "source": f"local-pdf:{p.parent.name}",
            "doi": "",
            "arxiv": na,
            "title": clean,
            "is_preprint": bool(na),
            "is_retracted": False,
        })
    return entries


def extract_from_zotero(
    data_dir: Path | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Read top-level regular items from `zotero.sqlite` strictly read-only via `zotero_bridge`."""
    warnings: list[str] = []
    if data_dir is None:
        warnings.append(
            "Zotero deduplication requested, but no Zotero data directory is configured; "
            "pass --zotero-data-dir, set RLG_ZOTERO_DATA_DIR/ZOTERO_DATA_DIR, "
            "or configure zotero.data_dir in obsidian.config.local.json."
        )
        return [], warnings

    resolved_dir = data_dir.expanduser()
    db_file = resolved_dir / "zotero.sqlite"
    if not db_file.is_file():
        warnings.append(f"Zotero database not found ({db_file}); skipping Zotero deduplication.")
        return [], warnings

    try:
        import zotero_bridge
    except Exception as exc:  # pragma: no cover
        warnings.append(f"Could not import zotero_bridge ({exc}); skipping Zotero deduplication.")
        return [], warnings

    entries: list[dict[str, Any]] = []
    try:
        with zotero_bridge.open_zotero_ro(resolved_dir) as (db, _access_mode):
            lib_id = zotero_bridge.get_user_library_id(db)
            has_deleted = zotero_bridge._table_has_column(db, "deletedItems", "itemID")
            sql = (
                "SELECT i.itemID, i.key, it.typeName FROM items i "
                "JOIN itemTypes it ON it.itemTypeID = i.itemTypeID "
                "WHERE it.typeName NOT IN ('attachment', 'note', 'annotation') "
            )
            params: list[Any] = []
            if has_deleted:
                sql += "AND i.itemID NOT IN (SELECT itemID FROM deletedItems) "
            if lib_id is not None:
                sql += "AND i.libraryID = ? "
                params.append(lib_id)
            sql += "ORDER BY i.key"
            item_rows = db.execute(sql, params).fetchall()
            if not item_rows:
                return [], warnings

            item_meta: dict[int, tuple[str, str]] = {
                int(r["itemID"]): (str(r["key"] or "").strip(), str(r["typeName"] or "").strip())
                for r in item_rows
            }
            fields_by_id: dict[int, dict[str, str]] = {}
            val_rows = db.execute(
                "SELECT d.itemID, f.fieldName, v.value FROM itemData d "
                "JOIN fields f ON f.fieldID = d.fieldID "
                "JOIN itemDataValues v ON v.valueID = d.valueID "
                "WHERE f.fieldName IN ('title', 'DOI', 'extra', 'url', 'archiveID')"
            ).fetchall()
            for vr in val_rows:
                iid = int(vr["itemID"])
                if iid in item_meta and vr["value"] is not None:
                    fields_by_id.setdefault(iid, {})[str(vr["fieldName"])] = str(vr["value"])

            for r in item_rows:
                iid = int(r["itemID"])
                key, item_type = item_meta[iid]
                vals = fields_by_id.get(iid, {})
                title = vals.get("title", "").strip()
                probe = {
                    "arxiv_id": vals.get("archiveID"),
                    "doi": vals.get("DOI"),
                    "url": vals.get("url"),
                    "meta": vals.get("extra"),
                }
                nd = extract_doi(probe, include_meta=True)
                na = extract_arxiv(probe, include_meta=True)
                if not (nd or na or title):
                    continue
                is_pre = _infer_is_preprint(
                    {"venue": "preprint" if item_type.lower() == "preprint" else ""},
                    doi=nd,
                    arxiv=na,
                )
                entries.append({
                    "source": f"zotero:{key}",
                    "zotero_key": key,
                    "doi": nd,
                    "arxiv": na,
                    "title": title,
                    "is_preprint": is_pre,
                })
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        # `zotero_bridge.open_zotero_ro` can raise before its `try/finally` on corrupt or
        # schema-incomplete DBs; close any leaked `conn` before cleaning up `tmp_ctx` so
        # Windows releases file locks and temp snapshots deterministically.
        leaked_conns: list[sqlite3.Connection] = []
        leaked_tmps: list[tempfile.TemporaryDirectory[str]] = []
        tb = exc.__traceback__
        while tb is not None:
            if tb.tb_frame.f_globals.get("__name__") == zotero_bridge.__name__:
                for val in tb.tb_frame.f_locals.values():
                    if isinstance(val, sqlite3.Connection) and val not in leaked_conns:
                        leaked_conns.append(val)
                    elif isinstance(val, tempfile.TemporaryDirectory) and val not in leaked_tmps:
                        leaked_tmps.append(val)
            tb = tb.tb_next
        for conn in leaked_conns:
            try:
                conn.close()
            except Exception:
                pass
        for tmp_ctx in leaked_tmps:
            try:
                tmp_ctx.cleanup()
            except Exception:
                pass
        warnings.append(f"Could not read Zotero database ({db_file}): {exc}; skipping Zotero deduplication.")
        return [], warnings

    return entries, warnings


def build_ledger(
    brief_dir: Path,
    *,
    exclude_json: Path | None = None,
    vault_notes_dirs: list[Path] | None = None,
    pdf_dirs: list[Path] | None = None,
    legacy_lists: list[Path] | None = None,
    reference_lists: list[Path] | None = None,
    extra_exclusions: list[dict[str, Any]] | None = None,
    include_zotero: bool = False,
    zotero_data_dir: Path | None = None,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    hard_prior, news_seen = extract_from_data_jsons(brief_dir / "_data", exclude_path=exclude_json)

    for lp in legacy_lists or []:
        hard_prior.extend(extract_from_markdown_list(lp))

    for ex in extra_exclusions or []:
        if not isinstance(ex, dict):
            continue
        nd = extract_doi(ex, include_meta=True)
        na = extract_arxiv(ex, include_meta=True)
        title = str(ex.get("title") or "").strip()
        src = str(ex.get("source") or "extra-exclusion").strip()
        if nd or na or title:
            hard_prior.append({
                "source": src,
                "doi": nd,
                "arxiv": na,
                "title": title,
                "is_preprint": _infer_is_preprint(ex, doi=nd, arxiv=na),
                "is_retracted": _as_bool(ex.get("is_retracted")),
            })
        if ex.get("url") and not (nd or na):
            cu = canonicalize_url(ex.get("url"))
            if cu:
                news_seen.append({
                    "source": src,
                    "canonical_url": cu,
                    "url": str(ex["url"]).strip(),
                    "title": title,
                    "event_date": str(ex.get("event_date") or "").strip(),
                })

    ref_entries: list[dict[str, Any]] = []
    for rp in reference_lists or []:
        ref_entries.extend(extract_from_markdown_list(rp))

    vault_entries: list[dict[str, Any]] = []
    for vd in vault_notes_dirs or []:
        vault_entries.extend(extract_from_vault_notes(vd))
    if len(vault_notes_dirs or []) > 1 and vault_entries:
        vault_entries = _merge_vault_entries(
            [(_vault_role_priority(str(e.get("source") or "")), e) for e in vault_entries]
        )

    zotero_entries: list[dict[str, Any]] = []
    if include_zotero or zotero_data_dir is not None:
        zotero_entries, z_warnings = extract_from_zotero(zotero_data_dir)
        if warnings is not None:
            warnings.extend(z_warnings)

    pdf_entries: list[dict[str, Any]] = []
    for pd in pdf_dirs or []:
        pdf_entries.extend(extract_local_pdfs(pd, exclude_dir=brief_dir))

    # Deduplicate news_seen by canonical_url / normalized title
    dedup_news: list[dict[str, str]] = []
    seen_n: set[str] = set()
    for n in news_seen:
        k = n.get("canonical_url") or norm_title(n.get("title"))
        if k and k not in seen_n:
            seen_n.add(k)
            dedup_news.append(n)

    return {
        "version": 1,
        "hard_exclusions": hard_prior,
        "reference_list": ref_entries,
        "vault_notes": vault_entries,
        "zotero_library": zotero_entries,
        "local_pdfs": pdf_entries,
        "news_seen": dedup_news,
        "counts": {
            "hard_exclusions": len(hard_prior),
            "reference_list": len(ref_entries),
            "vault_notes": len(vault_entries),
            "zotero_library": len(zotero_entries),
            "local_pdfs": len(pdf_entries),
            "news_seen": len(dedup_news),
        },
    }


def _arxiv_id_set(nd: str, na: str) -> set[str]:
    out: set[str] = set()
    if na:
        out.add(na)
    if nd and nd.startswith("10.48550/arxiv."):
        from_doi = norm_arxiv(nd)
        if from_doi:
            out.add(from_doi)
    return out


def _match_normalized(
    nd: str,
    cand_arxs: set[str],
    nt: str,
    id_doi: str,
    item_arxs: set[str],
    id_title: str,
    threshold: float,
) -> tuple[str, float] | None:
    if nd and id_doi and nd == id_doi:
        return "doi", 1.0
    if cand_arxs and item_arxs and (cand_arxs & item_arxs):
        return "arxiv", 1.0
    if nd and id_doi and is_publisher_doi(nd) and is_publisher_doi(id_doi) and nd != id_doi:
        return None
    if cand_arxs and item_arxs and not (cand_arxs & item_arxs):
        return None
    if nt and id_title and len(nt) >= 16 and len(id_title) >= 16:
        la, lb = len(nt), len(id_title)
        if (2.0 * min(la, lb) / (la + lb)) < threshold:
            return None
        sm = difflib.SequenceMatcher(None, nt, id_title)
        if sm.quick_ratio() < threshold:
            return None
        ratio = sm.ratio()
        if ratio >= threshold:
            return "title_similarity", round(ratio, 3)
    return None


def _papers_match(
    nd: str,
    na: str,
    nt: str,
    item: dict[str, Any],
    threshold: float,
) -> tuple[str, float] | None:
    id_doi = extract_doi(item, include_meta=True)
    id_arx = extract_arxiv(item, include_meta=True)
    id_title = norm_title(item.get("title"))
    return _match_normalized(
        nd,
        _arxiv_id_set(nd, na),
        nt,
        id_doi,
        _arxiv_id_set(id_doi, id_arx),
        id_title,
        threshold,
    )


_LEDGER_BUCKETS = (
    ("hard_exclusions", "HARD_DUPLICATE"),
    ("reference_list", "IN_REFERENCE_LIST"),
    ("vault_notes", "IN_VAULT_NOTES"),
    ("zotero_library", "IN_ZOTERO"),
    ("local_pdfs", "IN_LOCAL_LIBRARY"),
)


def _build_ledger_index(ledger: dict[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for bucket, _ in _LEDGER_BUCKETS:
        entries: list[tuple[dict[str, Any], str, set[str], str]] = []
        by_doi: dict[str, list[int]] = {}
        by_arxiv: dict[str, list[int]] = {}
        titled: list[int] = []
        raw_bucket = ledger.get(bucket)
        if not isinstance(raw_bucket, list):
            raw_bucket = []
        for item in raw_bucket:
            if not isinstance(item, dict):
                continue
            id_doi = extract_doi(item, include_meta=True)
            id_arx = extract_arxiv(item, include_meta=True)
            arxs = _arxiv_id_set(id_doi, id_arx)
            id_title = norm_title(item.get("title"))
            idx = len(entries)
            entries.append((item, id_doi, arxs, id_title))
            if id_doi:
                by_doi.setdefault(id_doi, []).append(idx)
            for ax in arxs:
                by_arxiv.setdefault(ax, []).append(idx)
            if len(id_title) >= 16:
                titled.append(idx)
        index[bucket] = {
            "entries": entries,
            "by_doi": by_doi,
            "by_arxiv": by_arxiv,
            "titled": titled,
        }
    return index


def _is_status_upgrade(cand: dict[str, Any], matched: dict[str, Any]) -> bool:
    """Return True when a previously seen preprint now has a publisher DOI, or is newly retracted."""
    if _as_bool(cand.get("is_retracted")):
        return not _as_bool(matched.get("is_retracted"))
    cand_pub = is_publisher_doi(extract_doi(cand, include_meta=True))
    matched_doi = extract_doi(matched, include_meta=True)
    matched_pub = is_publisher_doi(matched_doi)
    matched_pre = _infer_is_preprint(matched, doi=matched_doi)
    return cand_pub and matched_pre and not matched_pub


def check_paper_candidate(
    ledger: dict[str, Any],
    cand: dict[str, Any],
    *,
    threshold: float = 0.82,
    _index: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    nd = extract_doi(cand, include_meta=True)
    na = extract_arxiv(cand, include_meta=True)
    cand_arxs = _arxiv_id_set(nd, na)
    nt = norm_title(cand.get("title"))
    cand_has_long_title = len(nt) >= 16
    idx_map = _index if _index is not None else _build_ledger_index(ledger)

    hit_pairs: list[tuple[str, dict[str, Any]]] = []
    for bucket, severity in _LEDGER_BUCKETS:
        b_idx = idx_map.get(bucket)
        if not b_idx:
            continue
        entries = b_idx["entries"]
        seen_indices: set[int] = set()
        if nd:
            seen_indices.update(b_idx["by_doi"].get(nd, ()))
        for ax in cand_arxs:
            seen_indices.update(b_idx["by_arxiv"].get(ax, ()))

        matched_by_pos: dict[int, tuple[str, float]] = {}
        for pos in seen_indices:
            _, id_doi, item_arxs, id_title = entries[pos]
            m = _match_normalized(nd, cand_arxs, nt, id_doi, item_arxs, id_title, threshold)
            if m:
                matched_by_pos[pos] = m

        if cand_has_long_title:
            cand_is_pub = bool(nd and is_publisher_doi(nd))
            la = len(nt)
            for pos in b_idx["titled"]:
                if pos in seen_indices:
                    continue
                _, id_doi, item_arxs, id_title = entries[pos]
                lb = len(id_title)
                if (2.0 * min(la, lb) / (la + lb)) < threshold:
                    continue
                if cand_is_pub and id_doi and is_publisher_doi(id_doi) and nd != id_doi:
                    continue
                if cand_arxs and item_arxs and not (cand_arxs & item_arxs):
                    continue
                sm = difflib.SequenceMatcher(None, nt, id_title)
                if sm.quick_ratio() < threshold:
                    continue
                ratio = sm.ratio()
                if ratio >= threshold:
                    matched_by_pos[pos] = ("title_similarity", round(ratio, 3))

        for pos in sorted(matched_by_pos):
            item = entries[pos][0]
            m = matched_by_pos[pos]
            eff_sev = severity
            if severity in ("HARD_DUPLICATE", "IN_REFERENCE_LIST", "IN_VAULT_NOTES", "IN_ZOTERO") and _is_status_upgrade(cand, item):
                eff_sev = "STATUS_UPGRADE"
            hit_pairs.append((severity, {"severity": eff_sev, "match": m[0], "score": m[1], "matched": item}))

    cand_retracted = _as_bool(cand.get("is_retracted"))
    bucket_has_current: set[str] = set()
    for raw_sev, hit in hit_pairs:
        it = hit["matched"] or {}
        if cand_retracted:
            if _as_bool(it.get("is_retracted")):
                bucket_has_current.add(raw_sev)
        else:
            it_doi = extract_doi(it, include_meta=True)
            if (nd and it_doi and nd == it_doi) or (not _infer_is_preprint(it, doi=it_doi)):
                bucket_has_current.add(raw_sev)

    hits: list[dict[str, Any]] = []
    for raw_sev, hit in hit_pairs:
        if hit["severity"] == "STATUS_UPGRADE":
            if raw_sev in bucket_has_current or "HARD_DUPLICATE" in bucket_has_current:
                hit["severity"] = raw_sev
        hits.append(hit)

    status = "CLEAN"
    for sev in ("HARD_DUPLICATE", "STATUS_UPGRADE", "IN_REFERENCE_LIST", "IN_VAULT_NOTES", "IN_ZOTERO", "IN_LOCAL_LIBRARY"):
        if any(h["severity"] == sev for h in hits):
            status = sev
            break
    return {"status": status, "hits": hits}


def check_brief_dedup(
    obj: Any,
    ledger: dict[str, Any],
    *,
    threshold: float = 0.82,
) -> dict[str, Any]:
    paper_cands: list[dict[str, Any]] = []
    news_cands: list[dict[str, Any]] = []
    if isinstance(obj, list):
        paper_cands = [dict(x) for x in obj if isinstance(x, dict)]
    elif isinstance(obj, dict):
        if isinstance(obj.get("papers"), list):
            for it in obj["papers"]:
                if isinstance(it, dict):
                    paper_cands.append({"bucket": "papers", **it})
        for k in ("tier_a", "tier_b", "tier_c", "status_updates"):
            raw_bucket = obj.get(k)
            if isinstance(raw_bucket, list):
                for it in raw_bucket:
                    if isinstance(it, dict):
                        paper_cands.append({"bucket": k, **it})
        raw_news = obj.get("news")
        if raw_news is None and isinstance(obj.get("items"), list):
            raw_news = obj.get("items")
        if isinstance(raw_news, list):
            for it in raw_news:
                if isinstance(it, dict):
                    news_cands.append(dict(it))

    ledger_index = _build_ledger_index(ledger if isinstance(ledger, dict) else {})
    seen_in_file: list[tuple[dict[str, Any], str, set[str], str]] = []
    paper_results: list[dict[str, Any]] = []
    summary = {
        "clean": 0,
        "hard_duplicate": 0,
        "status_upgrade": 0,
        "in_reference_list": 0,
        "in_vault_notes": 0,
        "in_zotero": 0,
        "in_local_library": 0,
        "internal_duplicate": 0,
        "news_clean": 0,
        "news_duplicate": 0,
    }

    for c in paper_cands:
        bucket = str(c.get("bucket") or "")
        nd = extract_doi(c, include_meta=True)
        na = extract_arxiv(c, include_meta=True)
        cand_arxs = _arxiv_id_set(nd, na)
        nt = norm_title(c.get("title"))
        res = check_paper_candidate(ledger, c, threshold=threshold, _index=ledger_index)
        if bucket == "status_updates":
            # Status updates intentionally reference prior preprints; only flag HARD_DUPLICATE
            # against prior publisher DOIs or prior already-retracted matches.
            cand_ret = _as_bool(c.get("is_retracted"))
            kept_hits: list[dict[str, Any]] = []
            for h in res["hits"]:
                m_it = h["matched"] or {}
                m_doi = extract_doi(m_it, include_meta=True)
                if h["severity"] == "STATUS_UPGRADE":
                    kept_hits.append(h)
                elif h["severity"] == "HARD_DUPLICATE" and (
                    is_publisher_doi(m_doi) or (cand_ret and _as_bool(m_it.get("is_retracted")))
                ):
                    kept_hits.append(h)
            res["hits"] = kept_hits
            res["status"] = "CLEAN"
            for sev in ("HARD_DUPLICATE", "STATUS_UPGRADE"):
                if any(h["severity"] == sev for h in kept_hits):
                    res["status"] = sev
                    break
        for prev_rec, prev_doi, prev_arxs, prev_nt in seen_in_file:
            pm = _match_normalized(nd, cand_arxs, nt, prev_doi, prev_arxs, prev_nt, threshold)
            if pm:
                res["hits"].append({"severity": "INTERNAL_DUPLICATE", "match": pm[0], "score": pm[1], "matched": prev_rec})
                if res["status"] != "HARD_DUPLICATE":
                    res["status"] = "INTERNAL_DUPLICATE"
        seen_rec = {"source": "current-input", "bucket": bucket, "doi": nd, "arxiv": na, "title": str(c.get("title") or "")}
        seen_in_file.append((seen_rec, nd, cand_arxs, nt))
        key_map = res["status"].lower()
        if key_map in summary:
            summary[key_map] += 1
        paper_results.append({
            "bucket": bucket,
            "title": c.get("title", ""),
            "doi": c.get("doi") or nd,
            "arxiv_id": c.get("arxiv_id", "") or c.get("arxiv", "") or na,
            **res,
        })

    raw_news_seen = ledger.get("news_seen") if isinstance(ledger, dict) else []
    if not isinstance(raw_news_seen, list):
        raw_news_seen = []
    ledger_news_urls = {
        canonicalize_url(n.get("canonical_url") or n.get("url"))
        for n in raw_news_seen
        if isinstance(n, dict)
    }
    ledger_news_urls.discard("")
    ledger_news_titles = {
        nt_val
        for n in raw_news_seen
        if isinstance(n, dict)
        for nt_val in (norm_title(n.get("title")),)
        if _is_distinctive_news_title(nt_val)
    }

    file_news_urls: set[str] = set()
    file_news_titles: set[str] = set()
    news_results: list[dict[str, Any]] = []
    for n in news_cands:
        cu = canonicalize_url(n.get("canonical_url") or n.get("url"))
        nt = norm_title(n.get("title"))
        nt_ok = _is_distinctive_news_title(nt)
        status = "CLEAN"
        reason = ""
        if (cu and cu in ledger_news_urls) or (nt_ok and nt in ledger_news_titles):
            status = "HARD_DUPLICATE"
            reason = "url" if (cu and cu in ledger_news_urls) else "title"
        elif (cu and cu in file_news_urls) or (nt_ok and nt in file_news_titles):
            status = "INTERNAL_DUPLICATE"
            reason = "url" if (cu and cu in file_news_urls) else "title"
        if cu:
            file_news_urls.add(cu)
        if nt_ok:
            file_news_titles.add(nt)
        if status == "CLEAN":
            summary["news_clean"] += 1
        else:
            summary["news_duplicate"] += 1
        news_results.append({
            "title": n.get("title", ""),
            "url": n.get("url", ""),
            "canonical_url": cu,
            "status": status,
            "match": reason,
        })

    return {
        "ok": True,
        "counts": ledger.get("counts", {}) if isinstance(ledger, dict) else {},
        "summary": summary,
        "papers": paper_results,
        "news": news_results,
        "warnings": [],
    }


# ---------------------------------------------------------------------------
# Strict Pre-Render Validation Gate
# ---------------------------------------------------------------------------

def _validate_raw_doi_field(raw_doi: Any) -> tuple[str, bool]:
    """Validate an explicit `doi` field value; returns `(normalized, is_valid)`."""
    if raw_doi is None:
        return "", True
    if isinstance(raw_doi, (bool, dict, list)):
        return "", False
    s = str(raw_doi).strip()
    if not s:
        return "", True
    low = s.lower()
    if low.startswith(("http://", "https://")) and not re.match(r"^https?://(?:dx\.)?doi\.org/", low):
        return "", False
    stripped = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    stripped = re.sub(r"^doi:\s*", "", stripped, flags=re.IGNORECASE).strip()
    if not stripped or _has_unsafe_url_chars(stripped):
        return "", False
    nd = norm_doi(s)
    return (nd, True) if nd else ("", False)


def validate_brief(data: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(data, dict):
        return {"ok": False, "errors": ["Brief JSON root must be an object."], "warnings": [], "counts": {}}

    date_str = str(data.get("date") or "").strip() if not isinstance(data.get("date"), (bool, dict, list)) else ""
    date_ok = _is_valid_iso_date(date_str)
    if not date_ok:
        errors.append(f"Missing or invalid `date` ({data.get('date')!r}); expected YYYY-MM-DD.")

    if not str(data.get("title") or "").strip():
        warnings.append("Missing `title`; will fall back to profile title or default 'Weekly Radar · 每周前沿简报'.")

    mode_raw = data.get("mode")
    if mode_raw is None or (isinstance(mode_raw, str) and not mode_raw.strip()):
        mode = "light"
    elif isinstance(mode_raw, str):
        mode = mode_raw.strip().lower()
    else:
        mode = ""
    if mode not in VALID_MODES:
        errors.append(f"Invalid `mode` ({mode_raw!r}); expected one of {VALID_MODES}.")

    def _expect_list(obj: dict[str, Any], key: str, prefix: str = "") -> list[Any] | None:
        raw = obj.get(key)
        if raw is None:
            return []
        if not isinstance(raw, list):
            lbl = f"{prefix}`{key}`" if prefix else f"`{key}`"
            errors.append(f"{lbl} must be a list.")
            return None
        return raw

    tier_a = _expect_list(data, "tier_a")
    tier_b = _expect_list(data, "tier_b")
    tier_c = _expect_list(data, "tier_c")
    news = _expect_list(data, "news")
    status_updates = _expect_list(data, "status_updates")

    for opt_list_key in (
        "lead_paragraphs",
        "scale_notes",
        "reading_plan",
        "next_actions",
        "experiment_hooks",
        "tags",
        "priorities",
        "concepts",
    ):
        opt_val = _expect_list(data, opt_list_key)
        if opt_list_key == "tags" and isinstance(opt_val, list):
            if any(not isinstance(t, str) for t in opt_val):
                errors.append("`tags` items must be strings.")

    ver_raw = data.get("verification")
    if ver_raw is not None and not isinstance(ver_raw, dict):
        errors.append("`verification` must be an object.")
    elif isinstance(ver_raw, dict):
        for vk in ("items", "search_queries"):
            _expect_list(ver_raw, vk, prefix="`verification`.")

    buckets_all_valid = all(b is not None for b in (tier_a, tier_b, tier_c, news, status_updates))
    if buckets_all_valid and not any(b for b in (tier_a, tier_b, tier_c, news, status_updates) if b) and not str(data.get("coverage_note") or "").strip():
        errors.append("Brief has no papers, news, status_updates, or coverage_note.")

    for tier_name, bucket in (("tier_a", tier_a), ("tier_b", tier_b), ("tier_c", tier_c)):
        if not isinstance(bucket, list):
            continue
        for i, p in enumerate(bucket, start=1):
            label = f"{tier_name}[{i}]"
            if not isinstance(p, dict):
                errors.append(f"{label}: entry must be an object.")
                continue
            p_title = p.get("title")
            if not isinstance(p_title, str) or not p_title.strip():
                errors.append(f"{label}: missing `title`.")

            doi, doi_ok = _validate_raw_doi_field(p.get("doi"))
            if not doi_ok:
                errors.append(f"{label}: invalid `doi` ({p.get('doi')!r}).")

            raw_arx = p.get("arxiv_id") if p.get("arxiv_id") not in (None, "") else p.get("arxiv")
            field_arx = ""
            if raw_arx is not None and (not isinstance(raw_arx, str) or raw_arx.strip()):
                if isinstance(raw_arx, (bool, dict, list)) or not norm_arxiv(raw_arx):
                    errors.append(f"{label}: invalid `arxiv_id` ({raw_arx!r}).")
                else:
                    field_arx = norm_arxiv(raw_arx)

            doi_arx = norm_arxiv(doi) if doi.startswith("10.48550/arxiv.") else ""
            if doi_arx and field_arx and doi_arx != field_arx:
                errors.append(
                    f"{label}: conflicting arXiv ID between `doi` ({doi_arx!r}) and `arxiv_id` ({field_arx!r})."
                )

            raw_url = p.get("url")
            url_valid = ""
            if raw_url is not None and (not isinstance(raw_url, str) or raw_url.strip()):
                url_valid = safe_url(raw_url)
                if not url_valid:
                    errors.append(f"{label}: unsafe or invalid `url` ({raw_url!r}); only http(s) allowed.")

            arx = extract_arxiv(p)
            if not (doi or arx or url_valid):
                errors.append(f"{label}: must provide at least one verifiable identifier (`doi`, `arxiv_id`, or `url`).")

            _expect_list(p, "topics", prefix=f"{label}: ")
            authors_raw = p.get("authors")
            if isinstance(authors_raw, list) and any(not isinstance(a, str) for a in authors_raw):
                errors.append(f"{label}: `authors` list entries must be strings.")

            dd = p.get("deep_dive")
            if dd is not None and not isinstance(dd, dict):
                errors.append(f"{label}: `deep_dive` must be an object.")

            read_basis_raw = p.get("read_basis")
            read_basis = str(read_basis_raw or "").strip() if not isinstance(read_basis_raw, (bool, dict, list)) else ""
            if re.search(r"(?<![A-Za-z0-9_])L4(?![A-Za-z0-9_])", read_basis, flags=re.IGNORECASE):
                errors.append(f"{label}: `L4` (unverified memory) is strictly forbidden in `read_basis`.")
            elif not read_basis:
                warnings.append(f"{label}: missing `read_basis` (e.g. L1/L2/L3).")

            if _as_bool(p.get("is_retracted")):
                warnings.append(f"{label}: paper is flagged `is_retracted=true`; confirm it belongs in this brief or move to status_updates.")

            if tier_name == "tier_a":
                if mode == "deep" and not (isinstance(dd, dict) and dd):
                    warnings.append(f"{label}: `mode=deep` A-tier paper is missing structured `deep_dive`.")
                is_title_only = bool(
                    re.search(
                        r"(?:(?<![A-Za-z0-9_])L3(?![A-Za-z0-9_])|metadata[- ]only|据题名)",
                        read_basis,
                        flags=re.IGNORECASE,
                    )
                )
                if is_title_only:
                    warnings.append(
                        f"{label}: A-tier paper has title/metadata-only `read_basis` ({read_basis!r}); confirm abstract/full text before placing in A-tier."
                    )
                is_non_full = bool(
                    is_title_only
                    or re.search(
                        r"(?:(?<![A-Za-z0-9_])L2(?![A-Za-z0-9_])|abstract|metadata|据摘要)",
                        read_basis,
                        flags=re.IGNORECASE,
                    )
                )
                if isinstance(dd, dict) and is_non_full and not dd.get("to_verify_in_fulltext"):
                    warnings.append(f"{label}: non-full-text A-tier `deep_dive` should list `to_verify_in_fulltext` checks.")

    if isinstance(status_updates, list):
        for i, s in enumerate(status_updates, start=1):
            label = f"status_updates[{i}]"
            if not isinstance(s, dict):
                errors.append(f"{label}: entry must be an object.")
                continue
            s_title = s.get("title")
            if not isinstance(s_title, str) or not s_title.strip():
                errors.append(f"{label}: missing `title`.")
            s_doi, s_doi_ok = _validate_raw_doi_field(s.get("doi"))
            if not s_doi_ok:
                errors.append(f"{label}: invalid `doi` ({s.get('doi')!r}).")
            s_arx_raw = s.get("arxiv_id") if s.get("arxiv_id") not in (None, "") else s.get("arxiv")
            if s_arx_raw is not None and (not isinstance(s_arx_raw, str) or s_arx_raw.strip()):
                if isinstance(s_arx_raw, (bool, dict, list)) or not norm_arxiv(s_arx_raw):
                    errors.append(f"{label}: invalid `arxiv_id` ({s_arx_raw!r}).")
                elif s_doi.startswith("10.48550/arxiv.") and norm_arxiv(s_doi) and norm_arxiv(s_doi) != norm_arxiv(s_arx_raw):
                    errors.append(f"{label}: conflicting arXiv ID between `doi` and `arxiv_id`.")
            s_url_raw = s.get("url")
            if s_url_raw is not None and (not isinstance(s_url_raw, str) or s_url_raw.strip()):
                if not safe_url(s_url_raw):
                    errors.append(f"{label}: unsafe or invalid `url` ({s_url_raw!r}); only http(s) allowed.")
            _expect_list(s, "paragraphs", prefix=f"{label}: ")
            s_authors = s.get("authors")
            if isinstance(s_authors, list) and any(not isinstance(a, str) for a in s_authors):
                errors.append(f"{label}: `authors` list entries must be strings.")

    if isinstance(news, list):
        for i, n in enumerate(news, start=1):
            label = f"news[{i}]"
            if not isinstance(n, dict):
                errors.append(f"{label}: entry must be an object.")
                continue
            n_title = n.get("title")
            if not isinstance(n_title, str) or not n_title.strip():
                errors.append(f"{label}: missing `title`.")
            raw_url = n.get("url")
            raw_url_s = raw_url.strip() if isinstance(raw_url, str) else ""
            if not raw_url_s or _has_unsafe_url_chars(raw_url_s) or not is_safe_http_url(raw_url_s):
                errors.append(f"{label}: missing or invalid http(s) primary source `url`.")
            _expect_list(n, "topics", prefix=f"{label}: ")
            tier = str(n.get("source_tier") or "").strip().upper()
            if tier == "N3":
                errors.append(
                    f"{label}: `source_tier=N3` (community aggregator) cannot be published directly; trace to an N1/N2 primary source first."
                )
            elif tier not in PUBLISHABLE_NEWS_TIERS:
                errors.append(f"{label}: invalid `source_tier` ({tier!r}); expected one of {PUBLISHABLE_NEWS_TIERS}.")
            cat = str(n.get("category") or "").strip().lower()
            if cat not in VALID_CATEGORIES:
                errors.append(f"{label}: invalid `category` ({cat!r}); expected one of {VALID_CATEGORIES}.")
            ev_raw = n.get("event_date") if n.get("event_date") not in (None, "") else n.get("date")
            ev_date = str(ev_raw or "").strip() if not isinstance(ev_raw, (bool, dict, list)) else ""
            ev_ok = _is_valid_iso_date(ev_date)
            if not ev_ok:
                errors.append(f"{label}: missing or invalid `event_date` ({ev_raw!r}); expected YYYY-MM-DD.")
            elif date_ok and ev_date > date_str:
                warnings.append(f"{label}: `event_date` ({ev_date}) is after brief `date` ({date_str}).")
            rep_raw = n.get("reported_date")
            if rep_raw is not None and (not isinstance(rep_raw, str) or rep_raw.strip()):
                rep_date = rep_raw.strip() if isinstance(rep_raw, str) else ""
                if not _is_valid_iso_date(rep_date):
                    errors.append(f"{label}: invalid `reported_date` ({rep_raw!r}); expected YYYY-MM-DD.")
                elif ev_ok and rep_date < ev_date:
                    errors.append(f"{label}: `reported_date` ({rep_date}) is earlier than `event_date` ({ev_date}).")
            if not str(n.get("verified_facts") or "").strip():
                errors.append(f"{label}: missing `verified_facts` (must state concrete, verified facts).")
            if "claims_or_roadmap" not in n:
                warnings.append(f"{label}: missing `claims_or_roadmap` field (use empty string if purely factual).")
            if not str(n.get("impact") or "").strip():
                warnings.append(f"{label}: missing `impact` note explaining relevance to the user's research.")

    counts = {
        "tier_a": len(tier_a) if isinstance(tier_a, list) else 0,
        "tier_b": len(tier_b) if isinstance(tier_b, list) else 0,
        "tier_c": len(tier_c) if isinstance(tier_c, list) else 0,
        "news": len(news) if isinstance(news, list) else 0,
        "status_updates": len(status_updates) if isinstance(status_updates, list) else 0,
    }
    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings, "counts": counts}


# ---------------------------------------------------------------------------
# HTML & Markdown Rendering
# ---------------------------------------------------------------------------

def _badge_class_for_time(tag: str) -> str:
    low = tag.lower()
    if any(k in low for k in ("本周", "最新", "状态更新", "风向", "new")):
        return "pill pill-green"
    if any(k in low for k in ("近期补漏", "近期", "recent")):
        return "pill pill-blue"
    return "pill pill-neutral"


def _extract_citation(paper: dict[str, Any], default_style: str = "gbt7714") -> tuple[str, str]:
    if paper.get("citation"):
        style = str(paper.get("citation_style") or default_style).upper()
        tag = "GB/T 7714" if "GBT" in style or "7714" in style else ("BibTeX" if "BIB" in style else "引文")
        return tag, str(paper["citation"]).strip()
    if paper.get("citation_bibtex"):
        return "BibTeX", str(paper["citation_bibtex"]).strip()
    if paper.get("citation_gbt7714"):
        return "GB/T 7714", str(paper["citation_gbt7714"]).strip()
    return "", ""


def _render_paper_card(
    paper: dict[str, Any],
    tier: str,
    idx: int,
    *,
    concept_label: str = "概念辨析",
    relevance_label: str = "课题衔接",
    citation_style: str = "gbt7714",
) -> str:
    title = esc(paper.get("title", ""))
    title_zh = esc(paper.get("title_zh", ""))
    authors_raw = paper.get("authors")
    authors = esc(", ".join(str(a) for a in authors_raw if a is not None) if isinstance(authors_raw, list) else (authors_raw or ""))
    venue = esc(paper.get("venue", ""))
    venue_tier = esc(paper.get("venue_tier", ""))
    pub_date = esc(paper.get("pub_date", ""))
    time_tag_raw = str(paper.get("time_tag") or "")
    time_tag = esc(time_tag_raw)
    doi = norm_doi(paper.get("doi"))
    arxiv_id = str(paper.get("arxiv_id") or paper.get("arxiv") or "").strip()
    arxiv_norm = extract_arxiv(paper)
    arxiv_display = re.sub(r"^arxiv\s*:\s*", "", arxiv_id, flags=re.IGNORECASE)
    url = (
        safe_url(paper.get("url"))
        or (f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv_norm}" if arxiv_norm else ""))
    )
    default_link_lbl = (
        "arXiv 原文"
        if (arxiv_id or arxiv_norm) and "arxiv" in url.lower()
        else ("DOI 原文" if doi or "doi.org" in url.lower() else "原文")
    )
    link_label = esc(paper.get("link_label") or default_link_lbl)
    evidence = esc(paper.get("evidence_level", ""))
    read_basis = esc(paper.get("read_basis", ""))
    topics_raw = paper.get("topics")
    topics = [str(t).strip() for t in topics_raw if str(t).strip()] if isinstance(topics_raw, list) else []
    pillar = esc(paper.get("pillar", ""))
    summary = str(paper.get("summary") or "").strip()
    relevance = str(paper.get("relevance") or paper.get("phd_relevance") or "").strip()
    concept_note = str(paper.get("concept_distinction") or "").strip()
    risk_note = str(paper.get("risk_boundary") or "").strip()
    cite_tag, cite_text = _extract_citation(paper, default_style=citation_style)
    is_retracted = _as_bool(paper.get("is_retracted"))

    tier_label = {"A": "A级精读", "B": "B级选读", "C": "C级速览"}.get(tier, tier)
    tier_cls = {"A": "pill pill-tier-a", "B": "pill pill-tier-b", "C": "pill pill-tier-c"}.get(tier, "pill pill-neutral")

    topic_attr = json.dumps(topics, ensure_ascii=False)
    pills: list[str] = [f'<span class="{tier_cls}">{tier_label} · [{idx}]</span>']
    if is_retracted:
        pills.append('<span class="pill pill-danger">撤稿警示</span>')
    if time_tag:
        pills.append(f'<span class="{_badge_class_for_time(time_tag_raw)}">{time_tag}</span>')
    if venue_tier:
        pills.append(f'<span class="pill pill-venue">{venue_tier}</span>')
    if evidence:
        pills.append(f'<span class="pill pill-evidence">{evidence}</span>')
    for t in topics:
        pills.append(f'<span class="pill pill-topic">{esc(t)}</span>')

    meta_parts = [
        p
        for p in [
            venue,
            pub_date,
            (f"DOI: {esc(doi)}" if doi else ""),
            (f"arXiv: {esc(arxiv_display)}" if arxiv_display and not doi else ""),
            read_basis,
        ]
        if p
    ]
    meta_html = ' <span class="sep">|</span> '.join(meta_parts)
    link_html = (
        f'<a class="ext-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{link_label} <span aria-hidden="true">↗</span></a>'
        if url
        else ""
    )

    body_blocks: list[str] = []
    if is_retracted:
        body_blocks.append(
            '<div class="danger-note"><span class="boundary-label">撤稿/撤回提示：</span>'
            "权威元数据接口检测到该条目存在撤稿或撤回记录，请勿直接将其作为可靠结论引用。</div>"
        )

    deep_dive = paper.get("deep_dive") if tier == "A" else None
    if deep_dive and isinstance(deep_dive, dict):
        dd_sections: list[str] = []
        for num, heading, field in (
            ("01", "研究痛点与问题建模", "problem_formulation"),
            ("02", "核心方法与算法架构拆解", "method_breakdown"),
            ("03", "验证方式与关键结论", "verification_evidence"),
            ("04", "对你课题的借鉴切入点", "actionable_takeaways"),
        ):
            val = deep_dive.get(field)
            if not val:
                continue
            if isinstance(val, list):
                li_html = "".join(f"<li>{render_inline_md_to_html(str(x))}</li>" for x in val)
                inner = f'<ul class="dd-list">{li_html}</ul>'
            else:
                inner = f'<p class="card-p">{render_inline_md_to_html(str(val))}</p>'
            dd_sections.append(
                f'<div class="dd-item"><div class="dd-heading"><span class="dd-num">{num}</span>{heading}</div>{inner}</div>'
            )
        if summary:
            body_blocks.append(f'<p class="card-p a-oneliner"><span class="field-k">一句话定位：</span>{render_inline_md_to_html(summary)}</p>')
        if dd_sections:
            body_blocks.append(
                '<div class="deep-dive-box"><div class="deep-dive-banner">A 级精读 · 结构化解读</div>'
                f'{"".join(dd_sections)}</div>'
            )
        if relevance:
            body_blocks.append(f'<p class="card-p" style="margin-top:12px;"><span class="field-k">{esc(relevance_label)}：</span>{render_inline_md_to_html(relevance)}</p>')
        if concept_note:
            body_blocks.append(f'<p class="card-p" style="margin-top:8px;"><span class="field-k">{esc(concept_label)}：</span>{render_inline_md_to_html(concept_note)}</p>')
        if risk_note:
            body_blocks.append(
                f'<div class="boundary-note"><span class="boundary-label">边界与风险提示：</span>{render_inline_md_to_html(risk_note)}</div>'
            )
        tv = deep_dive.get("to_verify_in_fulltext")
        if tv:
            tv_txt = "；".join(str(x) for x in tv) if isinstance(tv, list) else str(tv)
            body_blocks.append(
                f'<div class="verify-checklist"><span class="boundary-label">下载全文重点核查项：</span>{render_inline_md_to_html(tv_txt)}</div>'
            )
    else:
        if summary:
            body_blocks.append(f'<p class="card-p"><span class="field-k">核心内容：</span>{render_inline_md_to_html(summary)}</p>')
        if relevance:
            body_blocks.append(f'<p class="card-p"><span class="field-k">{esc(relevance_label)}：</span>{render_inline_md_to_html(relevance)}</p>')
        if concept_note:
            body_blocks.append(f'<p class="card-p"><span class="field-k">{esc(concept_label)}：</span>{render_inline_md_to_html(concept_note)}</p>')
        if risk_note:
            body_blocks.append(
                f'<div class="boundary-note"><span class="boundary-label">边界与风险提示：</span>{render_inline_md_to_html(risk_note)}</div>'
            )

    citation_html = ""
    if cite_text:
        is_bib = cite_tag == "BibTeX" or "\n" in cite_text
        if is_bib:
            cite_body = f'<span class="cite-tag">{esc(cite_tag)}</span><pre class="citation-pre">{esc(cite_text)}</pre>'
        else:
            cite_body = f'<span class="cite-tag">{esc(cite_tag)}</span> {esc(cite_text)}'
        citation_html = (
            '\n        <div class="citation-bar">'
            f'<div class="citation-text">{cite_body}</div>'
            f'<button type="button" class="copy-btn" data-label="复制引文" data-copy="{esc(cite_text)}" onclick="copyCitation(this)">复制引文</button>'
            "</div>"
        )

    card_cls = f"radar-card paper-card paper-card-{tier.lower()}"
    subtitle_html = f'<div class="paper-title-zh">{title_zh}</div>' if title_zh else ""
    pillar_badge = f'<span class="pillar-chip">{pillar}</span>' if pillar and tier != "A" else ""

    return f"""
      <article class="{card_cls}" data-kind="paper" data-tier="{esc(tier)}" data-topics="{esc(topic_attr)}">
        <div class="pill-row">{"".join(pills)}{pillar_badge}</div>
        <h3 class="paper-title">{title}</h3>
        {subtitle_html}
        {f'<div class="paper-authors">作者：{authors}</div>' if authors else ''}
        {f'<div class="paper-meta">{meta_html}</div>' if meta_html else ''}
        {f'<div class="link-row">{link_html}</div>' if link_html else ''}
        <div class="card-body">
          {"".join(body_blocks)}
        </div>{citation_html}
      </article>"""


def _render_status_card(item: dict[str, Any]) -> str:
    badge = esc(item.get("badge") or "论文状态更新")
    title = esc(item.get("title") or "")
    authors_raw = item.get("authors")
    authors = esc(", ".join(str(a) for a in authors_raw if a is not None) if isinstance(authors_raw, list) else (authors_raw or ""))
    meta = esc(item.get("meta") or "")
    url = safe_url(item.get("url"))
    link_label = esc(item.get("link_label") or "查看原文")
    paragraphs_raw = item.get("paragraphs")
    if isinstance(paragraphs_raw, list):
        paragraphs = paragraphs_raw
    elif isinstance(paragraphs_raw, str) and paragraphs_raw.strip():
        paragraphs = [paragraphs_raw]
    else:
        paragraphs = []
    caution = str(item.get("caution") or "").strip()

    link_html = (
        f'<div class="link-row"><a class="ext-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{link_label} <span aria-hidden="true">↗</span></a></div>'
        if url
        else ""
    )
    p_html = "".join(f'<p class="card-p">{render_inline_md_to_html(str(p))}</p>' for p in paragraphs)
    caution_html = (
        f'<p class="card-p caution-line"><strong>注意区分：</strong>{render_inline_md_to_html(caution)}</p>'
        if caution
        else ""
    )
    return f"""
      <div class="status-card">
        <div class="pill-row"><span class="pill pill-green">{badge}</span></div>
        <h3 class="paper-title">{title}</h3>
        {f'<div class="paper-authors">作者：{authors}</div>' if authors else ''}
        {f'<div class="paper-meta">{meta}</div>' if meta else ''}
        {link_html}
        <div class="card-body">{p_html}{caution_html}</div>
      </div>"""


def _render_news_card(item: dict[str, Any], idx: int) -> str:
    title = esc(item.get("title", ""))
    source_name = esc(item.get("source_name") or item.get("source") or "公开信源")
    tier = str(item.get("source_tier") or "N2").strip().upper()
    tier_cls = "pill pill-green" if tier == "N1" else "pill pill-blue"
    tier_label = NEWS_TIER_LABELS.get(tier, tier)
    cat = str(item.get("category") or "milestone").strip().lower()
    cat_label = CATEGORY_LABELS.get(cat, cat)
    event_date = esc(item.get("event_date") or item.get("date") or "")
    reported_date = esc(item.get("reported_date") or "")
    url = safe_url(item.get("url"))
    link_label = esc(item.get("link_label") or "一手来源")
    topics_raw = item.get("topics")
    topics = [str(t).strip() for t in topics_raw if str(t).strip()] if isinstance(topics_raw, list) else []
    facts = str(item.get("verified_facts") or "").strip()
    claims = str(item.get("claims_or_roadmap") or "").strip()
    impact = str(item.get("impact") or "").strip()

    pills = [
        f'<span class="pill pill-news">动态 · [N{idx}]</span>',
        f'<span class="{tier_cls}">{esc(tier_label)}</span>',
        f'<span class="pill pill-venue">{esc(cat_label)}</span>',
    ]
    for t in topics:
        pills.append(f'<span class="pill pill-topic">{esc(t)}</span>')

    meta_parts = [source_name]
    if event_date:
        meta_parts.append(f"事件日期：{event_date}")
    if reported_date and reported_date != event_date:
        meta_parts.append(f"报道日期：{reported_date}")
    meta_html = ' <span class="sep">|</span> '.join(p for p in meta_parts if p)

    link_html = (
        f'<div class="link-row"><a class="ext-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{link_label} <span aria-hidden="true">↗</span></a></div>'
        if url
        else ""
    )

    body_parts: list[str] = []
    if facts:
        body_parts.append(f'<p class="card-p"><span class="field-k">已落地事实：</span>{render_inline_md_to_html(facts)}</p>')
    if claims:
        body_parts.append(f'<p class="card-p"><span class="field-k">宣称与蓝图：</span>{render_inline_md_to_html(claims)}</p>')
    if impact:
        body_parts.append(f'<div class="boundary-note"><span class="boundary-label">实际影响与边界：</span>{render_inline_md_to_html(impact)}</div>')

    return f"""
      <article class="radar-card news-card" data-kind="news" data-tier="{esc(tier)}" data-category="{esc(cat)}" data-topics="{esc(json.dumps(topics, ensure_ascii=False))}">
        <div class="pill-row">{"".join(pills)}</div>
        <h3 class="paper-title">{title}</h3>
        <div class="paper-meta">{meta_html}</div>
        {link_html}
        <div class="card-body">{"".join(body_parts)}</div>
      </article>"""


def _merge_profile_defaults(data: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow merged dict where explicit brief JSON fields override profile defaults."""
    merged = dict(data)
    for key in (
        "title",
        "subtitle_line",
        "issue_label",
        "core_question",
        "priorities",
        "concepts",
        "concept_label",
        "relevance_label",
        "scale_notes",
        "citation_style",
        "footer_label",
        "pillar_default",
        "mode",
        "tags",
    ):
        if merged.get(key) in (None, "", []):
            if profile.get(key) not in (None, "", []):
                merged[key] = profile[key]
    return merged


def render_html(data: dict[str, Any], profile: dict[str, Any] | None = None) -> str:
    d = _merge_profile_defaults(data, profile or {})
    date_str = str(d.get("date") or "")
    date_display = str(d.get("date_cn") or date_str)
    mode = str(d.get("mode") or "light").strip().lower()
    mode_label = "Deep 深度版" if mode == "deep" else "Light 速览版"
    issue_label = str(d.get("issue_label") or "Weekly Radar · 每周前沿简报")
    title = str(d.get("title") or "每周前沿简报")
    subtitle_line = str(d.get("subtitle_line") or date_display)
    lead_paragraphs = d.get("lead_paragraphs") if isinstance(d.get("lead_paragraphs"), list) else []
    highlight_statement = str(d.get("highlight_statement") or "").strip()
    priorities = _normalize_pairs(d.get("priorities"))
    core_question = str(d.get("core_question") or "").strip()
    concepts = _normalize_pairs(d.get("concepts"))
    concept_label = str(d.get("concept_label") or "概念辨析")
    relevance_label = str(d.get("relevance_label") or "课题衔接")
    citation_style = str(d.get("citation_style") or "gbt7714")
    pillar_default = str(d.get("pillar_default") or "核心主线")
    footer_label = str(d.get("footer_label") or "Research, Let's Go! · Weekly Radar")
    window_summary = str(d.get("window_summary") or "").strip()
    coverage_note = str(d.get("coverage_note") or "").strip()
    status_updates = [s for s in (d.get("status_updates") or []) if isinstance(s, dict)] if isinstance(d.get("status_updates"), list) else []
    news_items = [n for n in (d.get("news") or []) if isinstance(n, dict)] if isinstance(d.get("news"), list) else []
    scale_notes = d.get("scale_notes") if isinstance(d.get("scale_notes"), list) else []

    tier_a = [p for p in (d.get("tier_a") or []) if isinstance(p, dict)] if isinstance(d.get("tier_a"), list) else []
    tier_b = [p for p in (d.get("tier_b") or []) if isinstance(p, dict)] if isinstance(d.get("tier_b"), list) else []
    tier_c = [p for p in (d.get("tier_c") or []) if isinstance(p, dict)] if isinstance(d.get("tier_c"), list) else []
    reading_plan = d.get("reading_plan") if isinstance(d.get("reading_plan"), list) else []
    raw_hooks = d.get("next_actions") if d.get("next_actions") is not None else d.get("experiment_hooks")
    hooks = raw_hooks if isinstance(raw_hooks, list) else []
    verification = d.get("verification") if isinstance(d.get("verification"), dict) else {}

    all_topics: list[str] = []
    for entry in (*tier_a, *tier_b, *tier_c, *news_items):
        entry_topics = entry.get("topics")
        if not isinstance(entry_topics, list):
            continue
        for t in entry_topics:
            ts = str(t).strip()
            if ts and ts not in all_topics:
                all_topics.append(ts)

    idx = 0
    a_cards: list[str] = []
    for p in tier_a:
        idx += 1
        a_cards.append(_render_paper_card(p, "A", idx, concept_label=concept_label, relevance_label=relevance_label, citation_style=citation_style))

    b_groups: dict[str, list[str]] = {}
    for p in tier_b:
        idx += 1
        pillar = str(p.get("pillar") or pillar_default)
        b_groups.setdefault(pillar, []).append(
            _render_paper_card(p, "B", idx, concept_label=concept_label, relevance_label=relevance_label, citation_style=citation_style)
        )
    b_html_parts: list[str] = []
    for pillar, cards in b_groups.items():
        head_html = (
            f'<h3 class="sub-group-title">{esc(pillar)}</h3>'
            if (len(b_groups) > 1 or pillar != pillar_default)
            else ""
        )
        b_html_parts.append(f'<div class="sub-group">{head_html}{"".join(cards)}</div>')

    c_cards: list[str] = []
    for p in tier_c:
        idx += 1
        c_cards.append(_render_paper_card(p, "C", idx, concept_label=concept_label, relevance_label=relevance_label, citation_style=citation_style))
    total_papers = idx

    news_cards = [_render_news_card(n, i) for i, n in enumerate(news_items, start=1)]
    total_news = len(news_cards)
    total_cards = total_papers + total_news

    # Optional intro framing blocks (omitted when not configured)
    intro_parts: list[str] = []
    for p in lead_paragraphs:
        intro_parts.append(f'<p class="body-p">{render_inline_md_to_html(str(p))}</p>')
    if highlight_statement:
        intro_parts.append(f'<p class="body-p lead-strong"><strong>{render_inline_md_to_html(highlight_statement)}</strong></p>')
    if priorities:
        prio_li = "".join(f"<li><strong>{esc(k)}：</strong>{render_inline_md_to_html(v)}</li>" for k, v in priorities)
        intro_parts.append(
            f'<details class="priority-details" open><summary>本期筛选优先级框架</summary><ol class="num-list">{prio_li}</ol></details>'
        )
    if core_question:
        intro_parts.append(f'<blockquote class="quote-box">{render_inline_md_to_html(core_question)}</blockquote>')
    if concepts:
        c_li = "".join(f"<li><strong>{esc(k)}：</strong>{render_inline_md_to_html(v)}</li>" for k, v in concepts)
        intro_parts.append(f'<p class="body-p">本期点评严格区分以下关键概念：</p><ul class="clean-list">{c_li}</ul>')
    intro_html = f'<section class="intro-block">{"".join(intro_parts)}</section>' if intro_parts else ""

    # Dynamic section list for clean numbering
    sections: list[tuple[str, str, str]] = []  # (anchor, toc_label, html)
    sec_no = 0

    if window_summary or coverage_note or status_updates or scale_notes:
        sec_no += 1
        num = _cn_num(sec_no)
        status_html = "".join(_render_status_card(s) for s in status_updates)
        scale_html = ""
        if scale_notes:
            s_li = "".join(f"<li>{render_inline_md_to_html(str(s))}</li>" for s in scale_notes)
            scale_html = f'<ul class="clean-list">{s_li}</ul>'
        sec_html = f"""
    <section id="sec-overview" class="section-block">
      <div class="section-head">
        <h2>{num}、本期窗口与状态更新</h2>
        {f'<p class="section-sub">{esc(window_summary)}</p>' if window_summary else ''}
      </div>
      {f'<p class="body-p">{render_inline_md_to_html(coverage_note)}</p>' if coverage_note else ''}
      {status_html}
      {scale_html}
    </section>"""
        sections.append(("sec-overview", f"{num}、窗口与更新", sec_html))

    # Filter bar (only if at least two kinds or at least one topic)
    filter_bar_html = ""
    if (total_papers > 0 and total_news > 0) or len(all_topics) >= 1:
        kind_btns = [f'<button type="button" class="filter-chip kind-chip active" data-filter-kind="ALL" aria-pressed="true" onclick="setKindFilter(this)">全部 ({total_cards})</button>']
        if total_papers > 0 and total_news > 0:
            kind_btns.append(f'<button type="button" class="filter-chip kind-chip" data-filter-kind="paper" aria-pressed="false" onclick="setKindFilter(this)">论文 ({total_papers})</button>')
            kind_btns.append(f'<button type="button" class="filter-chip kind-chip" data-filter-kind="news" aria-pressed="false" onclick="setKindFilter(this)">学术新闻 ({total_news})</button>')
        topic_btns = [
            f'<button type="button" class="filter-chip topic-chip" data-filter-topic="{esc(t)}" aria-pressed="false" onclick="toggleTopicFilter(this)">{esc(t)}</button>'
            for t in all_topics
        ]
        sep_html = '<span class="filter-sep" aria-hidden="true">|</span>' if topic_btns else ""
        filter_bar_html = (
            '\n    <div class="filter-bar" aria-label="筛选">'
            '<span class="filter-label">筛选：</span>'
            f'{"".join(kind_btns)}{sep_html}{"".join(topic_btns)}'
            "</div>"
            '\n    <p id="filter-empty" class="filter-empty is-hidden" role="status">当前筛选条件下暂无匹配条目。</p>'
        )

    if a_cards:
        sec_no += 1
        num = _cn_num(sec_no)
        sec_html = f"""
    <section id="sec-a" class="section-block" data-section-kind="paper">
      <div class="section-head">
        <h2>{num}、A 级精读 · {len(tier_a)} 篇</h2>
        <p class="section-sub">与当前研究主线高度贴合，建议优先投入阅读时间。</p>
      </div>
      {"".join(a_cards)}
    </section>"""
        sections.append(("sec-a", f"{num}、A级精读 ({len(tier_a)})", sec_html))

    if b_html_parts:
        sec_no += 1
        num = _cn_num(sec_no)
        sec_html = f"""
    <section id="sec-b" class="section-block" data-section-kind="paper">
      <div class="section-head">
        <h2>{num}、B 级选读 · {len(tier_b)} 篇</h2>
        <p class="section-sub">提供方法参考、对比基线或重要实验证据，按需选读。</p>
      </div>
      {"".join(b_html_parts)}
    </section>"""
        sections.append(("sec-b", f"{num}、B级选读 ({len(tier_b)})", sec_html))

    if c_cards:
        sec_no += 1
        num = _cn_num(sec_no)
        sec_html = f"""
    <section id="sec-c" class="section-block" data-section-kind="paper">
      <div class="section-head">
        <h2>{num}、C 级速览与交叉前沿 · {len(tier_c)} 篇</h2>
        <p class="section-sub">保留相邻方向与综述视野，作为背景参照。</p>
      </div>
      {"".join(c_cards)}
    </section>"""
        sections.append(("sec-c", f"{num}、C级速览 ({len(tier_c)})", sec_html))

    if news_cards:
        sec_no += 1
        num = _cn_num(sec_no)
        sec_html = f"""
    <section id="sec-news" class="section-block" data-section-kind="news">
      <div class="section-head">
        <h2>{num}、学术新闻与动态 · {total_news} 条</h2>
        <p class="section-sub">仅收录可溯源至 N1 一手官方或 N2 权威媒体的信号，严格区分已落地事实与宣称蓝图。</p>
      </div>
      {"".join(news_cards)}
    </section>"""
        sections.append(("sec-news", f"{num}、学术新闻 ({total_news})", sec_html))

    if reading_plan or hooks:
        sec_no += 1
        num = _cn_num(sec_no)
        plan_items = ""
        for step in reading_plan:
            if isinstance(step, dict):
                ref_val = str(step.get("ref") or "").strip()
                ref_txt = f"（{esc(ref_val)}）" if ref_val else ""
                plan_items += (
                    f'<li><strong>{esc(step.get("title", ""))}</strong>{ref_txt}：'
                    f'{render_inline_md_to_html(str(step.get("reason", "")))}</li>'
                )
            else:
                plan_items += f"<li>{render_inline_md_to_html(str(step))}</li>"
        hooks_html = ""
        if hooks:
            h_li = "".join(f"<li>{render_inline_md_to_html(str(h))}</li>" for h in hooks)
            hooks_html = f'<div class="soft-box"><div class="soft-box-title">后续推进与实验衔接建议</div><ul class="clean-list">{h_li}</ul></div>'
        sec_html = f"""
    <section id="sec-plan" class="section-block">
      <div class="section-head">
        <h2>{num}、建议阅读路线与后续动作</h2>
      </div>
      {f'<ol class="num-list">{plan_items}</ol>' if plan_items else ''}
      {hooks_html}
    </section>"""
        sections.append(("sec-plan", f"{num}、阅读路线", sec_html))

    if verification:
        ver_items_raw = verification.get("items")
        ver_rows = "".join(
            f"<tr><td>[{esc(r.get('index', ''))}]</td><td>{esc(r.get('short_title', ''))}</td>"
            f"<td><code>{esc(r.get('identifier', ''))}</code></td><td>{esc(r.get('channel', ''))}</td>"
            f"<td>{esc(r.get('status', '已核实'))}</td><td>{esc(r.get('note', ''))}</td></tr>"
            for r in (ver_items_raw if isinstance(ver_items_raw, list) else [])
            if isinstance(r, dict)
        )
        queries_raw = verification.get("search_queries")
        queries_list = "".join(
            f'<li><strong>{esc(q.get("group", ""))}：</strong>{esc(q.get("queries", ""))}</li>'
            for q in (queries_raw if isinstance(queries_raw, list) else [])
            if isinstance(q, dict)
        )
        dedup_sum = str(verification.get("dedup_summary") or "").strip()
        src_sum = str(verification.get("sources_summary") or "").strip()
        if any((dedup_sum, src_sum, ver_rows, queries_list)):
            sec_no += 1
            num = _cn_num(sec_no)
            soft_box_html = ""
            if dedup_sum or src_sum:
                soft_box_html = f"""
      <div class="soft-box">
        {f'<p class="card-p"><span class="field-k">去重校验：</span>{render_inline_md_to_html(dedup_sum)}</p>' if dedup_sum else ''}
        {f'<p class="card-p"><span class="field-k">数据源与未覆盖声明：</span>{render_inline_md_to_html(src_sum)}</p>' if src_sum else ''}
      </div>"""
            table_html = ""
            if ver_rows or queries_list:
                table_html = f"""
      <details class="ver-details">
        <summary>展开查看核验台账与检索式</summary>
        {f'<ul class="clean-list" style="margin-top:12px;">{queries_list}</ul>' if queries_list else ''}
        {f'<div class="table-wrap"><table><thead><tr><th>序号</th><th>简称</th><th>DOI / arXiv</th><th>核验通道</th><th>结果</th><th>备注</th></tr></thead><tbody>{ver_rows}</tbody></table></div>' if ver_rows else ''}
      </details>"""
            sec_html = f"""
    <section id="sec-verify" class="section-block">
      <div class="section-head">
        <h2>{num}、检索口径、去重与核验记录</h2>
        <p class="section-sub">无据条目一律剔除；未读全文严格按摘要/题名口径标注，绝不编造方法细节。</p>
      </div>{soft_box_html}{table_html}
    </section>"""
            sections.append(("sec-verify", f"{num}、核验记录", sec_html))

    toc_html = "".join(f'<a class="toc-link" href="#{anchor}">{esc(lbl)}</a>' for anchor, lbl, _ in sections)
    body_sections_html = ""
    inserted_filter = False
    for anchor, _, sec_html in sections:
        if not inserted_filter and anchor in ("sec-a", "sec-b", "sec-c", "sec-news"):
            body_sections_html += filter_bar_html
            inserted_filter = True
        body_sections_html += sec_html

    count_bits: list[str] = []
    if total_papers:
        count_bits.append(f"论文 {total_papers} 篇（A {len(tier_a)} / B {len(tier_b)} / C {len(tier_c)}）")
    if total_news:
        count_bits.append(f"动态 {total_news} 条")
    count_summary = " · ".join(count_bits) if count_bits else "本期空窗期记录"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)} · {esc(date_str)}</title>
  <style>
    :root {{
      --bg: #ffffff;
      --page-bg: #fcfcfd;
      --ink: #111827;
      --body: #2b303a;
      --muted: #6b7280;
      --border: #e5e7eb;
      --border-soft: #f0f2f5;
      --surface-soft: #f9fafb;
      --green-bg: #e8f8ee;
      --green-ink: #0e7a45;
      --blue-bg: #eef4ff;
      --blue-ink: #1d4ed8;
      --amber-bg: #fef7e6;
      --amber-ink: #9a5b00;
      --purple-bg: #f3effe;
      --purple-ink: #5b21b6;
      --red-bg: #fef2f2;
      --red-ink: #b91c1c;
      --neutral-bg: #f3f4f6;
      --neutral-ink: #4b5563;
      --link: #111827;
      --link-hover: #0e7a45;
      --radius-card: 14px;
    }}
    * {{ box-sizing: border-box; }}
    html {{
      scroll-behavior: smooth;
      background: var(--page-bg);
      color: var(--body);
      font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 15.5px;
      line-height: 1.78;
      -webkit-font-smoothing: antialiased;
    }}
    body {{ margin: 0; padding: 24px 16px 72px; background: var(--page-bg); overflow-x: hidden; }}
    .sheet {{
      width: 100%; max-width: 840px; margin: 0 auto; background: var(--bg);
      border: 1px solid var(--border-soft); border-radius: 18px; padding: 40px 44px 56px;
      box-shadow: 0 2px 12px rgba(17, 24, 39, 0.03); overflow-wrap: break-word;
    }}
    .kicker {{ font-size: 13px; color: var(--muted); margin-bottom: 10px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .kicker-dot {{ width: 7px; height: 7px; border-radius: 999px; background: #10b981; display: inline-block; }}
    .mode-badge {{ font-size: 11.5px; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: var(--neutral-bg); color: var(--neutral-ink); }}
    h1 {{ margin: 0 0 8px; font-size: 30px; line-height: 1.28; font-weight: 760; color: var(--ink); letter-spacing: -0.02em; }}
    .subtitle {{ font-size: 14px; color: var(--muted); margin: 0 0 22px; line-height: 1.6; }}
    .toc-bar {{ display: flex; flex-wrap: wrap; gap: 8px; padding: 12px 0 18px; margin-bottom: 18px; border-top: 1px solid var(--border-soft); border-bottom: 1px solid var(--border-soft); }}
    .toc-link {{ font-size: 13px; color: var(--muted); text-decoration: none; padding: 4px 11px; border-radius: 999px; background: var(--surface-soft); border: 1px solid var(--border-soft); }}
    .toc-link:hover {{ color: var(--ink); border-color: var(--border); background: #f3f4f6; }}
    .body-p {{ margin: 0 0 14px; color: var(--body); }}
    .lead-strong {{ color: var(--ink); margin-top: 16px; }}
    .priority-details {{ margin: 14px 0 18px; }}
    .priority-details summary {{ cursor: pointer; font-size: 14.5px; font-weight: 500; list-style: none; display: inline-flex; align-items: center; gap: 6px; margin-bottom: 8px; }}
    .priority-details summary::-webkit-details-marker {{ display: none; }}
    .priority-details summary::before {{ content: "▸"; color: var(--muted); font-size: 12px; transition: transform 0.15s ease; }}
    .priority-details[open] summary::before {{ transform: rotate(90deg); }}
    .num-list {{ margin: 6px 0 16px; padding-left: 22px; }}
    .num-list li, .clean-list li {{ margin-bottom: 6px; }}
    .clean-list {{ margin: 8px 0 16px; padding-left: 20px; }}
    .quote-box {{ margin: 18px 0 20px; padding: 14px 18px; border-left: 3px solid #d1d5db; background: var(--surface-soft); border-radius: 0 10px 10px 0; color: var(--ink); font-size: 15px; line-height: 1.75; }}
    .section-block {{ margin-top: 34px; }}
    .section-block.is-hidden {{ display: none; }}
    .section-head {{ margin-bottom: 16px; }}
    h2 {{ margin: 0 0 6px; font-size: 21px; line-height: 1.35; font-weight: 720; color: var(--ink); letter-spacing: -0.01em; }}
    .section-sub {{ margin: 0; font-size: 13.5px; color: var(--muted); }}
    .sub-group-title {{ margin: 22px 0 12px; font-size: 15.5px; font-weight: 680; color: var(--ink); padding-left: 10px; border-left: 3px solid #cbd5e1; }}
    .sub-group.is-hidden, .filter-empty.is-hidden {{ display: none; }}
    .filter-empty {{ margin: 20px 0; padding: 18px 20px; text-align: center; color: var(--muted); background: var(--surface-soft); border: 1px dashed var(--border); border-radius: 12px; font-size: 14px; }}
    .filter-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin: 18px 0 8px; padding: 12px 14px; background: var(--surface-soft); border: 1px solid var(--border-soft); border-radius: 12px; }}
    .filter-label {{ font-size: 12.5px; color: var(--muted); margin-right: 4px; }}
    .filter-sep {{ color: #d1d5db; margin: 0 2px; }}
    .filter-chip {{ font-family: inherit; font-size: 12.5px; color: var(--neutral-ink); background: #fff; border: 1px solid var(--border); border-radius: 999px; padding: 3px 10px; cursor: pointer; }}
    .filter-chip:hover {{ border-color: #9ca3af; color: var(--ink); }}
    .filter-chip.active {{ background: var(--ink); color: #fff; border-color: var(--ink); }}
    .status-card, .radar-card {{ background: var(--bg); border: 1px solid var(--border); border-radius: var(--radius-card); padding: 20px 24px; margin: 14px 0 18px; box-shadow: 0 1px 3px rgba(17, 24, 39, 0.025); }}
    .paper-card-a {{ border-color: #d5e9dd; background: linear-gradient(180deg, #fafefd 0%, #ffffff 68px); }}
    .paper-card-c {{ background: #fcfcfd; }}
    .news-card {{ border-color: #e4dcfb; background: linear-gradient(180deg, #fcfaff 0%, #ffffff 60px); }}
    .radar-card.is-hidden {{ display: none; }}
    .pill-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin-bottom: 10px; }}
    .pill {{ display: inline-flex; align-items: center; font-size: 12px; font-weight: 600; line-height: 1.35; padding: 3px 10px; border-radius: 999px; max-width: 100%; }}
    .pill-green, .pill-tier-a {{ background: var(--green-bg); color: var(--green-ink); }}
    .pill-blue, .pill-tier-b {{ background: var(--blue-bg); color: var(--blue-ink); }}
    .pill-tier-c, .pill-neutral {{ background: var(--neutral-bg); color: var(--neutral-ink); }}
    .pill-news {{ background: var(--purple-bg); color: var(--purple-ink); }}
    .pill-danger {{ background: var(--red-bg); color: var(--red-ink); }}
    .pill-venue {{ background: #f1f5f9; color: #334155; border: 1px solid #e2e8f0; font-weight: 500; }}
    .pill-evidence {{ background: #f8fafc; color: #475569; border: 1px solid #e2e8f0; font-weight: 500; }}
    .pill-topic {{ background: var(--amber-bg); color: var(--amber-ink); font-weight: 600; }}
    .pillar-chip {{ margin-left: auto; font-size: 12px; color: var(--muted); }}
    .paper-title {{ margin: 0 0 4px; font-size: 17px; line-height: 1.45; font-weight: 700; color: var(--ink); }}
    .paper-title-zh {{ font-size: 14px; color: #4b5563; margin-bottom: 8px; font-weight: 500; }}
    .paper-authors {{ font-size: 14px; color: var(--body); margin-bottom: 4px; }}
    .paper-meta {{ font-size: 13px; color: var(--muted); margin-bottom: 10px; line-height: 1.55; }}
    .sep {{ color: #d1d5db; margin: 0 4px; }}
    .link-row {{ margin-bottom: 12px; }}
    .ext-link {{ display: inline-flex; align-items: center; gap: 4px; font-size: 13.5px; font-weight: 600; color: var(--link); text-decoration: none; border-bottom: 1px solid #d1d5db; padding-bottom: 1px; }}
    .ext-link:hover {{ color: var(--link-hover); border-color: var(--link-hover); }}
    .card-p {{ margin: 0 0 10px; font-size: 14.8px; line-height: 1.75; color: var(--body); }}
    .card-p:last-child {{ margin-bottom: 0; }}
    .field-k {{ font-weight: 650; color: var(--ink); }}
    .caution-line {{ margin-top: 8px; color: var(--ink); }}
    .boundary-note {{ margin-top: 10px; padding: 10px 14px; background: var(--surface-soft); border-left: 3px solid #cbd5e1; border-radius: 0 8px 8px 0; font-size: 13.8px; color: #374151; line-height: 1.65; }}
    .danger-note {{ margin-bottom: 10px; padding: 10px 14px; background: var(--red-bg); border-left: 3px solid #dc2626; border-radius: 0 8px 8px 0; font-size: 13.6px; color: #7f1d1d; line-height: 1.6; }}
    .verify-checklist {{ margin-top: 8px; padding: 9px 14px; background: #fffdf7; border-left: 3px solid #e5c98b; border-radius: 0 8px 8px 0; font-size: 13.4px; color: #5b4620; line-height: 1.62; }}
    .a-oneliner {{ margin-bottom: 12px; color: var(--ink); }}
    .deep-dive-box {{ margin: 12px 0 4px; padding: 16px 18px 14px; background: #f8fbf9; border: 1px solid #dceee3; border-radius: 12px; }}
    .deep-dive-banner {{ font-size: 12.5px; font-weight: 700; color: var(--green-ink); padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid #e3f0e8; }}
    .dd-item {{ margin-bottom: 13px; }}
    .dd-item:last-child {{ margin-bottom: 0; }}
    .dd-heading {{ display: flex; align-items: center; gap: 7px; font-size: 14px; font-weight: 700; color: var(--ink); margin-bottom: 5px; }}
    .dd-num {{ display: inline-flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 700; color: var(--green-ink); background: var(--green-bg); padding: 1px 6px; border-radius: 999px; }}
    .dd-list {{ margin: 4px 0 0; padding-left: 20px; font-size: 14.4px; line-height: 1.72; }}
    .dd-list li {{ margin-bottom: 5px; }}
    .boundary-label {{ font-weight: 650; color: var(--ink); }}
    .citation-bar {{ margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border-soft); display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }}
    .citation-text {{ font-size: 12.6px; line-height: 1.6; color: var(--muted); word-break: break-word; flex: 1; }}
    .citation-pre {{ margin: 6px 0 0; white-space: pre-wrap; word-break: break-word; font-family: "Cascadia Code", "Fira Code", Consolas, monospace; font-size: 11.8px; line-height: 1.55; color: var(--body); background: var(--surface-soft); padding: 8px 10px; border-radius: 7px; border: 1px solid var(--border-soft); }}
    .cite-tag {{ display: inline-block; font-size: 11px; font-weight: 600; color: #475569; background: #f1f5f9; padding: 1px 6px; border-radius: 4px; margin-right: 5px; }}
    .copy-btn {{ font-family: inherit; font-size: 12px; color: var(--body); background: #fff; border: 1px solid var(--border); border-radius: 7px; padding: 4px 10px; cursor: pointer; white-space: nowrap; flex-shrink: 0; }}
    .copy-btn.copied {{ background: var(--green-bg); color: var(--green-ink); border-color: #a7f3d0; }}
    .soft-box {{ margin-top: 16px; padding: 16px 20px; background: var(--surface-soft); border: 1px solid var(--border-soft); border-radius: 12px; }}
    .soft-box-title {{ font-size: 14.5px; font-weight: 700; color: var(--ink); margin-bottom: 8px; }}
    .ver-details {{ margin-top: 12px; border: 1px solid var(--border); border-radius: 12px; padding: 12px 16px; background: #fff; }}
    .ver-details summary {{ cursor: pointer; font-weight: 600; font-size: 14px; color: var(--ink); }}
    .table-wrap {{ overflow-x: auto; margin-top: 12px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.8px; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border-soft); vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; background: var(--surface-soft); }}
    .inline-code, code {{ font-family: "Cascadia Code", "Fira Code", Consolas, monospace; font-size: 0.88em; background: #f3f4f6; padding: 1px 5px; border-radius: 4px; color: #1f2937; overflow-wrap: anywhere; }}
    .footer {{ margin-top: 40px; padding-top: 18px; border-top: 1px solid var(--border-soft); font-size: 12.5px; color: var(--muted); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; }}
    @media (max-width: 680px) {{
      body {{ padding: 0; background: #fff; }}
      .sheet {{ border: none; border-radius: 0; padding: 24px 18px 48px; box-shadow: none; }}
      h1 {{ font-size: 24px; }}
      .status-card, .radar-card {{ padding: 16px; }}
      .citation-bar {{ flex-direction: column; }}
      .pillar-chip {{ margin-left: 0; }}
    }}
    @media print {{
      body {{ background: #fff; padding: 0; }}
      .sheet {{ border: none; box-shadow: none; max-width: none; padding: 0; }}
      .toc-bar, .filter-bar, .filter-empty, .copy-btn {{ display: none !important; }}
      .paper-card-b, .paper-card-c, .news-card, .status-card, .dd-item {{ break-inside: avoid; }}
    }}
  </style>
</head>
<body>
  <main class="sheet">
    <header>
      <div class="kicker">
        <span class="kicker-dot" aria-hidden="true"></span>
        <span>{esc(issue_label)}</span>
        <span class="mode-badge">{esc(mode_label)}</span>
        <span class="sep">·</span>
        <span>{esc(count_summary)}</span>
      </div>
      <h1>{esc(title)}</h1>
      <p class="subtitle">{esc(subtitle_line)}</p>
      {f'<nav class="toc-bar" aria-label="简报导航">{toc_html}</nav>' if toc_html else ''}
    </header>
    {intro_html}
    {body_sections_html}
    <footer class="footer">
      <span>{esc(footer_label)}</span>
      <span>生成日期：{esc(date_str)}</span>
    </footer>
  </main>
  <script>
    let activeKind = 'ALL';
    let activeTopic = null;

    function copyCitation(btn) {{
      const text = btn.getAttribute('data-copy') || '';
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(() => markCopied(btn)).catch(() => fallbackCopy(text, btn));
      }} else {{
        fallbackCopy(text, btn);
      }}
    }}
    function fallbackCopy(text, btn) {{
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {{ document.execCommand('copy'); markCopied(btn); }} catch (e) {{}}
      document.body.removeChild(ta);
    }}
    function parseTopics(el) {{
      const raw = el.getAttribute('data-topics') || '';
      if (!raw) return [];
      try {{
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) return parsed.map(String);
      }} catch (e) {{}}
      return raw.split(',').filter(Boolean);
    }}
    function markCopied(btn) {{
      const defaultLabel = btn.getAttribute('data-label') || '复制引文';
      if (btn._copyTimer) clearTimeout(btn._copyTimer);
      btn.textContent = '已复制 ✓';
      btn.classList.add('copied');
      btn._copyTimer = setTimeout(() => {{
        btn.textContent = defaultLabel;
        btn.classList.remove('copied');
        btn._copyTimer = null;
      }}, 1600);
    }}
    function applyFilters() {{
      const cards = document.querySelectorAll('.radar-card');
      let visibleCount = 0;
      cards.forEach(card => {{
        const kindOk = (activeKind === 'ALL') || (card.getAttribute('data-kind') === activeKind);
        const topics = parseTopics(card);
        const topicOk = (!activeTopic) || topics.includes(activeTopic);
        const show = kindOk && topicOk;
        card.classList.toggle('is-hidden', !show);
        if (show) visibleCount += 1;
      }});
      document.querySelectorAll('.sub-group').forEach(grp => {{
        const visible = grp.querySelector('.radar-card:not(.is-hidden)');
        grp.classList.toggle('is-hidden', !visible);
      }});
      document.querySelectorAll('.section-block[data-section-kind]').forEach(sec => {{
        const visible = sec.querySelector('.radar-card:not(.is-hidden)');
        sec.classList.toggle('is-hidden', !visible);
      }});
      const emptyEl = document.getElementById('filter-empty');
      if (emptyEl) emptyEl.classList.toggle('is-hidden', !(cards.length > 0 && visibleCount === 0));
    }}
    function setKindFilter(btn) {{
      activeKind = btn.getAttribute('data-filter-kind') || 'ALL';
      document.querySelectorAll('.kind-chip').forEach(b => {{
        const isAct = (b === btn);
        b.classList.toggle('active', isAct);
        b.setAttribute('aria-pressed', String(isAct));
      }});
      applyFilters();
    }}
    function toggleTopicFilter(btn) {{
      const t = btn.getAttribute('data-filter-topic');
      activeTopic = (activeTopic === t) ? null : t;
      document.querySelectorAll('.topic-chip').forEach(b => {{
        const isAct = (b.getAttribute('data-filter-topic') === activeTopic);
        b.classList.toggle('active', isAct);
        b.setAttribute('aria-pressed', String(isAct));
      }});
      applyFilters();
    }}
  </script>
</body>
</html>
"""


def _extract_user_notes(existing_md: str) -> str:
    m_start = _USER_NOTES_START_RE.search(existing_md)
    if not m_start:
        return f"{USER_NOTES_START}\n## 个人批注与待跟进（手写保护区）\n\n-\n{USER_NOTES_END}"
    after = existing_md[m_start.end() :]
    m_end = _USER_NOTES_END_RE.search(after)
    if m_end:
        inner = after[: m_end.start()]
        trailing = after[m_end.end() :]
        if trailing.strip():
            merged = inner.rstrip() + "\n\n" + trailing.strip() + "\n"
            if not merged.startswith("\n"):
                merged = "\n" + merged
            return f"{USER_NOTES_START}{merged}{USER_NOTES_END}"
        return f"{USER_NOTES_START}{inner}{USER_NOTES_END}"
    cleaned = after.rstrip()
    if cleaned and not cleaned.startswith("\n"):
        cleaned = "\n" + cleaned
    return f"{USER_NOTES_START}{cleaned}\n{USER_NOTES_END}"


def render_md(
    data: dict[str, Any],
    profile: dict[str, Any] | None = None,
    *,
    stem: str = "",
    profile_id: str = "",
    existing_md: str = "",
) -> str:
    """Render concise Obsidian Markdown index with strict YAML frontmatter."""
    d = _merge_profile_defaults(data, profile or {})
    date_str = str(d.get("date") or "").strip()
    date_display = str(d.get("date_cn") or date_str)
    title = str(d.get("title") or "每周前沿简报")
    mode = str(d.get("mode") or "light").strip().lower()
    window_summary = str(d.get("window_summary") or "").strip()
    citation_style = str(d.get("citation_style") or "gbt7714")
    pillar_default = str(d.get("pillar_default") or "核心主线")
    status_updates = [s for s in (d.get("status_updates") or []) if isinstance(s, dict)] if isinstance(d.get("status_updates"), list) else []
    news_items = [n for n in (d.get("news") or []) if isinstance(n, dict)] if isinstance(d.get("news"), list) else []
    tier_a = [p for p in (d.get("tier_a") or []) if isinstance(p, dict)] if isinstance(d.get("tier_a"), list) else []
    tier_b = [p for p in (d.get("tier_b") or []) if isinstance(p, dict)] if isinstance(d.get("tier_b"), list) else []
    tier_c = [p for p in (d.get("tier_c") or []) if isinstance(p, dict)] if isinstance(d.get("tier_c"), list) else []
    verification = d.get("verification") if isinstance(d.get("verification"), dict) else {}

    all_topics = sorted({
        str(t).strip()
        for entry in (*tier_a, *tier_b, *tier_c, *news_items)
        if isinstance(entry.get("topics"), list)
        for t in entry["topics"]
        if str(t).strip()
    })
    tags_raw = d.get("tags")
    if not isinstance(tags_raw, list) or not tags_raw:
        tags_raw = ["weekly-radar", "paper-brief"]
    tags = [str(t).strip() for t in tags_raw if str(t).strip()]
    total_papers = len(tier_a) + len(tier_b) + len(tier_c)
    total_news = len(news_items)
    html_filename = f"{stem}.html" if stem else f"weekly-radar_{_sanitize_stem(date_str or 'undated')}.html"
    date_yaml = date_str if _is_valid_iso_date(date_str) else _yaml_str(date_str)

    lines: list[str] = [
        "---",
        f"title: {_yaml_str(f'{title}（{date_str}）')}",
        'type: "weekly-radar"',
        f"date: {date_yaml}",
        f"mode: {_yaml_str(mode)}",
        f"profile: {_yaml_str(profile_id or str(d.get('profile') or ''))}",
        f"window: {_yaml_str(window_summary)}",
        f"total_papers: {total_papers}",
        f"tier_a: {len(tier_a)}",
        f"tier_b: {len(tier_b)}",
        f"tier_c: {len(tier_c)}",
        f"total_news: {total_news}",
    ]
    if all_topics:
        lines.append("topics:")
        for t in all_topics:
            lines.append(f"  - {_yaml_str(t)}")
    else:
        lines.append("topics: []")
    if tags:
        lines.append("tags:")
        for t in tags:
            lines.append(f"  - {_yaml_str(t)}")
    else:
        lines.append("tags: []")
    lines.extend([
        "---",
        "",
        f"# {title} · 索引清单（{date_str}）",
        "",
        (
            f"> 日期：{date_display} ｜ 档位：`{mode}` ｜ "
            f"论文 {total_papers} 篇（A {len(tier_a)} / B {len(tier_b)} / C {len(tier_c)}）｜ "
            f"学术新闻 {total_news} 条 ｜ 完整阅读版：`{html_filename}`"
        ),
        "",
    ])

    if status_updates:
        lines.extend(["## 论文状态更新", ""])
        for s in status_updates:
            s_title = str(s.get("title") or "").strip()
            url = safe_url(s.get("url"))
            link_lbl = str(s.get("link_label") or "原文链接").strip()
            link_md = _md_link(link_lbl, url) if url else ""
            lines.append(f"- **{s_title}**")
            meta_txt = str(s.get("meta") or "").strip()
            if meta_txt:
                suffix = f" ｜ {link_md}" if link_md else ""
                lines.append(f"  - 信息：{meta_txt}{suffix}")
            elif link_md:
                lines.append(f"  - 链接：{link_md}")
        lines.append("")

    if news_items:
        lines.extend([f"## 学术新闻与动态（{total_news} 条）", ""])
        for i, n in enumerate(news_items, start=1):
            tier = str(n.get("source_tier") or "N2").upper()
            cat = CATEGORY_LABELS.get(str(n.get("category") or "").lower(), str(n.get("category") or ""))
            ev = str(n.get("event_date") or n.get("date") or "")
            src = str(n.get("source_name") or n.get("source") or "")
            n_title = str(n.get("title") or "").strip()
            url = safe_url(n.get("url"))
            link_txt = f" ｜ {_md_link('来源', url)}" if url else ""
            lines.append(f"- **[N{i}] {n_title}**（`{tier}` ｜ {cat} ｜ {ev} ｜ {src}{link_txt}）")
            if n.get("verified_facts"):
                lines.append(f"  - 事实：{n['verified_facts']}")
            if n.get("claims_or_roadmap"):
                lines.append(f"  - 蓝图/宣称：{n['claims_or_roadmap']}")
            if n.get("impact"):
                lines.append(f"  - 影响：{n['impact']}")
        lines.append("")

    def _append_paper(p: dict[str, Any], idx: int, tier_label: str, heading: str) -> None:
        doi = norm_doi(p.get("doi"))
        arx_raw = str(p.get("arxiv_id") or p.get("arxiv") or "").strip()
        arx_norm = extract_arxiv(p)
        arx_display = re.sub(r"^arxiv\s*:\s*", "", arx_raw, flags=re.IGNORECASE)
        url = (
            safe_url(p.get("url"))
            or (f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arx_norm}" if arx_norm else ""))
        )
        default_lbl = (
            "arXiv 原文"
            if (arx_raw or arx_norm) and "arxiv" in url.lower()
            else ("DOI 原文" if doi or "doi.org" in url.lower() else "原文")
        )
        link_lbl = str(p.get("link_label") or default_lbl).strip()
        link_txt = _md_link(link_lbl, url) if url else ""
        id_str = f"`DOI: {doi}`" if doi else (f"`arXiv: {arx_display}`" if arx_display else "")
        id_and_link = " ｜ ".join(x for x in (id_str, link_txt) if x)
        authors_raw = p.get("authors")
        authors = (
            ", ".join(str(a) for a in authors_raw if a is not None)
            if isinstance(authors_raw, list)
            else str(authors_raw or "").strip()
        )
        venue = str(p.get("venue") or "").strip()
        venue_tier = str(p.get("venue_tier") or "").strip()
        venue_full = f"{venue}（{venue_tier}）" if (venue and venue_tier and venue_tier not in venue and venue not in venue_tier) else (venue or venue_tier)
        p_topics = p.get("topics")
        topics_str = " / ".join(str(t) for t in p_topics if str(t).strip()) if isinstance(p_topics, list) else ""
        meta_row = " ｜ ".join(
            x
            for x in (
                f"**分级**：{tier_label}",
                (f"**专题**：{topics_str}" if topics_str else ""),
                (f"**证据**：{p.get('evidence_level')}" if p.get("evidence_level") else ""),
                (f"**口径**：{p.get('read_basis')}" if p.get("read_basis") else ""),
            )
            if x
        )
        cite_tag, cite_text = _extract_citation(p, default_style=citation_style)
        retract_flag = " [撤稿警示]" if _as_bool(p.get("is_retracted")) else ""
        p_title = str(p.get("title") or "").strip()
        lines.append(f"{heading} [{idx}] {p_title}{retract_flag}")
        if p.get("title_zh"):
            lines.append(f"- **中文题名**：{p['title_zh']}")
        if authors:
            lines.append(f"- **作者**：{authors}")
        if venue_full:
            lines.append(f"- **发表平台**：{venue_full}")
        date_tag = " ｜ ".join(x for x in (str(p.get("pub_date") or ""), str(p.get("time_tag") or "")) if x)
        if date_tag:
            lines.append(f"- **日期与标签**：{date_tag}")
        lines.append(f"- {meta_row}")
        if id_and_link:
            lines.append(f"- **链接**：{id_and_link}")
        if cite_text:
            if "\n" in cite_text or cite_tag == "BibTeX" or "`" in cite_text:
                max_ticks = max((len(m.group(0)) for m in re.finditer(r"`+", cite_text)), default=0)
                fence = "`" * max(3, max_ticks + 1)
                lang = "bibtex" if cite_tag == "BibTeX" else ""
                lines.append(f"- **{cite_tag}**：")
                lines.append(f"  {fence}{lang}")
                for cl in cite_text.splitlines():
                    lines.append(f"  {cl}")
                lines.append(f"  {fence}")
            else:
                lines.append(f"- **{cite_tag}**：`{cite_text}`")
        lines.append("")

    idx = 0
    if tier_a:
        lines.extend([f"## A 级精读（{len(tier_a)} 篇）", ""])
        for p in tier_a:
            idx += 1
            _append_paper(p, idx, "A级精读", "###")

    if tier_b:
        lines.extend([f"## B 级选读（{len(tier_b)} 篇）", ""])
        b_groups: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        for p in tier_b:
            idx += 1
            b_groups.setdefault(str(p.get("pillar") or pillar_default), []).append((idx, p))
        for pillar, items in b_groups.items():
            if len(b_groups) > 1 or pillar != pillar_default:
                lines.extend([f"### {pillar}", ""])
                h_lvl = "####"
            else:
                h_lvl = "###"
            for p_idx, p in items:
                _append_paper(p, p_idx, "B级选读", h_lvl)

    if tier_c:
        lines.extend([f"## C 级速览与交叉前沿（{len(tier_c)} 篇）", ""])
        for p in tier_c:
            idx += 1
            _append_paper(p, idx, "C级速览", "###")

    if not total_papers and not total_news and d.get("coverage_note"):
        lines.extend(["## 本期覆盖说明", "", str(d["coverage_note"]).strip(), ""])

    if verification.get("dedup_summary") or verification.get("sources_summary"):
        lines.extend(["## 核验与覆盖说明", ""])
        if verification.get("dedup_summary"):
            lines.append(f"- **去重**：{verification['dedup_summary']}")
        if verification.get("sources_summary"):
            lines.append(f"- **信源与缺口**：{verification['sources_summary']}")
        lines.append("")

    lines.append(_extract_user_notes(existing_md))
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# CLI Entrypoints
# ---------------------------------------------------------------------------

def _dedup_paths(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for p in paths:
        try:
            key = os.path.normcase(str(p.resolve()))
        except OSError:
            key = os.path.normcase(os.path.abspath(str(p)))
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _collect_ledger_sources(
    args: argparse.Namespace,
    profile: dict[str, Any],
) -> tuple[list[Path], list[Path], list[Path], list[Path], list[dict[str, Any]], bool, Path | None, list[str]]:
    def _to_paths(vals: Any) -> list[Path]:
        if isinstance(vals, (str, Path)):
            vals = [vals]
        elif not isinstance(vals, list):
            return []
        out: list[Path] = []
        for v in vals:
            s = str(v).strip()
            if s:
                out.append(Path(s).expanduser())
        return out

    warnings: list[str] = []
    no_config = bool(getattr(args, "no_config", False))
    vault_arg = str(getattr(args, "vault", None) or "").strip()

    vault_dirs = _to_paths(profile.get("vault_notes_dirs")) + _to_paths(getattr(args, "vault_notes_dir", None))
    want_vault_notes = bool(getattr(args, "include_vault_notes", False)) or (profile.get("auto_include_vault_notes") is True)
    if want_vault_notes:
        if not no_config or vault_arg:
            resolved_notes = _resolve_vault_notes_dir(vault_arg or None, no_config=no_config)
            if resolved_notes is not None:
                vault_dirs.append(resolved_notes)
            else:
                warnings.append(
                    "Vault notes auto-include requested, but no Obsidian vault is configured; "
                    "pass --vault, set RESEARCH_LETS_GO_VAULT, or configure obsidian.config.local.json."
                )
        else:
            warnings.append("Vault notes auto-include skipped because --no-config was set without --vault.")
    vault_dirs = _dedup_paths(vault_dirs)

    pdf_dirs = _to_paths(profile.get("pdf_dirs")) + _to_paths(getattr(args, "pdf_dir", None))
    legacy = _to_paths(profile.get("legacy_lists")) + _to_paths(getattr(args, "legacy_list", None))
    refs = _to_paths(profile.get("reference_lists")) + _to_paths(getattr(args, "reference_list", None))
    extras_raw = profile.get("extra_exclusions")
    if isinstance(extras_raw, list):
        extras: list[dict[str, Any]] = [x for x in extras_raw if isinstance(x, dict)]
    elif isinstance(extras_raw, dict):
        extras = [extras_raw]
    else:
        extras = []
    extra_file = getattr(args, "extra_exclusions", None)
    if extra_file:
        ef = Path(extra_file).expanduser()
        if not ef.is_file():
            raise ValueError(f"Extra exclusions file not found: {ef}")
        loaded = json.loads(ef.read_text(encoding="utf-8-sig"))
        if not isinstance(loaded, list):
            raise ValueError(f"Extra exclusions file must contain a JSON list: {ef}")
        extras.extend(x for x in loaded if isinstance(x, dict))

    zotero_arg = str(getattr(args, "zotero_data_dir", None) or "").strip()
    want_zotero = (
        bool(getattr(args, "include_zotero", False))
        or (profile.get("include_zotero") is True)
        or bool(zotero_arg)
    )
    zotero_dir = resolve_zotero_data_dir(zotero_arg or None, profile, no_config=no_config) if want_zotero else None

    return vault_dirs, pdf_dirs, legacy, refs, extras, want_zotero, zotero_dir, warnings


def _parse_sync_tiers(cli_val: str | None, profile: dict[str, Any]) -> list[str]:
    raw_cli = str(cli_val or "").strip()
    if raw_cli:
        tokens = [t.strip().upper() for t in raw_cli.split(",")]
        if any(not t for t in tokens):
            raise ValueError(f"Invalid --sync-tiers ({cli_val!r}); expected comma-separated subset of A,B,C.")
    else:
        prof_val = profile.get("sync_tiers")
        if prof_val is None or prof_val == "":
            tokens = ["A"]
        elif isinstance(prof_val, str):
            tokens = [t.strip().upper() for t in prof_val.split(",")]
        elif isinstance(prof_val, list):
            tokens = []
            for item in prof_val:
                if not isinstance(item, str):
                    raise ValueError(f"Invalid `sync_tiers` entry ({item!r}); expected subset of A,B,C.")
                tokens.append(item.strip().upper())
        else:
            raise ValueError(f"Invalid `sync_tiers` ({prof_val!r}); expected list or comma-separated string of A,B,C.")
    if not tokens:
        raise ValueError("`sync_tiers` must contain at least one tier from A, B, C.")
    invalid = [t for t in tokens if t not in {"A", "B", "C"}]
    if invalid:
        raise ValueError(f"Invalid sync tier(s) {invalid!r}; expected subset of A, B, C.")
    return [t for t in ("A", "B", "C") if t in set(tokens)]


def _clean_table_cell(val: Any) -> str:
    return re.sub(r"\s+", " ", str(val or "").replace("|", "/")).strip()


def _extract_year_int(paper: dict[str, Any]) -> int | None:
    raw_y = paper.get("year")
    if isinstance(raw_y, int) and not isinstance(raw_y, bool) and 1900 <= raw_y <= 2100:
        return raw_y
    if isinstance(raw_y, str):
        m = re.search(r"\b(19\d{2}|20\d{2}|2100)\b", raw_y)
        if m:
            return int(m.group(1))
    for key in ("pub_date", "date"):
        val = paper.get(key)
        if isinstance(val, str):
            m = re.search(r"\b(19\d{2}|20\d{2}|2100)\b", val)
            if m:
                return int(m.group(1))
    return None


def _build_candidate_records(
    data: dict[str, Any],
    tiers: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    warnings: list[str] = []
    for tier in tiers:
        bucket_key = f"tier_{tier.lower()}"
        raw_bucket = data.get(bucket_key)
        if not isinstance(raw_bucket, list):
            continue
        tier_pos = 0
        for pos, paper in enumerate(raw_bucket, start=1):
            if not isinstance(paper, dict):
                continue
            if _as_bool(paper.get("is_retracted")):
                p_title = str(paper.get("title") or "").strip() or f"{bucket_key}[{pos}]"
                warnings.append(f"Skipped retracted paper during --sync-candidates: {p_title!r} ({bucket_key}).")
                continue
            tier_pos += 1
            title = str(paper.get("title") or "").strip()
            authors_raw = paper.get("authors")
            if isinstance(authors_raw, list):
                authors = [str(a).strip() for a in authors_raw if a is not None and str(a).strip()]
            elif isinstance(authors_raw, str) and authors_raw.strip():
                authors = [authors_raw.strip()]
            else:
                authors = []
            doi = extract_doi(paper)
            arxiv_id = extract_arxiv(paper)
            url = (
                safe_url(paper.get("url"))
                or (f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ""))
            )
            oa_url = safe_url(paper.get("open_access_url"))
            abstract = str(paper.get("abstract") or "").strip()
            summary = str(paper.get("summary") or "").strip()
            raw_claim = str(
                paper.get("claim_summary") or paper.get("one_line_claim") or summary or ""
            ).strip()
            claim_summary = re.sub(r"\s+", " ", raw_claim).strip()
            if len(claim_summary) > 240:
                claim_summary = claim_summary[:240].rstrip() + "…"
            topics_raw = paper.get("topics")
            topics = [str(t).strip() for t in topics_raw if str(t).strip()] if isinstance(topics_raw, list) else []
            angles_raw = paper.get("angles")
            if isinstance(angles_raw, list):
                angles = [_clean_table_cell(a) for a in angles_raw if _clean_table_cell(a)]
            elif _clean_table_cell(paper.get("angle")):
                angles = [_clean_table_cell(paper.get("angle"))]
            else:
                angles = [_clean_table_cell(t) for t in topics if _clean_table_cell(t)]
            read_basis = str(paper.get("read_basis") or "").strip()
            ev_level = _clean_table_cell(paper.get("evidence_level") or read_basis)
            role = _clean_table_cell(paper.get("role") or paper.get("pillar") or f"Weekly Radar · Tier {tier}")
            reading_order = _clean_table_cell(paper.get("reading_order") or f"{tier}-{tier_pos}")
            records.append({
                "title": title,
                "authors": authors,
                "year": _extract_year_int(paper),
                "venue": str(paper.get("venue") or "").strip(),
                "doi": doi,
                "arxiv_id": arxiv_id,
                "url": url,
                "open_access_url": oa_url,
                "abstract": abstract,
                "summary": summary,
                "claim_summary": claim_summary,
                "evidence_level": ev_level,
                "read_basis": read_basis,
                "angles": angles,
                "topics": topics,
                "tier": tier,
                "role": role,
                "reading_order": reading_order,
                "source": "weekly-radar",
            })
    return records, warnings


def _sync_candidates_to_obsidian(
    records: list[dict[str, Any]],
    *,
    domain: str,
    vault: Path | None,
) -> dict[str, Any]:
    if not records:
        return {"status": "skipped", "reason": "no_matching_papers", "domain": domain, "count": 0}
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory(prefix="rlg_radar_sync_") as tmp_dir:
        tmp_json = Path(tmp_dir) / "candidates.json"
        tmp_json.write_text(
            json.dumps({"papers": records}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        cmd = [
            sys.executable,
            "-B",
            str(SCRIPT_DIR / "save_to_obsidian.py"),
            *(["--vault", str(vault)] if vault else []),
            "save-candidates",
            "--domain",
            domain,
            "--input-json",
            str(tmp_json),
        ]
        proc = subprocess.run(
            cmd,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=env,
            check=False,
        )
    if proc.returncode != 0:
        raise ValueError(
            f"save_to_obsidian.py save-candidates failed (rc={proc.returncode}): "
            f"stdout={proc.stdout.strip()!r} stderr={proc.stderr.strip()!r}"
        )
    try:
        parsed = json.loads(proc.stdout)
    except ValueError as exc:
        raise ValueError(
            f"save_to_obsidian.py save-candidates returned non-JSON stdout: {proc.stdout.strip()!r}"
        ) from exc
    return {"status": "ok", "domain": domain, "count": len(records), "result": parsed}


def _empty_ledger() -> dict[str, Any]:
    return {
        "version": 1,
        "hard_exclusions": [],
        "reference_list": [],
        "vault_notes": [],
        "zotero_library": [],
        "local_pdfs": [],
        "news_seen": [],
        "counts": {
            "hard_exclusions": 0,
            "reference_list": 0,
            "vault_notes": 0,
            "zotero_library": 0,
            "local_pdfs": 0,
            "news_seen": 0,
        },
    }


def _exclude_source_from_ledger(ledger: dict[str, Any], input_path: Path) -> dict[str, Any]:
    """Exclude entries originating from `input_path.name` when checking against a pre-built ledger."""
    name = input_path.name
    if not name or name == "ledger.json" or input_path.suffix.lower() != ".json":
        return ledger
    filtered = dict(ledger)
    counts = dict(ledger.get("counts") or {}) if isinstance(ledger.get("counts"), dict) else {}
    for key in ("hard_exclusions", "news_seen"):
        raw = ledger.get(key)
        if isinstance(raw, list):
            kept = [it for it in raw if not (isinstance(it, dict) and str(it.get("source") or "") == name)]
            filtered[key] = kept
            counts[key] = len(kept)
    filtered["counts"] = counts
    return filtered


def cmd_validate(args: argparse.Namespace) -> None:
    in_p = Path(args.input).expanduser()
    if not in_p.is_file():
        raise ValueError(f"Input JSON not found: {in_p}")
    data = json.loads(in_p.read_text(encoding="utf-8-sig"))
    target = data
    if isinstance(data, dict):
        profile, _ = load_radar_profile(args.config, args.profile, no_config=args.no_config)
        target = _merge_profile_defaults(data, profile)
    res = validate_brief(target)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if not res["ok"]:
        raise SystemExit(1)


def cmd_build_ledger(args: argparse.Namespace) -> None:
    profile, _ = load_radar_profile(args.config, args.profile, no_config=args.no_config)
    brief_dir = resolve_brief_dir(args.out_dir, profile, no_config=args.no_config, vault_arg=args.vault)
    vault_dirs, pdf_dirs, legacy, refs, extras, want_zotero, zotero_dir, cli_warnings = _collect_ledger_sources(args, profile)
    ledger = build_ledger(
        brief_dir,
        vault_notes_dirs=vault_dirs,
        pdf_dirs=pdf_dirs,
        legacy_lists=legacy,
        reference_lists=refs,
        extra_exclusions=extras,
        include_zotero=want_zotero,
        zotero_data_dir=zotero_dir,
        warnings=cli_warnings,
    )
    out_path = Path(args.out).expanduser() if args.out else (brief_dir / "_data" / "ledger.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {"ok": True, "saved": str(out_path), "counts": ledger["counts"], "warnings": cli_warnings},
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_check_dedup(args: argparse.Namespace) -> None:
    if not (0.0 <= args.threshold <= 1.0):
        raise ValueError(f"--threshold must be between 0.0 and 1.0, got {args.threshold!r}.")
    in_p = Path(args.input).expanduser()
    if not in_p.is_file():
        raise ValueError(f"Input JSON not found: {in_p}")
    obj = json.loads(in_p.read_text(encoding="utf-8-sig"))
    profile, _ = load_radar_profile(args.config, args.profile, no_config=args.no_config)
    brief_dir = resolve_brief_dir(args.out_dir, profile, input_path=in_p, no_config=args.no_config, vault_arg=args.vault)
    cli_warnings: list[str] = []
    if args.ledger:
        lp = Path(args.ledger).expanduser()
        if not lp.is_file():
            cli_warnings.append(f"Ledger file not found ({lp}); proceeding with empty ledger.")
            ledger = _empty_ledger()
        else:
            raw_led = json.loads(lp.read_text(encoding="utf-8-sig"))
            if not isinstance(raw_led, dict):
                raise ValueError(f"Ledger JSON root must be an object: {lp}")
            ledger = _exclude_source_from_ledger(raw_led, in_p)
    else:
        vault_dirs, pdf_dirs, legacy, refs, extras, want_zotero, zotero_dir, src_warnings = _collect_ledger_sources(args, profile)
        cli_warnings.extend(src_warnings)
        ledger = build_ledger(
            brief_dir,
            exclude_json=in_p,
            vault_notes_dirs=vault_dirs,
            pdf_dirs=pdf_dirs,
            legacy_lists=legacy,
            reference_lists=refs,
            extra_exclusions=extras,
            include_zotero=want_zotero,
            zotero_data_dir=zotero_dir,
            warnings=cli_warnings,
        )
    report = check_brief_dedup(obj, ledger, threshold=args.threshold)
    if cli_warnings:
        report.setdefault("warnings", []).extend(cli_warnings)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        op = Path(args.out).expanduser()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(text + "\n", encoding="utf-8")
    print(text)


def cmd_render(args: argparse.Namespace) -> None:
    in_p = Path(args.input).expanduser()
    if not in_p.is_file():
        raise ValueError(f"Input JSON not found: {in_p}")
    data = json.loads(in_p.read_text(encoding="utf-8-sig"))
    profile, prof_id = load_radar_profile(args.config, args.profile, no_config=args.no_config)
    if not isinstance(data, dict):
        if args.no_validate:
            raise ValueError("Brief JSON root must be an object.")
        val = validate_brief(data)
        print(json.dumps(val, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(1)
    if not args.no_validate:
        val = validate_brief(_merge_profile_defaults(data, profile))
        if not val["ok"]:
            print(json.dumps(val, ensure_ascii=False, indent=2), file=sys.stderr)
            raise SystemExit(1)

    sync_domain = ""
    sync_tiers: list[str] = []
    sync_vault: Path | None = None
    if str(args.sync_tiers or "").strip():
        sync_tiers = _parse_sync_tiers(args.sync_tiers, profile)
    if args.sync_candidates:
        if not sync_tiers:
            sync_tiers = _parse_sync_tiers(None, profile)
        sync_domain = (
            str(args.sync_domain or "").strip()
            or str(profile.get("sync_to_obsidian_domain") or "").strip()
        )
        cleaned_domain = re.sub(r"^\[\[([^\]|]*)(?:\|[^\]]*)?\]\]$", r"\1", sync_domain).strip()
        if not sync_domain or not cleaned_domain:
            raise ValueError(
                "--sync-candidates requires --sync-domain (or `sync_to_obsidian_domain` in the active profile)."
            )
        vault_arg = str(args.vault or "").strip()
        if vault_arg:
            sync_vault = Path(vault_arg).expanduser().resolve()
        elif args.no_config and not os.environ.get("RESEARCH_LETS_GO_VAULT", "").strip():
            raise ValueError(
                "--vault is required with --no-config when using --sync-candidates "
                "(unless RESEARCH_LETS_GO_VAULT is set)."
            )

    brief_dir = resolve_brief_dir(args.out_dir, profile, input_path=in_p, no_config=args.no_config, vault_arg=args.vault)
    brief_dir.mkdir(parents=True, exist_ok=True)
    date_str = str(data.get("date") or "undated").strip()
    stem_prefix = str(profile.get("stem_prefix") or "weekly-radar").strip()
    stem = _sanitize_stem(args.stem or f"{stem_prefix}_{date_str}")

    brief_dir_res = brief_dir.resolve()
    html_path = brief_dir / f"{stem}.html"
    md_path = brief_dir / f"{stem}.md"
    if html_path.resolve().parent != brief_dir_res or md_path.resolve().parent != brief_dir_res:
        raise ValueError(f"Resolved output stem escapes brief directory: {stem!r}")
    existing_md = md_path.read_text(encoding="utf-8-sig") if md_path.is_file() else ""

    html_path.write_text(render_html(data, profile), encoding="utf-8")
    md_path.write_text(
        render_md(data, profile, stem=stem, profile_id=prof_id, existing_md=existing_md),
        encoding="utf-8",
    )

    cli_warnings: list[str] = []
    ledger_saved = ""
    saved_data = ""
    if args.update_ledger:
        data_dir = brief_dir / "_data"
        data_dir.mkdir(parents=True, exist_ok=True)
        in_res = in_p.resolve()
        data_res = data_dir.resolve()
        if in_res.parent != data_res or in_res.name == "ledger.json":
            snap_name = "ledger-brief.json" if stem.lower() == "ledger" else f"{stem}.json"
            snap_path = data_dir / snap_name
            snap_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            saved_data = str(snap_path)
        vault_dirs, pdf_dirs, legacy, refs, extras, want_zotero, zotero_dir, src_warnings = _collect_ledger_sources(args, profile)
        cli_warnings.extend(src_warnings)
        ledger = build_ledger(
            brief_dir,
            vault_notes_dirs=vault_dirs,
            pdf_dirs=pdf_dirs,
            legacy_lists=legacy,
            reference_lists=refs,
            extra_exclusions=extras,
            include_zotero=want_zotero,
            zotero_data_dir=zotero_dir,
            warnings=cli_warnings,
        )
        lp = data_dir / "ledger.json"
        lp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ledger_saved = str(lp)

    sync_result: dict[str, Any] | None = None
    if args.sync_candidates:
        records, sync_warnings = _build_candidate_records(data, sync_tiers)
        cli_warnings.extend(sync_warnings)
        sync_result = _sync_candidates_to_obsidian(records, domain=sync_domain, vault=sync_vault)

    print(
        json.dumps(
            {
                "ok": True,
                "html": str(html_path),
                "md": str(md_path),
                "ledger": ledger_saved or None,
                "saved_data": saved_data or None,
                "sync_candidates": sync_result,
                "counts": {
                    "tier_a": len(data["tier_a"]) if isinstance(data.get("tier_a"), list) else 0,
                    "tier_b": len(data["tier_b"]) if isinstance(data.get("tier_b"), list) else 0,
                    "tier_c": len(data["tier_c"]) if isinstance(data.get("tier_c"), list) else 0,
                    "news": len(data["news"]) if isinstance(data.get("news"), list) else 0,
                    "status_updates": len(data["status_updates"]) if isinstance(data.get("status_updates"), list) else 0,
                },
                "warnings": cli_warnings,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _add_profile_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", help="Optional path to radar.config.local.json.")
    p.add_argument("--profile", default="", help="Profile ID inside config (default: default_profile).")
    p.add_argument("--no-config", action="store_true", help="Ignore default radar.config.local.json / env config.")


def _add_common_config_args(p: argparse.ArgumentParser) -> None:
    _add_profile_args(p)
    p.add_argument("--out-dir", help="Brief output directory (contains _data/, .html, .md).")


def _add_ledger_source_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--vault", help="Optional Obsidian vault path (overrides RESEARCH_LETS_GO_VAULT / obsidian.config.local.json).")
    p.add_argument("--include-vault-notes", action="store_true", help="Auto-include the configured Obsidian vault Notes dir in ledger dedup.")
    p.add_argument("--include-zotero", action="store_true", help="Include the user's Zotero library (strictly read-only) in ledger dedup.")
    p.add_argument("--zotero-data-dir", help="Optional Zotero data dir containing zotero.sqlite (implies --include-zotero).")
    p.add_argument("--vault-notes-dir", action="append", default=[], help="Obsidian Notes dir(s) to scan for already-read papers.")
    p.add_argument("--pdf-dir", action="append", default=[], help="Local PDF library dir(s) to flag owned PDFs.")
    p.add_argument("--legacy-list", action="append", default=[], help="Legacy Markdown paper list(s) for hard exclusion.")
    p.add_argument("--reference-list", action="append", default=[], help="Reference Markdown list(s) for soft exclusion (e.g. survey).")
    p.add_argument("--extra-exclusions", help="Optional JSON file containing a list of exclusion objects.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Weekly Radar deduplication, validation & dual HTML/MD renderer.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a Weekly Radar JSON brief against schema and N1/N2 guardrails.")
    p_val.add_argument("--input", required=True, help="Path to structured brief JSON.")
    _add_profile_args(p_val)
    p_val.set_defaults(func=cmd_validate)

    p_led = sub.add_parser("build-ledger", help="Rebuild cross-issue deduplication ledger.json.")
    _add_common_config_args(p_led)
    _add_ledger_source_args(p_led)
    p_led.add_argument("--out", help="Optional output path (default: <out-dir>/_data/ledger.json).")
    p_led.set_defaults(func=cmd_build_ledger)

    p_chk = sub.add_parser("check-dedup", help="Check candidate or brief JSON against cross-issue ledger.")
    p_chk.add_argument("--input", required=True, help="Candidate list or brief JSON.")
    _add_common_config_args(p_chk)
    _add_ledger_source_args(p_chk)
    p_chk.add_argument("--ledger", help="Pre-built ledger.json path (overrides directory scanning; missing file treated as empty with warning).")
    p_chk.add_argument("--threshold", type=float, default=0.82, help="Title similarity threshold (default: 0.82).")
    p_chk.add_argument("--out", help="Optional output JSON report path.")
    p_chk.set_defaults(func=cmd_check_dedup)

    p_ren = sub.add_parser("render", help="Validate and render a Weekly Radar JSON into paired .html and .md.")
    p_ren.add_argument("--input", required=True, help="Path to structured brief JSON.")
    _add_common_config_args(p_ren)
    _add_ledger_source_args(p_ren)
    p_ren.add_argument("--stem", default="", help="Optional output filename stem (default: <stem_prefix>_<date>).")
    p_ren.add_argument("--no-validate", action="store_true", help="Skip pre-render validation gate.")
    p_ren.add_argument("--update-ledger", action="store_true", help="Rebuild _data/ledger.json right after rendering.")
    p_ren.add_argument("--sync-candidates", action="store_true", help="Sync matching-tier papers to an Obsidian Domain MOC via save_to_obsidian.py.")
    p_ren.add_argument("--sync-domain", default="", help="Target Obsidian Domain MOC name (overrides profile sync_to_obsidian_domain).")
    p_ren.add_argument("--sync-tiers", default="", help="Comma-separated tiers to sync, subset of A,B,C (overrides profile sync_tiers; default: A).")
    p_ren.set_defaults(func=cmd_render)

    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
