#!/usr/bin/env python3
"""Safely validate and write Research, Let's Go! (科研-现在就出发) artifacts into an Obsidian vault.

Key safety guarantees:
  1. Strict pre-write YAML frontmatter syntax & schema validation (fail-fast, atomic:
     invalid YAML never writes any file to disk).
  2. Paper identity disambiguation via DOI / arXiv ID / normalized title:
     different papers that happen to share the same <Stem> NEVER overwrite each other
     and NEVER mix/inherit each other's <!-- USER-NOTES-START --> human notes.
  3. Abstract-only guardrail enforced in code: if input_scope == "abstract-only",
     concrete peer-review verdicts (Accept/Reject/Borderline) are rejected.
  4. Demand-driven single-doc writes (`save-doc`) as well as full 3-file bundles
     (`save-bundle`), with incremental Domain MOC row updates.

Subcommands:
  validate         Pre-flight validate one or more markdown files without writing.
  save-doc         Save a single paper document (_Brief, _Notes, or _AdvisorQA).
  save-bundle      Atomically validate and save all 3 interlinked paper files.
  save-candidates  Append verified literature-scouting candidates into Domains/<Domain>.md.
  list-domain      List all read paper notes in a domain for cross-paper gap synthesis.
  append-sparring  Append an interactive advisor sparring recap to <Stem>_AdvisorQA.md.
  save-idea        Create a new note in 02_My_Ideas/{Sparks,Questions,Inbox}/
                   (never overwrites existing user idea files).
  save-concept     Create or append a concept card in 01_AI_Papers/Concepts/.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote

try:
    import yaml as _pyyaml  # type: ignore
except ImportError:
    _pyyaml = None

SKILL_ROOT = Path(__file__).resolve().parent.parent
USER_MARKER = "<!-- USER-NOTES-START -->"
MOC_TABLE_MARKER = "<!-- PAPER-TABLE-END -->"
PENDING_TABLE_MARKER = "<!-- PENDING-TABLE-END -->"
ENGINEERING_TABLE_MARKER = "<!-- ENGINEERING-TABLE-END -->"
CANDIDATE_TABLE_MARKER = "<!-- CANDIDATE-TABLE-END -->"

ROLE_SUFFIX = {
    "brief": "_Brief",
    "notes": "_Notes",
    "advisor-qa": "_AdvisorQA",
}

ARTIFACT_ROLE_SUFFIX = {
    "fulltext": "_Fulltext",
    "translation": "_Translation",
}

ALL_ROLE_SUFFIX = {**ROLE_SUFFIX, **ARTIFACT_ROLE_SUFFIX}

ROLE_LABEL = {
    "brief": "简介",
    "notes": "精读",
    "advisor-qa": "导师QA",
    "fulltext": "原文",
    "translation": "译文",
}

VALID_INPUT_SCOPES = {"", "full-text", "abstract-only", "partial"}
VALID_PRIORITIES = {"", "A", "B", "C"}
CANONICAL_PAPER_STATUSES = {"skimmed", "deep-read", "cited", "dropped"}
VALID_PAPER_STATUSES = {"", "unread", "skimmed", "reading", "prep", "read", "deep-read", "cited", "dropped"}
VALID_MATERIAL_TYPES = {"", "academic-paper", "pending-fulltext", "engineering-doc"}
MATERIAL_FOLDER_MAP = {
    "academic-paper": "学术论文",
    "pending-fulltext": "待全文",
    "engineering-doc": "工程文档",
}
VALID_TRANSLATION_STATUSES = {
    "",
    "completed",
    "draft-unproofread",
    "chinese-original",
    "pending",
    "not_applicable",
}
VALID_ZOTERO_SYNC_STATUSES = {
    "",
    "verified",
    "ZOTERO_CLASSIFICATION_PENDING",
    "not_applicable",
}
ZOTERO_KEY_RE = re.compile(r"^[A-Z0-9]{8}$")
ZOTERO_URI_KEY_RE = re.compile(r"zotero://(?:select|open-pdf)/library/items/([A-Z0-9]{8})\b", re.IGNORECASE)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)
FORBIDDEN_ABSTRACT_VERDICT_RE = re.compile(
    r"\b(strong\s+accept|weak\s+accept|accept|borderline|major\s+revision|minor\s+revision|weak\s+reject|reject)\b",
    re.IGNORECASE,
)

DOI_PATTERN = re.compile(r"(10\.\d{4,9}/[^\s\"'<>?#]+)", re.IGNORECASE)
ARXIV_URL_PATTERN = re.compile(
    r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
    re.IGNORECASE,
)
ARXIV_DOI_PATTERN = re.compile(
    r"10\.48550/arxiv\.([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
    re.IGNORECASE,
)
ARXIV_RAW_PATTERN = re.compile(
    r"^(?:arxiv:)?([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)$",
    re.IGNORECASE,
)

DEFAULT_FOLDERS = {
    "dashboard": "00_Dashboard",
    "ai_notes": "01_AI_Papers/Notes",
    "ai_domains": "01_AI_Papers/Domains",
    "ai_concepts": "01_AI_Papers/Concepts",
    "idea_inbox": "02_My_Ideas/Inbox",
    "idea_sparks": "02_My_Ideas/Sparks",
    "idea_questions": "02_My_Ideas/Questions",
    "daily_logs": "03_Daily_Logs",
    "templates": "99_Templates",
}


class ValidationError(Exception):
    """Raised when YAML frontmatter syntax or schema validation fails."""


@dataclasses.dataclass(frozen=True)
class PaperIdentity:
    zotero_key: str = ""
    pdf_key: str = ""
    doi: str = ""
    arxiv_base: str = ""
    arxiv_raw: str = ""
    norm_title: str = ""
    source: str = ""


def normalize_zotero_key(raw: Any) -> str:
    if not raw:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    m_uri = ZOTERO_URI_KEY_RE.search(text)
    if m_uri:
        return m_uri.group(1).upper()
    up = text.upper()
    return up if ZOTERO_KEY_RE.fullmatch(up) else ""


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


WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


def _guard_windows_reserved(name: str, max_len: int) -> str:
    """Prefix Windows reserved device names (e.g. CON, NUL, COM1, LPT9) even before a dot."""
    base = name.split(".", 1)[0].strip().upper()
    if base in WINDOWS_RESERVED_NAMES:
        name = f"note-{name}"[:max_len].rstrip(" .-")
    return name or "Untitled"


def sanitize_slug(raw: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', "-", raw.strip())
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(".-")
    cleaned = (cleaned or "Untitled")[:max_len].rstrip(" .-")
    return _guard_windows_reserved(cleaned or "Untitled", max_len)


def sanitize_human_filename(raw: str, max_len: int = 96) -> str:
    """Preserve single spaces (e.g. 'YYYY-MM-DD 主题') while stripping illegal path chars."""
    cleaned = re.sub(r'[\\/:*?"<>|]+', "-", raw.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    cleaned = (cleaned or "Untitled")[:max_len].rstrip(" .")
    return _guard_windows_reserved(cleaned or "Untitled", max_len)


def _yaml_escape(value: Any) -> str:
    """Escape a scalar string for YAML double-quoted serialization (backslashes first)."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def _yaml_quote(value: Any) -> str:
    """Serialize any scalar as a valid YAML double-quoted string."""
    return f'"{_yaml_escape(value)}"'


def strip_wikilink(value: str) -> str:
    text = str(value).strip().strip('"').strip("'")
    match = re.match(r"^\[\[([^\]|]+)(?:\|[^\]]+)?\]\]$", text)
    return match.group(1).strip() if match else text


def normalize_doi(raw: str | None) -> str:
    if not raw:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^doi:\s*", "", text, flags=re.IGNORECASE)
    m = DOI_PATTERN.search(text)
    if not m:
        return ""
    return m.group(1).rstrip(".,;)").lower()


def normalize_arxiv(raw: str | None) -> tuple[str, str]:
    """Return (arxiv_base_without_version, arxiv_raw_normalized)."""
    if not raw:
        return "", ""
    text = str(raw).strip()
    if not text:
        return "", ""
    m_url = ARXIV_URL_PATTERN.search(text)
    if m_url:
        cand = m_url.group(1).lower()
    else:
        cleaned = re.sub(r"\.pdf$", "", text, flags=re.IGNORECASE).rstrip(".,;)")
        m_doi = ARXIV_DOI_PATTERN.search(cleaned)
        if m_doi:
            cand = m_doi.group(1).lower()
        else:
            m_raw = ARXIV_RAW_PATTERN.match(cleaned)
            if not m_raw:
                return "", ""
            cand = m_raw.group(1).lower()
    base = re.sub(r"v\d+$", "", cand)
    return base, cand


def normalize_title(raw: str | None) -> str:
    if not raw:
        return ""
    text = str(raw).strip()
    # Strip standard role suffixes appended on _Notes / _AdvisorQA / _Brief titles
    text = re.sub(
        r"\s*[—–-]\s*(?:精读[^—–-]*|导师[^—–-]*|组会[^—–-]*|论文简介[^—–-]*|仅摘要[^—–-]*|1\s*分钟[^—–-]*|brief|notes|advisor\s*q&?a)\s*$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "", text).lower()
    return text


def normalize_source(raw: str | None) -> str:
    if not raw:
        return ""
    return str(raw).strip().rstrip("/").lower()


# ---------------------------------------------------------------------------
# Strict zero-dependency YAML frontmatter parser & validator
# ---------------------------------------------------------------------------

def _strip_unquoted_comment(text: str) -> str:
    """Remove trailing `# comment` outside quotes."""
    in_single = False
    in_double = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and in_double:
            i += 2
            continue
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if i == 0 or text[i - 1].isspace():
                return text[:i].rstrip()
        i += 1
    return text.rstrip()


def _parse_yaml_scalar(raw: str, line_no: int) -> Any:
    s = _strip_unquoted_comment(raw.strip())
    if s == "":
        return None

    # Double-quoted string
    if s.startswith('"'):
        i = 1
        chars: list[str] = []
        closed = False
        while i < len(s):
            ch = s[i]
            if ch == "\\":
                if i + 1 >= len(s):
                    raise ValidationError(f"Line {line_no}: trailing backslash in double-quoted string.")
                nxt = s[i + 1]
                esc_map = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "r": "\r"}
                chars.append(esc_map.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                closed = True
                rest = s[i + 1 :].strip()
                if rest:
                    raise ValidationError(
                        f"Line {line_no}: unexpected trailing content after closing quote: {rest!r}"
                    )
                break
            chars.append(ch)
            i += 1
        if not closed:
            raise ValidationError(f"Line {line_no}: unclosed double-quoted string.")
        return "".join(chars)

    # Single-quoted string
    if s.startswith("'"):
        i = 1
        chars = []
        closed = False
        while i < len(s):
            ch = s[i]
            if ch == "'":
                if i + 1 < len(s) and s[i + 1] == "'":
                    chars.append("'")
                    i += 2
                    continue
                closed = True
                rest = s[i + 1 :].strip()
                if rest:
                    raise ValidationError(
                        f"Line {line_no}: unexpected trailing content after closing single quote: {rest!r}"
                    )
                break
            chars.append(ch)
            i += 1
        if not closed:
            raise ValidationError(f"Line {line_no}: unclosed single-quoted string.")
        return "".join(chars)

    # Inline list [...]
    if s.startswith("["):
        if not s.endswith("]"):
            raise ValidationError(f"Line {line_no}: unclosed inline list '['.")
        inner = s[1:-1].strip()
        if not inner:
            return []
        items: list[Any] = []
        cur: list[str] = []
        in_s = False
        in_d = False
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and in_d and i + 1 < len(inner):
                cur.append(ch)
                cur.append(inner[i + 1])
                i += 2
                continue
            if ch == "'" and not in_d:
                in_s = not in_s
                cur.append(ch)
            elif ch == '"' and not in_s:
                in_d = not in_d
                cur.append(ch)
            elif ch == "," and not in_s and not in_d:
                token = "".join(cur).strip()
                if not token:
                    raise ValidationError(f"Line {line_no}: empty element in inline list.")
                items.append(_parse_yaml_scalar(token, line_no))
                cur = []
            else:
                cur.append(ch)
            i += 1
        if in_s or in_d:
            raise ValidationError(f"Line {line_no}: unclosed quote inside inline list.")
        last_token = "".join(cur).strip()
        if last_token:
            items.append(_parse_yaml_scalar(last_token, line_no))
        return items

    if s.startswith("{"):
        raise ValidationError(
            f"Line {line_no}: inline mapping '{{...}}' is not supported in Obsidian Properties; use standard keys."
        )

    # Unquoted scalar checks: disallow ": " or trailing ":" that breaks YAML parsers
    if ": " in s or s.endswith(":"):
        raise ValidationError(
            f"Line {line_no}: unquoted colon in scalar value ({s!r}); wrap the value in double quotes."
        )
    if s[0] in {"&", "*", "!", "%", "@", "`", "|", ">", "?", ","}:
        raise ValidationError(
            f"Line {line_no}: unquoted value starts with reserved YAML indicator {s[0]!r}; wrap in quotes."
        )

    # Booleans / null
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in {"null", "~"}:
        return None

    # Pure integer
    if re.match(r"^[+-]?\d+$", s):
        return int(s)

    # Pure float
    if re.match(r"^[+-]?\d+\.\d+$", s):
        return float(s)

    return s


def extract_frontmatter_block(markdown: str) -> tuple[str, list[str]]:
    """Extract raw YAML frontmatter text between top-level `---` delimiters."""
    normalized = markdown.lstrip("\ufeff").replace("\r\n", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValidationError("Missing opening YAML frontmatter delimiter '---' on line 1.")

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValidationError("Unclosed YAML frontmatter: missing closing '---' delimiter.")
    fm_lines = lines[1:end_idx]
    if not any(line.strip() and not line.strip().startswith("#") for line in fm_lines):
        raise ValidationError("YAML frontmatter block is empty.")
    return "\n".join(fm_lines), fm_lines


def parse_frontmatter_strict(markdown: str) -> dict[str, Any]:
    """Strictly parse YAML frontmatter, rejecting broken syntax and duplicate keys."""
    fm_text, fm_lines = extract_frontmatter_block(markdown)

    # Always run our strict line-by-line parser (checks duplicate keys, tabs, unquoted colons)
    result: dict[str, Any] = {}
    current_list_key: str | None = None
    list_indent: int | None = None

    for line_idx, raw_line in enumerate(fm_lines):
        offset = line_idx + 2
        if "\t" in raw_line[: len(raw_line) - len(raw_line.lstrip())]:
            raise ValidationError(f"Line {offset}: tab indentation is invalid in YAML.")
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))

        # Block sequence item
        if stripped.startswith("- ") or stripped == "-":
            if current_list_key is None:
                raise ValidationError(f"Line {offset}: list item has no parent YAML key.")
            if list_indent is None:
                list_indent = indent
            elif indent != list_indent:
                raise ValidationError(
                    f"Line {offset}: inconsistent list indentation (expected {list_indent}, got {indent})."
                )
            item_raw = stripped[1:].strip()
            if not item_raw:
                raise ValidationError(f"Line {offset}: empty list item under key {current_list_key!r}.")
            val = _parse_yaml_scalar(item_raw, offset)
            assert isinstance(result[current_list_key], list)
            result[current_list_key].append(val)
            continue

        # Top-level key: value
        if indent > 0:
            raise ValidationError(
                f"Line {offset}: unexpected indentation ({indent} spaces); nested mappings are not supported in Obsidian Properties."
            )

        m_key = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:(.*)$", raw_line)
        if not m_key:
            raise ValidationError(f"Line {offset}: invalid YAML mapping entry: {raw_line!r}")

        key = m_key.group(1)
        val_raw = m_key.group(2)

        if key in result:
            raise ValidationError(f"Line {offset}: duplicate YAML key {key!r}.")

        if val_raw and not val_raw[0].isspace():
            raise ValidationError(
                f"Line {offset}: missing space after ':' for key {key!r}: {raw_line!r}"
            )

        cleaned_val = _strip_unquoted_comment(val_raw.strip())
        if cleaned_val == "":
            # Only start a block list when the next non-blank, non-comment line is a list item (`- ...`).
            # Otherwise treat `key:` (common in Obsidian Properties UI) as an empty/null scalar (`None`).
            next_is_list_item = False
            for nxt_line in fm_lines[line_idx + 1 :]:
                nxt_stripped = nxt_line.strip()
                if not nxt_stripped or nxt_stripped.startswith("#"):
                    continue
                if nxt_stripped.startswith("- ") or nxt_stripped == "-":
                    next_is_list_item = True
                break
            if next_is_list_item:
                result[key] = []
                current_list_key = key
                list_indent = None
            else:
                result[key] = None
                current_list_key = None
                list_indent = None
        else:
            parsed = _parse_yaml_scalar(cleaned_val, offset)
            result[key] = parsed
            current_list_key = None
            list_indent = None

    # Also cross-check with PyYAML if installed in the environment
    if _pyyaml is not None:
        try:
            loaded = _pyyaml.safe_load(fm_text)
        except Exception as exc:  # pragma: no cover
            raise ValidationError(f"PyYAML syntax error: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ValidationError("YAML frontmatter must parse to a key-value mapping.")

    return result


def validate_paper_frontmatter(
    markdown: str,
    expected_role: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Return (parsed_frontmatter, list_of_errors). Non-empty errors MUST block writing."""
    errors: list[str] = []
    try:
        fm = parse_frontmatter_strict(markdown)
    except ValidationError as exc:
        return {}, [str(exc)]

    # Required title
    title = fm.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("Field 'title' is required and must be a non-empty string.")

    # Required doc_role
    doc_role = fm.get("doc_role")
    if expected_role:
        if doc_role != expected_role:
            errors.append(f"Field 'doc_role' must be {expected_role!r}, got {doc_role!r}.")
    elif doc_role not in ALL_ROLE_SUFFIX:
        errors.append(
            f"Field 'doc_role' must be one of {sorted(ALL_ROLE_SUFFIX)}, got {doc_role!r}."
        )

    # Strict year: pure int (not bool, not str)
    year = fm.get("year")
    if isinstance(year, bool) or not isinstance(year, int) or not (year == 0 or 1900 <= year <= 2100):
        errors.append(
            f"Field 'year' must be an unquoted 4-digit integer (or 0 if unknown), got {year!r} ({type(year).__name__})."
        )

    # Strict date_read: valid YYYY-MM-DD (optional fallback to 'created' for archived fulltext/translation)
    date_read = fm.get("date_read")
    if date_read is None and doc_role in ARTIFACT_ROLE_SUFFIX and fm.get("created") is not None:
        date_read = fm.get("created")
    if isinstance(date_read, dt.date) and not isinstance(date_read, dt.datetime):
        pass
    elif isinstance(date_read, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", date_read):
        try:
            dt.date.fromisoformat(date_read)
        except ValueError:
            errors.append(f"Field 'date_read' is not a valid calendar date: {date_read!r}.")
    else:
        errors.append(f"Field 'date_read' must be YYYY-MM-DD, got {date_read!r}.")

    # Strict rating: optional, or int 1..5
    if "rating" in fm and fm["rating"] not in ("", None):
        rating = fm["rating"]
        if isinstance(rating, bool) or not isinstance(rating, int) or not (1 <= rating <= 5):
            errors.append(
                f"Field 'rating' must be an unquoted integer 1-5, got {rating!r} ({type(rating).__name__})."
            )

    # Strict reading_priority: '', 'A', 'B', or 'C'
    if "reading_priority" in fm and fm["reading_priority"] is not None:
        rp = fm["reading_priority"]
        if not isinstance(rp, str) or rp not in VALID_PRIORITIES:
            errors.append(
                f"Field 'reading_priority' must be '', 'A', 'B', or 'C', got {rp!r}."
            )

    # Paper reading status lifecycle validation
    if "status" in fm and fm["status"] is not None:
        st = fm["status"]
        if not isinstance(st, str) or st not in VALID_PAPER_STATUSES:
            errors.append(
                f"Field 'status' must be one of {sorted(CANONICAL_PAPER_STATUSES)} "
                f"(or legacy reading/prep/unread), got {st!r}."
            )

    # Optional local PDF / Zotero SSOT linkage fields
    if "pdf_file" in fm and fm["pdf_file"] is not None:
        if not isinstance(fm["pdf_file"], str):
            errors.append(f"Field 'pdf_file' must be a string path or wikilink, got {fm['pdf_file']!r}.")
    if "zotero_uri" in fm and fm["zotero_uri"] not in ("", None):
        z_uri = fm["zotero_uri"]
        if not isinstance(z_uri, str) or not z_uri.startswith(("zotero://", "http://", "https://")):
            errors.append(
                f"Field 'zotero_uri' must start with 'zotero://' or 'http(s)://', got {z_uri!r}."
            )
    if "zotero_pdf_uri" in fm and fm["zotero_pdf_uri"] not in ("", None):
        zp_uri = fm["zotero_pdf_uri"]
        if not isinstance(zp_uri, str) or not zp_uri.startswith(("zotero://", "http://", "https://")):
            errors.append(
                f"Field 'zotero_pdf_uri' must start with 'zotero://' or 'http(s)://', got {zp_uri!r}."
            )
    if "zotero_key" in fm and fm["zotero_key"] not in ("", None):
        zk = fm["zotero_key"]
        if not isinstance(zk, str) or not ZOTERO_KEY_RE.fullmatch(zk.strip().upper()):
            errors.append(f"Field 'zotero_key' must be an 8-char Zotero item key ([A-Z0-9]{{8}}), got {zk!r}.")
    if "pdf_key" in fm and fm["pdf_key"] not in ("", None):
        pk = fm["pdf_key"]
        if not isinstance(pk, str) or not ZOTERO_KEY_RE.fullmatch(pk.strip().upper()):
            errors.append(f"Field 'pdf_key' must be an 8-char Zotero PDF attachment key ([A-Z0-9]{{8}}), got {pk!r}.")
    if "zotero_collection" in fm and fm["zotero_collection"] is not None:
        if not isinstance(fm["zotero_collection"], str):
            errors.append(f"Field 'zotero_collection' must be a string, got {fm['zotero_collection']!r}.")
    if "zotero_sync_status" in fm and fm["zotero_sync_status"] is not None:
        zss = fm["zotero_sync_status"]
        if not isinstance(zss, str) or zss not in VALID_ZOTERO_SYNC_STATUSES:
            errors.append(
                f"Field 'zotero_sync_status' must be one of {sorted(VALID_ZOTERO_SYNC_STATUSES)}, got {zss!r}."
            )
    # Dual-dimension classification & academic evidence isolation guardrail
    mat_type = fm.get("material_type", "")
    if mat_type is None:
        mat_type = ""
    if not isinstance(mat_type, str) or mat_type not in VALID_MATERIAL_TYPES:
        errors.append(
            f"Field 'material_type' must be one of {sorted(VALID_MATERIAL_TYPES)}, got {mat_type!r}."
        )
    if "counted_as_academic_evidence" in fm and fm["counted_as_academic_evidence"] is not None:
        cae = fm["counted_as_academic_evidence"]
        if not isinstance(cae, bool):
            errors.append(
                f"Field 'counted_as_academic_evidence' must be a boolean (true/false), got {cae!r}."
            )
        elif mat_type in ("engineering-doc", "pending-fulltext") and cae is True:
            errors.append(
                f"Evidence isolation guardrail violated: material_type={mat_type!r} MUST set "
                "counted_as_academic_evidence: false."
            )

    # MinerU / Fulltext / Translation artifact provenance fields
    for sha_field in ("source_pdf_sha256", "source_fulltext_sha256"):
        if sha_field in fm and fm[sha_field] not in ("", None):
            sv = fm[sha_field]
            if not isinstance(sv, str) or not SHA256_RE.fullmatch(sv.strip()):
                errors.append(f"Field {sha_field!r} must be a 64-char hex SHA-256 digest, got {sv!r}.")
    if "translation_status" in fm and fm["translation_status"] is not None:
        ts = fm["translation_status"]
        if not isinstance(ts, str) or ts not in VALID_TRANSLATION_STATUSES:
            errors.append(
                f"Field 'translation_status' must be one of {sorted(VALID_TRANSLATION_STATUSES)}, got {ts!r}."
            )

    # Strict list fields
    for list_field in ("authors", "concepts", "tags", "secondary_domains"):
        if list_field in fm and fm[list_field] is not None:
            val = fm[list_field]
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                errors.append(f"Field {list_field!r} must be a YAML list of strings.")

    # DOI format sanity check (when non-empty)
    if "doi" in fm and fm["doi"] not in ("", None):
        if not isinstance(fm["doi"], str) or not normalize_doi(fm["doi"]):
            errors.append(f"Field 'doi' has invalid DOI format: {fm['doi']!r}.")

    # arXiv ID format sanity check (when non-empty)
    if "arxiv_id" in fm and fm["arxiv_id"] not in ("", None):
        if not isinstance(fm["arxiv_id"], str) or not normalize_arxiv(fm["arxiv_id"])[0]:
            errors.append(f"Field 'arxiv_id' has invalid arXiv ID format: {fm['arxiv_id']!r}.")

    # input_scope & abstract-only peer-review deferral guardrail
    input_scope = fm.get("input_scope", "")
    if input_scope is None:
        input_scope = ""
    if not isinstance(input_scope, str) or input_scope not in VALID_INPUT_SCOPES:
        errors.append(
            f"Field 'input_scope' must be one of {sorted(VALID_INPUT_SCOPES)}, got {input_scope!r}."
        )
    elif input_scope == "abstract-only":
        verdict = str(fm.get("reviewer_decision") or "").strip()
        if verdict and "deferred" not in verdict.lower() and FORBIDDEN_ABSTRACT_VERDICT_RE.search(verdict):
            errors.append(
                "Abstract-only guardrail violated: 'input_scope: abstract-only' must defer "
                f"peer-review verdict (use '' or 'Deferred (Abstract-Only)'), got {verdict!r}."
            )

    return fm, errors


# ---------------------------------------------------------------------------
# Deterministic Cross-Model Style & Slot-Contract Linter Gate
# ---------------------------------------------------------------------------

BANNED_FLUFF_PHRASES: tuple[str, ...] = (
    "赋能",
    "抓手",
    "颠覆性",
    "划时代",
    "干货满满",
    "开启新篇章",
    "拭目以待",
    "总而言之，",
    "综上所述，",
    "毫无疑问，",
    "不可否认的是",
)

BANNED_COLLOQUIAL_PHRASES: tuple[str, ...] = (
    "吃什么",
    "吐什么",
    "喂给它",
    "全挂",
    "傻卷",
    "傻啃",
    "作死",
    "保命三连招",
    "老本行",
    "假朋友",
    "拦路虎",
    "练嘴皮子",
    "贴脑门",
)

BANNED_COLLOQUIAL_PATTERNS: dict[str, re.Pattern[str]] = {
    # Avoid false-matching technical compounds like '安全挂载' / '完全挂起' / '全挂车'
    "全挂": re.compile(r"(?<![安完])全挂(?![载起钩架靠接车牌号])"),
    # Avoid false-matching technical compounds like '操作死区' / '工作死区' / '协作死锁'
    "作死": re.compile(r"(?<![操工动协运制写创])作死(?![区锁循点角亡机态线链程])"),
}

ALLOWED_ROLE_ICON_CHARS: tuple[str, ...] = (
    "🦊",
    "👨‍🍳",
    "👨",
    "🍳",
    "🦸",
    "⚔️",
    "⚔",
    "🎭",
    "🐋",
    "🥫",  # 午餐肉
    "🐰",  # legacy alias preserved for backward compatibility with existing vault notes
    "\ufe0f",
    "\u200d",
)

DECORATIVE_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
GROUNDING_ANCHOR_RE = re.compile(r"\[(?:Sec|Tab|Table|Fig|Eq|Ref|App|Alg|p\.)", re.IGNORECASE)
MD_TABLE_SEP_RE = re.compile(r"^\s*\|[\s:\-|]+\|\s*$", re.MULTILINE)


QUOTED_OR_CODE_SPAN_RE = re.compile(
    r"`[^`\n]+`|“[^”\n]*”|‘[^’\n]*’|「[^」\n]*」|『[^』\n]*』|《[^》\n]*》|\"[^\"\n]*\"|(?<![A-Za-z])'[^'\n]*'(?![A-Za-z])"
)


def _blank_fenced_code_preserving_lines(text: str) -> str:
    """Replace fenced code blocks with newline-preserving blanks so line numbers stay exact."""
    return re.sub(
        r"```.*?```",
        lambda m: "\n" * m.group(0).count("\n"),
        text,
        flags=re.DOTALL,
    )


def validate_markdown_style_and_structure(
    markdown: str,
    role: str | None = None,
    input_scope: str = "",
    material_type: str = "",
) -> list[str]:
    """Deterministic cross-model prose style & structural completeness linter.

    Enforces:
      1. Zero decorative emojis in Markdown headings (outside the 8 crew role icons);
      2. Zero AI marketing clichés or overly colloquial slang in AI-authored body text
         (YAML frontmatter, fenced/inline code, blockquotes `>`, quoted titles/excerpts,
         and `<!-- USER-NOTES-START -->` human notes are exempt);
      3. Role-specific anti-shrinkage & slot contracts (`brief`, `notes`, `advisor-qa`, `concept`),
         with dedicated relaxed thresholds for `abstract-only`, `partial`, `pending-fulltext`,
         and `engineering-doc` materials; verbatim `fulltext` and `translation` artifacts are exempt.
    """
    if role in ARTIFACT_ROLE_SUFFIX:
        return []
    errors: list[str] = []
    normalized = markdown.replace("\r\n", "\n")

    body_text = normalized
    body_start_line = 1
    if normalized.startswith("---\n"):
        end_idx = normalized.find("\n---\n", 4)
        if end_idx != -1:
            body_start_line = normalized[: end_idx + 5].count("\n") + 1
            body_text = normalized[end_idx + 5 :]

    # Never police the user's own handwritten notes below USER_MARKER
    if USER_MARKER in body_text:
        body_text = body_text.split(USER_MARKER, 1)[0]

    no_fenced = _blank_fenced_code_preserving_lines(body_text)
    lines = no_fenced.split("\n")

    for offset, raw_line in enumerate(lines):
        line_no = body_start_line + offset
        stripped = raw_line.strip()
        if not stripped:
            continue

        # 1. Heading decorative emoji gate
        if stripped.startswith("#") and re.match(r"^#{1,6}\s+", stripped):
            cleaned_heading = re.sub(r"`[^`\n]+`", "", stripped)
            for allowed in ALLOWED_ROLE_ICON_CHARS:
                cleaned_heading = cleaned_heading.replace(allowed, "")
            m_em = DECORATIVE_EMOJI_RE.search(cleaned_heading)
            if m_em:
                errors.append(
                    f"Line {line_no}: decorative emoji {m_em.group(0)!r} in Markdown heading ({stripped!r}); "
                    "keep headings plain text (only the 8 crew role icons are permitted)."
                )

        # 2. Banned fluff & colloquialism gate (exempt blockquotes `>`, inline code, and quoted titles/excerpts)
        if not stripped.startswith(">"):
            prose_line = QUOTED_OR_CODE_SPAN_RE.sub("", raw_line)
            for fluff in BANNED_FLUFF_PHRASES:
                if fluff in prose_line:
                    errors.append(
                        f"Line {line_no}: AI/marketing cliché {fluff!r} detected; "
                        "rewrite in concrete, factual scholarly prose (see references/humanizer-style.md)."
                    )
            for slang in BANNED_COLLOQUIAL_PHRASES:
                pat = BANNED_COLLOQUIAL_PATTERNS.get(slang)
                matched = bool(pat.search(prose_line)) if pat is not None else (slang in prose_line)
                if matched:
                    errors.append(
                        f"Line {line_no}: colloquial/casual expression {slang!r} detected; "
                        "rewrite in formal scholarly Chinese (see references/humanizer-style.md)."
                    )

    # 3. Role-specific anti-shrinkage & slot-contract checks
    clean_chars = len(re.sub(r"\s+", "", no_fenced))

    if role == "brief":
        min_brief_chars = 260 if input_scope in {"abstract-only", "partial"} else 320
        if clean_chars < min_brief_chars:
            errors.append(
                f"Brief anti-shrinkage check failed: body has only {clean_chars} non-whitespace chars "
                f"(expected >= {min_brief_chars} chars covering overview, academic positioning, and citations)."
            )
        if not re.search(r"```bibtex|@(?:article|inproceedings|misc|book|phdthesis|techreport)\s*\{", body_text, re.IGNORECASE):
            errors.append(
                "Brief slot-contract check failed: missing BibTeX citation block (` ```bibtex `)."
            )
        if input_scope not in {"abstract-only", "partial"}:
            prose_paras = [
                ln.strip()
                for ln in lines
                if len(re.sub(r"\s+", "", ln)) >= 45
                and not re.match(r"^(?:#{1,6}\s|\||[-*+]\s|\d+\.\s|>)", ln.strip())
            ]
            if len(prose_paras) < 2:
                errors.append(
                    "Brief slot-contract check failed: full-text Brief overview must contain at least 2 complete "
                    "prose paragraphs (do not collapse the overview into skeletal bullet lists)."
                )

    elif role == "notes":
        if material_type == "engineering-doc":
            if clean_chars < 220:
                errors.append(
                    f"Engineering-doc Notes anti-shrinkage check failed: body has only {clean_chars} chars (expected >= 220)."
                )
        elif input_scope == "abstract-only" or material_type == "pending-fulltext":
            if clean_chars < 240:
                errors.append(
                    f"Abstract-only Notes anti-shrinkage check failed: body has only {clean_chars} chars (expected >= 240)."
                )
            if not any(kw in no_fenced for kw in ("待查", "待核查", "核查清单", "待全文", "待核对")):
                errors.append(
                    "Abstract-only Notes slot-contract check failed: must include a full-text verification checklist ('待核查'/'待查'/'待全文')."
                )
        elif input_scope == "partial":
            if clean_chars < 450:
                errors.append(
                    f"Partial-text Notes anti-shrinkage check failed: body has only {clean_chars} chars (expected >= 450)."
                )
            table_count = len(MD_TABLE_SEP_RE.findall(no_fenced))
            if table_count < 1:
                errors.append(
                    "Partial-text Notes slot-contract check failed: expected at least 1 Markdown summary/verification table."
                )
            if not (GROUNDING_ANCHOR_RE.search(body_text) or any(kw in no_fenced for kw in ("待查", "待核查", "未读"))):
                errors.append(
                    "Partial-text Notes slot-contract check failed: must cite available section anchors (`[Sec ...]`) or mark unread sections ('待核查')."
                )
        else:
            if clean_chars < 1000:
                errors.append(
                    f"Full-text Notes anti-shrinkage check failed: body has only {clean_chars} non-whitespace chars "
                    "(expected >= 1000 chars for full 0-10 deep reading & review)."
                )
            table_count = len(MD_TABLE_SEP_RE.findall(no_fenced))
            if table_count < 2:
                errors.append(
                    f"Full-text Notes slot-contract check failed: found {table_count} Markdown table(s), "
                    "expected >= 2 (e.g. Contribution-Method-Evidence attribution table & severity-graded review table)."
                )
            if not GROUNDING_ANCHOR_RE.search(body_text):
                errors.append(
                    "Full-text Notes slot-contract check failed: missing explicit paper grounding anchors "
                    "(e.g. `[Sec 3]`, `[Tab 2]`, `[Fig 1]`, `[Eq 1]`, `[p.4]`)."
                )
            if not any(kw in no_fenced for kw in ("归因", "三联")):
                errors.append(
                    "Full-text Notes slot-contract check failed: missing Contribution-Method-Evidence attribution analysis ('归因'/'三联')."
                )
            if not re.search(r"\b(?:CRITICAL|MAJOR|MINOR)\b", body_text):
                errors.append(
                    "Full-text Notes slot-contract check failed: missing CRITICAL/MAJOR/MINOR severity-graded peer review."
                )

    elif role == "advisor-qa":
        if clean_chars < 450:
            errors.append(
                f"AdvisorQA anti-shrinkage check failed: body has only {clean_chars} chars (expected >= 450)."
            )
        q_count = len(re.findall(r"^>\s*\[!question\]", no_fenced, flags=re.MULTILINE))
        if q_count < 4:
            errors.append(
                f"AdvisorQA slot-contract check failed: found {q_count} `> [!question]` callout(s), expected >= 4."
            )

    elif role == "concept":
        top_preview = "\n".join(no_fenced.split("\n")[:30])
        if "[!tip]" not in top_preview or "[!example]" not in top_preview:
            errors.append(
                "Concept Card slot-contract check failed: top 30 lines must include both `> [!tip]` (I/O overview) "
                "and `> [!example]` (cross-disciplinary structural analogy & boundary) for Obsidian Hover Preview."
            )

    elif role == "baseline-spec":
        if clean_chars < 350:
            errors.append(
                f"Baseline Spec anti-shrinkage check failed: body has only {clean_chars} chars (expected >= 350)."
            )
        table_count = len(MD_TABLE_SEP_RE.findall(no_fenced))
        if table_count < 1:
            errors.append(
                "Baseline Spec slot-contract check failed: expected >= 1 Markdown table "
                "(module de-escalation matrix and/or canonical parameter table)."
            )
        if not re.search(r"\bType-[ABC]\b", body_text):
            errors.append(
                "Baseline Spec slot-contract check failed: must explicitly classify foundational data paradigm "
                "(`Type-A`, `Type-B`, or `Type-C`)."
            )
        if not any(kw in no_fenced for kw in ("判据", "验收", "Pass", "Sanity")):
            errors.append(
                "Baseline Spec slot-contract check failed: missing explicit L0 simulation pass/sanity criteria ('验收'/'判据')."
            )

    return errors


def _non_arxiv_doi(doi: str) -> str:
    """Return publisher DOI, ignoring synthetic `10.48550/arxiv.*` DOIs (handled via arxiv_base)."""
    return "" if ARXIV_DOI_PATTERN.search(doi or "") else (doi or "")


def extract_paper_identity(
    fm: dict[str, Any],
    cli_doi: str | None = None,
    cli_arxiv_id: str | None = None,
    cli_zotero_key: str | None = None,
    cli_pdf_key: str | None = None,
) -> PaperIdentity:
    zotero_key = (
        normalize_zotero_key(cli_zotero_key)
        or normalize_zotero_key(fm.get("zotero_key"))
        or normalize_zotero_key(fm.get("zotero_uri"))
    )
    pdf_key = (
        normalize_zotero_key(cli_pdf_key)
        or normalize_zotero_key(fm.get("pdf_key"))
        or normalize_zotero_key(fm.get("zotero_pdf_uri"))
    )
    source = str(fm.get("source") or "").strip()
    doi = normalize_doi(cli_doi) or normalize_doi(fm.get("doi")) or normalize_doi(source)
    arxiv_base, arxiv_raw = normalize_arxiv(cli_arxiv_id)
    if not arxiv_base:
        arxiv_base, arxiv_raw = normalize_arxiv(fm.get("arxiv_id"))
    if not arxiv_base and doi:
        arxiv_base, arxiv_raw = normalize_arxiv(doi)
    if not arxiv_base:
        arxiv_base, arxiv_raw = normalize_arxiv(source)
    norm_title = normalize_title(fm.get("title"))
    return PaperIdentity(
        zotero_key=zotero_key,
        pdf_key=pdf_key,
        doi=doi,
        arxiv_base=arxiv_base,
        arxiv_raw=arxiv_raw,
        norm_title=norm_title,
        source=normalize_source(source),
    )


def merge_identities(identities: list[PaperIdentity]) -> PaperIdentity:
    zotero_key = next((x.zotero_key for x in identities if x.zotero_key), "")
    pdf_key = next((x.pdf_key for x in identities if x.pdf_key), "")
    pub_doi = next((_non_arxiv_doi(x.doi) for x in identities if _non_arxiv_doi(x.doi)), "")
    any_doi = pub_doi or next((x.doi for x in identities if x.doi), "")
    arxiv_base = next((x.arxiv_base for x in identities if x.arxiv_base), "")
    arxiv_raw = next((x.arxiv_raw for x in identities if x.arxiv_raw), "")
    norm_title = next((x.norm_title for x in identities if x.norm_title), "")
    source = next((x.source for x in identities if x.source), "")
    return PaperIdentity(
        zotero_key=zotero_key,
        pdf_key=pdf_key,
        doi=any_doi,
        arxiv_base=arxiv_base,
        arxiv_raw=arxiv_raw,
        norm_title=norm_title,
        source=source,
    )


def identities_match(existing: PaperIdentity, incoming: PaperIdentity) -> bool:
    """Conservatively decide whether two identities refer to the exact same paper.

    Priority 1 (Zotero SSOT): if both carry a Zotero parent key, exact equality is authoritative.
    Priority 2..4: publisher DOI -> arXiv base -> any DOI -> normalized title.
    """
    if existing.zotero_key and incoming.zotero_key:
        return existing.zotero_key == incoming.zotero_key
    ex_pub_doi = _non_arxiv_doi(existing.doi)
    in_pub_doi = _non_arxiv_doi(incoming.doi)
    if ex_pub_doi and in_pub_doi:
        return ex_pub_doi == in_pub_doi
    if existing.arxiv_base and incoming.arxiv_base:
        return existing.arxiv_base == incoming.arxiv_base
    if existing.doi and incoming.doi:
        return existing.doi == incoming.doi

    # Cross-ID or single-ID cases: require identical non-empty normalized title
    if existing.norm_title and incoming.norm_title and existing.norm_title == incoming.norm_title:
        # Reject if both have distinct non-empty source URLs pointing to different identifiers
        if existing.source and incoming.source and existing.source != incoming.source:
            ex_doi, ex_ax = _non_arxiv_doi(normalize_doi(existing.source)), normalize_arxiv(existing.source)[0]
            in_doi, in_ax = _non_arxiv_doi(normalize_doi(incoming.source)), normalize_arxiv(incoming.source)[0]
            if (ex_doi and in_doi and ex_doi != in_doi) or (ex_ax and in_ax and ex_ax != in_ax):
                return False
        return True

    return False


def inspect_existing_dir_identity(paper_dir: Path) -> tuple[bool, PaperIdentity | None]:
    """Return (has_existing_paper_files, parsed_identity_or_None)."""
    if not paper_dir.exists() or not paper_dir.is_dir():
        return False, None
    md_files = sorted(paper_dir.glob("*.md"))
    if not md_files:
        return False, None

    # Prefer _Brief.md, then _Notes.md, then _AdvisorQA.md
    priority_files: list[Path] = []
    for suffix in ("_Brief.md", "_Notes.md", "_AdvisorQA.md"):
        for f in md_files:
            if f.name.endswith(suffix) and f not in priority_files:
                priority_files.append(f)
    for f in md_files:
        if f not in priority_files:
            priority_files.append(f)

    found: list[PaperIdentity] = []
    for f in priority_files:
        try:
            fm = parse_frontmatter_strict(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        found.append(extract_paper_identity(fm))

    if not found:
        return True, None
    return True, merge_identities(found)


def build_disambiguation_tag(identity: PaperIdentity) -> str:
    if identity.zotero_key:
        return f"zotero-{identity.zotero_key}"
    if identity.arxiv_base:
        return f"arxiv-{sanitize_slug(identity.arxiv_base, max_len=24)}"
    if identity.doi:
        digest = hashlib.sha1(identity.doi.encode("utf-8")).hexdigest()[:8]
        return f"doi-{digest}"
    seed = identity.norm_title or identity.source or "paper"
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]
    return f"id-{digest}"


def find_existing_paper_dir_by_zotero_key(
    notes_root: Path,
    zotero_key: str,
) -> tuple[Path, str] | None:
    """Vault-wide Zotero SSOT lookup: ensure one canonical folder per `zotero_key`."""
    zk = normalize_zotero_key(zotero_key)
    if not zk or not notes_root.exists():
        return None
    for md_path in sorted(notes_root.rglob("*.md")):
        if md_path.name.upper().startswith("README"):
            continue
        raw = md_path.read_text(encoding="utf-8-sig", errors="ignore")
        if not raw.startswith("---"):
            continue
        try:
            fm = parse_frontmatter_strict(raw)
        except Exception:
            continue
        found_zk = normalize_zotero_key(fm.get("zotero_key")) or normalize_zotero_key(fm.get("zotero_uri"))
        if found_zk == zk:
            stem = str(fm.get("paper_id") or md_path.parent.name)
            return md_path.parent, stem
    return None


def resolve_target_notes_base(
    notes_root: Path,
    domain: str | None,
    material_type: str | None,
) -> Path:
    """Resolve dual-dimension storage base (`Notes/<Domain>/<MaterialFolder>`) when active, else `Notes/`."""
    mat = (material_type or "").strip()
    dom = strip_wikilink(str(domain or ""))
    if mat in MATERIAL_FOLDER_MAP and dom:
        return notes_root / sanitize_slug(dom) / MATERIAL_FOLDER_MAP[mat]
    return notes_root


def resolve_paper_stem(
    notes_root: Path,
    requested_stem: str,
    incoming_id: PaperIdentity,
) -> tuple[str, bool, str | None]:
    """Resolve safe paper directory stem.

    Returns (final_stem, is_same_paper_update, disambiguated_from_or_None).
    """
    has_existing, existing_id = inspect_existing_dir_identity(notes_root / requested_stem)
    if not has_existing:
        return requested_stem, False, None

    if existing_id is not None and identities_match(existing_id, incoming_id):
        return requested_stem, True, None

    # Different paper collision! Never overwrite or inherit user notes.
    tag = build_disambiguation_tag(incoming_id)
    base_candidate = sanitize_slug(f"{requested_stem}-{tag}", max_len=96)
    candidate = base_candidate
    idx = 2
    while True:
        cand_has, cand_id = inspect_existing_dir_identity(notes_root / candidate)
        if not cand_has:
            return candidate, False, requested_stem
        if cand_id is not None and identities_match(cand_id, incoming_id):
            return candidate, True, requested_stem
        candidate = sanitize_slug(f"{base_candidate}-{idx}", max_len=96)
        idx += 1


def rewrite_stem_references(markdown: str, old_stem: str, new_stem: str) -> str:
    """Update internal paper_id and sibling wikilinks when a stem is disambiguated."""
    if old_stem == new_stem:
        return markdown
    updated = re.sub(
        rf'(^paper_id:\s*["\']?){re.escape(old_stem)}(["\']?\s*$)',
        rf"\g<1>{new_stem}\g<2>",
        markdown,
        flags=re.MULTILINE,
    )
    for suffix in ("_Brief", "_Notes", "_AdvisorQA", "_Fulltext", "_Translation"):
        updated = updated.replace(f"[[{old_stem}{suffix}", f"[[{new_stem}{suffix}")
    return updated


def read_input_text(content_file: str | None) -> str:
    if content_file:
        return Path(content_file).expanduser().read_text(encoding="utf-8-sig")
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


def write_note_safely(path: Path, content: str, allow_preserve_user_notes: bool) -> bool:
    preserved = False
    if allow_preserve_user_notes and path.exists():
        existing = path.read_text(encoding="utf-8-sig")
        if USER_MARKER in existing:
            content = merge_preserving_user_notes(existing, content)
            preserved = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return preserved


def _upsert_frontmatter_scalars(
    md_text: str,
    updates: dict[str, str],
    only_if_empty: set[str] | None = None,
) -> str:
    """Safely update or insert string scalar fields inside YAML frontmatter."""
    if not updates:
        return md_text
    normalized = md_text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return md_text
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        return md_text
    fm_block = normalized[4:end_idx]
    rest = normalized[end_idx:]
    lines = fm_block.split("\n")
    found_keys: set[str] = set()
    out_lines: list[str] = []
    fill_only = only_if_empty or set()
    for line in lines:
        m = re.match(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$", line)
        if m and m.group(1) in updates:
            k = m.group(1)
            found_keys.add(k)
            if k in fill_only:
                existing_raw = _strip_unquoted_comment(m.group(2).strip())
                if existing_raw not in ("", '""', "''", "null", "~"):
                    out_lines.append(line)
                    continue
            out_lines.append(f"{k}: {_yaml_quote(updates[k])}")
        else:
            out_lines.append(line)
    for k, v in updates.items():
        if k not in found_keys:
            out_lines.append(f"{k}: {_yaml_quote(v)}")
    return "---\n" + "\n".join(out_lines) + rest


def normalize_lifecycle_status(raw_status: str | None, has_full_notes: bool = False) -> str:
    st = str(raw_status or "").strip().lower()
    if st in {"cited", "dropped"}:
        return st
    if has_full_notes or st in {"deep-read", "read"}:
        return "deep-read"
    return "skimmed"


def resolve_lifecycle_status(
    *,
    role: str,
    raw_status: str,
    input_scope: str,
    paper_dir: Path,
    stem: str,
    cli_status: str | None = None,
) -> str:
    """Monotonically resolve canonical reading status (`skimmed` -> `deep-read` -> `cited`, or `dropped`)."""
    if cli_status:
        return cli_status.strip().lower()

    inc = str(raw_status or "").strip().lower()
    if inc in {"cited", "dropped"}:
        return inc

    sibling_statuses: set[str] = set()
    notes_full_exists = (role == "notes" and input_scope != "abstract-only")
    if paper_dir.exists():
        for r_key, suf in ROLE_SUFFIX.items():
            sib = paper_dir / f"{stem}{suf}.md"
            if sib.exists():
                try:
                    sib_fm = parse_frontmatter_strict(sib.read_text(encoding="utf-8-sig"))
                    s_val = str(sib_fm.get("status") or "").strip().lower()
                    if s_val:
                        sibling_statuses.add(s_val)
                    if r_key == "notes" and str(sib_fm.get("input_scope") or "") != "abstract-only":
                        notes_full_exists = True
                except Exception:
                    pass

    if "cited" in sibling_statuses:
        return "cited"
    if notes_full_exists or "deep-read" in sibling_statuses or "read" in sibling_statuses:
        return "deep-read"
    if inc in {"deep-read", "read"} and not (role == "notes" and input_scope == "abstract-only"):
        return "deep-read"
    return "skimmed"


ARTIFACT_SYNC_ALLOWLIST = {
    "zotero_key",
    "pdf_key",
    "zotero_uri",
    "zotero_pdf_uri",
    "zotero_collection",
    "zotero_sync_status",
    "material_type",
    "pdf_file",
    "fulltext_file",
    "translation_file",
    "translation_status",
    "source_pdf_sha256",
    "source_fulltext_sha256",
    "mineru_status",
}


def _sync_sibling_metadata(
    paper_dir: Path,
    stem: str,
    updates: dict[str, str],
    skip_paths: set[Path] | None = None,
    only_if_empty: set[str] | None = None,
) -> None:
    if not updates or not paper_dir.exists():
        return
    skip = {p.resolve() for p in (skip_paths or set())}
    artifact_updates = {k: v for k, v in updates.items() if k in ARTIFACT_SYNC_ALLOWLIST}
    for role_key, suf in ALL_ROLE_SUFFIX.items():
        sib = paper_dir / f"{stem}{suf}.md"
        if not sib.exists() or sib.resolve() in skip:
            continue
        eff_updates = artifact_updates if role_key in ARTIFACT_ROLE_SUFFIX else updates
        if not eff_updates:
            continue
        raw = sib.read_text(encoding="utf-8-sig")
        patched = _upsert_frontmatter_scalars(raw, eff_updates, only_if_empty=only_if_empty)
        if patched != raw:
            sib.write_text(patched, encoding="utf-8")


def _extract_candidate_row_identity(row_line: str) -> PaperIdentity:
    c_doi = normalize_doi(row_line)
    c_ax_base, c_ax_raw = "", ""
    for pat in (
        r"arXiv:([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
        r"10\.48550/arxiv\.([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)",
        r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
    ):
        m_ax = re.search(pat, row_line, flags=re.IGNORECASE)
        if m_ax:
            c_ax_raw = m_ax.group(1).lower()
            c_ax_base = re.sub(r"v\d+$", "", c_ax_raw)
            break
    m_link = re.search(r"\[((?:\\.|[^\]])+)\]\(https?://", row_line)
    cand_title = m_link.group(1).replace("\\|", "|") if m_link else ""
    if not cand_title:
        cols = [c.strip() for c in re.split(r"(?<!\\)\|", row_line.strip().strip("|"))]
        if len(cols) >= 3:
            cand_title = cols[2].replace("\\|", "|")
    return PaperIdentity(
        doi=c_doi,
        arxiv_base=c_ax_base,
        arxiv_raw=c_ax_raw,
        norm_title=normalize_title(cand_title),
        source="",
    )


def _clear_matching_candidates_from_moc(
    moc_text: str,
    identity: PaperIdentity | None,
) -> tuple[str, int]:
    """Remove pending candidate rows matching `identity` from `## 待读候选文献队列` ('读完即消项')."""
    if identity is None or CANDIDATE_TABLE_MARKER not in moc_text:
        return moc_text, 0
    sec_hdr = "## 待读候选文献队列"
    sec_idx = moc_text.find(sec_hdr)
    end_idx = moc_text.find(CANDIDATE_TABLE_MARKER, sec_idx if sec_idx != -1 else 0)
    if sec_idx == -1 or end_idx == -1:
        return moc_text, 0

    prefix = moc_text[:sec_idx]
    cand_block = moc_text[sec_idx:end_idx]
    suffix = moc_text[end_idx:]

    kept_lines: list[str] = []
    data_row_indices: list[int] = []
    cleared = 0
    for ln in cand_block.splitlines():
        stripped = ln.strip()
        if (
            stripped.startswith("|")
            and not stripped.startswith("| 顺位")
            and not re.match(r"^\|\s*:?-", stripped)
        ):
            row_id = _extract_candidate_row_identity(stripped)
            if identities_match(row_id, identity):
                cleared += 1
                continue
            data_row_indices.append(len(kept_lines))
        kept_lines.append(ln)

    if cleared == 0:
        return moc_text, 0

    # Tidy sequential `#1, #2, ...` order column for remaining candidate rows
    for seq_num, line_idx in enumerate(data_row_indices, start=1):
        kept_lines[line_idx] = re.sub(
            r"^\|\s*#\d+\s*\|",
            f"| #{seq_num} |",
            kept_lines[line_idx],
            count=1,
        )

    rebuilt_block = "\n".join(kept_lines)
    if cand_block.endswith("\n") and not rebuilt_block.endswith("\n"):
        rebuilt_block += "\n"
    return prefix + rebuilt_block + suffix, cleared


def _split_markdown_table_row(row: str) -> list[str]:
    """Split a Markdown table row on unescaped `|` outside `[[...]]` wikilinks.

    Handles both Obsidian table-escaped links (`[[Stem_Brief\\|简介]]`) and legacy
    unescaped links (`[[Stem_Brief|简介]]`) as well as escaped pipes (`\\|`) in text.
    """
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        bs_count = 0
        k = len(s) - 2
        while k >= 0 and s[k] == "\\":
            bs_count += 1
            k -= 1
        if bs_count % 2 == 0:
            s = s[:-1]

    cols: list[str] = []
    buf: list[str] = []
    in_wikilink = False
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if not in_wikilink and ch == "[" and i + 1 < n and s[i + 1] == "[":
            in_wikilink = True
            buf.append("[[")
            i += 2
            continue
        if in_wikilink and ch == "]" and i + 1 < n and s[i + 1] == "]":
            in_wikilink = False
            buf.append("]]")
            i += 2
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(s[i : i + 2])
            i += 2
            continue
        if ch == "|" and not in_wikilink:
            cols.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cols.append("".join(buf).strip())
    return cols


def build_moc_links_cell(paper_dir: Path, stem: str) -> str:
    parts: list[str] = []
    for role in ("brief", "notes", "advisor-qa", "fulltext", "translation"):
        suffix = ALL_ROLE_SUFFIX[role]
        if (paper_dir / f"{stem}{suffix}.md").exists():
            parts.append(f"[[{stem}{suffix}\\|{ROLE_LABEL[role]}]]")
    if (paper_dir / f"{stem}.pdf").exists():
        parts.append(f"[[{stem}.pdf\\|PDF]]")
    return " · ".join(parts) if parts else f"[[{stem}_Brief\\|简介]]"


def _ensure_moc_section(moc_text: str, heading: str, table_header: str, marker: str) -> str:
    if marker in moc_text:
        return moc_text
    block = f"\n\n{heading}\n\n{table_header}\n{marker}\n"
    if CANDIDATE_TABLE_MARKER in moc_text:
        idx = moc_text.find("## 待读候选文献队列")
        if idx != -1:
            return moc_text[:idx].rstrip() + block + "\n" + moc_text[idx:]
    if USER_MARKER in moc_text:
        before, after = moc_text.split(USER_MARKER, 1)
        return f"{before.rstrip()}{block}\n---\n\n{USER_MARKER}{after}"
    return f"{moc_text.rstrip()}{block}"


def update_domain_moc(
    vault_path: Path,
    folders: dict[str, str],
    domain_name: str,
    year: str,
    stem: str,
    paper_dir: Path,
    summary: str,
    reviewer_decision: str,
    status: str,
    identity: PaperIdentity | None = None,
    material_type: str = "",
    summary_is_explicit: bool = True,
) -> tuple[Path, str, int]:
    domains_dir = vault_path / folders["ai_domains"]
    domains_dir.mkdir(parents=True, exist_ok=True)
    safe_domain = sanitize_slug(domain_name)
    moc_path = domains_dir / f"{safe_domain}.md"

    safe_summary = summary.replace("|", "\\|").replace("\n", " ").strip() or "待补充定位"
    safe_verdict = reviewer_decision.replace("|", "\\|").replace("\n", " ").strip() or "-"
    links_cell = build_moc_links_cell(paper_dir, stem)
    zkey_cell = f"`{identity.zotero_key}`" if (identity and identity.zotero_key) else "-"
    mat = (material_type or "").strip()

    if mat == "pending-fulltext":
        target_marker = PENDING_TABLE_MARKER
        sec_heading = "## 待全文学术题录（不计入正式论文证据）"
        sec_header = "| 年份 | 题录入口 | Zotero Key | 摘要线索与待查重点 | 状态 |\n| :--- | :--- | :--- | :--- | :--- |"
        row = f"| {year or '-'} | {links_cell} | {zkey_cell} | {safe_summary} | {status or 'skimmed'} |"
    elif mat == "engineering-doc":
        target_marker = ENGINEERING_TABLE_MARKER
        sec_heading = "## 工程文档与实测参考（与学术论文证据隔离）"
        sec_header = "| 年份 | 工程文档入口 | Zotero Key | 核心定位与证据边界 | 状态 |\n| :--- | :--- | :--- | :--- | :--- |"
        row = f"| {year or '-'} | {links_cell} | {zkey_cell} | {safe_summary} | {status or 'deep-read'} |"
    else:
        target_marker = MOC_TABLE_MARKER
        sec_heading = "## 核心论文演进表（科研-现在就出发 自动维护）"
        sec_header = "| 年份 | 论文文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |\n| :--- | :--- | :--- | :--- | :--- |"
        row = f"| {year or '-'} | {links_cell} | {safe_summary} | {safe_verdict} | {status or 'skimmed'} |"

    if not moc_path.exists():
        content = f"""---
title: {_yaml_quote(f"{domain_name} MOC")}
type: "domain-moc"
tags:
  - domain-moc
  - ai-reading
---

# {domain_name} · 领域知识地图（Domain MOC）

> [!info] 领域一句话定位
> 由「科研-现在就出发」自动建立的领域演进地图。学术论文、待全文题录与工程文档分区隔离，工程资料与待全文题录不计入正式学术论文证据数。

## 核心论文演进表（科研-现在就出发 自动维护）

| 年份 | 论文文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{row + chr(10) if target_marker == MOC_TABLE_MARKER else ""}{MOC_TABLE_MARKER}

## 待全文学术题录（不计入正式论文证据）

| 年份 | 题录入口 | Zotero Key | 摘要线索与待查重点 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{row + chr(10) if target_marker == PENDING_TABLE_MARKER else ""}{PENDING_TABLE_MARKER}

## 工程文档与实测参考（与学术论文证据隔离）

| 年份 | 工程文档入口 | Zotero Key | 核心定位与证据边界 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{row + chr(10) if target_marker == ENGINEERING_TABLE_MARKER else ""}{ENGINEERING_TABLE_MARKER}

## 待读候选文献队列（科研-现在就出发 自动维护）

| 顺位 | 年份 | 文献与核验链接 | 身份ID (DOI/arXiv) | 检索视角 | 证据级 | 作者主张（基于摘要） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{CANDIDATE_TABLE_MARKER}

---

{USER_MARKER}
## 我对这个领域的阶段性理解（手写保护区）

- 目前观察到的核心痛点：
- 潜在可切入的研究空白（Research Gap）：
"""
        moc_path.write_text(content, encoding="utf-8")
        return moc_path, "created", 0

    existing = moc_path.read_text(encoding="utf-8-sig")
    existing_cleared, cleared_count = _clear_matching_candidates_from_moc(existing, identity)
    if target_marker != MOC_TABLE_MARKER:
        existing_cleared = _ensure_moc_section(existing_cleared, sec_heading, sec_header, target_marker)

    # Update existing row for the exact same stem inside managed MOC sections
    # (never touching the Candidate queue or USER-NOTES-START human notes)
    stem_row_re = re.compile(
        rf"^\|[^\n]*\[\[{re.escape(stem)}(?:_(?:Brief|Notes|AdvisorQA|Fulltext|Translation))?(?:\.pdf)?(?:\\?\|[^\]]+)?\]\][^\n]*$",
        flags=re.MULTILINE,
    )
    user_pos = existing_cleared.find(USER_MARKER)
    managed_limit = user_pos if user_pos != -1 else len(existing_cleared)

    def _section_span(text: str, marker: str) -> tuple[int, int] | None:
        m_pos = text.find(marker, 0, managed_limit)
        if m_pos == -1:
            return None
        hdr_pos = text.rfind("\n## ", 0, m_pos)
        sec_start = (hdr_pos + 1) if hdr_pos != -1 else 0
        return sec_start, m_pos

    target_span = _section_span(existing_cleared, target_marker)
    if target_span is not None:
        t_start, t_end = target_span
        t_match = stem_row_re.search(existing_cleared, t_start, t_end)
        if t_match:
            old_row = t_match.group(0)
            old_cols = _split_markdown_table_row(old_row)
            if target_marker == MOC_TABLE_MARKER:
                existing_summary = old_cols[2] if len(old_cols) > 2 else ""
                existing_verdict = old_cols[3] if len(old_cols) > 3 else ""
                if summary_is_explicit and summary.strip():
                    merged_summary = safe_summary
                elif existing_summary and existing_summary not in ("-", "待补充定位"):
                    merged_summary = existing_summary
                else:
                    merged_summary = safe_summary
                merged_verdict = (
                    safe_verdict
                    if reviewer_decision.strip()
                    else (existing_verdict or "-")
                )
                new_row = f"| {year or '-'} | {links_cell} | {merged_summary} | {merged_verdict} | {status or 'skimmed'} |"
            else:
                existing_summary = old_cols[3] if len(old_cols) > 3 else ""
                if summary_is_explicit and summary.strip():
                    merged_summary = safe_summary
                elif existing_summary and existing_summary not in ("-", "待补充定位"):
                    merged_summary = existing_summary
                else:
                    merged_summary = safe_summary
                new_row = f"| {year or '-'} | {links_cell} | {zkey_cell} | {merged_summary} | {status or 'skimmed'} |"
            if new_row == old_row and cleared_count == 0:
                return moc_path, "already_linked", 0
            updated = existing_cleared[: t_match.start()] + new_row + existing_cleared[t_match.end() :]
            moc_path.write_text(updated, encoding="utf-8")
            return moc_path, "updated", cleared_count

    # If the stem previously lived in a different managed section (e.g. pending-fulltext -> academic-paper),
    # migrate the row cleanly to the target section instead of corrupting the old section's table.
    migrated_from_other = False
    carried_summary = ""
    for other_marker in (MOC_TABLE_MARKER, PENDING_TABLE_MARKER, ENGINEERING_TABLE_MARKER):
        if other_marker == target_marker:
            continue
        o_span = _section_span(existing_cleared, other_marker)
        if o_span is None:
            continue
        o_match = stem_row_re.search(existing_cleared, o_span[0], o_span[1])
        if o_match:
            old_cols = _split_markdown_table_row(o_match.group(0))
            if other_marker == MOC_TABLE_MARKER and len(old_cols) > 2:
                carried_summary = old_cols[2]
            elif other_marker != MOC_TABLE_MARKER and len(old_cols) > 3:
                carried_summary = old_cols[3]
            cut_end = o_match.end()
            if cut_end < len(existing_cleared) and existing_cleared[cut_end] == "\n":
                cut_end += 1
            existing_cleared = existing_cleared[: o_match.start()] + existing_cleared[cut_end:]
            migrated_from_other = True
            break

    final_row = row
    if migrated_from_other and (not summary_is_explicit or not summary.strip()) and carried_summary and carried_summary not in ("-", "待补充定位"):
        if target_marker == MOC_TABLE_MARKER:
            final_row = f"| {year or '-'} | {links_cell} | {carried_summary} | {safe_verdict} | {status or 'skimmed'} |"
        else:
            final_row = f"| {year or '-'} | {links_cell} | {zkey_cell} | {carried_summary} | {status or ('deep-read' if mat == 'engineering-doc' else 'skimmed')} |"

    if target_marker in existing_cleared:
        updated = existing_cleared.replace(target_marker, f"{final_row}\n{target_marker}", 1)
    else:
        updated = f"{existing_cleared.rstrip()}\n\n{final_row}\n{target_marker}\n"
    moc_path.write_text(updated, encoding="utf-8")
    return moc_path, ("updated" if migrated_from_other else "appended"), cleared_count


def _emit_validation_failure(
    errors: dict[str, list[str]],
    reason: str = "Pre-write YAML validation failed; no files were written.",
) -> None:
    print(
        json.dumps(
            {
                "status": "error",
                "reason": reason,
                "errors": errors,
            },
            ensure_ascii=False,
            indent=2,
        ),
        file=sys.stderr,
    )
    raise SystemExit(1)


def _derive_requested_stem(
    cli_stem: str | None,
    fms: list[dict[str, Any]],
    year_fallback: str | None = None,
) -> str:
    if cli_stem:
        return sanitize_slug(cli_stem)
    for fm in fms:
        if fm.get("paper_id"):
            return sanitize_slug(str(fm["paper_id"]))
    first_fm = fms[0] if fms else {}
    year = year_fallback or str(first_fm.get("year") or "0000")
    short_title = str(first_fm.get("short_title") or first_fm.get("title") or "Paper")
    return sanitize_slug(f"{year}-{short_title}")


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_validate(args: argparse.Namespace) -> None:
    md_text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
    if args.role in ("concept", "baseline-spec"):
        yaml_errs: list[str] = []
        if md_text.startswith("---"):
            try:
                parse_frontmatter_strict(md_text)
            except ValidationError as exc:
                yaml_errs.append(str(exc))
        if yaml_errs:
            _emit_validation_failure({args.file: yaml_errs})
        if not getattr(args, "no_style_lint", False):
            style_errs = validate_markdown_style_and_structure(md_text, role=args.role)
            if style_errs:
                _emit_validation_failure(
                    {args.file: style_errs},
                    reason="Pre-write style/structure validation failed; no files were written.",
                )
        print(json.dumps({"status": "ok", "file": str(Path(args.file).expanduser().resolve()), "doc_role": args.role}, ensure_ascii=False, indent=2))
        return

    fm, errs = validate_paper_frontmatter(md_text, expected_role=args.role)
    if errs:
        _emit_validation_failure({args.file: errs})
    if not getattr(args, "no_style_lint", False):
        style_errs = validate_markdown_style_and_structure(
            md_text,
            role=str(fm.get("doc_role") or args.role or ""),
            input_scope=str(fm.get("input_scope") or ""),
            material_type=str(fm.get("material_type") or ""),
        )
        if style_errs:
            _emit_validation_failure(
                {args.file: style_errs},
                reason="Pre-write style/structure validation failed; no files were written.",
            )
    identity = extract_paper_identity(fm)
    print(
        json.dumps(
            {
                "status": "ok",
                "file": str(Path(args.file).expanduser().resolve()),
                "doc_role": fm.get("doc_role"),
                "identity": dataclasses.asdict(identity),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_save_doc(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]

    raw_md = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
    fm, errs = validate_paper_frontmatter(raw_md, expected_role=args.role)
    if errs:
        _emit_validation_failure({args.role or "document": errs})
    material_type = (getattr(args, "material_type", None) or str(fm.get("material_type") or "")).strip()
    if material_type and material_type not in VALID_MATERIAL_TYPES:
        _emit_validation_failure({"cli": [f"Invalid --material-type {material_type!r}."]})
    if material_type in ("engineering-doc", "pending-fulltext") and fm.get("counted_as_academic_evidence") is True:
        _emit_validation_failure(
            {
                args.role or "document": [
                    f"Evidence isolation guardrail violated: material_type={material_type!r} MUST set "
                    "counted_as_academic_evidence: false."
                ]
            }
        )
    if not getattr(args, "no_style_lint", False):
        style_errs = validate_markdown_style_and_structure(
            raw_md,
            role=str(fm.get("doc_role") or args.role or ""),
            input_scope=str(fm.get("input_scope") or ""),
            material_type=material_type,
        )
        if style_errs:
            _emit_validation_failure(
                {args.role or "document": style_errs},
                reason="Pre-write style/structure validation failed; no files were written.",
            )

    if getattr(args, "zotero_uri", None) and not str(args.zotero_uri).startswith(("zotero://", "http://", "https://")):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-uri' must start with 'zotero://' or 'http(s)://', got {args.zotero_uri!r}."]}
        )
    if getattr(args, "zotero_pdf_uri", None) and not str(args.zotero_pdf_uri).startswith(("zotero://", "http://", "https://")):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-pdf-uri' must start with 'zotero://' or 'http(s)://', got {args.zotero_pdf_uri!r}."]}
        )
    if getattr(args, "zotero_key", None) and not normalize_zotero_key(args.zotero_key):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-key' must be an 8-char Zotero key, got {args.zotero_key!r}."]}
        )
    if getattr(args, "pdf_key", None) and not normalize_zotero_key(args.pdf_key):
        _emit_validation_failure(
            {"cli": [f"Flag '--pdf-key' must be an 8-char Zotero PDF key, got {args.pdf_key!r}."]}
        )
    cli_norm_doi = normalize_doi(args.doi) if args.doi else ""
    if args.doi and not cli_norm_doi:
        _emit_validation_failure({"cli": [f"Flag '--doi' has invalid DOI format: {args.doi!r}."]})
    cli_ax_base, cli_ax_raw = normalize_arxiv(args.arxiv_id) if args.arxiv_id else ("", "")
    if args.arxiv_id and not cli_ax_base:
        _emit_validation_failure({"cli": [f"Flag '--arxiv-id' has invalid arXiv ID format: {args.arxiv_id!r}."]})

    role = str(fm["doc_role"])
    incoming_id = extract_paper_identity(
        fm,
        cli_doi=args.doi,
        cli_arxiv_id=args.arxiv_id,
        cli_zotero_key=getattr(args, "zotero_key", None),
        cli_pdf_key=getattr(args, "pdf_key", None),
    )
    requested_stem = _derive_requested_stem(args.stem, [fm], args.year)
    domain_raw = args.domain or fm.get("domain")

    # Vault-wide Zotero SSOT reuse: never duplicate an existing `zotero_key` across directories
    existing_z_hit = (
        find_existing_paper_dir_by_zotero_key(notes_root, incoming_id.zotero_key)
        if incoming_id.zotero_key
        else None
    )
    if existing_z_hit is not None:
        paper_dir, final_stem = existing_z_hit
        is_same_paper = True
        disambig_from = None
    else:
        target_base = resolve_target_notes_base(notes_root, str(domain_raw or ""), material_type)
        final_stem, is_same_paper, disambig_from = resolve_paper_stem(
            target_base, requested_stem, incoming_id
        )
        paper_dir = target_base / final_stem

    if is_same_paper and paper_dir.is_dir():
        _, existing_dir_id = inspect_existing_dir_identity(paper_dir)
        if existing_dir_id is not None:
            incoming_id = merge_identities([incoming_id, existing_dir_id])

    effective_status = resolve_lifecycle_status(
        role=role,
        raw_status=str(fm.get("status") or ""),
        input_scope=str(fm.get("input_scope") or ""),
        paper_dir=paper_dir if is_same_paper else (notes_root / "__nonexistent__"),
        stem=final_stem,
        cli_status=getattr(args, "status", None),
    )

    scalar_updates: dict[str, str] = {"status": effective_status}
    fill_only_fields: set[str] = {"doi", "arxiv_id"}
    if getattr(args, "pdf_file", None) is not None:
        scalar_updates["pdf_file"] = str(args.pdf_file)
    if getattr(args, "zotero_uri", None) is not None:
        scalar_updates["zotero_uri"] = str(args.zotero_uri)
    elif incoming_id.zotero_key and not fm.get("zotero_uri"):
        scalar_updates["zotero_uri"] = f"zotero://select/library/items/{incoming_id.zotero_key}"
        fill_only_fields.add("zotero_uri")
    if getattr(args, "zotero_pdf_uri", None) is not None:
        scalar_updates["zotero_pdf_uri"] = str(args.zotero_pdf_uri)
    elif incoming_id.pdf_key and not fm.get("zotero_pdf_uri"):
        scalar_updates["zotero_pdf_uri"] = f"zotero://open-pdf/library/items/{incoming_id.pdf_key}"
        fill_only_fields.add("zotero_pdf_uri")
    if incoming_id.zotero_key:
        scalar_updates["zotero_key"] = incoming_id.zotero_key
    if incoming_id.pdf_key:
        scalar_updates["pdf_key"] = incoming_id.pdf_key
    if material_type:
        scalar_updates["material_type"] = material_type
    if getattr(args, "fulltext_file", None) is not None:
        scalar_updates["fulltext_file"] = str(args.fulltext_file)
    if getattr(args, "translation_file", None) is not None:
        scalar_updates["translation_file"] = str(args.translation_file)
    if getattr(args, "zotero_collection", None) is not None:
        scalar_updates["zotero_collection"] = str(args.zotero_collection)
    if getattr(args, "zotero_sync_status", None) is not None:
        scalar_updates["zotero_sync_status"] = str(args.zotero_sync_status)
    if cli_norm_doi and not str(fm.get("doi") or "").strip():
        scalar_updates["doi"] = cli_norm_doi
    if cli_ax_raw and not str(fm.get("arxiv_id") or "").strip():
        scalar_updates["arxiv_id"] = cli_ax_raw

    final_md = rewrite_stem_references(raw_md, requested_stem, final_stem)
    final_md = _upsert_frontmatter_scalars(final_md, scalar_updates)
    _, post_errs = validate_paper_frontmatter(final_md, expected_role=role)
    if post_errs:
        _emit_validation_failure({role: post_errs})
    target_path = paper_dir / f"{final_stem}{ALL_ROLE_SUFFIX[role]}.md"

    preserved = write_note_safely(
        target_path, final_md, allow_preserve_user_notes=is_same_paper
    )
    if is_same_paper:
        _sync_sibling_metadata(
            paper_dir,
            final_stem,
            scalar_updates,
            skip_paths={target_path},
            only_if_empty=fill_only_fields,
        )

    moc_info = None
    if domain_raw and not args.no_moc:
        domain_clean = strip_wikilink(str(domain_raw))
        if domain_clean:
            moc_path, moc_action, cleared_count = update_domain_moc(
                vault_path=vault_path,
                folders=folders,
                domain_name=domain_clean,
                year=str(fm.get("year") or args.year or "-"),
                stem=final_stem,
                paper_dir=paper_dir,
                summary=args.moc_summary or str(fm.get("short_title") or fm.get("title") or ""),
                reviewer_decision=str(fm.get("reviewer_decision") or ""),
                status=effective_status,
                identity=incoming_id,
                material_type=material_type,
                summary_is_explicit=bool(args.moc_summary and args.moc_summary.strip()),
            )
            moc_info = {
                "path": str(moc_path),
                "action": moc_action,
                "cleared_candidates": cleared_count,
            }

    print(
        json.dumps(
            {
                "status": "ok",
                "role": role,
                "effective_status": effective_status,
                "material_type": material_type or "academic-paper",
                "stem": final_stem,
                "disambiguated_from": disambig_from,
                "identity": dataclasses.asdict(incoming_id),
                "paper_dir": str(paper_dir),
                "file": str(target_path),
                "preserved_user_notes": preserved,
                "moc": moc_info,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_save_bundle(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]

    brief_md = Path(args.brief_file).expanduser().read_text(encoding="utf-8-sig")
    notes_md = Path(args.notes_file).expanduser().read_text(encoding="utf-8-sig")
    qa_md = Path(args.qa_file).expanduser().read_text(encoding="utf-8-sig")

    # Strict atomic pre-write validation on ALL 3 files before touching disk
    fm_brief, err_brief = validate_paper_frontmatter(brief_md, expected_role="brief")
    fm_notes, err_notes = validate_paper_frontmatter(notes_md, expected_role="notes")
    fm_qa, err_qa = validate_paper_frontmatter(qa_md, expected_role="advisor-qa")

    yaml_errors = {
        k: v
        for k, v in [("brief", err_brief), ("notes", err_notes), ("advisor_qa", err_qa)]
        if v
    }
    if yaml_errors:
        _emit_validation_failure(yaml_errors)

    material_type = (
        getattr(args, "material_type", None)
        or str(fm_notes.get("material_type") or fm_brief.get("material_type") or "")
    ).strip()
    if material_type and material_type not in VALID_MATERIAL_TYPES:
        _emit_validation_failure({"cli": [f"Invalid --material-type {material_type!r}."]})
    if material_type in ("engineering-doc", "pending-fulltext"):
        iso_errs = {
            k: [
                f"Evidence isolation guardrail violated: material_type={material_type!r} MUST set "
                "counted_as_academic_evidence: false."
            ]
            for k, f_obj in [("brief", fm_brief), ("notes", fm_notes), ("advisor_qa", fm_qa)]
            if f_obj.get("counted_as_academic_evidence") is True
        }
        if iso_errs:
            _emit_validation_failure(iso_errs)

    if not getattr(args, "no_style_lint", False):
        s_brief = validate_markdown_style_and_structure(
            brief_md, role="brief", input_scope=str(fm_brief.get("input_scope") or ""), material_type=material_type
        )
        s_notes = validate_markdown_style_and_structure(
            notes_md, role="notes", input_scope=str(fm_notes.get("input_scope") or ""), material_type=material_type
        )
        s_qa = validate_markdown_style_and_structure(
            qa_md, role="advisor-qa", input_scope=str(fm_qa.get("input_scope") or ""), material_type=material_type
        )
        style_errors = {
            k: v
            for k, v in [("brief", s_brief), ("notes", s_notes), ("advisor_qa", s_qa)]
            if v
        }
        if style_errors:
            _emit_validation_failure(
                style_errors,
                reason="Pre-write style/structure validation failed; no files were written.",
            )

    # Pairwise bundle identity consistency check BEFORE touching disk
    raw_id_brief = extract_paper_identity(fm_brief)
    raw_id_notes = extract_paper_identity(fm_notes)
    raw_id_qa = extract_paper_identity(fm_qa)
    bundle_id_errs: list[str] = []
    for (name_a, id_a), (name_b, id_b) in (
        (("brief", raw_id_brief), ("notes", raw_id_notes)),
        (("brief", raw_id_brief), ("advisor_qa", raw_id_qa)),
        (("notes", raw_id_notes), ("advisor_qa", raw_id_qa)),
    ):
        if not identities_match(id_a, id_b):
            bundle_id_errs.append(
                f"Identity mismatch between {name_a} ({dataclasses.asdict(id_a)}) "
                f"and {name_b} ({dataclasses.asdict(id_b)})."
            )
    if bundle_id_errs:
        _emit_validation_failure(
            {"bundle_identity": bundle_id_errs},
            reason="Pre-write bundle identity validation failed; the three files do not belong to the same paper.",
        )

    if getattr(args, "zotero_uri", None) and not str(args.zotero_uri).startswith(("zotero://", "http://", "https://")):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-uri' must start with 'zotero://' or 'http(s)://', got {args.zotero_uri!r}."]}
        )
    if getattr(args, "zotero_pdf_uri", None) and not str(args.zotero_pdf_uri).startswith(("zotero://", "http://", "https://")):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-pdf-uri' must start with 'zotero://' or 'http(s)://', got {args.zotero_pdf_uri!r}."]}
        )
    if getattr(args, "zotero_key", None) and not normalize_zotero_key(args.zotero_key):
        _emit_validation_failure(
            {"cli": [f"Flag '--zotero-key' must be an 8-char Zotero key, got {args.zotero_key!r}."]}
        )
    if getattr(args, "pdf_key", None) and not normalize_zotero_key(args.pdf_key):
        _emit_validation_failure(
            {"cli": [f"Flag '--pdf-key' must be an 8-char Zotero PDF key, got {args.pdf_key!r}."]}
        )

    incoming_id = merge_identities(
        [
            extract_paper_identity(
                fm_brief,
                cli_doi=args.doi,
                cli_arxiv_id=args.arxiv_id,
                cli_zotero_key=getattr(args, "zotero_key", None),
                cli_pdf_key=getattr(args, "pdf_key", None),
            ),
            extract_paper_identity(
                fm_notes,
                cli_doi=args.doi,
                cli_arxiv_id=args.arxiv_id,
                cli_zotero_key=getattr(args, "zotero_key", None),
                cli_pdf_key=getattr(args, "pdf_key", None),
            ),
            extract_paper_identity(
                fm_qa,
                cli_doi=args.doi,
                cli_arxiv_id=args.arxiv_id,
                cli_zotero_key=getattr(args, "zotero_key", None),
                cli_pdf_key=getattr(args, "pdf_key", None),
            ),
        ]
    )

    cli_norm_doi = normalize_doi(args.doi) if args.doi else ""
    if args.doi and not cli_norm_doi:
        _emit_validation_failure({"cli": [f"Flag '--doi' has invalid DOI format: {args.doi!r}."]})
    cli_ax_base, cli_ax_raw = normalize_arxiv(args.arxiv_id) if args.arxiv_id else ("", "")
    if args.arxiv_id and not cli_ax_base:
        _emit_validation_failure({"cli": [f"Flag '--arxiv-id' has invalid arXiv ID format: {args.arxiv_id!r}."]})

    requested_stem = _derive_requested_stem(args.stem, [fm_brief, fm_notes, fm_qa], args.year)
    domain_raw = args.domain or fm_brief.get("domain") or fm_notes.get("domain")
    existing_z_hit = (
        find_existing_paper_dir_by_zotero_key(notes_root, incoming_id.zotero_key)
        if incoming_id.zotero_key
        else None
    )
    if existing_z_hit is not None:
        paper_dir, final_stem = existing_z_hit
        is_same_paper = True
        disambig_from = None
    else:
        target_base = resolve_target_notes_base(notes_root, str(domain_raw or ""), material_type)
        final_stem, is_same_paper, disambig_from = resolve_paper_stem(
            target_base, requested_stem, incoming_id
        )
        paper_dir = target_base / final_stem

    if is_same_paper and paper_dir.is_dir():
        _, existing_dir_id = inspect_existing_dir_identity(paper_dir)
        if existing_dir_id is not None:
            incoming_id = merge_identities([incoming_id, existing_dir_id])

    raw_bundle_status = next(
        (
            str(x)
            for x in (fm_notes.get("status"), fm_brief.get("status"), fm_qa.get("status"))
            if str(x or "").strip().lower() in {"cited", "dropped"}
        ),
        str(fm_notes.get("status") or fm_brief.get("status") or ""),
    )
    effective_status = resolve_lifecycle_status(
        role="notes",
        raw_status=raw_bundle_status,
        input_scope=str(fm_notes.get("input_scope") or ""),
        paper_dir=paper_dir if is_same_paper else (notes_root / "__nonexistent__"),
        stem=final_stem,
        cli_status=getattr(args, "status", None),
    )

    scalar_updates: dict[str, str] = {"status": effective_status}
    fill_only_fields: set[str] = {"doi", "arxiv_id"}
    if getattr(args, "pdf_file", None) is not None:
        scalar_updates["pdf_file"] = str(args.pdf_file)
    if getattr(args, "zotero_uri", None) is not None:
        scalar_updates["zotero_uri"] = str(args.zotero_uri)
    elif incoming_id.zotero_key:
        scalar_updates["zotero_uri"] = f"zotero://select/library/items/{incoming_id.zotero_key}"
        fill_only_fields.add("zotero_uri")
    if getattr(args, "zotero_pdf_uri", None) is not None:
        scalar_updates["zotero_pdf_uri"] = str(args.zotero_pdf_uri)
    elif incoming_id.pdf_key:
        scalar_updates["zotero_pdf_uri"] = f"zotero://open-pdf/library/items/{incoming_id.pdf_key}"
        fill_only_fields.add("zotero_pdf_uri")
    if incoming_id.zotero_key:
        scalar_updates["zotero_key"] = incoming_id.zotero_key
    if incoming_id.pdf_key:
        scalar_updates["pdf_key"] = incoming_id.pdf_key
    if material_type:
        scalar_updates["material_type"] = material_type
    if getattr(args, "zotero_collection", None) is not None:
        scalar_updates["zotero_collection"] = str(args.zotero_collection)
    if getattr(args, "zotero_sync_status", None) is not None:
        scalar_updates["zotero_sync_status"] = str(args.zotero_sync_status)
    if cli_norm_doi:
        scalar_updates["doi"] = cli_norm_doi
    if cli_ax_raw:
        scalar_updates["arxiv_id"] = cli_ax_raw

    brief_md = _upsert_frontmatter_scalars(
        rewrite_stem_references(brief_md, requested_stem, final_stem),
        scalar_updates,
        only_if_empty=fill_only_fields,
    )
    notes_md = _upsert_frontmatter_scalars(
        rewrite_stem_references(notes_md, requested_stem, final_stem),
        scalar_updates,
        only_if_empty=fill_only_fields,
    )
    qa_md = _upsert_frontmatter_scalars(
        rewrite_stem_references(qa_md, requested_stem, final_stem),
        scalar_updates,
        only_if_empty=fill_only_fields,
    )

    brief_path = paper_dir / f"{final_stem}_Brief.md"
    notes_path = paper_dir / f"{final_stem}_Notes.md"
    qa_path = paper_dir / f"{final_stem}_AdvisorQA.md"

    brief_preserved = write_note_safely(brief_path, brief_md, allow_preserve_user_notes=is_same_paper)
    notes_preserved = write_note_safely(notes_path, notes_md, allow_preserve_user_notes=is_same_paper)
    qa_preserved = write_note_safely(qa_path, qa_md, allow_preserve_user_notes=is_same_paper)

    moc_info = None
    if domain_raw and not args.no_moc:
        domain_clean = strip_wikilink(str(domain_raw))
        if domain_clean:
            moc_path, moc_action, cleared_count = update_domain_moc(
                vault_path=vault_path,
                folders=folders,
                domain_name=domain_clean,
                year=str(fm_brief.get("year") or args.year or "-"),
                stem=final_stem,
                paper_dir=paper_dir,
                summary=args.moc_summary
                or str(fm_brief.get("short_title") or fm_brief.get("title") or ""),
                reviewer_decision=str(fm_notes.get("reviewer_decision") or ""),
                status=effective_status,
                identity=incoming_id,
                material_type=material_type,
                summary_is_explicit=bool(args.moc_summary and args.moc_summary.strip()),
            )
            moc_info = {
                "path": str(moc_path),
                "action": moc_action,
                "cleared_candidates": cleared_count,
            }

    print(
        json.dumps(
            {
                "status": "ok",
                "effective_status": effective_status,
                "stem": final_stem,
                "disambiguated_from": disambig_from,
                "identity": dataclasses.asdict(incoming_id),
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
                "warnings": {},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def resolve_qa_note_path(notes_root: Path, note_ref: str, vault_root: Path | None = None) -> Path:
    """Resolve an AdvisorQA note path strictly inside `vault_root` (blocks path traversal)."""
    boundary = (vault_root or notes_root).expanduser().resolve()
    ref_path = Path(note_ref).expanduser()
    if ref_path.is_absolute():
        resolved = ref_path.resolve()
        if not resolved.is_relative_to(boundary):
            raise ValidationError(
                f"Path traversal blocked: --note {note_ref!r} resolves outside vault root ({boundary})."
            )
        return resolved

    if ".." in ref_path.parts or "/" in note_ref or "\\" in note_ref:
        resolved_rel = (notes_root / ref_path).resolve()
        if not resolved_rel.is_relative_to(boundary):
            raise ValidationError(
                f"Path traversal blocked: --note {note_ref!r} resolves outside vault root ({boundary})."
            )
        return resolved_rel

    stem = ref_path.stem if ref_path.suffix == ".md" else note_ref
    clean_stem = re.sub(r"_(Brief|Notes|AdvisorQA|Fulltext|Translation)$", "", stem)

    candidates = [
        notes_root / clean_stem / f"{clean_stem}_AdvisorQA.md",
        notes_root / f"{stem}.md",
    ]
    for cand in candidates:
        resolved = cand.resolve()
        if not resolved.is_relative_to(boundary):
            raise ValidationError(
                f"Path traversal blocked: --note {note_ref!r} resolves outside vault root ({boundary})."
            )
        if cand.exists():
            return resolved
    if notes_root.exists():
        found = next(notes_root.rglob(f"{clean_stem}_AdvisorQA.md"), None)
        if found:
            found_resolved = found.resolve()
            if found_resolved.is_relative_to(boundary):
                return found_resolved
    first_resolved = candidates[0].resolve()
    if not first_resolved.is_relative_to(boundary):
        raise ValidationError(
            f"Path traversal blocked: --note {note_ref!r} resolves outside vault root ({boundary})."
        )
    return first_resolved


def cmd_save_candidates(args: argparse.Namespace) -> None:
    """Append verified literature-scouting candidates into Domains/<Domain>.md (Option A)."""
    vault_path, folders = load_config(args.vault)
    domains_dir = vault_path / folders["ai_domains"]

    raw_json = Path(args.input_json).expanduser().read_text(encoding="utf-8-sig")
    data = json.loads(raw_json)
    items = data.get("papers") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        _emit_validation_failure(
            {"candidates": ["Input JSON must contain a non-empty list of candidate papers."]},
            reason="Pre-write candidate verification failed; no files were written.",
        )

    # Pre-write anti-hallucination gate: every candidate MUST have title + (doi or arxiv_id or verified url)
    validation_errors: list[str] = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            validation_errors.append(f"Item #{idx} must be a JSON object.")
            continue
        title = str(item.get("title") or "").strip()
        doi = normalize_doi(item.get("doi"))
        ax_base, _ = normalize_arxiv(item.get("arxiv_id") or item.get("doi") or item.get("url"))
        url = str(item.get("url") or "").strip()
        if not title:
            validation_errors.append(f"Item #{idx}: missing required 'title'.")
        if not (doi or ax_base or url.startswith(("http://", "https://"))):
            validation_errors.append(
                f"Item #{idx} ({title!r}): unverified candidate must have a real DOI, arXiv ID, or http(s) URL."
            )
    if validation_errors:
        _emit_validation_failure(
            {"candidates": validation_errors},
            reason="Pre-write candidate verification failed; no files were written.",
        )

    domains_dir.mkdir(parents=True, exist_ok=True)
    domain_clean = strip_wikilink(args.domain)
    safe_domain = sanitize_slug(domain_clean)
    moc_path = domains_dir / f"{safe_domain}.md"

    if not moc_path.exists():
        content = f"""---
title: {_yaml_quote(f"{domain_clean} MOC")}
type: "domain-moc"
tags:
  - domain-moc
  - ai-reading
---

# {domain_clean} · 领域知识地图（Domain MOC）

> [!info] 领域一句话定位
> 由「科研-现在就出发」自动建立的领域演进地图，包含已读论文演进表与待读候选队列。

## 核心论文演进表（科研-现在就出发 自动维护）

| 年份 | 论文文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{MOC_TABLE_MARKER}

## 待读候选文献队列（科研-现在就出发 自动维护）

| 顺位 | 年份 | 文献与核验链接 | 身份ID (DOI/arXiv) | 检索视角 | 证据级 | 作者主张（基于摘要） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{CANDIDATE_TABLE_MARKER}

---

{USER_MARKER}
## 我对这个领域的阶段性理解（手写保护区）

- 目前观察到的核心痛点：
- 潜在可切入的研究空白（Research Gap）：
"""
        moc_path.write_text(content, encoding="utf-8")
        moc_action = "created"
    else:
        moc_action = "updated"

    existing = moc_path.read_text(encoding="utf-8-sig")
    if CANDIDATE_TABLE_MARKER not in existing:
        candidate_section = (
            "\n\n## 待读候选文献队列（科研-现在就出发 自动维护）\n\n"
            "| 顺位 | 年份 | 文献与核验链接 | 身份ID (DOI/arXiv) | 检索视角 | 证据级 | 作者主张（基于摘要） |\n"
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
            f"{CANDIDATE_TABLE_MARKER}\n"
        )
        if USER_MARKER in existing:
            before, after = existing.split(USER_MARKER, 1)
            existing = f"{before.rstrip()}{candidate_section}\n---\n\n{USER_MARKER}{after}"
        else:
            existing = f"{existing.rstrip()}{candidate_section}"

    existing_lower = existing.lower()
    existing_norm_titles: set[str] = set()
    for line in existing.splitlines():
        if line.startswith("|"):
            m_link = re.search(r"\[([^\]]+)\]\(https?://", line)
            if m_link:
                existing_norm_titles.add(normalize_title(m_link.group(1)))

    added_rows: list[str] = []
    skipped = 0
    for idx, item in enumerate(items, start=1):
        title = str(item["title"]).strip().replace("|", "\\|").replace("\n", " ")
        doi = normalize_doi(item.get("doi"))
        ax_base, ax_raw = normalize_arxiv(item.get("arxiv_id") or item.get("url"))
        norm_t = normalize_title(title)

        # Deduplicate against existing MOC content
        if (doi and doi in existing_lower) or (ax_base and ax_base in existing_lower) or (norm_t and norm_t in existing_norm_titles):
            skipped += 1
            continue

        year = str(item.get("year") or "-")
        url = str(item.get("url") or "").strip() or (f"https://doi.org/{doi}" if doi else f"https://arxiv.org/abs/{ax_base}")
        id_cell = f"`doi:{doi}`" if doi else (f"`arXiv:{ax_raw or ax_base}`" if ax_base else "-")
        priority = str(item.get("reading_order") or f"#{idx}")
        angles = item.get("angles") or ([item.get("angle")] if item.get("angle") else [])
        angle_cell = " / ".join(str(a) for a in angles if a) or str(item.get("role") or "主线检索")
        ev_cell = str(item.get("evidence_level") or ("L2 (abstract)" if item.get("abstract") else "L3 (metadata-only)"))
        claim = str(item.get("claim_summary") or item.get("one_line_claim") or "").strip()
        if not claim:
            raw_abs = str(item.get("abstract") or "").strip()
            claim = (raw_abs[:120] + "…") if len(raw_abs) > 120 else (raw_abs or "仅元数据（L3），待查摘要/全文")
        claim = claim.replace("|", "\\|").replace("\n", " ")

        row = f"| {priority} | {year} | [{title}]({url}) | {id_cell} | {angle_cell} | {ev_cell} | {claim} |"
        added_rows.append(row)
        if doi:
            existing_lower += f" {doi}"
        if ax_base:
            existing_lower += f" {ax_base}"
        if norm_t:
            existing_norm_titles.add(norm_t)

    if added_rows:
        insertion = "\n".join(added_rows) + f"\n{CANDIDATE_TABLE_MARKER}"
        updated = existing.replace(CANDIDATE_TABLE_MARKER, insertion, 1)
        moc_path.write_text(updated, encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "ok",
                "moc_path": str(moc_path),
                "action": moc_action if added_rows else "unchanged",
                "added_count": len(added_rows),
                "skipped_duplicates": skipped,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_list_domain(args: argparse.Namespace) -> None:
    """List all read paper bundles belonging to a domain (with academic vs engineering evidence isolation)."""
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    target_domain = sanitize_slug(strip_wikilink(args.domain)).lower()
    raw_domain_low = strip_wikilink(args.domain).lower()
    mat_filter = (getattr(args, "material_type", None) or "").strip()
    academic_only = bool(getattr(args, "academic_only", False))

    papers: dict[str, dict[str, Any]] = {}
    if notes_root.exists():
        for md_path in sorted(notes_root.rglob("*.md")):
            try:
                fm = parse_frontmatter_strict(md_path.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            doc_domain = strip_wikilink(str(fm.get("domain") or ""))
            sec_domains = [strip_wikilink(str(d)) for d in (fm.get("secondary_domains") or []) if str(d).strip()]
            all_doms = [doc_domain] + sec_domains
            if not any(
                d and (d.lower() == raw_domain_low or sanitize_slug(d).lower() == target_domain)
                for d in all_doms
            ):
                continue
            stem = str(fm.get("paper_id") or md_path.parent.name)
            entry = papers.setdefault(
                stem,
                {
                    "stem": stem,
                    "title": "",
                    "year": fm.get("year") or 0,
                    "zotero_key": "",
                    "pdf_key": "",
                    "doi": "",
                    "arxiv_id": "",
                    "material_type": "",
                    "counted_as_academic_evidence": None,
                    "is_secondary_domain": doc_domain.lower() != raw_domain_low and sanitize_slug(doc_domain).lower() != target_domain,
                    "input_scope": "",
                    "reviewer_decision": "",
                    "files": {},
                },
            )
            role = str(fm.get("doc_role") or "")
            if role in ALL_ROLE_SUFFIX:
                entry["files"][role] = str(md_path)
            if not entry["title"] or role in ("brief", "notes"):
                entry["title"] = str(fm.get("title") or entry["title"])
            zk = normalize_zotero_key(fm.get("zotero_key")) or normalize_zotero_key(fm.get("zotero_uri"))
            if zk and not entry["zotero_key"]:
                entry["zotero_key"] = zk
            pk = normalize_zotero_key(fm.get("pdf_key")) or normalize_zotero_key(fm.get("zotero_pdf_uri"))
            if pk and not entry["pdf_key"]:
                entry["pdf_key"] = pk
            if fm.get("doi"):
                entry["doi"] = str(fm["doi"])
            if fm.get("arxiv_id"):
                entry["arxiv_id"] = str(fm["arxiv_id"])
            if fm.get("material_type"):
                entry["material_type"] = str(fm["material_type"])
            if isinstance(fm.get("counted_as_academic_evidence"), bool):
                entry["counted_as_academic_evidence"] = fm["counted_as_academic_evidence"]
            if fm.get("input_scope"):
                entry["input_scope"] = str(fm["input_scope"])
            if fm.get("reviewer_decision"):
                entry["reviewer_decision"] = str(fm["reviewer_decision"])

    for entry in papers.values():
        if not entry["material_type"]:
            entry["material_type"] = "academic-paper"
        if entry["counted_as_academic_evidence"] is None:
            entry["counted_as_academic_evidence"] = entry["material_type"] == "academic-paper"

    all_ordered = sorted(papers.values(), key=lambda x: (int(x.get("year") or 0), x["stem"]), reverse=True)
    academic_cnt = sum(1 for p in all_ordered if p["material_type"] == "academic-paper")
    pending_cnt = sum(1 for p in all_ordered if p["material_type"] == "pending-fulltext")
    eng_cnt = sum(1 for p in all_ordered if p["material_type"] == "engineering-doc")

    ordered = all_ordered
    if academic_only:
        ordered = [p for p in ordered if p["counted_as_academic_evidence"]]
    elif mat_filter:
        ordered = [p for p in ordered if p["material_type"] == mat_filter]

    moc_path = vault_path / folders["ai_domains"] / f"{sanitize_slug(strip_wikilink(args.domain))}.md"
    print(
        json.dumps(
            {
                "status": "ok",
                "domain": strip_wikilink(args.domain),
                "moc_exists": moc_path.exists(),
                "moc_path": str(moc_path),
                "paper_count": len(ordered),
                "evidence_breakdown": {
                    "academic_paper": academic_cnt,
                    "pending_fulltext": pending_cnt,
                    "engineering_doc": eng_cnt,
                },
                "papers": ordered,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_append_sparring(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    try:
        target = resolve_qa_note_path(notes_root, args.note, vault_root=vault_path)
    except ValidationError as exc:
        _emit_validation_failure({"append_sparring": [str(exc)]}, reason=str(exc))

    if not target.exists():
        raise SystemExit(f"Error: AdvisorQA note not found: {target}")

    recap = read_input_text(args.content_file).strip()
    today = dt.date.today().isoformat()
    block = f"\n\n### 模拟导师过招复盘（{today} · {args.persona}）\n\n{recap}\n"

    existing = target.read_text(encoding="utf-8-sig")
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
        "baseline-spec": folders["idea_sparks"],
        "question": folders["idea_questions"],
        "inbox": folders["idea_inbox"],
    }
    target_dir = vault_path / bucket_map[args.kind]
    today = dt.date.today().isoformat()
    body = read_input_text(args.content_file).strip()

    if body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"idea": [str(exc)]})
        final_content = body + "\n"
    else:
        inspired_yaml = ""
        if args.inspired_by:
            items = "\n".join(f"  - {_yaml_quote(f'[[{strip_wikilink(p)}]]')}" for p in args.inspired_by)
            inspired_yaml = f"inspired_by:\n{items}\n"
        domain_line = f"domain: {_yaml_quote(f'[[{strip_wikilink(args.domain)}]]')}\n" if args.domain else ""
        paradigm_val = (args.data_paradigm or "").strip()
        if not paradigm_val and args.kind == "baseline-spec":
            m_par = re.search(r"\b(Type-[ABC])\b", body)
            paradigm_val = m_par.group(1) if m_par else "Type-B"
        paradigm_line = f"data_paradigm: {_yaml_quote(paradigm_val)}\n" if paradigm_val else ""
        status_map = {"question": "open", "baseline-spec": "l0-spec"}
        status_default = status_map.get(args.kind, "seed")
        scratchpad = ""
        if args.kind == "baseline-spec" and USER_MARKER not in body:
            scratchpad = (
                f"\n\n---\n\n{USER_MARKER}\n"
                "## 导师反馈与仿真记录备注（手写保护区）\n\n- \n"
            )
        final_content = (
            f"---\n"
            f"title: {_yaml_quote(args.title)}\n"
            f"idea_type: {_yaml_quote(args.kind)}\n"
            f"{paradigm_line}"
            f"status: {_yaml_quote(status_default)}\n"
            f"{domain_line}"
            f"{inspired_yaml}"
            f"created: {today}\n"
            f"tags:\n"
            f"  - my-idea\n"
            f"  - {args.kind}\n"
            f"---\n\n"
            f"# {args.title}\n\n"
            f"{body}{scratchpad}\n"
        )

    if not getattr(args, "no_style_lint", False) and args.kind == "baseline-spec":
        style_errs = validate_markdown_style_and_structure(final_content, role="baseline-spec")
        if style_errs:
            _emit_validation_failure(
                {args.kind: style_errs},
                reason="Pre-write style/structure validation failed; no files were written.",
            )

    target_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize_slug(f"{today}-{args.slug or args.title}")
    target_path = next_unique_path(target_dir, stem)
    target_path.write_text(final_content, encoding="utf-8")
    print(json.dumps({"status": "ok", "kind": args.kind, "idea_path": str(target_path)}, ensure_ascii=False, indent=2))


def _append_seen_in_frontmatter(md_text: str, paper_clean: str) -> str:
    """Insert a new `seen_in` wikilink entry into YAML frontmatter without duplicating keys."""
    if not paper_clean:
        return md_text
    normalized = md_text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return md_text
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        return md_text
    fm_block = normalized[4:end_idx]
    rest = normalized[end_idx:]
    target_link = f"[[{paper_clean}]]"
    entry_line = f"  - {_yaml_quote(target_link)}"
    if target_link in fm_block:
        return md_text

    # 1. Inline list form: `seen_in: []` or `seen_in: ["[[PaperA]]", ...]`
    m_inline = re.search(r"^seen_in:[ \t]*(\[[^\n]*\])[ \t]*$", fm_block, flags=re.MULTILINE)
    if m_inline:
        try:
            existing_items = _parse_yaml_scalar(m_inline.group(1), 1)
        except ValidationError:
            existing_items = None
        if isinstance(existing_items, list):
            if any(strip_wikilink(str(item)) == paper_clean for item in existing_items):
                return md_text
            block_lines = ["seen_in:"] + [f"  - {_yaml_quote(item)}" for item in existing_items] + [entry_line]
            fm_block = fm_block[: m_inline.start()] + "\n".join(block_lines) + fm_block[m_inline.end() :]
            return f"---\n{fm_block}{rest}"

    # 2. Block list or bare key form: `seen_in:` followed by optional `- ...` items
    m_block = re.search(r"^seen_in:[ \t]*(?:\n[ \t]*-[ \t]+.*)*", fm_block, flags=re.MULTILINE)
    if m_block and re.match(r"^seen_in:[ \t]*(?:$|\n)", m_block.group(0)):
        fm_block = fm_block[: m_block.end()] + f"\n{entry_line}" + fm_block[m_block.end() :]
        return f"---\n{fm_block}{rest}"

    # 3. Single scalar form: `seen_in: "[[PaperA]]"`
    m_scalar = re.search(r"^seen_in:[ \t]+(.+)$", fm_block, flags=re.MULTILINE)
    if m_scalar:
        try:
            existing_val = _parse_yaml_scalar(m_scalar.group(1), 1)
        except ValidationError:
            existing_val = m_scalar.group(1).strip().strip('"').strip("'")
        items_out: list[str] = ["seen_in:"]
        if existing_val is not None and str(existing_val).strip():
            if strip_wikilink(str(existing_val)) == paper_clean:
                return md_text
            items_out.append(f"  - {_yaml_quote(existing_val)}")
        items_out.append(entry_line)
        fm_block = fm_block[: m_scalar.start()] + "\n".join(items_out) + fm_block[m_scalar.end() :]
        return f"---\n{fm_block}{rest}"

    # 4. No `seen_in` key yet
    fm_block = fm_block.rstrip() + f"\nseen_in:\n{entry_line}"
    return f"---\n{fm_block}{rest}"


def cmd_save_concept(args: argparse.Namespace) -> None:
    """Create, update, or incrementally enrich a ScholarPhi-style Obsidian Hover Concept Card."""
    vault_path, folders = load_config(args.vault)
    concepts_dir = vault_path / folders["ai_concepts"]
    stem = sanitize_slug(args.slug or args.name)
    target_path = concepts_dir / f"{stem}.md"
    body = read_input_text(args.content_file).strip()
    today = dt.date.today().isoformat()

    if body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"concept": [str(exc)]})

    paper_clean = strip_wikilink(args.from_paper) if args.from_paper else ""

    if target_path.exists() and not args.overwrite:
        existing = target_path.read_text(encoding="utf-8-sig")
        if paper_clean and f"[[{paper_clean}]]" in existing:
            action = "already_linked"
        else:
            if not getattr(args, "no_style_lint", False):
                s_errs = validate_markdown_style_and_structure(body, role=None)
                if s_errs:
                    _emit_validation_failure(
                        {"concept": s_errs},
                        reason="Pre-write style/structure validation failed; no files were written.",
                    )
            updated = _append_seen_in_frontmatter(existing, paper_clean) if paper_clean else existing
            paper_ref = f"[[{paper_clean}]]" if paper_clean else ""
            addition = f"\n\n### 补充语境（{today}{(' · ' + paper_ref) if paper_ref else ''}）\n\n{body}\n"
            if USER_MARKER in updated:
                before_u, after_u = updated.split(USER_MARKER, 1)
                updated = f"{before_u.rstrip()}{addition}\n---\n\n{USER_MARKER}{after_u}"
            else:
                updated = updated.rstrip() + addition
            if updated.startswith("---\n"):
                try:
                    parse_frontmatter_strict(updated)
                except ValidationError as exc:
                    _emit_validation_failure({"concept": [str(exc)]})
            concepts_dir.mkdir(parents=True, exist_ok=True)
            target_path.write_text(updated, encoding="utf-8")
            action = "appended"
    else:
        if body.startswith("---"):
            final_content = body + "\n"
        else:
            aliases_list: list[str] = []
            for cand_alias in [args.name] + list(args.aliases or []):
                cleaned_a = str(cand_alias).strip()
                if cleaned_a and cleaned_a != stem and cleaned_a not in aliases_list:
                    aliases_list.append(cleaned_a)
            aliases_yaml = "aliases: []\n"
            if aliases_list:
                items = "\n".join(f"  - {_yaml_quote(a)}" for a in aliases_list)
                aliases_yaml = f"aliases:\n{items}\n"

            domain_line = f"domain: {_yaml_quote(f'[[{strip_wikilink(args.domain)}]]')}\n" if args.domain else 'domain: ""\n'
            from_line = f"seen_in:\n  - {_yaml_quote(f'[[{paper_clean}]]')}\n" if paper_clean else "seen_in: []\n"
            body_clean = re.sub(rf"^#\s+{re.escape(args.name)}\s*\n+", "", body).strip()
            user_tail = (
                ""
                if USER_MARKER in body_clean
                else f"\n\n---\n\n{USER_MARKER}\n## 我的理解与补充例子（手写保护区）\n\n- \n"
            )
            final_content = (
                f"---\n"
                f"title: {_yaml_quote(args.name)}\n"
                f'type: "concept"\n'
                f"{aliases_yaml}"
                f"prior_background: {_yaml_quote(args.prior_background or '')}\n"
                f"{domain_line}"
                f"{from_line}"
                f"created: {today}\n"
                f"tags:\n"
                f"  - concept\n"
                f"  - ai-reading\n"
                f"---\n\n"
                f"# {args.name}\n\n"
                f"{body_clean}"
                f"{user_tail}"
            )
        if not getattr(args, "no_style_lint", False):
            s_errs = validate_markdown_style_and_structure(final_content, role="concept")
            if s_errs:
                _emit_validation_failure(
                    {"concept": s_errs},
                    reason="Pre-write style/structure validation failed; no files were written.",
                )
        concepts_dir.mkdir(parents=True, exist_ok=True)
        if args.overwrite and target_path.exists():
            write_note_safely(target_path, final_content, allow_preserve_user_notes=True)
            action = "updated"
        else:
            target_path.write_text(final_content, encoding="utf-8")
            action = "created"

    print(
        json.dumps(
            {"status": "ok", "concept_path": str(target_path), "stem": stem, "action": action},
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_memory(args: argparse.Namespace) -> None:
    """Read or safely update 00_Dashboard/Research_Memory.md (preserving human notes)."""
    vault_path, folders = load_config(args.vault)
    mem_path = vault_path / folders["dashboard"] / "Research_Memory.md"

    if args.action == "show":
        if not mem_path.exists():
            print(
                json.dumps(
                    {
                        "status": "ok",
                        "exists": False,
                        "is_active": False,
                        "cross_disciplinary_active": False,
                        "prior_background": "",
                        "target_field": "",
                        "memory_path": str(mem_path),
                        "content": "",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        content = mem_path.read_text(encoding="utf-8-sig")
        is_active = True
        prior_bg = ""
        target_f = ""
        try:
            fm = parse_frontmatter_strict(content)
            if str(fm.get("status") or "").lower() == "template":
                is_active = False
            prior_bg = str(fm.get("prior_background") or "").strip()
            target_f = str(fm.get("target_field") or "").strip()
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "status": "ok",
                    "exists": True,
                    "is_active": is_active,
                    "cross_disciplinary_active": bool(prior_bg),
                    "prior_background": prior_bg,
                    "target_field": target_f,
                    "memory_path": str(mem_path),
                    "content": content,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    body = read_input_text(args.content_file).strip()
    if body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"research_memory": [str(exc)]})
        final_content = body + "\n"
    else:
        final_content = (
            "---\n"
            'title: "我的课题主线与约束记忆（Research Memory）"\n'
            'type: "research-memory"\n'
            f"prior_background: {_yaml_quote(args.prior_background or '')}\n"
            f"target_field: {_yaml_quote(args.target_field or '')}\n"
            'status: "active"\n'
            "tags:\n"
            "  - dashboard\n"
            "  - research-memory\n"
            "---\n\n"
            "# 我的课题主线与约束记忆（Research Memory）\n\n"
            f"{body}\n\n"
            "---\n\n"
            f"{USER_MARKER}\n"
            "## 随手补充备注（手写保护区）\n\n- \n"
        )

    preserved = write_note_safely(mem_path, final_content, allow_preserve_user_notes=True)
    print(
        json.dumps(
            {
                "status": "ok",
                "action": "updated",
                "memory_path": str(mem_path),
                "prior_background": args.prior_background or "",
                "preserved_user_notes": preserved,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_save_daily(args: argparse.Namespace) -> None:
    """Save a topic-focused daily research log as `03_Daily_Logs/YYYY-MM-DD 主题.md`."""
    vault_path, folders = load_config(args.vault)
    daily_dir = vault_path / folders["daily_logs"]
    log_date = (args.date or dt.date.today().isoformat()).strip()
    try:
        dt.date.fromisoformat(log_date)
    except ValueError:
        _emit_validation_failure({"daily_log": [f"Invalid --date {log_date!r}; expected YYYY-MM-DD."]})

    clean_theme = re.sub(r"^\d{4}-\d{2}-\d{2}\s*", "", args.theme.strip()).strip()
    if not clean_theme:
        _emit_validation_failure({"daily_log": ["--theme must not be empty."]})

    heading_title = f"{log_date} {clean_theme}"
    body = read_input_text(args.content_file).strip()

    if body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"daily_log": [str(exc)]})
        final_content = body + "\n"
    else:
        dom_line = f"domain: {_yaml_quote(f'[[{strip_wikilink(args.domain)}]]')}\n" if args.domain else 'domain: ""\n'
        papers_yaml = "related_papers: []\n"
        if args.related_papers:
            items = "\n".join(f"  - {_yaml_quote(f'[[{strip_wikilink(p)}]]')}" for p in args.related_papers)
            papers_yaml = f"related_papers:\n{items}\n"
        ideas_yaml = "related_ideas: []\n"
        if args.related_ideas:
            items = "\n".join(f"  - {_yaml_quote(f'[[{strip_wikilink(i)}]]')}" for i in args.related_ideas)
            ideas_yaml = f"related_ideas:\n{items}\n"

        # Strip duplicate H1 if caller already included `# YYYY-MM-DD ...`
        body_clean = re.sub(rf"^#\s+{re.escape(heading_title)}\s*\n+", "", body).strip()
        user_tail = "" if USER_MARKER in body_clean else f"\n\n---\n\n{USER_MARKER}\n## 个人随手备注（手写保护区）\n\n- \n"
        final_content = (
            "---\n"
            f"title: {_yaml_quote(heading_title)}\n"
            'log_type: "daily"\n'
            f"date: {log_date}\n"
            f"project: {_yaml_quote(args.project or '')}\n"
            f"{dom_line}"
            f"{papers_yaml}"
            f"{ideas_yaml}"
            "tags:\n"
            "  - daily-log\n"
            "---\n\n"
            f"# {heading_title}\n\n"
            f"{body_clean}"
            f"{user_tail}"
        )

    if not getattr(args, "no_style_lint", False):
        s_errs = validate_markdown_style_and_structure(final_content, role="daily")
        if s_errs:
            _emit_validation_failure(
                {"daily_log": s_errs},
                reason="Pre-write style/structure validation failed; no files were written.",
            )

    daily_dir.mkdir(parents=True, exist_ok=True)
    base_name = sanitize_human_filename(heading_title)
    if args.overwrite:
        target_path = daily_dir / f"{base_name}.md"
        preserved = write_note_safely(target_path, final_content, allow_preserve_user_notes=True)
    else:
        target_path = next_unique_path(daily_dir, base_name)
        target_path.write_text(final_content, encoding="utf-8")
        preserved = False

    print(
        json.dumps(
            {
                "status": "ok",
                "daily_log_path": str(target_path),
                "date": log_date,
                "theme": clean_theme,
                "preserved_user_notes": preserved,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_save_weekly(args: argparse.Namespace) -> None:
    """Save a weekly review & advisor report draft into `03_Daily_Logs/YYYY-Wxx ...`."""
    vault_path, folders = load_config(args.vault)
    daily_dir = vault_path / folders["daily_logs"]
    today = dt.date.today()
    iso_y, iso_w, _ = today.isocalendar()
    week_id = (args.week or f"{iso_y}-W{iso_w:02d}").strip()
    if not re.match(r"^\d{4}-W\d{2}$", week_id):
        _emit_validation_failure({"weekly_review": [f"Invalid --week {week_id!r}; expected YYYY-Wxx (e.g. 2026-W49)."]})

    clean_title = re.sub(r"^\d{4}-W\d{2}\s*", "", args.title.strip()).strip() or "周复盘与周报草稿"
    heading_title = f"{week_id} {clean_title}"
    body = read_input_text(args.content_file).strip()

    if body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"weekly_review": [str(exc)]})
        final_content = body + "\n"
    else:
        body_clean = re.sub(rf"^#\s+{re.escape(heading_title)}\s*\n+", "", body).strip()
        user_tail = "" if USER_MARKER in body_clean else f"\n\n---\n\n{USER_MARKER}\n## 导师反馈与下周调整（手写保护区）\n\n- \n"
        final_content = (
            "---\n"
            f"title: {_yaml_quote(heading_title)}\n"
            'log_type: "weekly"\n'
            f"week: {_yaml_quote(week_id)}\n"
            f"date: {today.isoformat()}\n"
            "tags:\n"
            "  - weekly-review\n"
            "  - daily-log\n"
            "---\n\n"
            f"# {heading_title}\n\n"
            f"{body_clean}"
            f"{user_tail}"
        )

    if not getattr(args, "no_style_lint", False):
        s_errs = validate_markdown_style_and_structure(final_content, role="weekly")
        if s_errs:
            _emit_validation_failure(
                {"weekly_review": s_errs},
                reason="Pre-write style/structure validation failed; no files were written.",
            )

    daily_dir.mkdir(parents=True, exist_ok=True)
    base_name = sanitize_human_filename(heading_title)
    if args.overwrite:
        target_path = daily_dir / f"{base_name}.md"
        preserved = write_note_safely(target_path, final_content, allow_preserve_user_notes=True)
    else:
        target_path = next_unique_path(daily_dir, base_name)
        target_path.write_text(final_content, encoding="utf-8")
        preserved = False

    print(
        json.dumps(
            {
                "status": "ok",
                "weekly_path": str(target_path),
                "week": week_id,
                "preserved_user_notes": preserved,
                "chat_announcement_required": True,
                "reminder": "请务必在对话框中明确告知用户：本周复盘已保存至上述路径，并简要列出本周推进摘要与待拍板事项。",
            },
            ensure_ascii=False,
            indent=2,
        )
    )


ATTACHMENT_EXTS = frozenset({".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".pdf", ".csv", ".bib"})
EMBED_MEDIA_EXTS = frozenset({".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".pdf"})


def _parse_iso_date_or_none(raw: Any) -> dt.date | None:
    if isinstance(raw, dt.date) and not isinstance(raw, dt.datetime):
        return raw
    text = str(raw or "").strip()
    if len(text) >= 10:
        try:
            return dt.date.fromisoformat(text[:10])
        except ValueError:
            return None
    return None


def _alpha_suffix(index: int) -> str:
    """Convert 1-based citekey collision index to lowercase letters: 1->'b', 25->'z', 26->'aa', 27->'ab', ..."""
    chars: list[str] = []
    n = index
    while True:
        chars.append(chr(ord("a") + (n % 26)))
        n = n // 26 - 1
        if n < 0:
            break
    return "".join(reversed(chars))


def _strip_code_spans(md_text: str) -> str:
    """Remove fenced code blocks and inline code before scanning wikilinks."""
    no_fenced = re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]+`", "", no_fenced)


def cmd_vault_status(args: argparse.Namespace) -> None:
    """Read-only weekly review inventory & vault health lint (never modifies any file)."""
    vault_path, folders = load_config(args.vault)
    today = dt.date.today()
    cutoff = today - dt.timedelta(days=max(1, args.days))
    stale_cutoff = today - dt.timedelta(days=14)

    # 1. Research Memory status
    mem_path = vault_path / folders["dashboard"] / "Research_Memory.md"
    mem_exists = mem_path.exists()
    mem_active = False
    if mem_exists:
        mem_txt = mem_path.read_text(encoding="utf-8-sig", errors="ignore")
        mem_active = True
        try:
            fm = parse_frontmatter_strict(mem_txt)
            if str(fm.get("status") or "").lower() == "template":
                mem_active = False
        except Exception:
            pass

    # 2. Recent daily/weekly logs (skip folder guide READMEs)
    daily_dir = vault_path / folders["daily_logs"]
    recent_logs: list[dict[str, Any]] = []
    if daily_dir.exists():
        for p in sorted(daily_dir.glob("*.md"), reverse=True):
            if p.name.upper().startswith("README"):
                continue
            txt = p.read_text(encoding="utf-8-sig", errors="ignore")
            log_date_str = ""
            log_type = "daily"
            try:
                fm = parse_frontmatter_strict(txt)
                if str(fm.get("type") or "") == "folder-guide":
                    continue
                log_date_str = str(fm.get("date") or "")
                log_type = str(fm.get("log_type") or "daily")
            except Exception:
                pass
            if not log_date_str:
                m_d = re.match(r"^(\d{4}-\d{2}-\d{2})", p.stem)
                if m_d:
                    log_date_str = m_d.group(1)
            parsed_log_date = _parse_iso_date_or_none(log_date_str)
            if parsed_log_date is None:
                parsed_log_date = dt.date.fromtimestamp(p.stat().st_mtime)
            if parsed_log_date >= cutoff:
                recent_logs.append(
                    {
                        "name": p.stem,
                        "log_type": log_type,
                        "date": log_date_str,
                        "path": str(p),
                    }
                )

    # 3. Recent read papers
    notes_dir = vault_path / folders["ai_notes"]
    recent_papers: dict[str, dict[str, Any]] = {}
    if notes_dir.exists():
        for p in sorted(notes_dir.rglob("*.md")):
            try:
                fm = parse_frontmatter_strict(p.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            parsed_read_date = _parse_iso_date_or_none(fm.get("date_read"))
            if parsed_read_date is None:
                parsed_read_date = dt.date.fromtimestamp(p.stat().st_mtime)
            if parsed_read_date >= cutoff:
                stem = str(fm.get("paper_id") or p.parent.name)
                entry = recent_papers.setdefault(
                    stem,
                    {"stem": stem, "title": str(fm.get("title") or stem), "domain": str(fm.get("domain") or ""), "roles": []},
                )
                if fm.get("doc_role"):
                    entry["roles"].append(str(fm["doc_role"]))

    # 4. Ideas inventory & stale seeds (> 14 days untouched in seed/open/inbox)
    idea_counts = {"inbox": 0, "sparks": 0, "questions": 0}
    recent_ideas: list[dict[str, str]] = []
    stale_ideas: list[dict[str, str]] = []
    for key, folder_key in [("inbox", "idea_inbox"), ("sparks", "idea_sparks"), ("questions", "idea_questions")]:
        idir = vault_path / folders[folder_key]
        if not idir.exists():
            continue
        for p in sorted(idir.glob("*.md")):
            if p.name.upper().startswith("README"):
                continue
            idea_counts[key] += 1
            created_str = ""
            status_val = ""
            try:
                fm = parse_frontmatter_strict(p.read_text(encoding="utf-8-sig"))
                created_str = str(fm.get("created") or "")
                status_val = str(fm.get("status") or "")
            except Exception:
                pass
            c_date = _parse_iso_date_or_none(created_str)
            if c_date is None:
                c_date = dt.date.fromtimestamp(p.stat().st_mtime)
            if c_date >= cutoff:
                recent_ideas.append({"bucket": key, "name": p.stem, "status": status_val, "path": str(p)})
            elif status_val in {"", "seed", "open"} and c_date <= stale_cutoff:
                stale_ideas.append({"bucket": key, "name": p.stem, "created": c_date.isoformat(), "path": str(p)})

    # 5. Non-destructive Vault Health Lint (broken wikilinks & YAML warnings, excluding 99_Templates)
    templates_dir = (vault_path / folders["templates"]).resolve()
    known_targets: set[str] = set()
    scannable_md: list[Path] = []
    if vault_path.exists():
        for f in vault_path.rglob("*"):
            if not f.is_file() or any(part.startswith(".") for part in f.relative_to(vault_path).parts):
                continue
            ext_low = f.suffix.lower()
            if ext_low in {".md", ".base", ".canvas"}:
                known_targets.add(f.stem.lower())
                known_targets.add(f.name.lower())
                rel_no_ext = f.relative_to(vault_path).with_suffix("").as_posix().lower()
                known_targets.add(rel_no_ext)
                known_targets.add(f.relative_to(vault_path).as_posix().lower())
                if ext_low == ".md" and not f.resolve().is_relative_to(templates_dir):
                    scannable_md.append(f)
            elif ext_low in ATTACHMENT_EXTS:
                known_targets.add(f.name.lower())
                known_targets.add(f.relative_to(vault_path).as_posix().lower())

    broken_links: list[dict[str, str]] = []
    broken_images: list[dict[str, str]] = []
    yaml_warnings: list[dict[str, str]] = []
    style_warnings: list[dict[str, Any]] = []
    zotero_key_folders: dict[str, set[str]] = {}
    wikilink_re = re.compile(r"(!?)\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]+)?\]\]")
    md_img_re = re.compile(r"!\[[^\]]*\]\((?:<([^>]+)>|([^)\s]+))(?:\s+(?:\"[^\"]*\"|'[^']*'))?\)")

    ai_lint_prefixes = tuple(
        p.rstrip("/") + "/"
        for p in (folders["ai_notes"], folders["ai_concepts"], folders["daily_logs"])
    )

    for md_file in sorted(scannable_md):
        raw_txt = md_file.read_text(encoding="utf-8-sig", errors="ignore")
        if raw_txt.startswith("---\n"):
            try:
                fm_a = parse_frontmatter_strict(raw_txt)
                aliases_val = fm_a.get("aliases")
                if isinstance(aliases_val, list):
                    for al in aliases_val:
                        if str(al).strip():
                            known_targets.add(str(al).strip().lower())
                elif isinstance(aliases_val, str) and aliases_val.strip():
                    known_targets.add(aliases_val.strip().lower())
            except ValidationError:
                pass

    for md_file in sorted(scannable_md):
        raw_txt = md_file.read_text(encoding="utf-8-sig", errors="ignore")
        rel_str = md_file.relative_to(vault_path).as_posix()
        fm_cur: dict[str, Any] = {}
        if raw_txt.startswith("---\n"):
            try:
                fm_cur = parse_frontmatter_strict(raw_txt)
            except ValidationError as exc:
                yaml_warnings.append({"file": rel_str, "error": str(exc)})

        if fm_cur and rel_str.startswith(folders["ai_notes"].rstrip("/") + "/"):
            zk = normalize_zotero_key(fm_cur.get("zotero_key")) or normalize_zotero_key(fm_cur.get("zotero_uri"))
            if zk:
                folder_rel = md_file.parent.relative_to(vault_path).as_posix()
                zotero_key_folders.setdefault(zk, set()).add(folder_rel)
            if (
                str(fm_cur.get("material_type") or "") in ("engineering-doc", "pending-fulltext")
                and fm_cur.get("counted_as_academic_evidence") is True
            ):
                yaml_warnings.append(
                    {
                        "file": rel_str,
                        "error": (
                            f"Evidence isolation guardrail violated: material_type={fm_cur.get('material_type')!r} "
                            "must set counted_as_academic_evidence: false."
                        ),
                    }
                )

        raw_tags = fm_cur.get("tags") if isinstance(fm_cur.get("tags"), list) else []
        is_legacy_migrated = any(str(t).strip() == "migrated-from-legacy" for t in raw_tags)

        if (
            rel_str.startswith(ai_lint_prefixes)
            and not md_file.name.upper().startswith("README")
            and str(fm_cur.get("type") or "") != "folder-guide"
            and not is_legacy_migrated
        ):
            inferred_role = str(fm_cur.get("doc_role") or "")
            if not inferred_role and str(fm_cur.get("type") or "") == "concept":
                inferred_role = "concept"
            inferred_mat = str(fm_cur.get("material_type") or "")
            if inferred_role not in ARTIFACT_ROLE_SUFFIX:
                s_errs = validate_markdown_style_and_structure(
                    raw_txt,
                    role=inferred_role or None,
                    input_scope=str(fm_cur.get("input_scope") or ""),
                    material_type=inferred_mat,
                )
                if s_errs:
                    style_warnings.append({"file": rel_str, "errors": s_errs})

        # Optional sibling navigation links (`[[<Stem>_Notes|...]]` / `[[<Stem>_AdvisorQA|...]]` / `[[<Stem>_Brief|...]]`)
        # inside a paper note are intentionally allowed on demand-driven single-doc saves (e.g. Brief-only papers).
        own_sibling_targets: set[str] = set()
        if str(fm_cur.get("doc_role") or "") in ROLE_SUFFIX:
            stems_for_doc = {
                str(fm_cur.get("paper_id") or "").strip(),
                re.sub(r"_(?:Brief|Notes|AdvisorQA)$", "", md_file.stem),
            }
            for s in stems_for_doc:
                if s:
                    for suf in ROLE_SUFFIX.values():
                        own_sibling_targets.add(f"{s}{suf}".lower())

        # Strip frontmatter before scanning body links, or scan non-code body:
        # Note: in Brief/Notes frontmatter, sibling links like notes_link: "[[Stem_Notes]]" might point to
        # an optional unread mode in single-doc mode — so only flag BODY wikilinks as broken!
        body_part = raw_txt
        if raw_txt.startswith("---\n"):
            end_idx = raw_txt.find("\n---\n", 4)
            if end_idx != -1:
                body_part = raw_txt[end_idx + 5 :]
        clean_body = _strip_code_spans(body_part)
        for m in wikilink_re.finditer(clean_body):
            is_embed = bool(m.group(1))
            target = m.group(2).rstrip("\\").strip()
            if not target or target.startswith("<") or "填写" in target:
                continue
            target_low = target.lower()
            if target_low in known_targets:
                continue
            target_ext = Path(target).suffix.lower()
            if is_embed and target_ext in EMBED_MEDIA_EXTS:
                continue
            target_base_no_ext = re.sub(r"\.md$", "", target_low.rsplit("/", 1)[-1])
            if own_sibling_targets and target_base_no_ext in own_sibling_targets:
                continue
            broken_links.append({"file": rel_str, "missing_target": target})
        for im in md_img_re.finditer(clean_body):
            img_ref = (im.group(1) or im.group(2) or "").strip()
            if not img_ref or img_ref.startswith(("http://", "https://", "data:")):
                continue
            resolved_img = (md_file.parent / img_ref).resolve()
            if not resolved_img.is_file():
                decoded_ref = unquote(img_ref)
                resolved_img = (md_file.parent / decoded_ref).resolve()
            if not resolved_img.is_file():
                broken_images.append({"file": rel_str, "missing_image": img_ref})

    dup_zotero_keys = [
        {"zotero_key": zk, "folders": sorted(fset)}
        for zk, fset in sorted(zotero_key_folders.items())
        if len(fset) > 1
    ]

    print(
        json.dumps(
            {
                "status": "ok",
                "window_days": args.days,
                "since_date": cutoff.isoformat(),
                "research_memory": {
                    "exists": mem_exists,
                    "is_active": mem_active,
                    "path": str(mem_path),
                },
                "recent_logs": recent_logs,
                "recent_papers": list(recent_papers.values()),
                "ideas_summary": {
                    "totals": idea_counts,
                    "recent": recent_ideas,
                    "stale_seeds_over_14d": stale_ideas,
                },
                "health_lint": {
                    "scanned_markdown_files": len(scannable_md),
                    "yaml_warning_count": len(yaml_warnings),
                    "yaml_warnings": yaml_warnings[:20],
                    "style_warning_count": len(style_warnings),
                    "style_warnings": style_warnings[:20],
                    "broken_wikilink_count": len(broken_links),
                    "broken_wikilinks": broken_links[:30],
                    "broken_image_count": len(broken_images),
                    "broken_images": broken_images[:30],
                    "duplicate_zotero_key_count": len(dup_zotero_keys),
                    "duplicate_zotero_keys": dup_zotero_keys[:20],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


BIBTEX_FENCE_RE = re.compile(r"```bibtex\s*\n(.*?)```", re.IGNORECASE | re.DOTALL)
BIBTEX_HEAD_RE = re.compile(r"(@[A-Za-z]+\s*\{\s*)([^,\s]+)(\s*,)", re.MULTILINE)


def _extract_bibtex_entries(md_text: str) -> list[str]:
    """Extract individual `@type{key, ...}` BibTeX entries from fenced ```bibtex blocks."""
    entries: list[str] = []
    blocks = [m.group(1).strip() for m in BIBTEX_FENCE_RE.finditer(md_text) if m.group(1).strip()]
    for blk in blocks:
        starts = [m.start() for m in re.finditer(r"@[A-Za-z]+\s*\{", blk)]
        if not starts:
            continue
        for i, st_pos in enumerate(starts):
            end_pos = starts[i + 1] if i + 1 < len(starts) else len(blk)
            chunk = blk[st_pos:end_pos].strip()
            if chunk:
                entries.append(chunk)
    return entries


def _scan_vault_papers(notes_root: Path) -> list[dict[str, Any]]:
    """Aggregate paper metadata across `_Brief`, `_Notes`, and `_AdvisorQA` per `<Stem>` folder."""
    grouped: dict[str, dict[str, Any]] = {}
    if not notes_root.exists():
        return []

    for md_path in sorted(notes_root.rglob("*.md")):
        if md_path.name.upper().startswith("README"):
            continue
        raw_txt = md_path.read_text(encoding="utf-8-sig", errors="ignore")
        if not raw_txt.startswith("---\n"):
            continue
        try:
            fm = parse_frontmatter_strict(raw_txt)
        except Exception:
            continue
        role = str(fm.get("doc_role") or "")
        if role not in ALL_ROLE_SUFFIX:
            continue

        stem = str(fm.get("paper_id") or md_path.parent.name)
        entry = grouped.setdefault(
            stem,
            {
                "stem": stem,
                "title": "",
                "short_title": "",
                "year": 0,
                "domain": "",
                "secondary_domains": [],
                "material_type": "",
                "counted_as_academic_evidence": None,
                "zotero_key": "",
                "pdf_key": "",
                "zotero_collection": "",
                "zotero_sync_status": "",
                "raw_statuses": [],
                "has_full_notes": False,
                "reading_priority": "",
                "rating": None,
                "reviewer_decision": "",
                "input_scope": "",
                "citekey": "",
                "doi": "",
                "arxiv_id": "",
                "pdf_file": "",
                "fulltext_file": "",
                "translation_file": "",
                "translation_status": "",
                "zotero_uri": "",
                "zotero_pdf_uri": "",
                "source_pdf_sha256": "",
                "tags": [],
                "files": {},
                "_bibtex": [],
                "_search_parts": [stem],
            },
        )
        entry["files"][role] = str(md_path)
        if (md_path.parent / f"{stem}.pdf").is_file():
            entry["files"]["pdf"] = str(md_path.parent / f"{stem}.pdf")
        if not entry["title"] or role in ("brief", "notes"):
            entry["title"] = str(fm.get("title") or entry["title"])
        if not entry["short_title"] or role == "brief":
            entry["short_title"] = str(fm.get("short_title") or entry["short_title"])
        if isinstance(fm.get("year"), int) and fm["year"] > int(entry["year"] or 0):
            entry["year"] = fm["year"]
        doc_dom = strip_wikilink(str(fm.get("domain") or ""))
        if doc_dom and (not entry["domain"] or role in ("brief", "notes")):
            entry["domain"] = doc_dom
        if isinstance(fm.get("secondary_domains"), list):
            for sd in fm["secondary_domains"]:
                sd_clean = strip_wikilink(str(sd))
                if sd_clean and sd_clean not in entry["secondary_domains"]:
                    entry["secondary_domains"].append(sd_clean)
        if fm.get("material_type") and not entry["material_type"]:
            entry["material_type"] = str(fm["material_type"])
        if isinstance(fm.get("counted_as_academic_evidence"), bool) and entry["counted_as_academic_evidence"] is None:
            entry["counted_as_academic_evidence"] = fm["counted_as_academic_evidence"]
        if fm.get("zotero_key") and not entry["zotero_key"]:
            entry["zotero_key"] = normalize_zotero_key(fm["zotero_key"])
        if fm.get("pdf_key") and not entry["pdf_key"]:
            entry["pdf_key"] = normalize_zotero_key(fm["pdf_key"])
        if fm.get("zotero_collection") and not entry["zotero_collection"]:
            entry["zotero_collection"] = str(fm["zotero_collection"])
        if fm.get("zotero_sync_status") and not entry["zotero_sync_status"]:
            entry["zotero_sync_status"] = str(fm["zotero_sync_status"])
        if fm.get("status"):
            entry["raw_statuses"].append(str(fm["status"]).strip().lower())
        if role == "notes" and str(fm.get("input_scope") or "") != "abstract-only":
            entry["has_full_notes"] = True
        if fm.get("reading_priority") and (not entry["reading_priority"] or role == "brief"):
            entry["reading_priority"] = str(fm["reading_priority"]).strip().upper()
        if isinstance(fm.get("rating"), int):
            entry["rating"] = fm["rating"]
        if fm.get("reviewer_decision") and (not entry["reviewer_decision"] or role == "notes"):
            entry["reviewer_decision"] = str(fm["reviewer_decision"])
        if fm.get("input_scope") and (not entry["input_scope"] or role == "notes"):
            entry["input_scope"] = str(fm["input_scope"])
        if fm.get("citekey") and not entry["citekey"]:
            entry["citekey"] = str(fm["citekey"])
        if fm.get("doi") and not entry["doi"]:
            entry["doi"] = normalize_doi(str(fm["doi"]))
        if fm.get("arxiv_id") and not entry["arxiv_id"]:
            entry["arxiv_id"] = normalize_arxiv(str(fm["arxiv_id"]))[1]
        if fm.get("pdf_file") and not entry["pdf_file"]:
            entry["pdf_file"] = str(fm["pdf_file"])
        if fm.get("fulltext_file") and not entry["fulltext_file"]:
            entry["fulltext_file"] = str(fm["fulltext_file"])
        if fm.get("translation_file") and not entry["translation_file"]:
            entry["translation_file"] = str(fm["translation_file"])
        if fm.get("translation_status") and not entry["translation_status"]:
            entry["translation_status"] = str(fm["translation_status"])
        if fm.get("zotero_uri") and not entry["zotero_uri"]:
            entry["zotero_uri"] = str(fm["zotero_uri"])
        if fm.get("zotero_pdf_uri") and not entry["zotero_pdf_uri"]:
            entry["zotero_pdf_uri"] = str(fm["zotero_pdf_uri"])
        if fm.get("source_pdf_sha256") and not entry["source_pdf_sha256"]:
            entry["source_pdf_sha256"] = str(fm["source_pdf_sha256"])
        zk = normalize_zotero_key(fm.get("zotero_key")) or normalize_zotero_key(fm.get("zotero_uri"))
        if zk and not entry["zotero_key"]:
            entry["zotero_key"] = zk
        pk = normalize_zotero_key(fm.get("pdf_key")) or normalize_zotero_key(fm.get("zotero_pdf_uri"))
        if pk and not entry["pdf_key"]:
            entry["pdf_key"] = pk
        if fm.get("zotero_collection") and not entry["zotero_collection"]:
            entry["zotero_collection"] = str(fm["zotero_collection"])
        if fm.get("zotero_sync_status") and not entry["zotero_sync_status"]:
            entry["zotero_sync_status"] = str(fm["zotero_sync_status"])
        if isinstance(fm.get("tags"), list):
            for tg in fm["tags"]:
                if str(tg) not in entry["tags"]:
                    entry["tags"].append(str(tg))

        bibs = _extract_bibtex_entries(raw_txt)
        if bibs:
            if role == "brief":
                entry["_bibtex"] = bibs + entry["_bibtex"]
            else:
                entry["_bibtex"].extend(bibs)
        if role not in ARTIFACT_ROLE_SUFFIX:
            entry["_search_parts"].append(raw_txt)

    all_roles = ("brief", "notes", "advisor-qa")
    results: list[dict[str, Any]] = []
    for stem, rec in grouped.items():
        if not rec["material_type"]:
            rec["material_type"] = "academic-paper"
        if rec["counted_as_academic_evidence"] is None:
            rec["counted_as_academic_evidence"] = rec["material_type"] == "academic-paper"
        raw_st = rec.pop("raw_statuses")
        has_full = rec.pop("has_full_notes")
        if "dropped" in raw_st:
            eff_st = "dropped"
        elif "cited" in raw_st:
            eff_st = "cited"
        elif has_full or "deep-read" in raw_st or "read" in raw_st:
            eff_st = "deep-read"
        else:
            eff_st = "skimmed"
        rec["status"] = eff_st
        present = [r for r in all_roles if r in rec["files"]]
        rec["present_roles"] = present
        rec["missing_roles"] = [r for r in all_roles if r not in rec["files"]]
        rec["_search_blob"] = "\n".join(rec.pop("_search_parts")).lower()
        results.append(rec)

    prio_rank = {"A": 0, "B": 1, "C": 2, "": 3}
    results.sort(
        key=lambda r: (
            prio_rank.get(r.get("reading_priority") or "", 3),
            -int(r.get("year") or 0),
            r["stem"],
        )
    )
    return results


def _filter_scanned_papers(
    papers: list[dict[str, Any]],
    *,
    domain: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    missing_role: str | None = None,
    has_role: str | None = None,
    input_scope: str | None = None,
    keyword: str | None = None,
    stems: list[str] | None = None,
    material_type: str | None = None,
    zotero_key: str | None = None,
    academic_only: bool = False,
) -> list[dict[str, Any]]:
    dom_raw = strip_wikilink(domain).lower() if domain else ""
    dom_slug = sanitize_slug(strip_wikilink(domain)).lower() if domain else ""
    prios = {p.strip().upper() for p in (priority or "").split(",") if p.strip()}
    statuses = {s.strip().lower() for s in (status or "").split(",") if s.strip()}
    stem_set = {s.strip() for s in (stems or []) if s.strip()}
    mat_types = {m.strip().lower() for m in (material_type or "").split(",") if m.strip()}
    zk_filter = normalize_zotero_key(zotero_key) if zotero_key else ""
    kw_low = (keyword or "").strip().lower()

    matched: list[dict[str, Any]] = []
    for p in papers:
        if stem_set and p["stem"] not in stem_set:
            continue
        if zk_filter and (p.get("zotero_key") or "").upper() != zk_filter:
            continue
        if academic_only and not p.get("counted_as_academic_evidence", False):
            continue
        if mat_types and (p.get("material_type") or "academic-paper").lower() not in mat_types:
            continue
        if dom_raw:
            p_doms = [p.get("domain") or ""] + list(p.get("secondary_domains") or [])
            if not any(
                d.lower() == dom_raw or sanitize_slug(d).lower() == dom_slug
                for d in p_doms if d
            ):
                continue
        if prios and (p.get("reading_priority") or "") not in prios:
            continue
        if statuses and (p.get("status") or "") not in statuses:
            continue
        if missing_role and missing_role not in p.get("missing_roles", []):
            continue
        if has_role and has_role not in p.get("present_roles", []):
            continue
        if input_scope and (p.get("input_scope") or "") != input_scope:
            continue
        if kw_low and kw_low not in p.get("_search_blob", ""):
            continue
        matched.append(p)
    return matched


def cmd_query_papers(args: argparse.Namespace) -> None:
    """Filter and search papers across the vault by priority, status, missing role, domain, material type, Zotero key, or keyword."""
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    all_papers = _scan_vault_papers(notes_root)
    matched = _filter_scanned_papers(
        all_papers,
        domain=args.domain,
        priority=args.priority,
        status=args.status,
        missing_role=args.missing_role,
        has_role=args.has_role,
        input_scope=args.input_scope,
        keyword=args.keyword,
        material_type=getattr(args, "material_type", None),
        zotero_key=getattr(args, "zotero_key", None),
        academic_only=bool(getattr(args, "academic_only", False)),
    )
    public_rows: list[dict[str, Any]] = []
    for p in matched[: max(1, args.limit)]:
        row = {k: v for k, v in p.items() if not k.startswith("_")}
        public_rows.append(row)

    print(
        json.dumps(
            {
                "status": "ok",
                "total_in_vault": len(all_papers),
                "matched_count": len(matched),
                "returned_count": len(public_rows),
                "papers": public_rows,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_export_bib(args: argparse.Namespace) -> None:
    """Extract, deduplicate, and export BibTeX entries from vault papers into a clean `.bib` file."""
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    all_papers = _scan_vault_papers(notes_root)
    matched = _filter_scanned_papers(
        all_papers,
        domain=args.domain,
        priority=args.priority,
        status=args.status,
        stems=args.stems,
        material_type=getattr(args, "material_type", None),
        academic_only=bool(getattr(args, "academic_only", False)),
    )

    seen_identities: list[PaperIdentity] = []
    used_citekeys: set[str] = set()
    exported_entries: list[str] = []
    renamed_citekeys: list[dict[str, str]] = []
    missing_bibtex_stems: list[str] = []
    deduped_duplicates = 0

    for p in matched:
        bib_list: list[str] = p.get("_bibtex") or []
        if not bib_list:
            missing_bibtex_stems.append(p["stem"])
            continue
        ax_base, ax_raw = normalize_arxiv(p.get("arxiv_id") or p.get("doi"))
        pid = PaperIdentity(
            zotero_key=normalize_zotero_key(p.get("zotero_key")),
            doi=normalize_doi(p.get("doi")),
            arxiv_base=ax_base,
            arxiv_raw=ax_raw,
            norm_title=normalize_title(p.get("title")),
            source="",
        )
        if any(identities_match(ex_id, pid) for ex_id in seen_identities):
            deduped_duplicates += 1
            continue
        seen_identities.append(pid)

        entry_str = bib_list[0].strip()
        m_head = BIBTEX_HEAD_RE.search(entry_str)
        if m_head:
            orig_key = m_head.group(2).strip()
            final_key = orig_key
            collision_idx = 1
            while final_key.lower() in used_citekeys:
                final_key = f"{orig_key}{_alpha_suffix(collision_idx)}"
                collision_idx += 1
            used_citekeys.add(final_key.lower())
            if final_key != orig_key:
                entry_str = (
                    entry_str[: m_head.start()]
                    + f"{m_head.group(1)}{final_key}{m_head.group(3)}"
                    + entry_str[m_head.end() :]
                )
                renamed_citekeys.append({"stem": p["stem"], "from": orig_key, "to": final_key})
        exported_entries.append(entry_str)

    bib_output = ("\n\n".join(exported_entries) + "\n") if exported_entries else ""
    out_path_str: str | None = None
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(bib_output, encoding="utf-8")
        out_path_str = str(out_path)

    payload: dict[str, Any] = {
        "status": "ok",
        "matched_papers": len(matched),
        "exported_count": len(exported_entries),
        "deduped_duplicates": deduped_duplicates,
        "renamed_citekeys": renamed_citekeys,
        "missing_bibtex_stems": missing_bibtex_stems,
        "out_path": out_path_str,
    }
    if not args.out:
        payload["bibtex"] = bib_output
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and write Research, Let's Go! notes safely to Obsidian.")
    parser.add_argument("--vault", help="Override Obsidian vault path.")
    parser.add_argument(
        "--no-style-lint",
        action="store_true",
        help="Bypass prose style & structural completeness linter (YAML & identity checks still apply).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Pre-validate a paper, concept, or baseline-spec markdown file without writing.")
    p_val.add_argument("--file", required=True, help="Path to markdown file.")
    p_val.add_argument("--role", choices=["brief", "notes", "advisor-qa", "fulltext", "translation", "concept", "baseline-spec"], help="Expected doc_role.")
    p_val.set_defaults(func=cmd_validate)

    p_doc = sub.add_parser(
        "save-doc",
        help="Validate and save a single paper document (_Brief, _Notes, _AdvisorQA, _Fulltext, or _Translation) with Zotero SSOT & identity disambiguation.",
    )
    p_doc.add_argument("--file", required=True, help="Path to paper markdown file.")
    p_doc.add_argument("--role", choices=["brief", "notes", "advisor-qa", "fulltext", "translation"], help="Expected doc_role (auto-read from YAML if omitted).")
    p_doc.add_argument("--stem", help="Paper stem (e.g. 2025-Smith-RobustMPC).")
    p_doc.add_argument("--doi", help="Optional DOI for paper identity disambiguation.")
    p_doc.add_argument("--arxiv-id", help="Optional arXiv ID for paper identity disambiguation.")
    p_doc.add_argument("--zotero-key", help="Optional 8-char Zotero parent item key (authoritative SSOT).")
    p_doc.add_argument("--pdf-key", help="Optional 8-char Zotero PDF attachment key.")
    p_doc.add_argument("--year", help="Publication year fallback.")
    p_doc.add_argument("--domain", help="Domain name for MOC linking & dual-dimension directory.")
    p_doc.add_argument("--material-type", choices=["academic-paper", "pending-fulltext", "engineering-doc"], help="Dimension-2 material nature (enables dual-dimension folder + MOC isolation).")
    p_doc.add_argument("--status", choices=sorted(CANONICAL_PAPER_STATUSES), help="Explicitly set canonical paper lifecycle status.")
    p_doc.add_argument("--pdf-file", help="Optional local PDF path or Obsidian wikilink to record in frontmatter.")
    p_doc.add_argument("--fulltext-file", help="Optional archived MinerU fulltext wikilink to record in frontmatter.")
    p_doc.add_argument("--translation-file", help="Optional archived Chinese translation wikilink to record in frontmatter.")
    p_doc.add_argument("--zotero-uri", help="Optional zotero:// select URI to record in frontmatter.")
    p_doc.add_argument("--zotero-pdf-uri", help="Optional zotero:// open-pdf URI to record in frontmatter.")
    p_doc.add_argument("--zotero-collection", help="Optional real Zotero collection path to record in frontmatter.")
    p_doc.add_argument(
        "--zotero-sync-status",
        choices=sorted(VALID_ZOTERO_SYNC_STATUSES),
        help="Optional Zotero collection sync verification status.",
    )
    p_doc.add_argument("--moc-summary", help="One-line positioning for Domain MOC table.")
    p_doc.add_argument("--no-moc", action="store_true", help="Skip updating Domain MOC.")
    p_doc.set_defaults(func=cmd_save_doc)

    p_bundle = sub.add_parser(
        "save-bundle",
        help="Atomically validate and save all 3 interlinked paper markdown files (_Brief, _Notes, _AdvisorQA).",
    )
    p_bundle.add_argument("--brief-file", required=True, help="Path to Brief+Citations markdown.")
    p_bundle.add_argument("--notes-file", required=True, help="Path to Deep Notes+Peer Review markdown.")
    p_bundle.add_argument("--qa-file", required=True, help="Path to Advisor Q&A markdown.")
    p_bundle.add_argument("--stem", help="Paper stem (e.g. 2025-Smith-RobustMPC).")
    p_bundle.add_argument("--doi", help="Optional DOI for paper identity disambiguation.")
    p_bundle.add_argument("--arxiv-id", help="Optional arXiv ID for paper identity disambiguation.")
    p_bundle.add_argument("--zotero-key", help="Optional 8-char Zotero parent item key (authoritative SSOT).")
    p_bundle.add_argument("--pdf-key", help="Optional 8-char Zotero PDF attachment key.")
    p_bundle.add_argument("--year", help="Publication year fallback.")
    p_bundle.add_argument("--domain", help="Domain name for MOC linking & dual-dimension directory.")
    p_bundle.add_argument("--material-type", choices=["academic-paper", "pending-fulltext", "engineering-doc"], help="Dimension-2 material nature.")
    p_bundle.add_argument("--status", choices=sorted(CANONICAL_PAPER_STATUSES), help="Explicitly set canonical paper lifecycle status.")
    p_bundle.add_argument("--pdf-file", help="Optional local PDF path or Obsidian wikilink to record in frontmatter.")
    p_bundle.add_argument("--zotero-uri", help="Optional zotero:// select URI to record in frontmatter.")
    p_bundle.add_argument("--zotero-pdf-uri", help="Optional zotero:// open-pdf URI to record in frontmatter.")
    p_bundle.add_argument("--zotero-collection", help="Optional real Zotero collection path to record in frontmatter.")
    p_bundle.add_argument(
        "--zotero-sync-status",
        choices=sorted(VALID_ZOTERO_SYNC_STATUSES),
        help="Optional Zotero collection sync verification status.",
    )
    p_bundle.add_argument("--moc-summary", help="One-line positioning for Domain MOC table.")
    p_bundle.add_argument("--no-moc", action="store_true", help="Skip updating Domain MOC.")
    p_bundle.set_defaults(func=cmd_save_bundle)

    p_cand = sub.add_parser(
        "save-candidates",
        help="Append verified literature-scouting candidates into Domains/<Domain>.md.",
    )
    p_cand.add_argument("--domain", required=True, help="Target domain MOC name (e.g. On-Orbit-Servicing).")
    p_cand.add_argument("--school", default="", help=argparse.SUPPRESS)
    p_cand.add_argument("--input-json", required=True, help="Path to JSON file from search_papers.py (or custom candidate list).")
    p_cand.set_defaults(func=cmd_save_candidates)

    p_list = sub.add_parser(
        "list-domain",
        help="List all read papers in a domain to drive Stage 4 cross-paper gap synthesis.",
    )
    p_list.add_argument("--domain", required=True, help="Target domain name.")
    p_list.add_argument("--material-type", choices=["academic-paper", "pending-fulltext", "engineering-doc"], help="Filter by Dimension-2 material nature.")
    p_list.add_argument("--academic-only", action="store_true", help="Return ONLY formal academic evidence (exclude pending-fulltext and engineering-doc).")
    p_list.set_defaults(func=cmd_list_domain)

    p_spar = sub.add_parser("append-sparring", help="Append advisor sparring recap to _AdvisorQA.md.")
    p_spar.add_argument("--note", required=True, help="Paper stem or absolute path to _AdvisorQA.md.")
    p_spar.add_argument("--persona", default="🦊 老狐狸·权威挑剔型", help="Advisor persona used.")
    p_spar.add_argument("--content-file", help="Path to recap markdown (reads stdin if omitted).")
    p_spar.set_defaults(func=cmd_append_sparring)

    p_idea = sub.add_parser("save-idea", help="Save a user idea/question/L0-baseline-spec into 02_My_Ideas/.")
    p_idea.add_argument("--kind", choices=["spark", "question", "inbox", "baseline-spec"], default="spark")
    p_idea.add_argument("--title", required=True, help="Idea, question, or L0 baseline spec title.")
    p_idea.add_argument("--slug", help="Optional English slug for filename.")
    p_idea.add_argument("--domain", help="Optional related domain.")
    p_idea.add_argument("--data-paradigm", choices=["Type-A", "Type-B", "Type-C"], help="Foundational data paradigm for baseline-spec.")
    p_idea.add_argument("--inspired-by", nargs="*", help="Related paper note stems.")
    p_idea.add_argument("--content-file", help="Path to idea body (reads stdin if omitted).")
    p_idea.set_defaults(func=cmd_save_idea)

    p_concept = sub.add_parser("save-concept", help="Create or incrementally update a ScholarPhi-style Hover Concept Card.")
    p_concept.add_argument("--name", required=True, help="Concept display title (e.g. '控制障碍函数 (Control Barrier Function)').")
    p_concept.add_argument("--slug", help="Clean English filename slug (e.g. 'Control-Barrier-Function').")
    p_concept.add_argument("--aliases", nargs="*", help="Obsidian aliases for hover/wikilink matching (e.g. CBF 控制障碍函数).")
    p_concept.add_argument("--prior-background", help="User's undergraduate/familiar source background used for analogy.")
    p_concept.add_argument("--domain", help="Related domain name.")
    p_concept.add_argument("--from-paper", help="Paper note stem where this concept appeared.")
    p_concept.add_argument("--overwrite", action="store_true", help="Rewrite main body in place while preserving user notes.")
    p_concept.add_argument("--content-file", help="Path to concept markdown (reads stdin if omitted).")
    p_concept.set_defaults(func=cmd_save_concept)

    p_mem = sub.add_parser("memory", help="Read or update 00_Dashboard/Research_Memory.md.")
    p_mem.add_argument("--action", choices=["show", "update"], default="show")
    p_mem.add_argument("--school", default="", help=argparse.SUPPRESS)
    p_mem.add_argument("--prior-background", help="Undergraduate / familiar prior discipline (enables cross-disciplinary bridge).")
    p_mem.add_argument("--target-field", help="New target graduate research field.")
    p_mem.add_argument("--content-file", help="Path to updated memory markdown (for --action update).")
    p_mem.set_defaults(func=cmd_memory)

    p_daily = sub.add_parser("save-daily", help="Save a topic-focused daily log `YYYY-MM-DD 主题.md` into 03_Daily_Logs/.")
    p_daily.add_argument("--theme", required=True, help="Concrete topic pushed forward today.")
    p_daily.add_argument("--date", help="Work date YYYY-MM-DD (defaults to today).")
    p_daily.add_argument("--project", help="Optional project tag/identifier.")
    p_daily.add_argument("--domain", help="Optional linked domain MOC.")
    p_daily.add_argument("--related-papers", nargs="*", help="Related paper note stems.")
    p_daily.add_argument("--related-ideas", nargs="*", help="Related idea note stems.")
    p_daily.add_argument("--overwrite", action="store_true", help="Update same date+theme log in place (preserving user notes).")
    p_daily.add_argument("--content-file", help="Path to daily log body (reads stdin if omitted).")
    p_daily.set_defaults(func=cmd_save_daily)

    p_weekly = sub.add_parser("save-weekly", help="Save weekly review `YYYY-Wxx 周复盘与周报草稿.md` into 03_Daily_Logs/.")
    p_weekly.add_argument("--week", help="ISO week YYYY-Wxx (defaults to current week).")
    p_weekly.add_argument("--title", default="周复盘与周报草稿", help="Suffix title after YYYY-Wxx.")
    p_weekly.add_argument("--overwrite", action="store_true", help="Update existing same-week review in place (preserving user notes).")
    p_weekly.add_argument("--content-file", help="Path to weekly review markdown (reads stdin if omitted).")
    p_weekly.set_defaults(func=cmd_save_weekly)

    p_status = sub.add_parser("vault-status", help="Read-only weekly activity inventory & broken-link/YAML health lint.")
    p_status.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7).")
    p_status.set_defaults(func=cmd_vault_status)

    p_query = sub.add_parser(
        "query-papers",
        help="Filter and search papers across the vault by priority, status, missing role, domain, or keyword.",
    )
    p_query.add_argument("--domain", help="Filter by domain MOC name.")
    p_query.add_argument("--priority", help="Filter by reading_priority (comma-separated, e.g. 'A' or 'A,B').")
    p_query.add_argument(
        "--status",
        help="Filter by lifecycle status (comma-separated, e.g. 'skimmed' or 'deep-read,cited').",
    )
    p_query.add_argument("--missing-role", choices=["brief", "notes", "advisor-qa"], help="Only papers missing this role.")
    p_query.add_argument("--has-role", choices=["brief", "notes", "advisor-qa"], help="Only papers having this role.")
    p_query.add_argument("--input-scope", choices=["full-text", "abstract-only", "partial"], help="Filter by input_scope.")
    p_query.add_argument("--material-type", help="Filter by material_type (comma-separated: academic-paper,pending-fulltext,engineering-doc).")
    p_query.add_argument("--zotero-key", help="Filter by exact 8-char Zotero parent key.")
    p_query.add_argument("--academic-only", action="store_true", help="Only return formal academic evidence (exclude engineering-doc and pending-fulltext).")
    p_query.add_argument("--keyword", help="Case-insensitive keyword search across title, tags, citekey, DOI/arXiv, and body.")
    p_query.add_argument("--limit", type=int, default=50, help="Max papers returned (default: 50).")
    p_query.set_defaults(func=cmd_query_papers)

    p_bib = sub.add_parser(
        "export-bib",
        help="Extract, deduplicate, and export BibTeX entries from vault papers into a `.bib` file.",
    )
    p_bib.add_argument("--domain", help="Optional domain filter.")
    p_bib.add_argument("--priority", help="Optional reading_priority filter (e.g. 'A,B').")
    p_bib.add_argument("--status", help="Optional status filter (e.g. 'deep-read,cited').")
    p_bib.add_argument("--material-type", help="Optional material_type filter (comma-separated).")
    p_bib.add_argument("--academic-only", action="store_true", help="Only export BibTeX for formal academic papers.")
    p_bib.add_argument("--stems", nargs="*", help="Optional explicit paper stems to export.")
    p_bib.add_argument("--out", help="Output `.bib` path (e.g. references.bib). Prints JSON with bibtex if omitted.")
    p_bib.set_defaults(func=cmd_export_bib)

    return parser


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main() -> None:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
