#!/usr/bin/env python3
"""Zero-dependency academic literature discovery, term-probing, snowballing & verification CLI.

Queries free, official scholarly APIs using Python stdlib only (no API keys required):
  - OpenAlex         (https://api.openalex.org/works)                    — 240M+ works, topics/keywords, citation graph
  - arXiv            (https://export.arxiv.org/api/query)                — preprints with proper Boolean/phrase compilation
  - Crossref         (https://api.crossref.org/works)                    — publisher DOI authority & citation counts
  - Semantic Scholar (https://api.semanticscholar.org/graph/v1/paper)    — influential citations, TLDR & graph fallback

Capabilities inspired by open-source research skills (paper-search-pro, scholar-megasearch):
  1. `locate`         Fast known-item lookup for a specific paper by partial/fuzzy title, acronym, author, or year
                      (title-field locked + acronym-to-initials matching, avoiding broad-topic noise).
  2. `probe`          Map a fuzzy topic into canonical English academic terms, OpenAlex topics & seed papers.
  3. `search`         Multi-source retrieval with OpenAlex `title_and_abstract.search` precision filtering,
                      Concept-Block coverage gating (`--blocks`, `--strict-blocks`), negative `--exclude` filtering,
                      `--reviews-only`, and meta-word stripping (`顶刊`/`Q1`/`中科院一区`).
  4. `snowball`       1-hop backward (`references`) & forward (`cited_by`) citation chasing from 1-5 seed papers,
                      highlighting multi-seed co-citation overlap (`seed_overlap`).
  5. `verify`         Verify existence & metadata of a single paper by DOI, arXiv ID, or title (+ first author).
  6. `dedup`          3-tier deduplication (DOI -> arXiv base ID -> first-author surname + title Jaccard >= 0.90),
                      publisher-over-preprint merge, multi-source corroboration filter (`--min-sources`), & ranking.
  7. `export-queries` Generate paste-ready Boolean search strings for closed databases (WOS, Scopus, IEEE, 知网 CNKI).
  8. `baseline-hunt`  De-escalate complex topics/papers: trace high-citation foundational root papers & canonical
                      public datasets / standard benchmark test cases, with domain data-paradigm classification.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

USER_AGENT = "ResearchLetsGo/1.6.1 (https://github.com/Xinhui-Luo/research-lets-go)"
DEFAULT_TIMEOUT = 15

RESOURCE_URL_PATTERN = re.compile(
    r"(https?://(?:www\.)?(?:github\.com|gitlab\.com|zenodo\.org|huggingface\.co|kaggle\.com|"
    r"figshare\.com|archive\.ics\.uci\.edu|ieee-dataport\.org|datadryad\.org|osf\.io)/[^\s\"'<>)\]]+)",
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
OPENALEX_ID_PATTERN = re.compile(r"^(?:https?://openalex\.org/)?(W\d+)$", re.IGNORECASE)

STOPWORDS = {
    "a", "an", "the", "in", "of", "for", "on", "to", "and", "with", "by",
    "from", "via", "using", "based", "towards", "toward", "into", "at", "as",
    "is", "are", "be", "or", "et", "al", "study", "paper", "approach", "method",
}

META_NOISE_PATTERNS = [
    r"中科院\s*[一二三四1-4]\s*区",
    r"\bJCR\s*Q[1-4]\b",
    r"\bSJR\s*Q[1-4]\b",
    r"\bQ[1-4]\b",
    r"\b(?:SCI|SSCI|CSSCI|EI)\b",
    r"顶刊|顶会|核心期刊|高水平论文|高被引",
    r"\btop\s+(?:journal|journals|venue|venues|conference|conferences)\b",
    r"\bhigh[- ]impact\b",
]

SOURCE_PRIORITY = {
    "crossref": 3,
    "openalex": 2,
    "s2": 2,
    "arxiv": 1,
}


# ---------------------------------------------------------------------------
# Normalization & Query Compilation Helpers
# ---------------------------------------------------------------------------

def normalize_doi(raw: str | None) -> str:
    if not raw:
        return ""
    text = str(raw).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^doi:\s*", "", text, flags=re.IGNORECASE)
    m = DOI_PATTERN.search(text)
    return m.group(1).rstrip(".,;)").lower() if m else ""


def normalize_arxiv(raw: str | None) -> tuple[str, str]:
    if not raw:
        return "", ""
    text = str(raw).strip()
    # Also detect OpenAlex arXiv DOIs: 10.48550/arxiv.2604.14399
    m_ax_doi = re.search(r"10\.48550/arxiv\.([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", text, flags=re.IGNORECASE)
    if m_ax_doi:
        cand = m_ax_doi.group(1).lower()
        return re.sub(r"v\d+$", "", cand), cand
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


def normalize_openalex_id(raw: str | None) -> str:
    if not raw:
        return ""
    m = OPENALEX_ID_PATTERN.match(str(raw).strip())
    return m.group(1).upper() if m else ""


def strip_meta_noise(query: str) -> tuple[str, list[str]]:
    """Strip partition/venue meta-words (e.g. '中科院一区', 'Q1', '顶刊') so they never pollute keyword search."""
    stripped_markers: list[str] = []
    cleaned = query
    for pat in META_NOISE_PATTERNS:
        for m in re.finditer(pat, cleaned, flags=re.IGNORECASE):
            stripped_markers.append(m.group(0).strip())
        cleaned = re.sub(pat, " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return (cleaned or query.strip()), stripped_markers


def parse_concept_blocks(raw_blocks: list[str] | None) -> list[list[str]]:
    """Parse ['term1a|term1b', 'term2a|term2b'] into [['term1a', 'term1b'], ['term2a', 'term2b']]."""
    if not raw_blocks:
        return []
    blocks: list[list[str]] = []
    for raw in raw_blocks:
        terms = [
            t.strip().strip('"').strip("'")
            for t in re.split(r"\s*(?:\||\bOR\b)\s*", str(raw))
            if t.strip().strip('"').strip("'")
        ]
        if terms:
            blocks.append(terms)
    return blocks


def parse_exclude_terms(raw_excludes: list[str] | None) -> list[str]:
    """Parse ['medical|clinical', 'finance'] into deduplicated lowercase terms ['medical', 'clinical', 'finance']."""
    if not raw_excludes:
        return []
    out: list[str] = []
    for raw in raw_excludes:
        for part in re.split(r"\s*(?:\||,|\bOR\b)\s*", str(raw)):
            cleaned = part.strip().strip('"').strip("'")
            if cleaned and cleaned.lower() not in {x.lower() for x in out}:
                out.append(cleaned)
    return out


def _quote_if_phrase(term: str, quote_char: str = '"') -> str:
    t = term.strip().strip('"').strip("'")
    if " " in t or "-" in t:
        return f"{quote_char}{t}{quote_char}"
    return t


def _sanitize_oa_filter_term(term: str) -> str:
    """Sanitize ',' and ':' which are reserved delimiters inside OpenAlex `filter=` parameters."""
    t = re.sub(r"[,:]+", " ", term.strip().strip('"').strip("'"))
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return ""
    if " " in t or "-" in t:
        return f'"{t}"'
    return t


def _write_out_file(out_arg: str | None, text: str) -> None:
    """Write JSON/text output to `--out`, automatically creating missing parent directories."""
    if not out_arg:
        return
    out_path = Path(out_arg).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8")


def _effective_blocks_for_relevance(blocks: list[list[str]], query: str) -> list[list[str]]:
    """Combine `--blocks` with extra units from `--query` when both are provided."""
    if not blocks:
        return []
    eff = [list(b) for b in blocks]
    if query:
        for unit in _extract_query_units(query):
            u_low = unit.lower()
            if not any(any(t.lower() == u_low for t in b) for b in eff):
                eff.append([unit])
    return eff


def compile_openalex_search_filters(
    query: str | None,
    blocks: list[list[str]],
    exclude_terms: list[str] | None = None,
    field_scope: str = "title_and_abstract",
) -> list[str]:
    """Compile OpenAlex `title_and_abstract.search` or `title.search` filter clauses to prevent full-text noise."""
    if field_scope == "fulltext":
        return []
    filter_key = "title.search" if field_scope == "title" else "title_and_abstract.search"
    excl_clean = [_sanitize_oa_filter_term(x) for x in (exclude_terms or []) if _sanitize_oa_filter_term(x)]
    not_suffix = f" NOT ({' OR '.join(excl_clean)})" if excl_clean else ""

    raw_exprs: list[str] = []
    clean_q, _ = strip_meta_noise(query or "")
    # Remove colons/commas that break OpenAlex filter key:value,key:value parsing
    q_sanitized = re.sub(r"[,:]+", " ", clean_q)
    q_sanitized = re.sub(r"\s+", " ", q_sanitized).strip()
    if q_sanitized:
        raw_exprs.append(q_sanitized)

    if blocks:
        for blk in blocks:
            sanitized = [_sanitize_oa_filter_term(t) for t in blk if _sanitize_oa_filter_term(t)]
            if not sanitized:
                continue
            inner = " OR ".join(sanitized)
            raw_exprs.append(f"({inner})" if len(sanitized) > 1 else inner)

    if not raw_exprs:
        return []

    clauses: list[str] = []
    for idx, expr in enumerate(raw_exprs):
        if not_suffix and idx == len(raw_exprs) - 1:
            if blocks:
                expr = f"({expr}{not_suffix})"
            else:
                expr = f"({expr}){not_suffix}"
        clauses.append(f"{filter_key}:{expr}")
    return clauses


def compile_query_for_source(
    query: str | None,
    blocks: list[list[str]],
    source: str,
    exclude_terms: list[str] | None = None,
) -> str:
    """Compile structured concept blocks, raw query, or both combined into native syntax per engine."""
    excl = parse_exclude_terms(exclude_terms)
    clean_q, _ = strip_meta_noise(query or "")
    if blocks:
        if source == "openalex":
            parts: list[str] = []
            if clean_q:
                q_part = (
                    f"({clean_q})"
                    if (" " in clean_q and not (clean_q.startswith("(") and clean_q.endswith(")")))
                    else clean_q
                )
                parts.append(q_part)
            for blk in blocks:
                inner = " OR ".join(_quote_if_phrase(t) for t in blk)
                parts.append(f"({inner})" if len(blk) > 1 else inner)
            base = " AND ".join(parts)
            if excl:
                not_part = " OR ".join(_quote_if_phrase(x) for x in excl)
                base = f"({base}) NOT ({not_part})"
            return base
        if source == "arxiv":
            parts = []
            if clean_q:
                q_ax = compile_arxiv_raw_query(clean_q)
                parts.append(f"({q_ax})" if " " in q_ax else q_ax)
            for blk in blocks:
                inner = " OR ".join(f"all:{_quote_if_phrase(t)}" for t in blk)
                parts.append(f"({inner})" if len(blk) > 1 else inner)
            base = " AND ".join(parts)
            if excl:
                not_part = " OR ".join(f"all:{_quote_if_phrase(x)}" for x in excl)
                base = f"({base}) ANDNOT ({not_part})"
            return base
        # Crossref & Semantic Scholar rank best with concise primary phrases from each block (+ query if supplied)
        primary_terms: list[str] = []
        if clean_q:
            plain_q = re.sub(r"\b(?:AND|OR|NOT|ANDNOT)\b", " ", clean_q)
            plain_q = re.sub(r"[()]+", " ", plain_q)
            plain_q = re.sub(r"\s+", " ", plain_q).strip()
            if plain_q:
                primary_terms.append(plain_q)
        for blk in blocks:
            primary_terms.extend(blk[:2])
        return " ".join(primary_terms)

    if source == "arxiv":
        base = compile_arxiv_raw_query(clean_q)
        if excl:
            not_part = " OR ".join(f"all:{_quote_if_phrase(x)}" for x in excl)
            base = f"({base}) ANDNOT ({not_part})"
        return base
    if source == "openalex" and excl:
        not_part = " OR ".join(_quote_if_phrase(x) for x in excl)
        return f"({clean_q}) NOT ({not_part})" if clean_q else ""
    if source in ("crossref", "s2"):
        # Remove explicit boolean operators/parens for bag-of-phrase engines if user wrote AND/OR
        plain = re.sub(r"\b(?:AND|OR|NOT|ANDNOT)\b", " ", clean_q)
        plain = re.sub(r"[()]+", " ", plain)
        return re.sub(r"\s+", " ", plain).strip() or clean_q
    return clean_q


def compile_arxiv_raw_query(raw_query: str) -> str:
    """Fix arXiv's default OR trap by joining plain words/phrases with AND while preserving explicit Boolean."""
    q = raw_query.strip()
    if not q:
        return "all:*"
    # If caller already specified arXiv field prefixes (ti:, abs:, all:, cat:), keep as-is
    if re.search(r"\b(?:all|ti|abs|au|cat):", q):
        return q

    # Tokenize keeping quoted phrases, parentheses, and boolean operators
    token_re = re.compile(r'"[^"]+"|\(|\)|\b(?:AND|OR|ANDNOT)\b|[^\s()"]+')
    tokens = token_re.findall(q)
    has_explicit_bool = any(tok in {"AND", "OR", "ANDNOT"} for tok in tokens)

    out: list[str] = []
    for tok in tokens:
        if tok in {"(", ")", "AND", "OR", "ANDNOT"}:
            out.append(tok)
        elif tok.startswith('"') and tok.endswith('"'):
            out.append(f"all:{tok}")
        else:
            out.append(f"all:{tok}")

    if has_explicit_bool:
        return " ".join(out)
    # No explicit boolean -> join all terms/phrases with AND so medical/unrelated single-word matches don't leak in
    term_tokens = [t for t in out if t not in {"(", ")"}]
    return " AND ".join(term_tokens) if term_tokens else f"all:{q}"


def _light_stem(token: str) -> str:
    """Lightweight deterministic English suffix stripper for stem-tolerant concept matching."""
    t = token.lower()
    if len(t) <= 3 or re.search(r"[\u4e00-\u9fff]", t):
        return t
    if t.endswith("ies") and len(t) > 4:
        return t[:-3] + "y"
    if t.endswith("ing") and len(t) >= 6:
        base = t[:-3]
        if len(base) >= 4 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if t.endswith("ed") and len(t) >= 5:
        base = t[:-2]
        if len(base) >= 4 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if re.search(r"(?:ses|xes|zes|ches|shes)$", t) and len(t) >= 5:
        return t[:-2]
    if t.endswith("s") and not t.endswith(("ss", "us", "is")) and len(t) >= 4:
        return t[:-1]
    return t


def _stemmed_token_set(text: str | None) -> set[str]:
    if not text:
        return set()
    cleaned = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", " ", text.lower()).strip()
    out: set[str] = set()
    for w in cleaned.split():
        if w and w not in STOPWORDS:
            out.add(w)
            out.add(_light_stem(w))
    return out


def _term_matches_text(term: str, raw_text_lower: str, stemmed_tokens: set[str]) -> bool:
    """Check if a concept term/phrase matches text via exact/hyphen-aware phrase regex or multi-word stem coverage."""
    t = term.strip().strip('"').strip("'").lower()
    if not t:
        return False

    # Step A: Exact / hyphen-space interchangeable boundary match (preserves compounds like 'on-orbit', 'in-context')
    if re.search(r"[\u4e00-\u9fff]", t):
        if t in raw_text_lower:
            return True
    else:
        parts = [re.escape(p) for p in re.split(r"[- ]+", t) if p]
        if parts:
            # Allow optional plural 's'/'es' on the final word
            last = parts[-1] + r"(?:es|s)?"
            pat_body = r"[- ]?".join(parts[:-1] + [last]) if len(parts) > 1 else last
            pat = rf"(?<![0-9a-z]){pat_body}(?![0-9a-z])"
            if re.search(pat, raw_text_lower):
                return True

    # Step B: Reordered multi-word phrase match (only when term has >=2 whitespace-separated words)
    ws_words = [w for w in t.split() if w]
    if len(ws_words) < 2:
        return False

    required_units: list[str] = []
    for w in ws_words:
        if "-" in w:
            required_units.append(w)
        else:
            clean_w = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", w)
            if clean_w and clean_w not in STOPWORDS:
                required_units.append(clean_w)
    if not required_units:
        return False

    matched_units = 0
    for unit in required_units:
        if "-" in unit:
            if _term_matches_text(unit, raw_text_lower, stemmed_tokens):
                matched_units += 1
        elif unit in stemmed_tokens or _light_stem(unit) in stemmed_tokens:
            matched_units += 1

    need = len(required_units) if len(required_units) <= 3 else max(2, math.ceil(0.75 * len(required_units)))
    return matched_units >= need


def _record_text_blobs(rec: dict[str, Any]) -> tuple[str, set[str], str, set[str]]:
    title_lower = (rec.get("title") or "").lower()
    full_lower = " ".join(
        [
            rec.get("title") or "",
            rec.get("abstract") or "",
            rec.get("tldr") or "",
            rec.get("venue") or "",
            " ".join(rec.get("topics") or []),
            " ".join(rec.get("keywords") or []),
        ]
    ).lower()
    return title_lower, _stemmed_token_set(title_lower), full_lower, _stemmed_token_set(full_lower)


def matches_exclude_terms(rec: dict[str, Any], exclude_terms: list[str]) -> list[str]:
    """Return list of negative `--exclude` terms found in the record (empty list means clean)."""
    if not exclude_terms:
        return []
    _, _, full_lower, full_stems = _record_text_blobs(rec)
    return [term for term in exclude_terms if _term_matches_text(term, full_lower, full_stems)]


def _extract_query_units(query: str) -> list[str]:
    """Extract quoted phrases and informative tokens from a plain query string."""
    clean_q, _ = strip_meta_noise(query or "")
    if not clean_q:
        return []
    units: list[str] = []
    for m in re.finditer(r'"([^"]+)"', clean_q):
        ph = m.group(1).strip()
        if ph:
            units.append(ph)
    remainder = re.sub(r'"[^"]+"', " ", clean_q)
    remainder = re.sub(r"\b(?:AND|OR|NOT|ANDNOT)\b", " ", remainder)
    for tok in re.split(r"[^0-9a-zA-Z\u4e00-\u9fff-]+", remainder):
        t = tok.strip("-")
        if t and t.lower() not in STOPWORDS and len(t) > 1:
            units.append(t)
    return list(dict.fromkeys(units))


def annotate_record_relevance(
    rec: dict[str, Any],
    blocks: list[list[str]],
    query: str = "",
) -> dict[str, Any]:
    """Compute deterministic `block_coverage` and `title_hit_ratio` for relevance gating and ranking."""
    out = dict(rec)
    title_lower, title_stems, full_lower, full_stems = _record_text_blobs(rec)

    eff_blocks = _effective_blocks_for_relevance(blocks, query)
    if eff_blocks:
        n_blocks = len(eff_blocks)
        full_hits = 0
        title_hits = 0
        for blk in eff_blocks:
            if any(_term_matches_text(term, full_lower, full_stems) for term in blk):
                full_hits += 1
            if any(_term_matches_text(term, title_lower, title_stems) for term in blk):
                title_hits += 1
        b_cov = round(full_hits / n_blocks, 4)
        t_cov = round(title_hits / n_blocks, 4)
        out["matched_blocks"] = full_hits
        out["total_blocks"] = n_blocks
        out["block_coverage"] = b_cov
        out["title_hit_ratio"] = t_cov
        out["_relevance_match"] = round(0.65 * b_cov + 0.35 * t_cov, 4)
        return out

    units = _extract_query_units(query)
    if units:
        n_units = len(units)
        full_hits = sum(1 for u in units if _term_matches_text(u, full_lower, full_stems))
        title_hits = sum(1 for u in units if _term_matches_text(u, title_lower, title_stems))
        q_cov = round(full_hits / n_units, 4)
        t_cov = round(title_hits / n_units, 4)
        out["matched_query_terms"] = full_hits
        out["total_query_terms"] = n_units
        out["block_coverage"] = q_cov
        out["title_hit_ratio"] = t_cov
        out["_relevance_match"] = round(0.60 * q_cov + 0.40 * t_cov, 4)
    return out


def acronym_matches_title(acronym: str, title: str | None) -> bool:
    """Check if an acronym (e.g. 'MADHP') matches contiguous word initials in a paper title."""
    acr = re.sub(r"[^a-zA-Z0-9]", "", acronym or "").lower()
    if len(acr) < 3 or not title:
        return False
    words_all = [w for w in re.split(r"[^a-zA-Z0-9]+", title.lower()) if w]
    if not words_all:
        return False
    initials_all = "".join(w[0] for w in words_all)
    initials_nostop = "".join(w[0] for w in words_all if w not in STOPWORDS)
    return acr in initials_all or acr in initials_nostop


def tokenize_title(title: str | None) -> set[str]:
    if not title:
        return set()
    cleaned = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", " ", title.lower()).strip()
    tokens = [t for t in cleaned.split() if t and t not in STOPWORDS]
    return set(tokens)


def title_jaccard(title_a: str | None, title_b: str | None) -> float:
    ta, tb = tokenize_title(title_a), tokenize_title(title_b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def extract_first_author_surname(authors: list[str] | None) -> str:
    if not authors:
        return ""
    first = str(authors[0]).strip()
    if not first:
        return ""
    if "," in first:
        surname = first.split(",", 1)[0].strip()
    else:
        parts = first.split()
        surname = parts[-1].strip() if parts else first
    return re.sub(r"[^a-zA-Z\u4e00-\u9fff-]+", "", surname).lower()


def strip_html_tags(text: str | None) -> str:
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", no_tags).strip()


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        if isinstance(idxs, list):
            for pos in idxs:
                if isinstance(pos, int):
                    positions.append((pos, word))
    if not positions:
        return ""
    positions.sort(key=lambda pair: pair[0])
    return " ".join(word for _, word in positions).strip()


def http_get_bytes(url: str, timeout: int = DEFAULT_TIMEOUT, mailto: str | None = None) -> bytes:
    ua = f"{USER_AGENT} (mailto:{mailto})" if mailto else USER_AGENT
    req = urllib.request.Request(
        url,
        headers={"User-Agent": ua, "Accept": "application/json, application/atom+xml, */*"},
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt == 0:
                time.sleep(1.2)
                continue
            raise
    raise RuntimeError("Unreachable")


# ---------------------------------------------------------------------------
# Record Factory & Source Parsers (OpenAlex, arXiv, Crossref, Semantic Scholar)
# ---------------------------------------------------------------------------

def _make_record(
    *,
    title: str,
    authors: list[str],
    year: int,
    venue: str,
    doi: str,
    arxiv_id: str,
    url: str,
    open_access_url: str,
    abstract: str,
    citation_count: int | None,
    source_name: str,
    source_rank: int,
    is_preprint: bool,
    angle: str = "",
    openalex_id: str = "",
    influential_citation_count: int | None = None,
    tldr: str = "",
    topics: list[str] | None = None,
    keywords: list[str] | None = None,
    seed_overlap: int = 0,
) -> dict[str, Any]:
    arxiv_base, arxiv_raw = normalize_arxiv(arxiv_id or doi)
    # Do not store 10.48550/arxiv.* as a publisher DOI if we also want publisher priority clean,
    # Wait: keeping real normalized DOI is great because 10.48550/arxiv.* is valid on doi.org!
    norm_doi = normalize_doi(doi)
    evidence_level = "L2 (abstract)" if abstract.strip() else "L3 (metadata-only)"
    rec: dict[str, Any] = {
        "title": title,
        "authors": authors,
        "first_author_surname": extract_first_author_surname(authors),
        "year": year,
        "venue": venue,
        "doi": norm_doi,
        "arxiv_id": arxiv_raw,
        "arxiv_base": arxiv_base,
        "openalex_id": normalize_openalex_id(openalex_id),
        "url": url,
        "open_access_url": open_access_url,
        "abstract": abstract,
        "tldr": tldr,
        "citation_count": citation_count if isinstance(citation_count, int) else None,
        "influential_citation_count": (
            influential_citation_count if isinstance(influential_citation_count, int) else None
        ),
        "evidence_level": evidence_level,
        "is_preprint": is_preprint,
        "primary_source": source_name,
        "verified_by": [source_name],
        "best_rank": source_rank,
        "angles": [angle] if angle else [],
    }
    if topics:
        rec["topics"] = topics
    if keywords:
        rec["keywords"] = keywords
    if seed_overlap > 0:
        rec["seed_overlap"] = seed_overlap
    return rec


def _parse_openalex_work(item: dict[str, Any], rank: int = 1, angle: str = "") -> dict[str, Any] | None:
    title = (item.get("display_name") or item.get("title") or "").strip()
    if not title:
        return None
    doi = normalize_doi(item.get("doi"))
    authors = [
        (a.get("author") or {}).get("display_name", "").strip()
        for a in (item.get("authorships") or [])
        if (a.get("author") or {}).get("display_name")
    ]
    year = item.get("publication_year") or 0
    primary_loc = item.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    venue = (source_obj.get("display_name") or "").strip()
    landing = (primary_loc.get("landing_page_url") or "").strip()
    oa_url = ((item.get("open_access") or {}).get("oa_url") or "").strip()
    arxiv_base, arxiv_raw = normalize_arxiv(doi or landing or oa_url)
    if not arxiv_base:
        for loc in item.get("locations") or []:
            cand_url = loc.get("landing_page_url") or loc.get("pdf_url") or ""
            arxiv_base, arxiv_raw = normalize_arxiv(cand_url)
            if arxiv_base:
                break

    abstract = reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
    oa_id = normalize_openalex_id(item.get("id"))
    best_url = (
        (f"https://doi.org/{doi}" if doi else "")
        or landing
        or oa_url
        or (item.get("id") or "")
    )
    topics = [
        t.get("display_name", "").strip()
        for t in (item.get("topics") or [])[:4]
        if t.get("display_name")
    ]
    keywords = [
        k.get("display_name", "").strip()
        for k in (item.get("keywords") or [])[:6]
        if k.get("display_name")
    ]
    is_arxiv_doi = doi.startswith("10.48550/arxiv.")
    rec = _make_record(
        title=title,
        authors=authors,
        year=int(year) if isinstance(year, int) else 0,
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_raw,
        url=best_url,
        open_access_url=oa_url,
        abstract=abstract,
        citation_count=item.get("cited_by_count"),
        source_name="openalex",
        source_rank=rank,
        is_preprint=(
            "arxiv" in venue.lower()
            or item.get("type") == "preprint"
            or is_arxiv_doi
            or (bool(arxiv_base) and not doi)
        ),
        angle=angle,
        openalex_id=oa_id,
        topics=topics,
        keywords=keywords,
    )
    work_type = (item.get("type") or "").strip().lower()
    if work_type:
        rec["work_type"] = work_type
    return rec


_OA_SCOPED_SEARCH_PREFIXES: tuple[str, ...] = (
    "title.search:",
    "title_and_abstract.search:",
    "abstract.search:",
    "display_name.search:",
    "default.search:",
    "fulltext.search:",
)


def search_openalex(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
    sort: str = "balanced",
    reviews_only: bool = False,
    work_type: str | None = None,
    mailto: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    extra_filters: list[str] | None = None,
    use_search_param: bool | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "per-page": str(max(1, min(limit, 50))),
    }
    filters: list[str] = list(extra_filters or [])
    has_scoped_search = any(
        f.strip().lower().startswith(_OA_SCOPED_SEARCH_PREFIXES) for f in filters
    )
    send_search = (not has_scoped_search) if use_search_param is None else bool(use_search_param)
    if send_search and query:
        params["search"] = query
    if from_year:
        filters.append(f"from_publication_date:{from_year}-01-01")
    if to_year:
        filters.append(f"to_publication_date:{to_year}-12-31")
    if reviews_only:
        filters.append("type:review")
    elif work_type:
        filters.append(f"type:{work_type}")
    if filters:
        params["filter"] = ",".join(filters)
    if sort == "citations":
        params["sort"] = "cited_by_count:desc"
    elif sort == "recent":
        params["sort"] = "publication_date:desc"
    if mailto:
        params["mailto"] = mailto

    url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
    payload = json.loads(http_get_bytes(url, timeout=timeout, mailto=mailto).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for rank, item in enumerate(payload.get("results") or [], start=1):
        rec = _parse_openalex_work(item, rank=rank)
        if rec:
            results.append(rec)
    return results


def search_arxiv(
    compiled_query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
    sort: str = "balanced",
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict[str, Any]]:
    sort_by = "submittedDate" if sort == "recent" else "relevance"
    params = {
        "search_query": compiled_query,
        "start": "0",
        "max_results": str(max(1, min(limit * 2 if (from_year or to_year) else limit, 50))),
        "sortBy": sort_by,
        "sortOrder": "descending",
    }
    url = f"https://export.arxiv.org/api/query?{urllib.parse.urlencode(params)}"
    xml_bytes = http_get_bytes(url, timeout=timeout)
    root = ET.fromstring(xml_bytes)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

    results: list[dict[str, Any]] = []
    rank = 0
    for entry in root.findall("atom:entry", ns):
        title_el = entry.find("atom:title", ns)
        title = re.sub(r"\s+", " ", (title_el.text or "")).strip() if title_el is not None else ""
        if not title or title.lower() == "error":
            continue
        id_el = entry.find("atom:id", ns)
        id_url = (id_el.text or "").strip() if id_el is not None else ""
        arxiv_base, arxiv_raw = normalize_arxiv(id_url)
        pub_el = entry.find("atom:published", ns)
        pub_str = (pub_el.text or "").strip() if pub_el is not None else ""
        year = int(pub_str[:4]) if len(pub_str) >= 4 and pub_str[:4].isdigit() else 0

        if from_year and year and year < from_year:
            continue
        if to_year and year and year > to_year:
            continue

        authors = [
            re.sub(r"\s+", " ", (a.find("atom:name", ns).text or "")).strip()
            for a in entry.findall("atom:author", ns)
            if a.find("atom:name", ns) is not None and (a.find("atom:name", ns).text or "").strip()
        ]
        summary_el = entry.find("atom:summary", ns)
        abstract = re.sub(r"\s+", " ", (summary_el.text or "")).strip() if summary_el is not None else ""
        doi_el = entry.find("arxiv:doi", ns)
        doi = normalize_doi(doi_el.text if doi_el is not None else "")
        jref_el = entry.find("arxiv:journal_ref", ns)
        journal_ref = re.sub(r"\s+", " ", (jref_el.text or "")).strip() if jref_el is not None else ""
        primary_cat_el = entry.find("arxiv:primary_category", ns)
        primary_cat = primary_cat_el.attrib.get("term", "") if primary_cat_el is not None else ""

        venue = journal_ref or (f"arXiv preprint ({primary_cat})" if primary_cat else "arXiv preprint")
        abs_url = f"https://arxiv.org/abs/{arxiv_base}" if arxiv_base else id_url
        pdf_url = f"https://arxiv.org/pdf/{arxiv_base}.pdf" if arxiv_base else ""

        rank += 1
        results.append(
            _make_record(
                title=title,
                authors=authors,
                year=year,
                venue=venue,
                doi=doi,
                arxiv_id=arxiv_raw,
                url=abs_url,
                open_access_url=pdf_url or abs_url,
                abstract=abstract,
                citation_count=None,
                source_name="arxiv",
                source_rank=rank,
                is_preprint=not bool(journal_ref),
            )
        )
        if len(results) >= limit:
            break
    return results


def _extract_crossref_year(item: dict[str, Any]) -> int:
    for key in ("published-print", "published-online", "issued", "created"):
        parts = ((item.get(key) or {}).get("date-parts") or [[]])[0]
        if parts and isinstance(parts[0], int):
            return parts[0]
    return 0


def search_crossref(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
    sort: str = "balanced",
    reviews_only: bool = False,
    mailto: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    title_only: bool = False,
    author_hint: str | None = None,
) -> list[dict[str, Any]]:
    q_eff = f"{query} review survey" if reviews_only else query
    params: dict[str, str] = {
        ("query.title" if title_only else "query.bibliographic"): q_eff,
        "rows": str(max(1, min(limit, 50))),
    }
    if author_hint:
        params["query.author"] = author_hint
    filters: list[str] = []
    if from_year:
        filters.append(f"from-pub-date:{from_year}-01-01")
    if to_year:
        filters.append(f"until-pub-date:{to_year}-12-31")
    if filters:
        params["filter"] = ",".join(filters)
    if sort == "citations":
        params["sort"] = "is-referenced-by-count"
        params["order"] = "desc"
    elif sort == "recent":
        params["sort"] = "published"
        params["order"] = "desc"
    if mailto:
        params["mailto"] = mailto

    url = f"https://api.crossref.org/works?{urllib.parse.urlencode(params)}"
    payload = json.loads(http_get_bytes(url, timeout=timeout, mailto=mailto).decode("utf-8"))
    items = ((payload.get("message") or {}).get("items") or [])
    results: list[dict[str, Any]] = []

    for rank, item in enumerate(items, start=1):
        titles = item.get("title") or []
        title = strip_html_tags(titles[0]) if titles else ""
        if not title:
            continue
        doi = normalize_doi(item.get("DOI"))
        authors: list[str] = []
        for a in item.get("author") or []:
            given = (a.get("given") or "").strip()
            family = (a.get("family") or "").strip()
            full = f"{given} {family}".strip() or (a.get("name") or "").strip()
            if full:
                authors.append(full)
        year = _extract_crossref_year(item)
        containers = item.get("container-title") or []
        venue = strip_html_tags(containers[0]) if containers else (item.get("publisher") or "").strip()
        abstract = strip_html_tags(item.get("abstract"))
        url_val = f"https://doi.org/{doi}" if doi else (item.get("URL") or "")
        results.append(
            _make_record(
                title=title,
                authors=authors,
                year=year,
                venue=venue,
                doi=doi,
                arxiv_id="",
                url=url_val,
                open_access_url="",
                abstract=abstract,
                citation_count=item.get("is-referenced-by-count"),
                source_name="crossref",
                source_rank=rank,
                is_preprint=(item.get("type") == "posted-content" or doi.startswith("10.48550/arxiv.")),
            )
        )
    return results


def _parse_s2_paper(item: dict[str, Any], rank: int = 1, angle: str = "") -> dict[str, Any] | None:
    title = (item.get("title") or "").strip()
    if not title:
        return None
    ext = item.get("externalIds") or {}
    doi = normalize_doi(ext.get("DOI"))
    arxiv_raw = str(ext.get("ArXiv") or "").strip()
    authors = [(a.get("name") or "").strip() for a in (item.get("authors") or []) if (a.get("name") or "").strip()]
    year = int(item.get("year") or 0)
    venue = (item.get("venue") or "").strip()
    oa_pdf = ((item.get("openAccessPdf") or {}).get("url") or "").strip()
    abstract = (item.get("abstract") or "").strip()
    tldr_text = ((item.get("tldr") or {}).get("text") or "").strip()
    url_val = (
        (f"https://doi.org/{doi}" if doi else "")
        or (f"https://arxiv.org/abs/{arxiv_raw}" if arxiv_raw else "")
        or (item.get("url") or "").strip()
    )
    if not url_val:
        return None
    return _make_record(
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_raw,
        url=url_val,
        open_access_url=oa_pdf,
        abstract=abstract,
        citation_count=item.get("citationCount"),
        influential_citation_count=item.get("influentialCitationCount"),
        tldr=tldr_text,
        source_name="s2",
        source_rank=rank,
        is_preprint=("arxiv" in venue.lower() or (bool(arxiv_raw) and not doi)),
        angle=angle,
    )


def search_semantic_scholar(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "query": query,
        "limit": str(max(1, min(limit, 30))),
        "fields": "title,authors,year,venue,externalIds,url,openAccessPdf,abstract,citationCount,influentialCitationCount,tldr",
    }
    if from_year or to_year:
        y_start = str(from_year) if from_year else ""
        y_end = str(to_year) if to_year else ""
        params["year"] = f"{y_start}-{y_end}"
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?{urllib.parse.urlencode(params)}"
    payload = json.loads(http_get_bytes(url, timeout=timeout).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for rank, item in enumerate(payload.get("data") or [], start=1):
        rec = _parse_s2_paper(item, rank=rank)
        if rec:
            results.append(rec)
    return results


# ---------------------------------------------------------------------------
# Unified 3-Tier Deduplication, Merging & Ranking Engine
# ---------------------------------------------------------------------------

def records_are_duplicate(a: dict[str, Any], b: dict[str, Any]) -> bool:
    oa_a = normalize_openalex_id(a.get("openalex_id"))
    oa_b = normalize_openalex_id(b.get("openalex_id"))
    if oa_a and oa_b and oa_a == oa_b:
        return True

    doi_a, doi_b = normalize_doi(a.get("doi")), normalize_doi(b.get("doi"))
    # Avoid treating an arXiv-DOI vs publisher-DOI of the SAME paper as non-duplicates:
    # if both have non-arxiv DOIs (or identical DOIs), compare directly!
    if doi_a and doi_b:
        if doi_a == doi_b:
            return True
        if not doi_a.startswith("10.48550/arxiv.") and not doi_b.startswith("10.48550/arxiv."):
            return False

    ax_a = a.get("arxiv_base") or normalize_arxiv(a.get("arxiv_id") or a.get("doi"))[0]
    ax_b = b.get("arxiv_base") or normalize_arxiv(b.get("arxiv_id") or b.get("doi"))[0]
    if ax_a and ax_b:
        return ax_a == ax_b

    # Fallback: first-author surname exact match AND title Jaccard >= 0.90
    sur_a = a.get("first_author_surname") or extract_first_author_surname(a.get("authors"))
    sur_b = b.get("first_author_surname") or extract_first_author_surname(b.get("authors"))
    if sur_a and sur_b and sur_a == sur_b:
        if title_jaccard(a.get("title"), b.get("title")) >= 0.90:
            return True
    return False


def _record_completeness_score(rec: dict[str, Any]) -> tuple[int, int, int, int]:
    """Higher tuple wins as the primary record during duplicate merge."""
    doi = normalize_doi(rec.get("doi"))
    has_pub_doi = 1 if (doi and not doi.startswith("10.48550/arxiv.")) else 0
    is_published = 0 if rec.get("is_preprint") else 1
    has_venue = 1 if (rec.get("venue") or "").strip() and "arxiv" not in (rec.get("venue") or "").lower() else 0
    src_prio = SOURCE_PRIORITY.get(str(rec.get("primary_source") or ""), 0)
    cites = rec.get("citation_count") or 0
    return (is_published, has_pub_doi + has_venue, src_prio, cites)


def merge_duplicate_records(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    winner, loser = (a, b) if _record_completeness_score(a) >= _record_completeness_score(b) else (b, a)
    merged = dict(winner)

    # Prefer publisher DOI over 10.48550/arxiv.* DOI
    w_doi = normalize_doi(merged.get("doi"))
    l_doi = normalize_doi(loser.get("doi"))
    if (not w_doi or w_doi.startswith("10.48550/arxiv.")) and l_doi and not l_doi.startswith("10.48550/arxiv."):
        merged["doi"] = l_doi
        merged["url"] = f"https://doi.org/{l_doi}"
    elif not w_doi and l_doi:
        merged["doi"] = l_doi

    if not merged.get("arxiv_id") and loser.get("arxiv_id"):
        merged["arxiv_id"] = loser["arxiv_id"]
        merged["arxiv_base"] = loser.get("arxiv_base") or normalize_arxiv(loser["arxiv_id"])[0]
    if not merged.get("openalex_id") and loser.get("openalex_id"):
        merged["openalex_id"] = loser["openalex_id"]
    if len(loser.get("abstract") or "") > len(merged.get("abstract") or ""):
        merged["abstract"] = loser["abstract"]
    if not merged.get("tldr") and loser.get("tldr"):
        merged["tldr"] = loser["tldr"]
    if not merged.get("open_access_url") and loser.get("open_access_url"):
        merged["open_access_url"] = loser["open_access_url"]
    if len(loser.get("authors") or []) > len(merged.get("authors") or []):
        merged["authors"] = loser["authors"]
        merged["first_author_surname"] = extract_first_author_surname(loser["authors"])
    if not merged.get("year") and loser.get("year"):
        merged["year"] = loser["year"]
    if not merged.get("venue") and loser.get("venue"):
        merged["venue"] = loser["venue"]

    for count_key in ("citation_count", "influential_citation_count"):
        c_w = merged.get(count_key)
        c_l = loser.get(count_key)
        if isinstance(c_w, int) and isinstance(c_l, int):
            merged[count_key] = max(c_w, c_l)
        elif isinstance(c_l, int):
            merged[count_key] = c_l

    for list_key in ("topics", "keywords"):
        combined = list(dict.fromkeys((merged.get(list_key) or []) + (loser.get(list_key) or [])))
        if combined:
            merged[list_key] = combined[:6]

    overlap = int(winner.get("seed_overlap") or 0) + int(loser.get("seed_overlap") or 0)
    if overlap > 0:
        merged["seed_overlap"] = overlap

    merged["verified_by"] = sorted(set(winner.get("verified_by") or []) | set(loser.get("verified_by") or []))
    merged["angles"] = sorted(set(winner.get("angles") or []) | set(loser.get("angles") or []))
    merged["best_rank"] = min(int(winner.get("best_rank") or 999), int(loser.get("best_rank") or 999))
    merged["evidence_level"] = "L2 (abstract)" if (merged.get("abstract") or "").strip() else "L3 (metadata-only)"
    if merged.get("doi") and not merged.get("url"):
        merged["url"] = f"https://doi.org/{merged['doi']}"
    return merged


def _normalize_input_record(rec: dict[str, Any]) -> dict[str, Any]:
    out = dict(rec)
    out["doi"] = normalize_doi(out.get("doi"))
    ax_base, ax_raw = normalize_arxiv(out.get("arxiv_id") or out.get("doi"))
    if ax_base:
        out["arxiv_base"] = ax_base
        out["arxiv_id"] = out.get("arxiv_id") if normalize_arxiv(out.get("arxiv_id"))[0] else ax_raw
    else:
        out["arxiv_base"] = ""
    if out.get("openalex_id"):
        out["openalex_id"] = normalize_openalex_id(out.get("openalex_id"))
    if not out.get("first_author_surname") and out.get("authors"):
        out["first_author_surname"] = extract_first_author_surname(out.get("authors"))
    if not out.get("angles") and out.get("angle"):
        out["angles"] = [str(out["angle"])]
    out["evidence_level"] = "L2 (abstract)" if (out.get("abstract") or "").strip() else "L3 (metadata-only)"
    return out


def deduplicate_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    for raw_rec in records:
        rec = _normalize_input_record(raw_rec)
        matched_idx = None
        for idx, existing in enumerate(unique):
            if records_are_duplicate(existing, rec):
                matched_idx = idx
                break
        if matched_idx is None:
            unique.append(rec)
        else:
            unique[matched_idx] = merge_duplicate_records(unique[matched_idx], rec)
    return unique


def rank_records(
    records: list[dict[str, Any]],
    sort: str = "balanced",
    current_year: int | None = None,
) -> list[dict[str, Any]]:
    if not records:
        return []
    eff_year = current_year if current_year is not None else dt.date.today().year
    if sort == "recent":
        return sorted(
            records,
            key=lambda r: (
                int(r.get("year") or 0),
                int(r.get("seed_overlap") or 0),
                int(r.get("citation_count") or 0),
                -int(r.get("best_rank") or 999),
            ),
            reverse=True,
        )
    if sort == "citations":
        return sorted(
            records,
            key=lambda r: (
                int(r.get("citation_count") or 0),
                int(r.get("influential_citation_count") or 0),
                int(r.get("year") or 0),
                -int(r.get("best_rank") or 999),
            ),
            reverse=True,
        )

    # Balanced: relevance + recency + log_citations + multi-source corroboration + multi-seed snowball overlap
    max_log_cite = max((math.log1p(max(0, int(r.get("citation_count") or 0))) for r in records), default=1.0) or 1.0
    scored: list[tuple[float, dict[str, Any]]] = []
    for r in records:
        rank_val = max(1, int(r.get("best_rank") or 20))
        engine_rel = 1.0 / (1.0 + 0.25 * (rank_val - 1))
        year = int(r.get("year") or 0)
        age = max(0, eff_year - year) if year else 15
        recency_score = max(0.0, 1.0 - min(age, 15) / 15.0)
        cite_score = math.log1p(max(0, int(r.get("citation_count") or 0))) / max_log_cite
        n_sources = len(r.get("verified_by") or [])
        corroboration_bonus = min(0.12, 0.05 * max(0, n_sources - 1))
        overlap_bonus = min(0.25, 0.12 * max(0, int(r.get("seed_overlap") or 0) - 1))
        infl_bonus = 0.03 if int(r.get("influential_citation_count") or 0) >= 5 else 0.0

        out = dict(r)
        lexical_rel = out.pop("_relevance_match", None)
        if lexical_rel is None:
            total = round(
                0.48 * engine_rel
                + 0.28 * recency_score
                + 0.24 * cite_score
                + corroboration_bonus
                + overlap_bonus
                + infl_bonus,
                4,
            )
        else:
            combined_rel = 0.38 * engine_rel + 0.62 * float(lexical_rel)
            full_cov_bonus = 0.08 if float(out.get("block_coverage") or 0.0) >= 0.999 else 0.0
            title_cov_bonus = 0.06 if float(out.get("title_hit_ratio") or 0.0) >= 0.999 else 0.0
            total = round(
                0.50 * combined_rel
                + 0.26 * recency_score
                + 0.24 * cite_score
                + corroboration_bonus
                + overlap_bonus
                + infl_bonus
                + full_cov_bonus
                + title_cov_bonus,
                4,
            )
        out["score"] = total
        scored.append((total, out))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored]


# ---------------------------------------------------------------------------
# Subcommands: locate, probe, search, snowball, verify, dedup, export-queries
# ---------------------------------------------------------------------------

def _compile_arxiv_title_query(clean_q: str, author_hint: str | None = None) -> str:
    tokens = _extract_query_units(clean_q)
    if not tokens:
        tokens = [w for w in re.split(r"\s+", clean_q.strip()) if w]
    parts = [f"ti:{_quote_if_phrase(tok)}" for tok in tokens[:8]]
    expr = " AND ".join(parts) if parts else f"ti:{_quote_if_phrase(clean_q)}"
    if author_hint:
        expr = f"({expr}) AND au:{_quote_if_phrase(author_hint)}"
    return expr


def score_locate_candidate(
    rec: dict[str, Any],
    clean_q: str,
    author_hint: str | None = None,
    year_hint: int | None = None,
    venue_hint: str | None = None,
    max_log_cite: float = 1.0,
) -> dict[str, Any]:
    """Score a candidate specifically for known-item / single-paper lookup precision."""
    out = dict(rec)
    title_str = rec.get("title") or ""
    title_lower, title_stems, full_lower, full_stems = _record_text_blobs(rec)

    q_units = _extract_query_units(clean_q)
    if not q_units:
        q_units = [w for w in re.split(r"[^0-9a-zA-Z\u4e00-\u9fff]+", clean_q.lower()) if w]

    title_hits = 0
    full_hits = 0
    has_acronym_init_match = False
    for u in q_units:
        in_title = _term_matches_text(u, title_lower, title_stems)
        if not in_title and acronym_matches_title(u, title_str):
            in_title = True
            has_acronym_init_match = True
        if in_title:
            title_hits += 1
            full_hits += 1
        elif _term_matches_text(u, full_lower, full_stems):
            full_hits += 1

    n_u = max(1, len(q_units))
    title_recall = title_hits / n_u
    full_recall = full_hits / n_u
    jacc = title_jaccard(clean_q, title_str)

    norm_q = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", clean_q.lower()).strip()
    norm_t = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", title_lower).strip()
    exact_bonus = 0.0
    if norm_q and norm_q == norm_t:
        exact_bonus = 0.24
    elif norm_q and len(norm_q) >= 10 and (norm_t.startswith(norm_q) or norm_q in norm_t):
        exact_bonus = 0.14
    elif has_acronym_init_match or any(
        len(u) >= 3 and re.match(rf"^{re.escape(u.lower())}\s*[:\-]", title_lower) for u in q_units
    ):
        exact_bonus = 0.10

    author_adj = 0.0
    author_matched = None
    if author_hint:
        want_au = re.sub(r"[^a-zA-Z\u4e00-\u9fff-]+", "", author_hint).lower()
        if want_au:
            first_sur = (rec.get("first_author_surname") or "").lower()
            all_authors = " ".join(rec.get("authors") or []).lower()
            if want_au == first_sur or (first_sur and want_au in first_sur):
                author_adj = 0.18
                author_matched = "first_author"
            elif want_au in all_authors:
                author_adj = 0.12
                author_matched = "co_author"
            elif rec.get("authors"):
                author_adj = -0.25
                author_matched = "mismatch"

    year_adj = 0.0
    if year_hint:
        ry = int(rec.get("year") or 0)
        if ry == year_hint:
            year_adj = 0.10
        elif ry and abs(ry - year_hint) == 1:
            year_adj = 0.05
        elif ry and abs(ry - year_hint) >= 2:
            year_adj = -0.18

    venue_adj = 0.0
    if venue_hint:
        v_tokens = _stemmed_token_set(venue_hint)
        rec_v_tokens = _stemmed_token_set(rec.get("venue"))
        if v_tokens and (v_tokens & rec_v_tokens):
            venue_adj = 0.08

    cite_tiebreak = 0.08 * (math.log1p(max(0, int(rec.get("citation_count") or 0))) / max(1.0, max_log_cite))
    score = round(
        0.42 * title_recall
        + 0.18 * jacc
        + 0.12 * full_recall
        + exact_bonus
        + author_adj
        + year_adj
        + venue_adj
        + cite_tiebreak,
        4,
    )

    if (norm_q and norm_q == norm_t) or (title_recall >= 0.85 and score >= 0.60 and author_matched != "mismatch"):
        confidence = "HIGH"
    elif score >= 0.42 or (full_recall >= 0.75 and author_matched != "mismatch"):
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    out["locate_score"] = score
    out["title_recall"] = round(title_recall, 4)
    out["full_recall"] = round(full_recall, 4)
    out["match_confidence"] = confidence
    if author_matched:
        out["author_check"] = author_matched
    return out


def cmd_locate(args: argparse.Namespace) -> None:
    """Fast, high-precision known-item lookup for a specific paper (by partial title, acronym, author, year, or ID)."""
    raw_q = (args.query or args.title or "").strip()
    if not raw_q:
        raise SystemExit("Error: Provide --query (or --title) to locate a specific paper.")

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    errors: dict[str, str] = {}
    candidates: list[dict[str, Any]] = []

    # 1. Instant exact-ID fast path if query contains a DOI or arXiv ID
    direct_doi = normalize_doi(raw_q)
    direct_ax, _ = normalize_arxiv(raw_q)
    if direct_doi or direct_ax:
        oa_work = _resolve_openalex_seed(direct_doi or direct_ax, mailto=args.mailto, timeout=args.timeout)
        if oa_work:
            parsed = _parse_openalex_work(oa_work, rank=1, angle="exact-id")
            if parsed:
                candidates.append(parsed)
        if direct_doi and "crossref" in sources:
            try:
                url = f"https://api.crossref.org/works/{urllib.parse.quote(direct_doi, safe='')}"
                data = json.loads(http_get_bytes(url, timeout=args.timeout, mailto=args.mailto).decode("utf-8"))
                item = data.get("message") or {}
                titles = item.get("title") or []
                if titles:
                    authors = [
                        f"{(a.get('given') or '').strip()} {(a.get('family') or '').strip()}".strip()
                        for a in (item.get("author") or [])
                    ]
                    candidates.append(
                        _make_record(
                            title=strip_html_tags(titles[0]),
                            authors=[a for a in authors if a],
                            year=_extract_crossref_year(item),
                            venue=strip_html_tags((item.get("container-title") or [""])[0]),
                            doi=direct_doi,
                            arxiv_id=direct_ax,
                            url=f"https://doi.org/{direct_doi}",
                            open_access_url="",
                            abstract=strip_html_tags(item.get("abstract")),
                            citation_count=item.get("is-referenced-by-count"),
                            source_name="crossref",
                            source_rank=1,
                            is_preprint=(item.get("type") == "posted-content" or direct_doi.startswith("10.48550/arxiv.")),
                            angle="exact-id",
                        )
                    )
            except Exception as exc:
                errors["crossref_id"] = str(exc)
        if direct_ax and "arxiv" in sources and not candidates:
            try:
                url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(direct_ax)}"
                root = ET.fromstring(http_get_bytes(url, timeout=args.timeout))
                ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
                for entry in root.findall("atom:entry", ns):
                    t_el = entry.find("atom:title", ns)
                    t_txt = re.sub(r"\s+", " ", (t_el.text or "")).strip() if t_el is not None else ""
                    if t_txt and t_txt.lower() != "error":
                        authors = [
                            (a.find("atom:name", ns).text or "").strip()
                            for a in entry.findall("atom:author", ns)
                            if a.find("atom:name", ns) is not None
                        ]
                        pub_el = entry.find("atom:published", ns)
                        pub_str = (pub_el.text or "").strip() if pub_el is not None else ""
                        yr = int(pub_str[:4]) if len(pub_str) >= 4 and pub_str[:4].isdigit() else 0
                        s_el = entry.find("atom:summary", ns)
                        abs_txt = re.sub(r"\s+", " ", (s_el.text or "")).strip() if s_el is not None else ""
                        doi_el = entry.find("arxiv:doi", ns)
                        candidates.append(
                            _make_record(
                                title=t_txt,
                                authors=[a for a in authors if a],
                                year=yr,
                                venue="arXiv preprint",
                                doi=normalize_doi(doi_el.text if doi_el is not None else ""),
                                arxiv_id=direct_ax,
                                url=f"https://arxiv.org/abs/{direct_ax}",
                                open_access_url=f"https://arxiv.org/pdf/{direct_ax}.pdf",
                                abstract=abs_txt,
                                citation_count=None,
                                source_name="arxiv",
                                source_rank=1,
                                is_preprint=True,
                                angle="exact-id",
                            )
                        )
            except Exception as exc:
                errors["arxiv_id"] = str(exc)

        merged_id = deduplicate_records(candidates)
        for m in merged_id:
            m["locate_score"] = 1.0
            m["match_confidence"] = "HIGH"
        payload = {
            "status": "ok" if merged_id else "not_found",
            "mode": "exact_id",
            "query": raw_q,
            "returned_count": len(merged_id[: args.limit]),
            "errors": errors,
            "matches": merged_id[: args.limit],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        _write_out_file(args.out, text + "\n")
        print(text)
        return

    clean_q, _ = strip_meta_noise(raw_q)
    y_from = (args.year - 1) if args.year else None
    y_to = (args.year + 1) if args.year else None
    q_units = _extract_query_units(clean_q)
    oa_author_filter = [f"raw_author_name.search:{_sanitize_oa_filter_term(args.author)}"] if args.author else []

    # 2. Tier-1: Strict Title-Field Locked Lookup
    if "openalex" in sources:
        try:
            oa_blocks = [[u] for u in q_units[:7]] if q_units else []
            title_filters = compile_openalex_search_filters(None if oa_blocks else clean_q, oa_blocks, field_scope="title") + oa_author_filter
            candidates.extend(
                search_openalex(
                    clean_q,
                    limit=8,
                    from_year=y_from,
                    to_year=y_to,
                    mailto=args.mailto,
                    timeout=args.timeout,
                    extra_filters=title_filters,
                )
            )
        except Exception as exc:
            errors["openalex_title"] = str(exc)

    if "crossref" in sources:
        try:
            candidates.extend(
                search_crossref(
                    clean_q,
                    limit=8,
                    from_year=y_from,
                    to_year=y_to,
                    mailto=args.mailto,
                    timeout=args.timeout,
                    title_only=True,
                    author_hint=args.author,
                )
            )
        except Exception as exc:
            errors["crossref_title"] = str(exc)

    if "arxiv" in sources:
        try:
            ax_ti_q = _compile_arxiv_title_query(clean_q, author_hint=args.author)
            candidates.extend(
                search_arxiv(ax_ti_q, limit=8, from_year=y_from, to_year=y_to, timeout=args.timeout)
            )
        except Exception as exc:
            errors["arxiv_title"] = str(exc)

    # 3. Tier-2: Title+Abstract Rescue (catches acronyms introduced only in abstract, e.g. 'MADHP', or short queries)
    has_likely_acronym = any(
        len(u) >= 3 and sum(1 for c in u if c.isupper()) >= 2 for u in re.findall(r"[A-Za-z0-9-]+", raw_q)
    )
    dedup_tier1 = deduplicate_records(candidates)
    max_cite_t1 = max((math.log1p(max(0, int(r.get("citation_count") or 0))) for r in dedup_tier1), default=1.0) or 1.0
    has_high_t1 = any(
        score_locate_candidate(r, clean_q, args.author, args.year, args.venue, max_cite_t1)["match_confidence"] == "HIGH"
        for r in dedup_tier1
    )

    if not has_high_t1 or has_likely_acronym or len(q_units) <= 3:
        if "openalex" in sources:
            try:
                oa_blocks = [[u] for u in q_units[:6]] if q_units else []
                ta_filters = compile_openalex_search_filters(None if oa_blocks else clean_q, oa_blocks, field_scope="title_and_abstract") + oa_author_filter
                candidates.extend(
                    search_openalex(
                        clean_q,
                        limit=8,
                        from_year=y_from,
                        to_year=y_to,
                        mailto=args.mailto,
                        timeout=args.timeout,
                        extra_filters=ta_filters,
                    )
                )
            except Exception as exc:
                errors["openalex_ta"] = str(exc)

        if "arxiv" in sources:
            try:
                ax_all_q = compile_arxiv_raw_query(clean_q)
                if args.author:
                    ax_all_q = f"({ax_all_q}) AND au:{_quote_if_phrase(args.author)}"
                candidates.extend(
                    search_arxiv(ax_all_q, limit=6, from_year=y_from, to_year=y_to, timeout=args.timeout)
                )
            except Exception as exc:
                errors["arxiv_ta"] = str(exc)

        if "s2" in sources or "semanticscholar" in sources:
            try:
                s2_q = f"{clean_q} {args.author or ''}".strip()
                candidates.extend(
                    search_semantic_scholar(s2_q, limit=6, from_year=y_from, to_year=y_to, timeout=args.timeout)
                )
            except Exception as exc:
                errors["s2"] = str(exc)

    merged = deduplicate_records(candidates)
    max_log_cite = max((math.log1p(max(0, int(r.get("citation_count") or 0))) for r in merged), default=1.0) or 1.0
    scored = [
        score_locate_candidate(
            r,
            clean_q=clean_q,
            author_hint=args.author,
            year_hint=args.year,
            venue_hint=args.venue,
            max_log_cite=max_log_cite,
        )
        for r in merged
    ]
    scored.sort(
        key=lambda r: (
            float(r.get("locate_score") or 0.0),
            int(r.get("citation_count") or 0),
        ),
        reverse=True,
    )

    # Prune low-overlap Crossref tail noise unless nothing else matched
    strong = [r for r in scored if float(r.get("locate_score") or 0.0) >= 0.28 and float(r.get("full_recall") or 0.0) > 0]
    final_matches = (strong if strong else scored)[: args.limit]

    payload = {
        "status": "ok" if final_matches else "not_found",
        "mode": "known_item_locate",
        "query": raw_q,
        "author_hint": args.author or "",
        "year_hint": args.year,
        "venue_hint": args.venue or "",
        "candidates_inspected": len(merged),
        "returned_count": len(final_matches),
        "top_confidence": final_matches[0]["match_confidence"] if final_matches else "NONE",
        "errors": errors,
        "matches": final_matches,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, text + "\n")
    print(text)


def cmd_probe(args: argparse.Namespace) -> None:
    """Fast probe for fuzzy topics: surfaces real academic terminology, OpenAlex topics, venues & seed papers."""
    clean_q, stripped = strip_meta_noise(args.query)
    exclude_terms = parse_exclude_terms(getattr(args, "exclude", None))
    errors: dict[str, str] = {}
    hits: list[dict[str, Any]] = []

    try:
        oa_filters = compile_openalex_search_filters(clean_q, [], exclude_terms=exclude_terms, field_scope="title_and_abstract")
        oa_q = compile_query_for_source(clean_q, [], "openalex", exclude_terms=exclude_terms)
        oa_hits = search_openalex(
            oa_q,
            limit=args.limit,
            mailto=args.mailto,
            timeout=args.timeout,
            extra_filters=oa_filters,
        )
        if not oa_hits:
            # Probe is exploratory: if strict title_and_abstract yields 0 for rough terms, fall back to OpenAlex search
            oa_hits = search_openalex(oa_q, limit=args.limit, mailto=args.mailto, timeout=args.timeout)
        hits.extend(oa_hits)
    except Exception as exc:
        errors["openalex"] = str(exc)

    try:
        ax_q = compile_query_for_source(clean_q, [], "arxiv", exclude_terms=exclude_terms)
        hits.extend(search_arxiv(ax_q, limit=max(4, args.limit // 2), timeout=args.timeout))
    except Exception as exc:
        errors["arxiv"] = str(exc)

    deduped_raw = deduplicate_records(hits)
    if exclude_terms:
        deduped_raw = [r for r in deduped_raw if not matches_exclude_terms(r, exclude_terms)]
    deduped = rank_records(deduped_raw, sort="balanced")
    topic_counter: collections.Counter[str] = collections.Counter()
    kw_counter: collections.Counter[str] = collections.Counter()
    venue_counter: collections.Counter[str] = collections.Counter()
    bigram_counter: collections.Counter[str] = collections.Counter()

    for rec in deduped:
        for t in rec.get("topics") or []:
            topic_counter[t] += 1
        for k in rec.get("keywords") or []:
            kw_counter[k.lower()] += 1
        v = (rec.get("venue") or "").strip()
        if v and "arxiv" not in v.lower():
            venue_counter[v] += 1
        words = [
            w for w in re.sub(r"[^a-zA-Z0-9-]+", " ", (rec.get("title") or "").lower()).split()
            if len(w) > 2 and w not in STOPWORDS
        ]
        for i in range(len(words) - 1):
            bigram_counter[f"{words[i]} {words[i + 1]}"] += 1

    seed_candidates = [
        {
            "title": r["title"],
            "year": r.get("year"),
            "venue": r.get("venue"),
            "doi": r.get("doi"),
            "arxiv_id": r.get("arxiv_id"),
            "openalex_id": r.get("openalex_id"),
            "citation_count": r.get("citation_count"),
        }
        for r in deduped[:6]
    ]

    payload = {
        "status": "ok" if deduped or not errors else "partial_error",
        "raw_query": args.query,
        "cleaned_query": clean_q,
        "stripped_meta_markers": stripped,
        "errors": errors,
        "discovered_topics": [t for t, _ in topic_counter.most_common(8)],
        "discovered_keywords": [k for k, _ in kw_counter.most_common(12)],
        "frequent_title_phrases": [bg for bg, c in bigram_counter.most_common(10) if c >= 2],
        "top_venues": [v for v, _ in venue_counter.most_common(6)],
        "seed_candidates": seed_candidates,
        "next_step_hint": (
            "Use discovered_keywords / discovered_topics to build 2-3 orthogonal --blocks for `search`, "
            "and pass 1-3 relevant seed DOIs/arXiv IDs to `snowball`."
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def filter_and_annotate_search_records(
    records: list[dict[str, Any]],
    blocks: list[list[str]],
    clean_q: str,
    exclude_terms: list[str] | None = None,
    strict_blocks: bool = False,
    disable_relevance_filter: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply deterministic `--exclude` filtering and Concept-Block / query-term coverage gating."""
    excl = parse_exclude_terms(exclude_terms)
    after_exclude: list[dict[str, Any]] = []
    excluded_count = 0
    for rec in records:
        if excl and matches_exclude_terms(rec, excl):
            excluded_count += 1
            continue
        after_exclude.append(annotate_record_relevance(rec, blocks, clean_q))

    if disable_relevance_filter or (not blocks and not clean_q):
        return after_exclude, {
            "excluded_count": excluded_count,
            "filtered_low_relevance_count": 0,
            "precision_fallback": "",
        }

    kept: list[dict[str, Any]] = []
    eff_blocks = _effective_blocks_for_relevance(blocks, clean_q)
    if eff_blocks:
        n_b = len(eff_blocks)
        if strict_blocks:
            min_b = n_b
        elif n_b <= 2:
            min_b = n_b
        else:
            min_b = n_b - 1
        for rec in after_exclude:
            if int(rec.get("matched_blocks") or 0) >= min_b:
                kept.append(rec)
    else:
        q_units = _extract_query_units(clean_q)
        n_u = len(q_units)
        if n_u == 0:
            kept = list(after_exclude)
        else:
            min_u = n_u if (strict_blocks or n_u <= 2) else max(2, math.ceil(0.60 * n_u))
            for rec in after_exclude:
                if int(rec.get("matched_query_terms") or 0) >= min_u:
                    kept.append(rec)

    fallback_msg = ""
    if not kept and after_exclude and not strict_blocks:
        kept = [r for r in after_exclude if float(r.get("block_coverage") or 0.0) > 0]
        if kept:
            fallback_msg = (
                "No candidate matched all required concept blocks simultaneously; "
                "relaxed to partial-block matches (inspect `block_coverage` or broaden block synonyms)."
            )

    dropped_rel = len(after_exclude) - len(kept)
    return kept, {
        "excluded_count": excluded_count,
        "filtered_low_relevance_count": dropped_rel,
        "precision_fallback": fallback_msg,
    }


def cmd_search(args: argparse.Namespace) -> None:
    if not args.query and not args.blocks:
        raise SystemExit("Error: Provide --query and/or --blocks.")
    blocks = parse_concept_blocks(args.blocks)
    exclude_terms = parse_exclude_terms(args.exclude)
    clean_q, stripped_markers = strip_meta_noise(args.query or "")
    oa_field_scope = "fulltext" if args.fulltext else "title_and_abstract"

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    raw_records: list[dict[str, Any]] = []
    compiled_queries: dict[str, Any] = {}
    source_errors: dict[str, str] = {}

    for src in sources:
        compiled = compile_query_for_source(clean_q, blocks, src, exclude_terms=exclude_terms)
        compiled_queries[src] = compiled
        try:
            if src == "openalex":
                oa_filters = compile_openalex_search_filters(
                    clean_q,
                    blocks,
                    exclude_terms=exclude_terms,
                    field_scope=oa_field_scope,
                )
                if oa_filters:
                    compiled_queries["openalex_filters"] = oa_filters
                hits = search_openalex(
                    compiled,
                    limit=args.per_source,
                    from_year=args.from_year,
                    to_year=args.to_year,
                    sort=args.sort,
                    reviews_only=args.reviews_only,
                    mailto=args.mailto,
                    timeout=args.timeout,
                    extra_filters=oa_filters,
                )
            elif src == "arxiv":
                hits = search_arxiv(
                    compiled,
                    limit=args.per_source,
                    from_year=args.from_year,
                    to_year=args.to_year,
                    sort=args.sort,
                    timeout=args.timeout,
                )
            elif src == "crossref":
                hits = search_crossref(
                    compiled,
                    limit=args.per_source,
                    from_year=args.from_year,
                    to_year=args.to_year,
                    sort=args.sort,
                    reviews_only=args.reviews_only,
                    mailto=args.mailto,
                    timeout=args.timeout,
                )
            elif src in ("s2", "semanticscholar"):
                hits = search_semantic_scholar(
                    compiled,
                    limit=args.per_source,
                    from_year=args.from_year,
                    to_year=args.to_year,
                    timeout=args.timeout,
                )
            else:
                source_errors[src] = f"Unknown source {src!r} (supported: openalex, arxiv, crossref, s2)"
                continue
            if args.angle:
                for h in hits:
                    h["angles"] = [args.angle]
            raw_records.extend(hits)
        except Exception as exc:
            source_errors[src] = str(exc)

    deduped = deduplicate_records(raw_records)
    if args.min_sources and args.min_sources > 1:
        deduped = [r for r in deduped if len(r.get("verified_by") or []) >= args.min_sources]

    gated, gate_stats = filter_and_annotate_search_records(
        deduped,
        blocks=blocks,
        clean_q=clean_q,
        exclude_terms=exclude_terms,
        strict_blocks=bool(args.strict_blocks),
        disable_relevance_filter=bool(args.no_relevance_filter),
    )
    ranked = rank_records(gated, sort=args.sort)[: args.limit]

    payload = {
        "status": "ok" if ranked or not source_errors else "partial_error",
        "query": args.query or "",
        "concept_blocks": blocks,
        "exclude_terms": exclude_terms,
        "strict_blocks": bool(args.strict_blocks),
        "openalex_field_scope": oa_field_scope,
        "stripped_meta_markers": stripped_markers,
        "compiled_queries": compiled_queries,
        "angle": args.angle or "",
        "reviews_only": bool(args.reviews_only),
        "sources_requested": sources,
        "source_errors": source_errors,
        "raw_count": len(raw_records),
        "deduped_count": len(deduped),
        "excluded_count": gate_stats["excluded_count"],
        "filtered_low_relevance_count": gate_stats["filtered_low_relevance_count"],
        "returned_count": len(ranked),
        "precision_fallback": gate_stats["precision_fallback"],
        "notice": "All candidates are L2 (abstract) or L3 (metadata-only); peer-review verdicts MUST be deferred until full text is inspected.",
        "papers": ranked,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, text + "\n")
    print(text)


def _resolve_openalex_seed(seed: str, mailto: str | None, timeout: int) -> dict[str, Any] | None:
    oa_id = normalize_openalex_id(seed)
    doi = normalize_doi(seed)
    ax_base, _ = normalize_arxiv(seed)

    candidate_urls: list[str] = []
    if oa_id:
        candidate_urls.append(f"https://api.openalex.org/works/{oa_id}")
    if doi:
        candidate_urls.append(f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}")
    if ax_base:
        candidate_urls.append(f"https://api.openalex.org/works/https://doi.org/10.48550/arxiv.{ax_base}")

    for url in candidate_urls:
        try:
            q_url = f"{url}?mailto={urllib.parse.quote(mailto)}" if mailto else url
            return json.loads(http_get_bytes(q_url, timeout=timeout, mailto=mailto).decode("utf-8"))
        except Exception:
            continue
    return None


def _snowball_via_s2(seed: str, direction: str, per_seed: int, timeout: int) -> list[dict[str, Any]]:
    doi = normalize_doi(seed)
    ax_base, _ = normalize_arxiv(seed)
    ident = f"DOI:{doi}" if doi else (f"ARXIV:{ax_base}" if ax_base else "")
    if not ident:
        return []
    subfields = "title,authors,year,venue,externalIds,url,openAccessPdf,abstract,citationCount,influentialCitationCount"
    fields: list[str] = ["title"]
    if direction in ("both", "backward"):
        fields.append(f"references.{subfields.replace(',', ',references.')}")
    if direction in ("both", "forward"):
        fields.append(f"citations.{subfields.replace(',', ',citations.')}")
    url = (
        f"https://api.semanticscholar.org/graph/v1/paper/{urllib.parse.quote(ident, safe=':')}"
        f"?fields={','.join(fields)}"
    )
    payload = json.loads(http_get_bytes(url, timeout=timeout).decode("utf-8"))
    out: list[dict[str, Any]] = []
    if direction in ("both", "backward"):
        for idx, ref_obj in enumerate((payload.get("references") or [])[:per_seed], start=1):
            rec = _parse_s2_paper(ref_obj, rank=idx, angle="snowball-backward")
            if rec:
                rec["seed_overlap"] = 1
                out.append(rec)
    if direction in ("both", "forward"):
        for idx, cit_obj in enumerate((payload.get("citations") or [])[:per_seed], start=1):
            rec = _parse_s2_paper(cit_obj, rank=idx, angle="snowball-forward")
            if rec:
                rec["seed_overlap"] = 1
                out.append(rec)
    return out


def cmd_snowball(args: argparse.Namespace) -> None:
    """1-hop backward (references) and forward (cited_by) citation chasing across 1-5 seed papers."""
    resolved_seeds: list[dict[str, Any]] = []
    seed_errors: dict[str, str] = {}
    collected: list[dict[str, Any]] = []

    for seed in args.seeds:
        seed_neighbors: list[dict[str, Any]] = []
        oa_work = _resolve_openalex_seed(seed, mailto=args.mailto, timeout=args.timeout)
        if oa_work and oa_work.get("id"):
            oa_id = normalize_openalex_id(oa_work.get("id"))
            resolved_seeds.append(
                {
                    "input": seed,
                    "openalex_id": oa_id,
                    "title": oa_work.get("display_name") or oa_work.get("title"),
                    "year": oa_work.get("publication_year"),
                }
            )
            # 1. Backward references (batch fetch up to 100 in chunks of 50 so OpenAlex sorts ALL refs by citations)
            if args.direction in ("both", "backward"):
                all_ref_ids = [
                    normalize_openalex_id(r)
                    for r in (oa_work.get("referenced_works") or [])
                    if normalize_openalex_id(r)
                ][:100]
                if all_ref_ids:
                    try:
                        fetched_back: list[dict[str, Any]] = []
                        for start_idx in range(0, len(all_ref_ids), 50):
                            chunk_ids = all_ref_ids[start_idx : start_idx + 50]
                            params = {
                                "filter": f"openalex:{'|'.join(chunk_ids)}",
                                "per-page": str(len(chunk_ids)),
                                "sort": "cited_by_count:desc",
                            }
                            if args.mailto:
                                params["mailto"] = args.mailto
                            b_url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
                            b_data = json.loads(http_get_bytes(b_url, timeout=args.timeout, mailto=args.mailto).decode("utf-8"))
                            for rank, item in enumerate(b_data.get("results") or [], start=1):
                                rec = _parse_openalex_work(item, rank=rank, angle="snowball-backward")
                                if rec:
                                    fetched_back.append(rec)
                        fetched_back.sort(key=lambda r: int(r.get("citation_count") or 0), reverse=True)
                        seed_neighbors.extend(fetched_back[: args.per_seed])
                    except Exception as exc:
                        seed_errors[f"{seed}:backward"] = str(exc)

            # 2. Forward citations (works that cite this seed: top-cited + most recent)
            if args.direction in ("both", "forward") and oa_id:
                half = max(3, args.per_seed // 2)
                for sort_mode in ("cited_by_count:desc", "publication_date:desc"):
                    try:
                        params = {
                            "filter": f"cites:{oa_id}",
                            "per-page": str(half),
                            "sort": sort_mode,
                        }
                        if args.from_year:
                            params["filter"] += f",from_publication_date:{args.from_year}-01-01"
                        if args.mailto:
                            params["mailto"] = args.mailto
                        f_url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
                        f_data = json.loads(http_get_bytes(f_url, timeout=args.timeout, mailto=args.mailto).decode("utf-8"))
                        for rank, item in enumerate(f_data.get("results") or [], start=1):
                            rec = _parse_openalex_work(item, rank=rank, angle="snowball-forward")
                            if rec:
                                seed_neighbors.append(rec)
                    except Exception as exc:
                        seed_errors[f"{seed}:forward:{sort_mode}"] = str(exc)
        else:
            # Fallback to Semantic Scholar citation graph
            try:
                s2_hits = _snowball_via_s2(seed, args.direction, args.per_seed, args.timeout)
                if s2_hits:
                    resolved_seeds.append({"input": seed, "resolved_via": "s2"})
                    seed_neighbors.extend(s2_hits)
                else:
                    seed_errors[seed] = "Seed not found in OpenAlex or Semantic Scholar."
            except Exception as exc:
                seed_errors[seed] = f"OpenAlex miss & S2 error: {exc}"

        # Deduplicate within this single seed so seed_overlap counts distinct connected seeds accurately
        for unique_neighbor in deduplicate_records(seed_neighbors):
            unique_neighbor["seed_overlap"] = 1
            collected.append(unique_neighbor)

    # Remove the input seeds themselves from collected candidates
    seed_oa_ids = {s.get("openalex_id") for s in resolved_seeds if s.get("openalex_id")}
    seed_dois = {normalize_doi(s) for s in args.seeds if normalize_doi(s)}
    seed_axs = {normalize_arxiv(s)[0] for s in args.seeds if normalize_arxiv(s)[0]}

    filtered: list[dict[str, Any]] = []
    for rec in collected:
        if rec.get("openalex_id") and rec["openalex_id"] in seed_oa_ids:
            continue
        if rec.get("doi") and rec["doi"] in seed_dois:
            continue
        if rec.get("arxiv_base") and rec["arxiv_base"] in seed_axs:
            continue
        if args.from_year and rec.get("year") and int(rec["year"]) < args.from_year:
            continue
        filtered.append(rec)

    # Note: within a single seed, forwardcited_by_count + publication_date might return same paper twice;
    # pre-dedup per source or cap seed_overlap to len(args.seeds)
    deduped = deduplicate_records(filtered)
    exclude_terms = parse_exclude_terms(getattr(args, "exclude", None))
    if exclude_terms:
        deduped = [r for r in deduped if not matches_exclude_terms(r, exclude_terms)]
    max_seeds = len(args.seeds)
    for r in deduped:
        if int(r.get("seed_overlap") or 0) > max_seeds:
            r["seed_overlap"] = max_seeds

    ranked = rank_records(deduped, sort=args.sort)[: args.limit]
    payload = {
        "status": "ok" if ranked or resolved_seeds else "error",
        "seeds_requested": args.seeds,
        "resolved_seeds": resolved_seeds,
        "direction": args.direction,
        "seed_errors": seed_errors,
        "raw_neighbors": len(filtered),
        "deduped_count": len(deduped),
        "returned_count": len(ranked),
        "notice": "Papers with seed_overlap >= 2 connect multiple seed papers (co-cited baselines or direct follow-ups).",
        "papers": ranked,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, text + "\n")
    print(text)


def cmd_verify(args: argparse.Namespace) -> None:
    if not (args.doi or args.arxiv_id or args.title):
        raise SystemExit("Error: Provide --doi, --arxiv-id, or --title to verify.")

    matches: list[dict[str, Any]] = []
    errors: dict[str, str] = {}

    if args.doi:
        norm_doi = normalize_doi(args.doi)
        if not norm_doi:
            raise SystemExit(f"Error: Invalid DOI format: {args.doi!r}")
        try:
            url = f"https://api.crossref.org/works/{urllib.parse.quote(norm_doi, safe='')}"
            data = json.loads(http_get_bytes(url, timeout=args.timeout, mailto=args.mailto).decode("utf-8"))
            item = data.get("message") or {}
            titles = item.get("title") or []
            if titles:
                authors = [
                    f"{(a.get('given') or '').strip()} {(a.get('family') or '').strip()}".strip()
                    for a in (item.get("author") or [])
                ]
                matches.append(
                    _make_record(
                        title=strip_html_tags(titles[0]),
                        authors=[a for a in authors if a],
                        year=_extract_crossref_year(item),
                        venue=strip_html_tags((item.get("container-title") or [""])[0]),
                        doi=norm_doi,
                        arxiv_id="",
                        url=f"https://doi.org/{norm_doi}",
                        open_access_url="",
                        abstract=strip_html_tags(item.get("abstract")),
                        citation_count=item.get("is-referenced-by-count"),
                        source_name="crossref",
                        source_rank=1,
                        is_preprint=(item.get("type") == "posted-content" or norm_doi.startswith("10.48550/arxiv.")),
                    )
                )
        except Exception as exc:
            errors["crossref"] = str(exc)

    if args.arxiv_id:
        ax_base, _ = normalize_arxiv(args.arxiv_id)
        if not ax_base:
            raise SystemExit(f"Error: Invalid arXiv ID format: {args.arxiv_id!r}")
        try:
            url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(ax_base)}"
            root = ET.fromstring(http_get_bytes(url, timeout=args.timeout))
            ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
            for entry in root.findall("atom:entry", ns):
                t_el = entry.find("atom:title", ns)
                title = re.sub(r"\s+", " ", (t_el.text or "")).strip() if t_el is not None else ""
                if not title or title.lower() == "error":
                    continue
                authors = [
                    (a.find("atom:name", ns).text or "").strip()
                    for a in entry.findall("atom:author", ns)
                    if a.find("atom:name", ns) is not None
                ]
                pub_el = entry.find("atom:published", ns)
                pub_str = (pub_el.text or "").strip() if pub_el is not None else ""
                year = int(pub_str[:4]) if len(pub_str) >= 4 and pub_str[:4].isdigit() else 0
                s_el = entry.find("atom:summary", ns)
                abstract = re.sub(r"\s+", " ", (s_el.text or "")).strip() if s_el is not None else ""
                doi_el = entry.find("arxiv:doi", ns)
                matches.append(
                    _make_record(
                        title=title,
                        authors=[a for a in authors if a],
                        year=year,
                        venue="arXiv preprint",
                        doi=normalize_doi(doi_el.text if doi_el is not None else ""),
                        arxiv_id=ax_base,
                        url=f"https://arxiv.org/abs/{ax_base}",
                        open_access_url=f"https://arxiv.org/pdf/{ax_base}.pdf",
                        abstract=abstract,
                        citation_count=None,
                        source_name="arxiv",
                        source_rank=1,
                        is_preprint=True,
                    )
                )
        except Exception as exc:
            errors["arxiv"] = str(exc)

    if args.title and not matches:
        clean_title, _ = strip_meta_noise(args.title)
        oa_title_filters = compile_openalex_search_filters(clean_title, [], field_scope="title")
        if args.first_author:
            oa_title_filters.append(f"raw_author_name.search:{_sanitize_oa_filter_term(args.first_author)}")
        for fn_name, fn in [
            ("openalex", lambda qq: search_openalex(qq, limit=6, mailto=args.mailto, timeout=args.timeout, extra_filters=oa_title_filters)),
            ("crossref", lambda qq: search_crossref(qq, limit=6, mailto=args.mailto, timeout=args.timeout, title_only=True, author_hint=args.first_author)),
            ("arxiv", lambda qq: search_arxiv(_compile_arxiv_title_query(qq, author_hint=args.first_author), limit=6, timeout=args.timeout)),
        ]:
            try:
                hits = fn(clean_title)
                for h in hits:
                    sim = title_jaccard(clean_title, h.get("title"))
                    author_ok = True
                    if args.first_author:
                        want = re.sub(r"[^a-zA-Z\u4e00-\u9fff-]+", "", args.first_author).lower()
                        author_ok = want in (h.get("first_author_surname") or "") or any(
                            want in a.lower() for a in (h.get("authors") or [])
                        )
                    if sim >= 0.78 and author_ok:
                        matches.append(h)
            except Exception as exc:
                errors[fn_name] = str(exc)

    merged = deduplicate_records(matches)
    verdict = "VERIFIED" if merged else "UNVERIFIABLE"
    warnings: list[str] = []
    if not merged and args.title:
        warnings.append(
            "No exact title match (>=0.78 Jaccard). If you only remember a partial title or acronym, use `locate --query ...` instead of `verify`."
        )
    if merged and args.first_author:
        want = re.sub(r"[^a-zA-Z\u4e00-\u9fff-]+", "", args.first_author).lower()
        actual_first = merged[0].get("first_author_surname") or ""
        if want and actual_first and want != actual_first:
            warnings.append(
                f"First-author mismatch: expected surname {want!r}, verified first author surname is {actual_first!r}."
            )

    print(
        json.dumps(
            {
                "status": "ok",
                "verdict": verdict,
                "warnings": warnings,
                "errors": errors,
                "matches": merged[:3],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_dedup(args: argparse.Namespace) -> None:
    all_records: list[dict[str, Any]] = []
    for file_str in args.inputs:
        data = json.loads(Path(file_str).expanduser().read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("papers"), list):
            all_records.extend(data["papers"])
        elif isinstance(data, dict) and isinstance(data.get("matches"), list):
            all_records.extend(data["matches"])
        elif isinstance(data, list):
            all_records.extend(data)
        else:
            raise SystemExit(
                f"Error: Expected JSON list or object with 'papers' or 'matches' list in {file_str}"
            )

    deduped = deduplicate_records(all_records)
    exclude_terms = parse_exclude_terms(getattr(args, "exclude", None))
    if exclude_terms:
        deduped = [r for r in deduped if not matches_exclude_terms(r, exclude_terms)]
    if args.min_sources and args.min_sources > 1:
        deduped = [r for r in deduped if len(r.get("verified_by") or []) >= args.min_sources]
    ranked = rank_records(deduped, sort=args.sort)
    if args.limit:
        ranked = ranked[: args.limit]

    payload = {
        "status": "ok",
        "input_files": args.inputs,
        "raw_count": len(all_records),
        "deduped_count": len(deduped),
        "returned_count": len(ranked),
        "papers": ranked,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, text + "\n")
    print(text)


def cmd_export_queries(args: argparse.Namespace) -> None:
    """Generate paste-ready Boolean search strings for subscription databases (WOS, Scopus, IEEE, CNKI)."""
    en_blocks = parse_concept_blocks(args.blocks)
    zh_blocks = parse_concept_blocks(args.zh_blocks)
    en_excl = parse_exclude_terms(getattr(args, "exclude", None))
    zh_excl = parse_exclude_terms(getattr(args, "zh_exclude", None))
    if not en_blocks and not zh_blocks:
        raise SystemExit("Error: Provide --blocks (English) and/or --zh-blocks (Chinese).")

    cur_year = dt.date.today().year
    strategies: dict[str, str] = {}
    if en_blocks:
        en_excl_or = " OR ".join(f'"{x}"' for x in en_excl)
        # Web of Science (TS=)
        wos_groups = ["(" + " OR ".join(f'"{t}"' for t in blk) + ")" for blk in en_blocks]
        wos_core = " AND ".join(wos_groups)
        if en_excl_or:
            wos_core = f"({wos_core}) NOT ({en_excl_or})"
        wos_str = f"TS=({wos_core})"
        if args.from_year or args.to_year:
            from_y = args.from_year if args.from_year is not None else min(1900, args.to_year)
            to_y = args.to_year if args.to_year is not None else max(cur_year, from_y)
            wos_str += f" AND PY=({from_y}-{to_y})"
        strategies["web_of_science"] = wos_str

        # Scopus (TITLE-ABS-KEY)
        scopus_str = f"TITLE-ABS-KEY({' AND '.join(wos_groups)})"
        if en_excl_or:
            scopus_str += f" AND NOT TITLE-ABS-KEY({en_excl_or})"
        if args.from_year:
            scopus_str += f" AND PUBYEAR > {args.from_year - 1}"
        if args.to_year:
            scopus_str += f" AND PUBYEAR < {args.to_year + 1}"
        strategies["scopus"] = scopus_str

        # IEEE Xplore
        ieee_groups = [
            "(" + " OR ".join(f'"All Metadata":"{t}"' for t in blk) + ")"
            for blk in en_blocks
        ]
        ieee_str = " AND ".join(ieee_groups)
        if en_excl:
            ieee_excl = " OR ".join(f'"All Metadata":"{x}"' for x in en_excl)
            ieee_str = f"({ieee_str}) NOT ({ieee_excl})"
        strategies["ieee_xplore"] = ieee_str

    if zh_blocks:
        zh_excl_plus = " + ".join(f"'{x}'" for x in zh_excl)
        # CNKI 知网「专业检索」语法: SU %= ('词1' + '词2') * ('词3' + '词4') - ('排除词1' + '排除词2')
        cnki_groups = ["(" + " + ".join(f"'{t}'" for t in blk) + ")" for blk in zh_blocks]
        cnki_str = f"SU %= {' * '.join(cnki_groups)}"
        if zh_excl_plus:
            cnki_str += f" - ({zh_excl_plus})"
        if args.from_year or args.to_year:
            from_y = args.from_year if args.from_year is not None else min(1900, args.to_year)
            to_y = args.to_year if args.to_year is not None else max(cur_year, from_y)
            cnki_str += f" AND YE BETWEEN ('{from_y}', '{to_y}')"
        strategies["cnki_professional"] = cnki_str

        # Wanfang 万方专业检索
        wf_groups = ["(" + " + ".join(f'题名或关键词:("{t}")' for t in blk) + ")" for blk in zh_blocks]
        wf_str = " * ".join(wf_groups)
        if zh_excl:
            wf_str += " - (" + " + ".join(f'题名或关键词:("{x}")' for x in zh_excl) + ")"
        strategies["wanfang"] = wf_str

    print(
        json.dumps(
            {
                "status": "ok",
                "en_blocks": en_blocks,
                "zh_blocks": zh_blocks,
                "en_exclude": en_excl,
                "zh_exclude": zh_excl,
                "paste_ready_queries": strategies,
                "usage_note": (
                    "Paste `web_of_science` into WOS Advanced Search, `scopus` into Scopus Advanced, "
                    "and `cnki_professional` into 知网 -> 高级检索 -> 专业检索 (keep half-width single quotes)."
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def extract_resource_hints(*texts: str | None) -> list[str]:
    """Extract explicit public dataset/code repository URLs mentioned in verified metadata."""
    seen: list[str] = []
    for raw in texts:
        if not raw:
            continue
        for m in RESOURCE_URL_PATTERN.finditer(str(raw)):
            cand = m.group(1).rstrip(".,;)")
            if cand and cand not in seen:
                seen.append(cand)
    return seen


def classify_baseline_role(rec: dict[str, Any]) -> str:
    """Classify a record into dataset_or_benchmark, tutorial_or_survey, or foundational_root."""
    wtype = (rec.get("work_type") or "").lower()
    if wtype == "dataset":
        return "dataset_or_benchmark"
    blob = " ".join(
        [
            rec.get("title") or "",
            rec.get("venue") or "",
            " ".join(rec.get("keywords") or []),
        ]
    ).lower()
    if re.search(
        r"\b(?:dataset|datasets|data set|benchmark|benchmarks|testbed|corpus|standard test|test system|suite)\b",
        blob,
    ):
        return "dataset_or_benchmark"
    if wtype == "review" or re.search(
        r"\b(?:survey|review|tutorial|primer|introduction to|fundamentals of|overview)\b",
        blob,
    ):
        return "tutorial_or_survey"
    return "foundational_root"


def infer_data_paradigm_hint(
    topic_text: str,
    dataset_hits: list[dict[str, Any]],
    root_hits: list[dict[str, Any]],
) -> dict[str, Any]:
    """Recommend Type-A (public toy dataset), Type-B (canonical plant/scenario), or Type-C (synthetic ground-truth)."""
    corpus = " ".join(
        [topic_text or ""]
        + [r.get("title") or "" for r in root_hits[:6]]
        + [" ".join(r.get("topics") or []) for r in root_hits[:6]]
    ).lower()

    physics_ctrl_hits = len(
        re.findall(
            r"\b(?:control|controller|planning|planner|dynamics|kinematics|spacecraft|satellite|orbital|"
            r"legged|manipulator|robotics|robot|gnc|attitude|trajectory|mpc|lqr|pid|lyapunov|power system|"
            r"ieee \d+-bus|finite element|aerospace|vehicle|guidance)\b",
            corpus,
        )
    )
    est_inv_hits = len(
        re.findall(
            r"\b(?:kalman|state estimation|filtering|system identification|inverse problem|denoising|pde|ode)\b",
            corpus,
        )
    )
    ml_data_hits = len(
        re.findall(
            r"\b(?:classification|segmentation|object detection|nlp|question answering|time series forecasting|"
            r"fault diagnosis|bearing|imagenet|cifar|mnist|uci|recommender)\b",
            corpus,
        )
    )
    verified_dataset_records = sum(
        1 for d in dataset_hits if (d.get("work_type") == "dataset" or (d.get("citation_count") or 0) >= 10)
    )

    if ml_data_hits > physics_ctrl_hits or (verified_dataset_records >= 3 and physics_ctrl_hits == 0):
        return {
            "recommended_paradigm": "Type-A (Public Canonical Toy Dataset)",
            "rationale": "Topic aligns with data-driven tasks or has established public benchmark datasets.",
            "action_hint": (
                "Select the smallest canonical public dataset (or single-condition subset) from `datasets_and_benchmarks` "
                "before attempting custom or multimodal datasets."
            ),
        }
    if est_inv_hits >= 2 and est_inv_hits >= physics_ctrl_hits:
        return {
            "recommended_paradigm": "Type-C (Synthetic Ground-Truth Generator)",
            "rationale": "Topic centers on estimation/filtering/identification/PDEs where exact analytical truth x*(t) is vital.",
            "action_hint": (
                "Construct a deterministic synthetic trajectory/signal with known ground truth x*(t) and controlled SNR "
                "from a foundational root paper before testing noisy field logs."
            ),
        }
    if physics_ctrl_hits >= 1:
        return {
            "recommended_paradigm": "Type-B (Canonical Plant & Standard Test Scenario)",
            "rationale": "Topic is physics/dynamics/control/planning-driven where external static .csv datasets rarely exist.",
            "action_hint": (
                "Do NOT chase non-existent .csv datasets. Extract canonical simplified plant/geometry parameters, boundary "
                "conditions, and standard step/obstacle test cases from `foundational_roots`."
            ),
        }
    return {
        "recommended_paradigm": "Type-A or Type-B (Verify Against Foundational Root Paper)",
        "rationale": "Mixed or general domain signals; inspect `foundational_roots` and `datasets_and_benchmarks`.",
        "action_hint": (
            "If `datasets_and_benchmarks` contains a standard community toy dataset, use Type-A; otherwise extract "
            "simplified mathematical parameters and synthetic inputs (Type-B/Type-C) from the top foundational root."
        ),
    }


def _enrich_baseline_record(rec: dict[str, Any]) -> dict[str, Any]:
    rec["baseline_role"] = classify_baseline_role(rec)
    hints = extract_resource_hints(rec.get("abstract"), rec.get("url"), rec.get("open_access_url"))
    if hints:
        rec["resource_hints"] = hints
    return rec


def _matches_core_tokens(rec: dict[str, Any], core_tokens: set[str]) -> bool:
    if not core_tokens:
        return True
    blob_tokens = tokenize_title(f"{rec.get('title') or ''} {rec.get('abstract') or ''}")
    need = 1 if len(core_tokens) <= 1 else 2
    return len(core_tokens & blob_tokens) >= need


def cmd_baseline_hunt(args: argparse.Namespace) -> None:
    """De-escalate a complex paper or brand-new topic: hunt foundational root papers & canonical datasets/benchmarks."""
    if not args.from_paper and not args.topic and not args.blocks:
        raise SystemExit("Error: Provide at least one of --from-paper, --topic, or --blocks.")

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    errors: dict[str, str] = {}
    seed_info: dict[str, Any] | None = None
    root_pool: list[dict[str, Any]] = []
    data_pool: list[dict[str, Any]] = []

    # 1. If a "too complex" paper is given, trace all its references sorted by citation count
    derived_topic = ""
    if args.from_paper:
        oa_seed = _resolve_openalex_seed(args.from_paper, mailto=args.mailto, timeout=args.timeout)
        if oa_seed and oa_seed.get("id"):
            seed_oa_id = normalize_openalex_id(oa_seed.get("id"))
            seed_topics = [
                t.get("display_name", "").strip()
                for t in (oa_seed.get("topics") or [])[:3]
                if t.get("display_name")
            ]
            seed_keywords = [
                k.get("display_name", "").strip()
                for k in (oa_seed.get("keywords") or [])[:5]
                if k.get("display_name")
            ]
            seed_info = {
                "input": args.from_paper,
                "openalex_id": seed_oa_id,
                "title": oa_seed.get("display_name") or oa_seed.get("title"),
                "year": oa_seed.get("publication_year"),
                "topics": seed_topics,
                "keywords": seed_keywords,
            }
            if not args.topic and not args.blocks:
                derived_topic = " ".join((seed_keywords[:3] or seed_topics[:2])).strip()

            ref_ids = [
                normalize_openalex_id(r)
                for r in (oa_seed.get("referenced_works") or [])
                if normalize_openalex_id(r)
            ][:100]
            for start_idx in range(0, len(ref_ids), 50):
                chunk = ref_ids[start_idx : start_idx + 50]
                try:
                    params = {
                        "filter": f"openalex:{'|'.join(chunk)}",
                        "per-page": str(len(chunk)),
                        "sort": "cited_by_count:desc",
                    }
                    if args.mailto:
                        params["mailto"] = args.mailto
                    b_url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
                    b_data = json.loads(http_get_bytes(b_url, timeout=args.timeout, mailto=args.mailto).decode("utf-8"))
                    for rank, item in enumerate(b_data.get("results") or [], start=1):
                        rec = _parse_openalex_work(item, rank=rank, angle="seed-foundational-ref")
                        if rec:
                            _enrich_baseline_record(rec)
                            if rec["baseline_role"] == "dataset_or_benchmark":
                                data_pool.append(rec)
                            else:
                                root_pool.append(rec)
                except Exception as exc:
                    errors[f"from_paper_refs_{start_idx}"] = str(exc)
        else:
            try:
                s2_refs = _snowball_via_s2(args.from_paper, "backward", 30, args.timeout)
                if s2_refs:
                    seed_info = {"input": args.from_paper, "resolved_via": "s2"}
                    for rec in s2_refs:
                        _enrich_baseline_record(rec)
                        if rec["baseline_role"] == "dataset_or_benchmark":
                            data_pool.append(rec)
                        else:
                            root_pool.append(rec)
                else:
                    errors["from_paper"] = "Could not resolve --from-paper in OpenAlex or Semantic Scholar."
            except Exception as exc:
                errors["from_paper"] = str(exc)

    # 2. Core topic / concept-block search for foundational roots + datasets/benchmarks
    blocks = parse_concept_blocks(args.blocks)
    exclude_terms = parse_exclude_terms(getattr(args, "exclude", None))
    raw_topic = args.topic or derived_topic
    clean_topic, _ = strip_meta_noise(raw_topic) if raw_topic else ("", [])

    if blocks or clean_topic:
        oa_core_q = compile_query_for_source(clean_topic, blocks, "openalex", exclude_terms=exclude_terms)
        oa_core_filters = compile_openalex_search_filters(
            clean_topic, blocks, exclude_terms=exclude_terms, field_scope="title_and_abstract"
        )
        plain_core_q = compile_query_for_source(clean_topic, blocks, "crossref")
        core_tokens = tokenize_title(plain_core_q)

        # 2a. High-citation foundational roots & tutorials
        if "openalex" in sources:
            try:
                if seed_info:
                    time.sleep(0.25)
                for rec in search_openalex(
                    oa_core_q,
                    limit=args.limit,
                    sort="citations",
                    mailto=args.mailto,
                    timeout=args.timeout,
                    extra_filters=oa_core_filters,
                ):
                    if _matches_core_tokens(rec, core_tokens):
                        rec["angles"] = ["foundational-citations"]
                        _enrich_baseline_record(rec)
                        (data_pool if rec["baseline_role"] == "dataset_or_benchmark" else root_pool).append(rec)
            except Exception as exc:
                errors["openalex_roots"] = str(exc)

        if "crossref" in sources:
            try:
                # Use Crossref relevance ranking (not global citation sort, which triggers single-word OR traps)
                for rec in search_crossref(
                    plain_core_q,
                    limit=max(6, args.limit),
                    sort="balanced",
                    mailto=args.mailto,
                    timeout=args.timeout,
                ):
                    if _matches_core_tokens(rec, core_tokens):
                        rec["angles"] = ["foundational-crossref"]
                        _enrich_baseline_record(rec)
                        (data_pool if rec["baseline_role"] == "dataset_or_benchmark" else root_pool).append(rec)
            except Exception as exc:
                errors["crossref_roots"] = str(exc)

        # 2b. Explicit Datasets (OpenAlex type:dataset) & Benchmark / Standard Test Case papers
        if "openalex" in sources:
            try:
                time.sleep(0.25)
                for rec in search_openalex(
                    oa_core_q,
                    limit=max(5, args.limit // 2),
                    sort="citations",
                    work_type="dataset",
                    mailto=args.mailto,
                    timeout=args.timeout,
                    extra_filters=oa_core_filters,
                ):
                    if _matches_core_tokens(rec, core_tokens):
                        rec["angles"] = ["public-dataset"]
                        _enrich_baseline_record(rec)
                        data_pool.append(rec)
            except Exception as exc:
                errors["openalex_datasets"] = str(exc)
            try:
                time.sleep(0.25)
                bench_q_prefix = clean_topic if blocks else None
                bench_blocks = (blocks if blocks else [[clean_topic]]) + [["dataset", "benchmark", "testbed", "standard test"]]
                bench_q = compile_query_for_source(bench_q_prefix, bench_blocks, "openalex", exclude_terms=exclude_terms)
                bench_filters = compile_openalex_search_filters(
                    bench_q_prefix, bench_blocks, exclude_terms=exclude_terms, field_scope="title_and_abstract"
                )
                for rec in search_openalex(
                    bench_q,
                    limit=args.limit,
                    sort="citations",
                    mailto=args.mailto,
                    timeout=args.timeout,
                    extra_filters=bench_filters,
                ):
                    if _matches_core_tokens(rec, core_tokens):
                        rec["angles"] = ["benchmark-paper"]
                        _enrich_baseline_record(rec)
                        data_pool.append(rec)
            except Exception as exc:
                errors["openalex_benchmarks"] = str(exc)

        if "arxiv" in sources:
            try:
                ax_q_prefix = clean_topic if blocks else None
                ax_blocks = (blocks if blocks else [[clean_topic]]) + [["benchmark", "dataset", "testbed"]]
                for rec in search_arxiv(
                    compile_query_for_source(ax_q_prefix, ax_blocks, "arxiv", exclude_terms=exclude_terms),
                    limit=max(5, args.limit // 2),
                    timeout=args.timeout,
                ):
                    if _matches_core_tokens(rec, core_tokens):
                        rec["angles"] = ["arxiv-benchmark"]
                        _enrich_baseline_record(rec)
                        data_pool.append(rec)
            except Exception as exc:
                errors["arxiv_benchmarks"] = str(exc)

    dedup_roots_all = [_enrich_baseline_record(r) for r in deduplicate_records(root_pool)]
    if exclude_terms:
        dedup_roots_all = [r for r in dedup_roots_all if not matches_exclude_terms(r, exclude_terms)]
        data_pool = [r for r in data_pool if not matches_exclude_terms(r, exclude_terms)]
    dedup_roots_all.sort(
        key=lambda r: (
            1 if "seed-foundational-ref" in (r.get("angles") or []) else 0,
            int(r.get("citation_count") or 0),
            -int(r.get("best_rank") or 99),
        ),
        reverse=True,
    )
    dedup_roots = dedup_roots_all[: args.limit]
    dedup_data = [_enrich_baseline_record(r) for r in rank_records(deduplicate_records(data_pool), sort="citations")][
        : args.limit
    ]

    # Combined `papers` array enables direct handoff to `save_to_obsidian.py save-candidates`
    combined_for_candidates = deduplicate_records(dedup_roots[:6] + dedup_data[:6])

    paradigm_hint = infer_data_paradigm_hint(
        clean_topic or " ".join(" ".join(b) for b in blocks),
        dedup_data,
        dedup_roots,
    )

    payload = {
        "status": "ok" if (dedup_roots or dedup_data) else "error",
        "from_paper": seed_info,
        "core_topic_used": clean_topic or blocks,
        "data_paradigm_diagnosis": paradigm_hint,
        "foundational_roots_count": len(dedup_roots),
        "datasets_and_benchmarks_count": len(dedup_data),
        "foundational_roots": dedup_roots,
        "datasets_and_benchmarks": dedup_data,
        "papers": combined_for_candidates,
        "source_errors": errors,
        "notice": (
            "Metadata & abstracts only (L2/L3). Inspect `data_paradigm_diagnosis` first: for Type-B physics/control/robotics "
            "topics, extract canonical simplified plant/geometry parameters from `foundational_roots` rather than chasing "
            "non-existent .csv files."
        ),
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    _write_out_file(args.out, text + "\n")
    print(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Zero-dependency scholarly discovery, term-probing, snowballing, verification & dedup CLI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_loc = sub.add_parser(
        "locate",
        help="Fast known-item lookup for a specific paper by partial/fuzzy title, acronym, author, year, or ID.",
    )
    p_loc.add_argument("--query", help="Partial/fuzzy paper title, method acronym (e.g. 'LoRA', 'MADHP'), or DOI/arXiv ID.")
    p_loc.add_argument("--title", help="Alias for --query.")
    p_loc.add_argument("--author", help="Optional author surname or full name hint.")
    p_loc.add_argument("--year", type=int, help="Optional publication year hint (allows +-1 yr preprint-to-journal lag).")
    p_loc.add_argument("--venue", help="Optional journal or conference keyword hint.")
    p_loc.add_argument("--sources", default="openalex,arxiv,crossref,s2", help="Comma-separated: openalex,arxiv,crossref,s2")
    p_loc.add_argument("--limit", type=int, default=5, help="Max top matches returned (default: 5).")
    p_loc.add_argument("--mailto", help="Optional contact email for OpenAlex/Crossref polite pool.")
    p_loc.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_loc.add_argument("--out", help="Optional path to save JSON output.")
    p_loc.set_defaults(func=cmd_locate)

    p_probe = sub.add_parser(
        "probe",
        help="Map a fuzzy research topic into canonical academic terms, OpenAlex topics, venues & seed papers.",
    )
    p_probe.add_argument("--query", required=True, help="Initial English or rough topic phrase.")
    p_probe.add_argument("--exclude", nargs="+", help="Optional negative terms separated by | to strip cross-domain noise.")
    p_probe.add_argument("--limit", type=int, default=10, help="Number of probe works to inspect.")
    p_probe.add_argument("--mailto", help="Optional contact email for OpenAlex polite pool.")
    p_probe.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_probe.set_defaults(func=cmd_probe)

    p_search = sub.add_parser("search", help="Search OpenAlex, arXiv, Crossref, and/or Semantic Scholar.")
    p_search.add_argument("--query", help="Search query string (or use --blocks for Boolean concept blocks).")
    p_search.add_argument(
        "--blocks",
        nargs="+",
        help="Orthogonal concept blocks joined by AND, synonyms separated by | (e.g. 'on-orbit servicing|satellite rendezvous' 'vision-language|embodied agent').",
    )
    p_search.add_argument(
        "--exclude",
        nargs="+",
        help="Negative terms to exclude across all sources, separated by | (e.g. 'medical|clinical|finance').",
    )
    p_search.add_argument(
        "--strict-blocks",
        action="store_true",
        help="Require 100%% of concept blocks to match in title/abstract/keywords (even when >=3 blocks are given).",
    )
    p_search.add_argument(
        "--no-relevance-filter",
        action="store_true",
        help="Disable post-fetch block/query coverage filtering.",
    )
    p_search.add_argument(
        "--fulltext",
        action="store_true",
        help="Allow OpenAlex full-text body search instead of default title_and_abstract precision scope.",
    )
    p_search.add_argument("--sources", default="openalex,arxiv,crossref", help="Comma-separated: openalex,arxiv,crossref,s2")
    p_search.add_argument("--from-year", type=int, help="Minimum publication year.")
    p_search.add_argument("--to-year", type=int, help="Maximum publication year.")
    p_search.add_argument("--per-source", type=int, default=8, help="Max results fetched per source.")
    p_search.add_argument("--limit", type=int, default=12, help="Final max deduplicated results returned.")
    p_search.add_argument("--sort", choices=["balanced", "recent", "citations"], default="balanced")
    p_search.add_argument("--reviews-only", action="store_true", help="Target review/survey papers first.")
    p_search.add_argument("--min-sources", type=int, default=1, help="Require corroboration by >= N sources.")
    p_search.add_argument("--angle", help="Tag results with search angle (e.g. mainstream, critic, prior-art).")
    p_search.add_argument("--mailto", help="Optional contact email for OpenAlex/Crossref polite pool.")
    p_search.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_search.add_argument("--out", help="Optional path to save JSON output.")
    p_search.set_defaults(func=cmd_search)

    p_snow = sub.add_parser(
        "snowball",
        help="1-hop backward (references) & forward (cited_by) citation chasing from 1-5 seed DOIs/arXiv IDs.",
    )
    p_snow.add_argument("--seeds", nargs="+", required=True, help="1-5 seed DOIs, arXiv IDs, or OpenAlex W-IDs.")
    p_snow.add_argument("--direction", choices=["both", "backward", "forward"], default="both")
    p_snow.add_argument("--per-seed", type=int, default=16, help="Max neighbors fetched per direction per seed.")
    p_snow.add_argument("--from-year", type=int, help="Optional minimum publication year filter.")
    p_snow.add_argument("--exclude", nargs="+", help="Optional negative terms separated by | to filter neighbors.")
    p_snow.add_argument("--sort", choices=["balanced", "recent", "citations"], default="balanced")
    p_snow.add_argument("--limit", type=int, default=15, help="Max deduplicated neighbors returned.")
    p_snow.add_argument("--mailto", help="Optional email for OpenAlex polite pool.")
    p_snow.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_snow.add_argument("--out", help="Optional path to save JSON output.")
    p_snow.set_defaults(func=cmd_snowball)

    p_ver = sub.add_parser("verify", help="Verify existence and metadata of a single candidate paper.")
    p_ver.add_argument("--doi", help="DOI to verify via Crossref.")
    p_ver.add_argument("--arxiv-id", help="arXiv ID to verify via arXiv API.")
    p_ver.add_argument("--title", help="Paper title to verify across T1 APIs.")
    p_ver.add_argument("--first-author", help="Optional first-author surname check.")
    p_ver.add_argument("--mailto", help="Optional email for polite pool.")
    p_ver.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_ver.set_defaults(func=cmd_verify)

    p_dedup = sub.add_parser("dedup", help="Merge, deduplicate, and rank JSON files from multiple search/snowball runs.")
    p_dedup.add_argument("inputs", nargs="+", help="JSON result files from `search` or `snowball`.")
    p_dedup.add_argument("--exclude", nargs="+", help="Optional negative terms separated by | to strip off-topic items.")
    p_dedup.add_argument("--sort", choices=["balanced", "recent", "citations"], default="balanced")
    p_dedup.add_argument("--min-sources", type=int, default=1, help="Require corroboration by >= N sources.")
    p_dedup.add_argument("--limit", type=int, help="Optional cap on merged papers.")
    p_dedup.add_argument("--out", help="Optional path to write merged JSON.")
    p_dedup.set_defaults(func=cmd_dedup)

    p_exp = sub.add_parser(
        "export-queries",
        help="Generate paste-ready Boolean search strategies for Web of Science, Scopus, IEEE Xplore, and CNKI.",
    )
    p_exp.add_argument("--blocks", nargs="+", help="English concept blocks, synonyms separated by |.")
    p_exp.add_argument("--zh-blocks", nargs="+", help="Chinese concept blocks for CNKI/Wanfang, synonyms separated by |.")
    p_exp.add_argument("--exclude", nargs="+", help="Optional English negative terms separated by |.")
    p_exp.add_argument("--zh-exclude", nargs="+", help="Optional Chinese negative terms separated by |.")
    p_exp.add_argument("--from-year", type=int, help="Optional start year.")
    p_exp.add_argument("--to-year", type=int, help="Optional end year.")
    p_exp.set_defaults(func=cmd_export_queries)

    p_base = sub.add_parser(
        "baseline-hunt",
        help="De-escalate a complex paper or new topic: hunt foundational root papers & canonical datasets/benchmarks.",
    )
    p_base.add_argument(
        "--from-paper",
        help="Optional DOI, arXiv ID, or OpenAlex W-ID of the complex paper rejected as 'too complex'.",
    )
    p_base.add_argument("--topic", help="Core stripped-down topic phrase (e.g. 'legged robot foothold planning').")
    p_base.add_argument("--blocks", nargs="+", help="Optional orthogonal concept blocks (synonyms separated by |).")
    p_base.add_argument("--exclude", nargs="+", help="Optional negative terms separated by |.")
    p_base.add_argument("--sources", default="openalex,arxiv,crossref", help="Comma-separated: openalex,arxiv,crossref")
    p_base.add_argument("--limit", type=int, default=10, help="Max results per bucket (roots vs datasets/benchmarks).")
    p_base.add_argument("--mailto", help="Optional contact email for OpenAlex/Crossref polite pool.")
    p_base.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p_base.add_argument("--out", help="Optional path to write JSON output.")
    p_base.set_defaults(func=cmd_baseline_hunt)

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
