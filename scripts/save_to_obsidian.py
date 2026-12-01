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

try:
    import yaml as _pyyaml  # type: ignore
except ImportError:
    _pyyaml = None

SKILL_ROOT = Path(__file__).resolve().parent.parent
USER_MARKER = "<!-- USER-NOTES-START -->"
MOC_TABLE_MARKER = "<!-- PAPER-TABLE-END -->"
CANDIDATE_TABLE_MARKER = "<!-- CANDIDATE-TABLE-END -->"

ROLE_SUFFIX = {
    "brief": "_Brief",
    "notes": "_Notes",
    "advisor-qa": "_AdvisorQA",
}

ROLE_LABEL = {
    "brief": "简介",
    "notes": "精读",
    "advisor-qa": "导师QA",
}

VALID_INPUT_SCOPES = {"", "full-text", "abstract-only", "partial"}
VALID_PRIORITIES = {"", "A", "B", "C"}
FORBIDDEN_ABSTRACT_VERDICT_RE = re.compile(
    r"\b(strong\s+accept|weak\s+accept|accept|borderline|major\s+revision|minor\s+revision|weak\s+reject|reject)\b",
    re.IGNORECASE,
)

DOI_PATTERN = re.compile(r"(10\.\d{4,9}/[^\s\"'<>?#]+)", re.IGNORECASE)
ARXIV_URL_PATTERN = re.compile(
    r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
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
    doi: str = ""
    arxiv_base: str = ""
    arxiv_raw: str = ""
    norm_title: str = ""
    source: str = ""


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


def sanitize_human_filename(raw: str, max_len: int = 96) -> str:
    """Preserve single spaces (e.g. 'YYYY-MM-DD 主题') while stripping illegal path chars."""
    cleaned = re.sub(r'[\\/:*?"<>|]+', "-", raw.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return (cleaned or "Untitled")[:max_len]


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
        cleaned = re.sub(r"\.pdf$", "", text, flags=re.IGNORECASE)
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
    # Strip standard role suffixes appended on _Notes / _AdvisorQA titles
    text = re.sub(
        r"\s*[—–-]\s*(精读与审稿审核|导师关键提问与过招|论文简介与规范引用|brief|notes|advisor\s*q&?a)\s*$",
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
    normalized = markdown.replace("\r\n", "\n")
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

    for offset, raw_line in enumerate(fm_lines, start=2):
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
            # Prepare for block list (or empty/null if no items follow)
            result[key] = []
            current_list_key = key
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
    elif doc_role not in ROLE_SUFFIX:
        errors.append(
            f"Field 'doc_role' must be one of {sorted(ROLE_SUFFIX)}, got {doc_role!r}."
        )

    # Strict year: pure int (not bool, not str)
    year = fm.get("year")
    if isinstance(year, bool) or not isinstance(year, int) or not (year == 0 or 1900 <= year <= 2100):
        errors.append(
            f"Field 'year' must be an unquoted 4-digit integer (or 0 if unknown), got {year!r} ({type(year).__name__})."
        )

    # Strict date_read: valid YYYY-MM-DD
    date_read = fm.get("date_read")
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

    # Strict list fields
    for list_field in ("authors", "concepts", "tags"):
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


def extract_paper_identity(
    fm: dict[str, Any],
    cli_doi: str | None = None,
    cli_arxiv_id: str | None = None,
) -> PaperIdentity:
    source = str(fm.get("source") or "").strip()
    doi = normalize_doi(cli_doi) or normalize_doi(fm.get("doi")) or normalize_doi(source)
    arxiv_base, arxiv_raw = normalize_arxiv(cli_arxiv_id)
    if not arxiv_base:
        arxiv_base, arxiv_raw = normalize_arxiv(fm.get("arxiv_id"))
    if not arxiv_base:
        arxiv_base, arxiv_raw = normalize_arxiv(source)
    norm_title = normalize_title(fm.get("title"))
    return PaperIdentity(
        doi=doi,
        arxiv_base=arxiv_base,
        arxiv_raw=arxiv_raw,
        norm_title=norm_title,
        source=normalize_source(source),
    )


def merge_identities(identities: list[PaperIdentity]) -> PaperIdentity:
    doi = next((x.doi for x in identities if x.doi), "")
    arxiv_base = next((x.arxiv_base for x in identities if x.arxiv_base), "")
    arxiv_raw = next((x.arxiv_raw for x in identities if x.arxiv_raw), "")
    norm_title = next((x.norm_title for x in identities if x.norm_title), "")
    source = next((x.source for x in identities if x.source), "")
    return PaperIdentity(
        doi=doi,
        arxiv_base=arxiv_base,
        arxiv_raw=arxiv_raw,
        norm_title=norm_title,
        source=source,
    )


def identities_match(existing: PaperIdentity, incoming: PaperIdentity) -> bool:
    """Conservatively decide whether two identities refer to the exact same paper."""
    if existing.doi and incoming.doi:
        return existing.doi == incoming.doi
    if existing.arxiv_base and incoming.arxiv_base:
        return existing.arxiv_base == incoming.arxiv_base

    # Cross-ID or single-ID cases: require identical non-empty normalized title
    if existing.norm_title and incoming.norm_title and existing.norm_title == incoming.norm_title:
        # Reject if both have distinct non-empty source URLs pointing to different identifiers
        if existing.source and incoming.source and existing.source != incoming.source:
            ex_doi, ex_ax = normalize_doi(existing.source), normalize_arxiv(existing.source)[0]
            in_doi, in_ax = normalize_doi(incoming.source), normalize_arxiv(incoming.source)[0]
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
            fm = parse_frontmatter_strict(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        found.append(extract_paper_identity(fm))

    if not found:
        return True, None
    return True, merge_identities(found)


def build_disambiguation_tag(identity: PaperIdentity) -> str:
    if identity.arxiv_base:
        return f"arxiv-{sanitize_slug(identity.arxiv_base, max_len=24)}"
    if identity.doi:
        digest = hashlib.sha1(identity.doi.encode("utf-8")).hexdigest()[:8]
        return f"doi-{digest}"
    seed = identity.norm_title or identity.source or "paper"
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]
    return f"id-{digest}"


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
    for suffix in ("_Brief", "_Notes", "_AdvisorQA"):
        updated = updated.replace(f"[[{old_stem}{suffix}", f"[[{new_stem}{suffix}")
    return updated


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


def write_note_safely(path: Path, content: str, allow_preserve_user_notes: bool) -> bool:
    preserved = False
    if allow_preserve_user_notes and path.exists():
        existing = path.read_text(encoding="utf-8")
        if USER_MARKER in existing:
            content = merge_preserving_user_notes(existing, content)
            preserved = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return preserved


def build_moc_links_cell(paper_dir: Path, stem: str) -> str:
    parts: list[str] = []
    for role in ("brief", "notes", "advisor-qa"):
        suffix = ROLE_SUFFIX[role]
        if (paper_dir / f"{stem}{suffix}.md").exists():
            parts.append(f"[[{stem}{suffix}|{ROLE_LABEL[role]}]]")
    return " · ".join(parts) if parts else f"[[{stem}_Brief|简介]]"


def update_domain_moc(
    vault_path: Path,
    folders: dict[str, str],
    domain_name: str,
    school: str,
    year: str,
    stem: str,
    paper_dir: Path,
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
    links_cell = build_moc_links_cell(paper_dir, stem)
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

| 年份 | 论文文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
{row}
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
        return moc_path, "created"

    existing = moc_path.read_text(encoding="utf-8")
    # Update existing row for the exact same stem in place (e.g., Brief -> Brief + Notes)
    stem_row_re = re.compile(
        rf"^\|[^\n]*\[\[{re.escape(stem)}(?:_(?:Brief|Notes|AdvisorQA))?(?:\|[^\]]+)?\]\][^\n]*$",
        flags=re.MULTILINE,
    )
    match = stem_row_re.search(existing)
    if match:
        old_row = match.group(0)
        old_cols = [c.strip() for c in old_row.strip("|").split("|")]
        merged_summary = (
            safe_summary
            if summary.strip()
            else (old_cols[2] if len(old_cols) > 2 and old_cols[2] else safe_summary)
        )
        merged_verdict = (
            safe_verdict
            if reviewer_decision.strip()
            else (old_cols[3] if len(old_cols) > 3 and old_cols[3] else "-")
        )
        new_row = f"| {year or '-'} | {links_cell} | {merged_summary} | {merged_verdict} | {status or 'reading'} |"
        if new_row == old_row:
            return moc_path, "already_linked"
        updated = existing[: match.start()] + new_row + existing[match.end() :]
        moc_path.write_text(updated, encoding="utf-8")
        return moc_path, "updated"

    if MOC_TABLE_MARKER in existing:
        updated = existing.replace(MOC_TABLE_MARKER, f"{row}\n{MOC_TABLE_MARKER}", 1)
    else:
        updated = f"{existing.rstrip()}\n\n{row}\n{MOC_TABLE_MARKER}\n"
    moc_path.write_text(updated, encoding="utf-8")
    return moc_path, "appended"


def _emit_validation_failure(errors: dict[str, list[str]]) -> None:
    print(
        json.dumps(
            {
                "status": "error",
                "reason": "Pre-write YAML validation failed; no files were written.",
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
    md_text = Path(args.file).expanduser().read_text(encoding="utf-8")
    fm, errs = validate_paper_frontmatter(md_text, expected_role=args.role)
    if errs:
        _emit_validation_failure({args.file: errs})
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

    raw_md = Path(args.file).expanduser().read_text(encoding="utf-8")
    fm, errs = validate_paper_frontmatter(raw_md, expected_role=args.role)
    if errs:
        _emit_validation_failure({args.role or "document": errs})

    role = str(fm["doc_role"])
    incoming_id = extract_paper_identity(fm, cli_doi=args.doi, cli_arxiv_id=args.arxiv_id)
    requested_stem = _derive_requested_stem(args.stem, [fm], args.year)
    final_stem, is_same_paper, disambig_from = resolve_paper_stem(
        notes_root, requested_stem, incoming_id
    )

    final_md = rewrite_stem_references(raw_md, requested_stem, final_stem)
    paper_dir = notes_root / final_stem
    target_path = paper_dir / f"{final_stem}{ROLE_SUFFIX[role]}.md"

    preserved = write_note_safely(
        target_path, final_md, allow_preserve_user_notes=is_same_paper
    )

    domain_raw = args.domain or fm.get("domain")
    moc_info = None
    if domain_raw and not args.no_moc:
        domain_clean = strip_wikilink(str(domain_raw))
        if domain_clean:
            moc_path, moc_action = update_domain_moc(
                vault_path=vault_path,
                folders=folders,
                domain_name=domain_clean,
                school=str(fm.get("school") or "interdisciplinary"),
                year=str(fm.get("year") or args.year or "-"),
                stem=final_stem,
                paper_dir=paper_dir,
                summary=args.moc_summary or str(fm.get("short_title") or fm.get("title") or ""),
                reviewer_decision=str(fm.get("reviewer_decision") or ""),
                status=str(fm.get("status") or "reading"),
            )
            moc_info = {"path": str(moc_path), "action": moc_action}

    print(
        json.dumps(
            {
                "status": "ok",
                "role": role,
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

    brief_md = Path(args.brief_file).expanduser().read_text(encoding="utf-8")
    notes_md = Path(args.notes_file).expanduser().read_text(encoding="utf-8")
    qa_md = Path(args.qa_file).expanduser().read_text(encoding="utf-8")

    # Strict atomic pre-write validation on ALL 3 files before touching disk
    fm_brief, err_brief = validate_paper_frontmatter(brief_md, expected_role="brief")
    fm_notes, err_notes = validate_paper_frontmatter(notes_md, expected_role="notes")
    fm_qa, err_qa = validate_paper_frontmatter(qa_md, expected_role="advisor-qa")

    all_errors = {
        k: v
        for k, v in [("brief", err_brief), ("notes", err_notes), ("advisor_qa", err_qa)]
        if v
    }
    if all_errors:
        _emit_validation_failure(all_errors)

    incoming_id = merge_identities(
        [
            extract_paper_identity(fm_brief, cli_doi=args.doi, cli_arxiv_id=args.arxiv_id),
            extract_paper_identity(fm_notes, cli_doi=args.doi, cli_arxiv_id=args.arxiv_id),
            extract_paper_identity(fm_qa, cli_doi=args.doi, cli_arxiv_id=args.arxiv_id),
        ]
    )

    requested_stem = _derive_requested_stem(args.stem, [fm_brief, fm_notes, fm_qa], args.year)
    final_stem, is_same_paper, disambig_from = resolve_paper_stem(
        notes_root, requested_stem, incoming_id
    )

    brief_md = rewrite_stem_references(brief_md, requested_stem, final_stem)
    notes_md = rewrite_stem_references(notes_md, requested_stem, final_stem)
    qa_md = rewrite_stem_references(qa_md, requested_stem, final_stem)

    paper_dir = notes_root / final_stem
    brief_path = paper_dir / f"{final_stem}_Brief.md"
    notes_path = paper_dir / f"{final_stem}_Notes.md"
    qa_path = paper_dir / f"{final_stem}_AdvisorQA.md"

    brief_preserved = write_note_safely(brief_path, brief_md, allow_preserve_user_notes=is_same_paper)
    notes_preserved = write_note_safely(notes_path, notes_md, allow_preserve_user_notes=is_same_paper)
    qa_preserved = write_note_safely(qa_path, qa_md, allow_preserve_user_notes=is_same_paper)

    domain_raw = args.domain or fm_brief.get("domain") or fm_notes.get("domain")
    moc_info = None
    if domain_raw and not args.no_moc:
        domain_clean = strip_wikilink(str(domain_raw))
        if domain_clean:
            moc_path, moc_action = update_domain_moc(
                vault_path=vault_path,
                folders=folders,
                domain_name=domain_clean,
                school=str(fm_brief.get("school") or fm_notes.get("school") or "interdisciplinary"),
                year=str(fm_brief.get("year") or args.year or "-"),
                stem=final_stem,
                paper_dir=paper_dir,
                summary=args.moc_summary
                or str(fm_brief.get("short_title") or fm_brief.get("title") or ""),
                reviewer_decision=str(fm_notes.get("reviewer_decision") or ""),
                status=str(fm_brief.get("status") or "reading"),
            )
            moc_info = {"path": str(moc_path), "action": moc_action}

    print(
        json.dumps(
            {
                "status": "ok",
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


def cmd_save_candidates(args: argparse.Namespace) -> None:
    """Append verified literature-scouting candidates into Domains/<Domain>.md (Option A)."""
    vault_path, folders = load_config(args.vault)
    domains_dir = vault_path / folders["ai_domains"]

    raw_json = Path(args.input_json).expanduser().read_text(encoding="utf-8")
    data = json.loads(raw_json)
    items = data.get("papers") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        _emit_validation_failure({"candidates": ["Input JSON must contain a non-empty list of candidate papers."]})

    # Pre-write anti-hallucination gate: every candidate MUST have title + (doi or arxiv_id or verified url)
    validation_errors: list[str] = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            validation_errors.append(f"Item #{idx} must be a JSON object.")
            continue
        title = str(item.get("title") or "").strip()
        doi = normalize_doi(item.get("doi"))
        ax_base, _ = normalize_arxiv(item.get("arxiv_id") or item.get("url"))
        url = str(item.get("url") or "").strip()
        if not title:
            validation_errors.append(f"Item #{idx}: missing required 'title'.")
        if not (doi or ax_base or url.startswith(("http://", "https://"))):
            validation_errors.append(
                f"Item #{idx} ({title!r}): unverified candidate must have a real DOI, arXiv ID, or http(s) URL."
            )
    if validation_errors:
        _emit_validation_failure({"candidates": validation_errors})

    domains_dir.mkdir(parents=True, exist_ok=True)
    domain_clean = strip_wikilink(args.domain)
    safe_domain = sanitize_slug(domain_clean)
    moc_path = domains_dir / f"{safe_domain}.md"

    if not moc_path.exists():
        content = f"""---
title: "{domain_clean} MOC"
type: "domain-moc"
school: "{args.school or 'interdisciplinary'}"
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

    existing = moc_path.read_text(encoding="utf-8")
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
    """List all read paper bundles belonging to a domain (supports Stage 4 cross-paper synthesis)."""
    vault_path, folders = load_config(args.vault)
    notes_root = vault_path / folders["ai_notes"]
    target_domain = sanitize_slug(strip_wikilink(args.domain)).lower()
    raw_domain_low = strip_wikilink(args.domain).lower()

    papers: dict[str, dict[str, Any]] = {}
    if notes_root.exists():
        for md_path in sorted(notes_root.rglob("*.md")):
            try:
                fm = parse_frontmatter_strict(md_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            doc_domain = strip_wikilink(str(fm.get("domain") or ""))
            if not doc_domain:
                continue
            if doc_domain.lower() != raw_domain_low and sanitize_slug(doc_domain).lower() != target_domain:
                continue
            stem = str(fm.get("paper_id") or md_path.parent.name)
            entry = papers.setdefault(
                stem,
                {
                    "stem": stem,
                    "title": "",
                    "year": fm.get("year") or 0,
                    "school": fm.get("school") or "",
                    "doi": "",
                    "arxiv_id": "",
                    "input_scope": "",
                    "reviewer_decision": "",
                    "files": {},
                },
            )
            role = str(fm.get("doc_role") or "")
            if role in ROLE_SUFFIX:
                entry["files"][role] = str(md_path)
            if not entry["title"] or role == "brief":
                entry["title"] = str(fm.get("title") or entry["title"])
            if fm.get("doi"):
                entry["doi"] = str(fm["doi"])
            if fm.get("arxiv_id"):
                entry["arxiv_id"] = str(fm["arxiv_id"])
            if fm.get("input_scope"):
                entry["input_scope"] = str(fm["input_scope"])
            if fm.get("reviewer_decision"):
                entry["reviewer_decision"] = str(fm["reviewer_decision"])

    ordered = sorted(papers.values(), key=lambda x: (int(x.get("year") or 0), x["stem"]), reverse=True)
    moc_path = vault_path / folders["ai_domains"] / f"{sanitize_slug(strip_wikilink(args.domain))}.md"
    print(
        json.dumps(
            {
                "status": "ok",
                "domain": strip_wikilink(args.domain),
                "moc_exists": moc_path.exists(),
                "moc_path": str(moc_path),
                "paper_count": len(ordered),
                "papers": ordered,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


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
            items = "\n".join(f'  - "[[{strip_wikilink(p)}]]"' for p in args.inspired_by)
            inspired_yaml = f"inspired_by:\n{items}\n"
        domain_line = f'domain: "[[{strip_wikilink(args.domain)}]]"\n' if args.domain else ""
        status_default = "open" if args.kind == "question" else "seed"
        safe_title = args.title.replace('"', '\\"')
        final_content = (
            f"---\n"
            f'title: "{safe_title}"\n'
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

    target_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize_slug(f"{today}-{args.slug or args.title}")
    target_path = next_unique_path(target_dir, stem)
    target_path.write_text(final_content, encoding="utf-8")
    print(json.dumps({"status": "ok", "idea_path": str(target_path)}, ensure_ascii=False, indent=2))


def cmd_save_concept(args: argparse.Namespace) -> None:
    vault_path, folders = load_config(args.vault)
    concepts_dir = vault_path / folders["ai_concepts"]
    stem = sanitize_slug(args.name)
    target_path = concepts_dir / f"{stem}.md"
    body = read_input_text(args.content_file).strip()
    today = dt.date.today().isoformat()

    if not target_path.exists() and body.startswith("---"):
        try:
            parse_frontmatter_strict(body)
        except ValidationError as exc:
            _emit_validation_failure({"concept": [str(exc)]})

    concepts_dir.mkdir(parents=True, exist_ok=True)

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
            safe_name = args.name.replace('"', '\\"')
            final_content = (
                f"---\n"
                f'title: "{safe_name}"\n'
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
                        "memory_path": str(mem_path),
                        "content": "",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        content = mem_path.read_text(encoding="utf-8")
        is_active = True
        try:
            fm = parse_frontmatter_strict(content)
            if str(fm.get("status") or "").lower() == "template":
                is_active = False
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "status": "ok",
                    "exists": True,
                    "is_active": is_active,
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
        school_val = (args.school or "").replace('"', '\\"')
        final_content = (
            "---\n"
            'title: "我的课题主线与约束记忆（Research Memory）"\n'
            'type: "research-memory"\n'
            f'school: "{school_val}"\n'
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
        safe_title = heading_title.replace('"', '\\"')
        proj_str = (args.project or "").replace('"', '\\"')
        dom_line = f'domain: "[[{strip_wikilink(args.domain)}]]"\n' if args.domain else 'domain: ""\n'
        papers_yaml = "related_papers: []\n"
        if args.related_papers:
            items = "\n".join(f'  - "[[{strip_wikilink(p)}]]"' for p in args.related_papers)
            papers_yaml = f"related_papers:\n{items}\n"
        ideas_yaml = "related_ideas: []\n"
        if args.related_ideas:
            items = "\n".join(f'  - "[[{strip_wikilink(i)}]]"' for i in args.related_ideas)
            ideas_yaml = f"related_ideas:\n{items}\n"

        # Strip duplicate H1 if caller already included `# YYYY-MM-DD ...`
        body_clean = re.sub(rf"^#\s+{re.escape(heading_title)}\s*\n+", "", body).strip()
        user_tail = "" if USER_MARKER in body_clean else f"\n\n---\n\n{USER_MARKER}\n## 个人随手备注（手写保护区）\n\n- \n"
        final_content = (
            "---\n"
            f'title: "{safe_title}"\n'
            'log_type: "daily"\n'
            f"date: {log_date}\n"
            f'project: "{proj_str}"\n'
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
        safe_title = heading_title.replace('"', '\\"')
        body_clean = re.sub(rf"^#\s+{re.escape(heading_title)}\s*\n+", "", body).strip()
        user_tail = "" if USER_MARKER in body_clean else f"\n\n---\n\n{USER_MARKER}\n## 导师反馈与下周调整（手写保护区）\n\n- \n"
        final_content = (
            "---\n"
            f'title: "{safe_title}"\n'
            'log_type: "weekly"\n'
            f'week: "{week_id}"\n'
            f"date: {today.isoformat()}\n"
            "tags:\n"
            "  - weekly-review\n"
            "  - daily-log\n"
            "---\n\n"
            f"# {heading_title}\n\n"
            f"{body_clean}"
            f"{user_tail}"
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
        mem_txt = mem_path.read_text(encoding="utf-8", errors="ignore")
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
            txt = p.read_text(encoding="utf-8", errors="ignore")
            log_date_str = ""
            log_type = "daily"
            try:
                fm = parse_frontmatter_strict(txt)
                if str(fm.get("type") or "") == "folder-guide":
                    continue
                log_date_str = str(fm.get("date") or "")
                log_type = str(fm.get("log_type") or "daily")
            except Exception:
                m_d = re.match(r"^(\d{4}-\d{2}-\d{2})", p.stem)
                if m_d:
                    log_date_str = m_d.group(1)
            in_window = False
            if log_date_str:
                try:
                    in_window = dt.date.fromisoformat(log_date_str[:10]) >= cutoff
                except ValueError:
                    pass
            if not in_window:
                mtime_date = dt.date.fromtimestamp(p.stat().st_mtime)
                in_window = mtime_date >= cutoff
            if in_window:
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
                fm = parse_frontmatter_strict(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            d_read = str(fm.get("date_read") or "")
            in_win = False
            if d_read:
                try:
                    in_win = dt.date.fromisoformat(d_read[:10]) >= cutoff
                except ValueError:
                    pass
            if not in_win:
                in_win = dt.date.fromtimestamp(p.stat().st_mtime) >= cutoff
            if in_win:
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
                fm = parse_frontmatter_strict(p.read_text(encoding="utf-8"))
                created_str = str(fm.get("created") or "")
                status_val = str(fm.get("status") or "")
            except Exception:
                pass
            c_date = None
            if created_str:
                try:
                    c_date = dt.date.fromisoformat(created_str[:10])
                except ValueError:
                    pass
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
            if not f.is_file() or any(part.startswith(".") for part in f.parts):
                continue
            if f.suffix in {".md", ".base", ".canvas"}:
                known_targets.add(f.stem.lower())
                known_targets.add(f.name.lower())
                rel_no_ext = f.relative_to(vault_path).with_suffix("").as_posix().lower()
                known_targets.add(rel_no_ext)
                known_targets.add(f.relative_to(vault_path).as_posix().lower())
                if f.suffix == ".md" and not str(f.resolve()).startswith(str(templates_dir)):
                    scannable_md.append(f)

    broken_links: list[dict[str, str]] = []
    yaml_warnings: list[dict[str, str]] = []
    wikilink_re = re.compile(r"\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]+)?\]\]")

    for md_file in sorted(scannable_md):
        raw_txt = md_file.read_text(encoding="utf-8", errors="ignore")
        rel_str = md_file.relative_to(vault_path).as_posix()
        if raw_txt.startswith("---\n"):
            try:
                parse_frontmatter_strict(raw_txt)
            except ValidationError as exc:
                yaml_warnings.append({"file": rel_str, "error": str(exc)})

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
            target = m.group(1).strip()
            if not target or target.startswith("<") or "填写" in target:
                continue
            if target.lower() not in known_targets:
                broken_links.append({"file": rel_str, "missing_target": target})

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
                    "broken_wikilink_count": len(broken_links),
                    "broken_wikilinks": broken_links[:30],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and write Research, Let's Go! notes safely to Obsidian.")
    parser.add_argument("--vault", help="Override Obsidian vault path.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Pre-validate a paper markdown file without writing.")
    p_val.add_argument("--file", required=True, help="Path to markdown file.")
    p_val.add_argument("--role", choices=["brief", "notes", "advisor-qa"], help="Expected doc_role.")
    p_val.set_defaults(func=cmd_validate)

    p_doc = sub.add_parser(
        "save-doc",
        help="Validate and save a single paper document (_Brief, _Notes, or _AdvisorQA) with identity disambiguation.",
    )
    p_doc.add_argument("--file", required=True, help="Path to paper markdown file.")
    p_doc.add_argument("--role", choices=["brief", "notes", "advisor-qa"], help="Expected doc_role (auto-read from YAML if omitted).")
    p_doc.add_argument("--stem", help="Paper stem (e.g. 2025-Smith-RobustMPC).")
    p_doc.add_argument("--doi", help="Optional DOI for paper identity disambiguation.")
    p_doc.add_argument("--arxiv-id", help="Optional arXiv ID for paper identity disambiguation.")
    p_doc.add_argument("--year", help="Publication year fallback.")
    p_doc.add_argument("--domain", help="Domain name for MOC linking.")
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
    p_bundle.add_argument("--year", help="Publication year fallback.")
    p_bundle.add_argument("--domain", help="Domain name for MOC linking.")
    p_bundle.add_argument("--moc-summary", help="One-line positioning for Domain MOC table.")
    p_bundle.add_argument("--no-moc", action="store_true", help="Skip updating Domain MOC.")
    p_bundle.set_defaults(func=cmd_save_bundle)

    p_cand = sub.add_parser(
        "save-candidates",
        help="Append verified literature-scouting candidates into Domains/<Domain>.md.",
    )
    p_cand.add_argument("--domain", required=True, help="Target domain MOC name (e.g. On-Orbit-Servicing).")
    p_cand.add_argument("--school", default="interdisciplinary", help="College slug if creating new Domain MOC.")
    p_cand.add_argument("--input-json", required=True, help="Path to JSON file from search_papers.py (or custom candidate list).")
    p_cand.set_defaults(func=cmd_save_candidates)

    p_list = sub.add_parser(
        "list-domain",
        help="List all read papers in a domain to drive Stage 4 cross-paper gap synthesis.",
    )
    p_list.add_argument("--domain", required=True, help="Target domain name.")
    p_list.set_defaults(func=cmd_list_domain)

    p_spar = sub.add_parser("append-sparring", help="Append advisor sparring recap to _AdvisorQA.md.")
    p_spar.add_argument("--note", required=True, help="Paper stem or absolute path to _AdvisorQA.md.")
    p_spar.add_argument("--persona", default="🦊 老狐狸·权威挑剔型", help="Advisor persona used.")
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

    p_mem = sub.add_parser("memory", help="Read or update 00_Dashboard/Research_Memory.md.")
    p_mem.add_argument("--action", choices=["show", "update"], default="show")
    p_mem.add_argument("--school", help="Optional college lens slug when creating memory.")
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

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
