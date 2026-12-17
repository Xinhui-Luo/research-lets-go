#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency RSS 2.0 / Atom / RDF academic news & signal fetcher for Research, Let's Go!

Uses Python 3.9+ stdlib only (no API keys, no paywall/CAPTCHA bypass).
Supports:
  - RSS 2.0 (`<rss><channel><item>`), Atom 1.0 (`<feed><entry>`, incl. GitHub Releases),
    and RSS 1.0 / RDF (`rdf:RDF`).
  - Source reliability tiers: N1 (official primary), N2 (reputable science press/society),
    N3 (community aggregator — signals only, flagged `requires_primary_verification: true`).
  - Optional `--config radar.config.local.json [--profile <id>]` (auto-loads `radar.config.local.json`
    when neither `--config`, `RESEARCH_LETS_GO_RADAR_CONFIG`, `--no-config`, nor `--feed` is given)
    and repeatable `--feed`.
  - GitHub repo release shortcut (`github_repos: ["org/repo"]` -> `.../releases.atom`).
  - Date window filtering (`--from-date`, `--to-date`, `--days`, `--keep-undated`), word-boundary
    include/exclude keywords.
  - Canonical URL & normalized-title deduplication (preferring N1 > N2 > N3).
  - Optional persistent cross-issue `--ledger` suppression and `--cache` (ETag / Last-Modified).
  - Transparent error/skip reporting for HTTP 401/403/404/429, timeouts, and invalid XML.

Usage:
  python scripts/fetch_news.py --config radar.config.local.json --days 14 --out news_raw.json
  python scripts/fetch_news.py --feed "NASA|https://www.nasa.gov/rss/dyn/breaking_news.rss|N1|milestone" --days 7
"""

from __future__ import annotations

import argparse
import codecs
import concurrent.futures
import datetime as dt
import email.utils
import html
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "ResearchLetsGo-Radar/1.0 (https://github.com/Xinhui-Luo/research-lets-go)"
DEFAULT_TIMEOUT = 15
MAX_FEED_BYTES = 5 * 1024 * 1024  # 5 MiB safety cap per feed
MAX_SUMMARY_CHARS = 600

VALID_TIERS = ("N1", "N2", "N3")
TIER_PRIORITY = {"N1": 3, "N2": 2, "N3": 1}
VALID_CATEGORIES = ("status", "milestone", "release", "event", "policy")

TRACKING_QUERY_PARAMS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref_src",
    "ref_url",
    "share",
    "si",
    "spm",
}

_XML_BASE_ATTR = "{http://www.w3.org/XML/1998/namespace}base"
_UNSAFE_URL_CHAR_RE = re.compile(r"[\s\x00-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<(?:[a-zA-Z!/][^>]*?)>")
_ESCAPED_HTML_TAG_RE = re.compile(r"&lt;(?:/?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*?)?/?&gt;|!--)")
_CJK_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_GENERIC_RELEASE_TITLE_RE = re.compile(
    r"^(?:(?:pre|initial|new|latest|stable|beta|alpha|rc|maintenance|minor|major|security)\s+)*"
    r"(?:(?:release|releases|version|ver|v|update|updates|changelog|patch|hotfix|tag|build|notes?)\s+)*"
    r"v?\d+(?:\s+\d+)*(?:\s*(?:alpha|beta|rc|dev|post|patch|pre|final)\s*\d*)*$"
)


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def is_safe_http_url(url: str | None) -> bool:
    if not url:
        return False
    raw = str(url).strip()
    if not raw or _UNSAFE_URL_CHAR_RE.search(raw):
        return False
    try:
        parsed = urllib.parse.urlsplit(raw)
        host = parsed.hostname
        _ = parsed.port
    except Exception:
        return False
    return parsed.scheme.lower() in ("http", "https") and bool(host)


def canonicalize_url(url: str | None) -> str:
    """Normalize an HTTP(S) URL for deduplication (strip fragments, tracking params, trailing slash)."""
    if not url:
        return ""
    raw = str(url).strip()
    if not is_safe_http_url(raw):
        return ""
    parsed = urllib.parse.urlsplit(raw)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        pass
    host_part = f"[{host}]" if ":" in host else host
    port = parsed.port
    if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host_part = f"{host_part}:{port}"
    userinfo = f"{parsed.netloc.rsplit('@', 1)[0]}@" if "@" in parsed.netloc else ""
    netloc = f"{userinfo}{host_part}"
    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    q_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
    filtered = [
        (k, v)
        for k, v in q_pairs
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_QUERY_PARAMS
    ]
    filtered.sort()
    query = urllib.parse.urlencode(filtered)
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    t = html.unescape(str(title)).lower()
    t = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _is_distinctive_title(norm_t: str) -> bool:
    """Return True when a normalized title is specific enough for cross-item/ledger title dedup."""
    if not norm_t or _GENERIC_RELEASE_TITLE_RE.fullmatch(norm_t):
        return False
    if len(_CJK_CHAR_RE.findall(norm_t)) >= 6:
        return True
    return len(norm_t) >= 16 and len(norm_t.split()) >= 3


def _is_release_item(item: dict[str, Any]) -> bool:
    if str(item.get("category") or "").strip().lower() == "release":
        return True
    feed_url = str(item.get("feed_url") or "").strip()
    if feed_url:
        try:
            fp = urllib.parse.urlsplit(feed_url)
            if (fp.hostname or "").lower() == "github.com" and fp.path.lower().endswith("/releases.atom"):
                return True
        except ValueError:
            pass
    return False


def _collapse_text(raw: str | None, max_chars: int = MAX_SUMMARY_CHARS) -> str:
    if not raw:
        return ""
    text = re.sub(r"\s+", " ", str(raw)).strip()
    if max_chars > 0 and len(text) > max_chars:
        text = text[: max_chars - 1].rstrip() + "…"
    return text


def clean_html_text(raw: str | None, max_chars: int = MAX_SUMMARY_CHARS) -> str:
    if not raw:
        return ""
    text = str(raw)
    # Only pre-unescape when input has no real tags yet but contains double-escaped HTML tags
    if not _HTML_TAG_RE.search(text) and _ESCAPED_HTML_TAG_RE.search(text):
        text = html.unescape(text)
    text = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return _collapse_text(text, max_chars=max_chars)


def _format_utc_pair(utc_dt: dt.datetime) -> tuple[str, str]:
    day = f"{utc_dt.year:04d}-{utc_dt.month:02d}-{utc_dt.day:02d}"
    iso = f"{day}T{utc_dt.hour:02d}:{utc_dt.minute:02d}:{utc_dt.second:02d}Z"
    return day, iso


def parse_feed_datetime(raw: str | None) -> tuple[str, str]:
    """Parse RFC 2822 or ISO 8601 date strings into `(YYYY-MM-DD, ISO-UTC)` or `('', '')`."""
    if not raw:
        return "", ""
    s = str(raw).strip()
    if not s:
        return "", ""

    # Pure YYYY-MM-DD
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            d = dt.date.fromisoformat(s)
            day = f"{d.year:04d}-{d.month:02d}-{d.day:02d}"
            return day, f"{day}T00:00:00Z"
        except ValueError:
            return "", ""

    # ISO 8601 normalized for Python 3.9-3.10 datetime.fromisoformat compatibility
    iso_cand = re.sub(r"^(\d{4}-\d{2}-\d{2})[Tt\s]+", r"\1T", s)
    iso_cand = re.sub(r"\s+([Zz]|[+-]\d{2}(?::?\d{2})?)$", r"\1", iso_cand)
    if iso_cand.endswith(("Z", "z")):
        iso_cand = iso_cand[:-1] + "+00:00"
    else:
        iso_cand = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", iso_cand)
        iso_cand = re.sub(r"([+-]\d{2})$", r"\1:00", iso_cand)
    # Python 3.9-3.10 only accept 0, 3, or 6 fractional-second digits
    iso_cand = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), iso_cand)
    try:
        parsed = dt.datetime.fromisoformat(iso_cand)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return _format_utc_pair(parsed.astimezone(dt.timezone.utc))
    except (ValueError, OverflowError):
        pass

    # RFC 2822 (standard RSS pubDate)
    try:
        parsed_rfc = email.utils.parsedate_to_datetime(s)
        if parsed_rfc is not None:
            if parsed_rfc.tzinfo is None:
                parsed_rfc = parsed_rfc.replace(tzinfo=dt.timezone.utc)
            return _format_utc_pair(parsed_rfc.astimezone(dt.timezone.utc))
    except (TypeError, ValueError, IndexError, OverflowError):
        pass

    # Fallback leading YYYY-MM-DD
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            d = dt.date.fromisoformat(m.group(1))
            day = f"{d.year:04d}-{d.month:02d}-{d.day:02d}"
            return day, f"{day}T00:00:00Z"
        except ValueError:
            return "", ""
    return "", ""


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    if ":" in tag:
        return tag.rsplit(":", 1)[1].lower()
    return tag.lower()


def _child_elem(elem: ET.Element, names: tuple[str, ...]) -> ET.Element | None:
    """Return the first direct child matching `names` in priority order with non-empty text."""
    for name in names:
        for child in elem:
            if _local_tag(child.tag) == name and "".join(child.itertext()).strip():
                return child
    return None


def _child_text(elem: ET.Element, names: tuple[str, ...]) -> str:
    child = _child_elem(elem, names)
    return "".join(child.itertext()).strip() if child is not None else ""


def _first_parsed_date(elem: ET.Element, names: tuple[str, ...]) -> tuple[str, str]:
    for name in names:
        for child in elem:
            if _local_tag(child.tag) != name:
                continue
            txt = "".join(child.itertext()).strip()
            if not txt:
                continue
            day, iso = parse_feed_datetime(txt)
            if day:
                return day, iso
    return "", ""


def _clean_feed_text(elem: ET.Element | None, is_atom: bool, max_chars: int) -> str:
    if elem is None:
        return ""
    raw = "".join(elem.itertext()).strip()
    if not raw:
        return ""
    if is_atom:
        ctype = (elem.attrib.get("type") or "text").strip().lower()
        if ctype in ("text", "text/plain", "xhtml", "application/xhtml+xml"):
            return _collapse_text(raw, max_chars=max_chars)
    return clean_html_text(raw, max_chars=max_chars)


def _resolve_xml_base(elem: ET.Element, current_base: str) -> str:
    base_attr = (elem.attrib.get(_XML_BASE_ATTR) or "").strip()
    if not base_attr:
        return current_base
    if is_safe_http_url(base_attr):
        return base_attr
    if current_base and is_safe_http_url(current_base):
        try:
            joined = urllib.parse.urljoin(current_base, base_attr)
        except ValueError:
            return current_base
        if is_safe_http_url(joined):
            return joined
    return current_base


def _atom_link(entry: ET.Element, base_url: str = "") -> str:
    fallback = ""
    for child in entry:
        if _local_tag(child.tag) != "link":
            continue
        href = (child.attrib.get("href") or "").strip()
        if not href:
            href = "".join(child.itertext()).strip()
        if not href:
            continue
        link_base = _resolve_xml_base(child, base_url)
        resolved = href
        if not is_safe_http_url(resolved) and link_base and is_safe_http_url(link_base):
            try:
                resolved = urllib.parse.urljoin(link_base, resolved)
            except ValueError:
                continue
        if not is_safe_http_url(resolved):
            try:
                has_scheme = bool(urllib.parse.urlsplit(href).scheme)
            except ValueError:
                continue
            if not link_base and not has_scheme:
                resolved = href
            else:
                continue
        rel = (child.attrib.get("rel") or "alternate").strip().lower()
        link_type = (child.attrib.get("type") or "").strip().lower()
        if rel == "alternate" and (not link_type or "html" in link_type):
            return resolved
        if not fallback and rel == "alternate":
            fallback = resolved
    return fallback


def _guid_permalink(entry: ET.Element) -> str:
    for name in ("guid", "id"):
        for child in entry:
            if _local_tag(child.tag) != name:
                continue
            if name == "guid" and any(
                k.lower() == "ispermalink" and str(v).strip().lower() == "false"
                for k, v in child.attrib.items()
            ):
                continue
            txt = "".join(child.itertext()).strip()
            if is_safe_http_url(txt):
                return txt
    return ""


def _normalize_tier_and_category(
    feed_spec: dict[str, Any],
    label: str,
    warnings: list[str] | None = None,
) -> tuple[str, str]:
    raw_tier = feed_spec.get("tier")
    tier_str = "" if raw_tier is None else str(raw_tier).strip()
    if not tier_str:
        tier = "N2"
    elif tier_str.upper() in VALID_TIERS:
        tier = tier_str.upper()
    else:
        # Fail-safe to N3 so a typo of "N3" cannot bypass primary-source verification
        tier = "N3"
        if warnings is not None:
            warnings.append(f"Feed {label!r}: invalid tier {raw_tier!r}; defaulting fail-safe to 'N3'.")

    raw_cat = feed_spec.get("category")
    cat_str = "" if raw_cat is None else str(raw_cat).strip()
    if not cat_str:
        category = "milestone"
    elif cat_str.lower() in VALID_CATEGORIES:
        category = cat_str.lower()
    else:
        category = "milestone"
        if warnings is not None:
            warnings.append(f"Feed {label!r}: invalid category {raw_cat!r}; defaulting to 'milestone'.")
    return tier, category


def _prepare_xml_bytes(xml_bytes: bytes) -> bytes:
    cleaned = xml_bytes
    if cleaned.startswith(b"\xef\xbb\xbf"):
        cleaned = cleaned[3:]
    is_utf16_like = (
        cleaned.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00"))
        or (len(cleaned) >= 2 and cleaned[1] == 0)
    )
    if not is_utf16_like:
        cleaned = cleaned.lstrip(b" \t\r\n")
        if cleaned.startswith(b"\xef\xbb\xbf"):
            cleaned = cleaned[3:]

    # Transcode declared encodings not natively handled by Expat (e.g. GBK, Shift_JIS)
    if not is_utf16_like:
        enc_m = re.match(rb'<\?xml\b[^>]*\bencoding\s*=\s*["\']([^"\']+)["\']', cleaned[:256], flags=re.IGNORECASE)
        if enc_m:
            declared = enc_m.group(1).decode("ascii", errors="ignore").strip()
            try:
                canon_enc = codecs.lookup(declared).name
            except LookupError:
                canon_enc = ""
            if canon_enc and canon_enc not in ("utf-8", "utf-16", "utf-16-le", "utf-16-be", "iso8859-1", "ascii"):
                try:
                    decoded = cleaned.decode(canon_enc)
                except UnicodeDecodeError as exc:
                    raise ValueError(f"Failed to decode feed as {declared!r}: {exc}") from exc
                decoded = re.sub(
                    r'(<\?xml\b[^>]*\bencoding\s*=\s*["\'])([^"\']+)(["\'])',
                    r"\1UTF-8\3",
                    decoded,
                    count=1,
                    flags=re.IGNORECASE,
                )
                cleaned = decoded.encode("utf-8")

    # Billion Laughs guard: reject XML entity declarations outside CDATA
    if cleaned.startswith((b"\xff\xfe", b"\xfe\xff")) or (len(cleaned) >= 2 and (cleaned[0] == 0 or cleaned[1] == 0)):
        probe_enc = "utf-16-le" if (len(cleaned) >= 2 and cleaned[1] == 0 and not cleaned.startswith((b"\xff\xfe", b"\xfe\xff"))) else (
            "utf-16-be" if (len(cleaned) >= 2 and cleaned[0] == 0 and not cleaned.startswith((b"\xff\xfe", b"\xfe\xff"))) else "utf-16"
        )
        probe_txt = cleaned.decode(probe_enc, errors="ignore")
        probe_txt = re.sub(r"<!\[CDATA\[.*?\]\]>", "", probe_txt, flags=re.DOTALL)
        if re.search(r"<!ENTITY\b", probe_txt, flags=re.IGNORECASE):
            raise ValueError("Rejected XML feed containing <!ENTITY> declaration.")
    else:
        no_cdata = re.sub(rb"<!\[CDATA\[.*?\]\]>", b"", cleaned, flags=re.DOTALL)
        if re.search(rb"<!ENTITY\b", no_cdata, flags=re.IGNORECASE):
            raise ValueError("Rejected XML feed containing <!ENTITY> declaration.")
    return cleaned


def parse_feed_xml(
    xml_bytes: bytes,
    feed_spec: dict[str, Any],
    *,
    base_url: str | None = None,
    warnings: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Parse RSS 2.0, Atom 1.0, or RDF/RSS 1.0 bytes into normalized candidate signal dicts."""
    cleaned = _prepare_xml_bytes(xml_bytes)
    root = ET.fromstring(cleaned)
    root_name = _local_tag(root.tag)

    raw_spec_name = str(feed_spec.get("name") or "").strip()
    feed_url = str(feed_spec.get("url") or "").strip()
    feed_name = raw_spec_name or feed_url or "Feed"
    tier, default_cat = _normalize_tier_and_category(feed_spec, feed_name, warnings)
    root_base = _resolve_xml_base(root, str(base_url or feed_url).strip())

    entries: list[ET.Element] = []
    if root_name == "feed":
        entries = [c for c in root if _local_tag(c.tag) == "entry"]
        if not raw_spec_name:
            t = _clean_feed_text(_child_elem(root, ("title",)), is_atom=True, max_chars=120)
            if t:
                feed_name = t
    elif root_name == "rss":
        channel = next((c for c in root if _local_tag(c.tag) == "channel"), None)
        if channel is not None:
            root_base = _resolve_xml_base(channel, root_base)
            entries = [c for c in channel if _local_tag(c.tag) == "item"]
            if not raw_spec_name:
                t = _clean_feed_text(_child_elem(channel, ("title",)), is_atom=False, max_chars=120)
                if t:
                    feed_name = t
    elif root_name == "rdf":
        entries = [c for c in root if _local_tag(c.tag) == "item"]
        if not raw_spec_name:
            channel = next((c for c in root if _local_tag(c.tag) == "channel"), None)
            if channel is not None:
                t = _clean_feed_text(_child_elem(channel, ("title",)), is_atom=False, max_chars=120)
                if t:
                    feed_name = t
    else:
        entries = [el for el in root.iter() if _local_tag(el.tag) in ("item", "entry")]

    items: list[dict[str, Any]] = []
    for entry in entries:
        is_atom = _local_tag(entry.tag) == "entry"
        entry_base = _resolve_xml_base(entry, root_base)
        title = _clean_feed_text(_child_elem(entry, ("title",)), is_atom=is_atom, max_chars=300)
        if not title:
            continue
        if is_atom:
            raw_link = _atom_link(entry, base_url=entry_base)
        else:
            raw_link = _child_text(entry, ("link",))
            if not raw_link:
                raw_link = _atom_link(entry, base_url=entry_base)
        if not raw_link:
            raw_link = _guid_permalink(entry)
        if raw_link and not is_safe_http_url(raw_link) and is_safe_http_url(entry_base):
            try:
                raw_link = urllib.parse.urljoin(entry_base, raw_link)
            except ValueError:
                raw_link = ""
        canon_url = canonicalize_url(raw_link)
        if not canon_url:
            continue

        pub_day, pub_iso = _first_parsed_date(entry, ("published", "pubdate", "date", "issued", "updated", "created"))
        upd_day, upd_iso = _first_parsed_date(entry, ("updated", "modified"))

        summary = _clean_feed_text(
            _child_elem(entry, ("summary", "description", "encoded", "content")),
            is_atom=is_atom,
            max_chars=MAX_SUMMARY_CHARS,
        )

        tags: list[str] = []
        for child in entry:
            if _local_tag(child.tag) == "category":
                val = (
                    (child.attrib.get("label") or "").strip()
                    or (child.attrib.get("term") or "").strip()
                    or "".join(child.itertext()).strip()
                )
                if val and val not in tags:
                    tags.append(val)

        items.append({
            "title": title,
            "url": raw_link.strip(),
            "canonical_url": canon_url,
            "published_date": pub_day or upd_day,
            "published_at": pub_iso or upd_iso,
            "source_name": feed_name,
            "feed_url": feed_url,
            "source_tier": tier,
            "category": default_cat,
            "summary": summary,
            "tags": tags[:8],
            "requires_primary_verification": tier == "N3",
        })
    return items


class _SafeHttpRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if not is_safe_http_url(newurl):
            raise urllib.error.HTTPError(
                newurl, code, f"{msg} - Redirection to non-HTTP(S) URL is not allowed", headers, fp
            )
        old_scheme = urllib.parse.urlsplit(req.full_url).scheme.lower()
        new_scheme = urllib.parse.urlsplit(newurl).scheme.lower()
        if old_scheme == "https" and new_scheme == "http":
            raise urllib.error.HTTPError(
                newurl, code, f"{msg} - HTTPS-to-HTTP redirect downgrade is not allowed", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get_feed(
    url: str,
    timeout: int = DEFAULT_TIMEOUT,
    etag: str | None = None,
    last_modified: str | None = None,
) -> dict[str, Any]:
    """Fetch a single HTTP(S) feed with optional ETag/Last-Modified conditional headers."""
    if not is_safe_http_url(url):
        raise ValueError(f"Unsupported URL scheme (only http/https allowed): {url!r}")
    if timeout is None or timeout <= 0:
        raise ValueError(f"Timeout must be > 0, got {timeout!r}")
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.5",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_SafeHttpRedirectHandler)
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = resp.read(MAX_FEED_BYTES + 1)
            if len(data) > MAX_FEED_BYTES:
                raise ValueError(f"Feed exceeds {MAX_FEED_BYTES // (1024 * 1024)} MiB safety limit.")
            final_url = resp.geturl() if hasattr(resp, "geturl") else url
            if not is_safe_http_url(final_url):
                raise ValueError(f"Unsupported final URL after redirect: {final_url!r}")
            return {
                "status": getattr(resp, "status", 200) or 200,
                "body": data,
                "etag": resp.headers.get("ETag") or "",
                "last_modified": resp.headers.get("Last-Modified") or "",
                "final_url": final_url,
            }
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            hdrs = exc.headers
            new_etag = (hdrs.get("ETag") if hdrs else None) or etag or ""
            new_lm = (hdrs.get("Last-Modified") if hdrs else None) or last_modified or ""
            try:
                exc.close()
            except Exception:
                pass
            return {"status": 304, "body": b"", "etag": new_etag, "last_modified": new_lm}
        raise


def _parse_terms(raw_terms: list[str] | str | None) -> list[str]:
    if not raw_terms:
        return []
    if isinstance(raw_terms, str):
        items = [raw_terms]
    elif isinstance(raw_terms, (list, tuple, set)):
        items = list(raw_terms)
    else:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        for part in re.split(r"\s*(?:\||,)\s*", str(raw)):
            c = part.strip().strip('"').strip("'")
            if c and c.lower() not in seen:
                seen.add(c.lower())
                out.append(c)
    return out


def _compile_keyword_matcher(term: str) -> re.Pattern[str]:
    k = term.lower()
    prefix = r"(?<![a-z0-9_])" if (k and k[0].isascii() and (k[0].isalnum() or k[0] == "_")) else ""
    suffix = r"(?![a-z0-9_])" if (k and k[-1].isascii() and (k[-1].isalnum() or k[-1] == "_")) else ""
    return re.compile(prefix + re.escape(k) + suffix)


def parse_feed_cli_spec(raw: str) -> dict[str, str]:
    """Parse `'Name|URL|N1|category'` or plain `'URL'` into a feed dict, preserving `|` inside titles/URLs."""
    s = str(raw).strip()
    name = ""
    rest = ""
    if re.match(r"^https?://", s, flags=re.IGNORECASE):
        rest = s
    else:
        m = re.search(r"\|\s*(https?://)", s, flags=re.IGNORECASE)
        if m:
            name = s[: m.start()].strip()
            rest = s[m.start(1) :].strip()

    if rest:
        rparts = rest.split("|")
        tier = "N2"
        cat = "milestone"
        if len(rparts) == 1:
            url = rest.strip()
        elif "?" not in rparts[0]:
            url = rparts[0].strip()
            tier = rparts[1].strip().upper() if len(rparts) >= 2 and rparts[1].strip() else "N2"
            cat = rparts[2].strip().lower() if len(rparts) >= 3 and rparts[2].strip() else "milestone"
        else:
            # Query string may legitimately contain '|'; only peel trailing |tier|cat when recognizable
            if len(rparts) >= 3 and (
                rparts[-2].strip().upper() in VALID_TIERS
                or rparts[-1].strip().lower() in VALID_CATEGORIES
            ):
                url = "|".join(rparts[:-2]).strip()
                tier = rparts[-2].strip().upper() or "N2"
                cat = rparts[-1].strip().lower() or "milestone"
            elif len(rparts) >= 2 and rparts[-1].strip().upper() in VALID_TIERS:
                url = "|".join(rparts[:-1]).strip()
                tier = rparts[-1].strip().upper() or "N2"
            else:
                url = rest.strip()
        return {"name": name, "url": url, "tier": tier, "category": cat}

    parts = [p.strip() for p in s.split("|")]
    if len(parts) == 1:
        return {"name": "", "url": parts[0], "tier": "N2", "category": "milestone"}
    tier = parts[2].upper() if len(parts) >= 3 and parts[2] else "N2"
    cat = parts[3].lower() if len(parts) >= 4 and parts[3] else "milestone"
    return {"name": parts[0], "url": parts[1], "tier": tier, "category": cat}


def _load_config_bundle(
    config_path: Path,
    profile_id: str = "",
) -> tuple[list[dict[str, Any]], list[str], list[str], int | None, list[str]]:
    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict):
        raise ValueError(f"Config root must be a JSON object in {config_path}.")

    warnings: list[str] = []
    profiles = cfg.get("profiles")
    if profiles is None:
        prof_map: dict[str, Any] = {}
    elif isinstance(profiles, list):
        prof_map = {}
        for idx, p in enumerate(profiles):
            if not isinstance(p, dict):
                warnings.append(f"Config profiles[{idx}] is not an object; skipped.")
                continue
            pid = str(p.get("id") or "").strip()
            if not pid:
                warnings.append(f"Config profiles[{idx}] is missing 'id'; skipped.")
                continue
            prof_map[pid] = p
    elif isinstance(profiles, dict):
        prof_map = profiles
    else:
        raise ValueError(f"Config 'profiles' must be an object or list in {config_path}.")

    chosen_id = str(profile_id or "").strip() or str(cfg.get("default_profile") or "").strip()
    if not chosen_id:
        if len(prof_map) == 1:
            chosen_id = next(iter(prof_map))
        elif len(prof_map) >= 2:
            avail = ", ".join(sorted(str(k) for k in prof_map))
            raise ValueError(
                f"Multiple profiles in {config_path} ({avail}); specify --profile or set default_profile."
            )
        else:
            raise ValueError(f"No profiles found in {config_path}.")

    profile = prof_map.get(chosen_id)
    if not isinstance(profile, dict):
        raise ValueError(f"Profile {chosen_id!r} not found in {config_path}.")

    feeds: list[dict[str, Any]] = []
    raw_feeds = profile.get("news_feeds")
    if raw_feeds is not None and not isinstance(raw_feeds, list):
        warnings.append(f"Profile {chosen_id!r}: 'news_feeds' must be a list; ignored.")
        raw_feeds = []
    for f in raw_feeds or []:
        if isinstance(f, dict):
            if f.get("enabled", True) is False:
                continue
            if str(f.get("url") or "").strip():
                feeds.append(dict(f))
        elif isinstance(f, str) and f.strip():
            feeds.append(parse_feed_cli_spec(f))

    raw_repos = profile.get("github_repos")
    if raw_repos is not None and not isinstance(raw_repos, list):
        warnings.append(f"Profile {chosen_id!r}: 'github_repos' must be a list; ignored.")
        raw_repos = []
    for repo in raw_repos or []:
        r_tier: Any = "N1"
        r_cat: Any = "release"
        if isinstance(repo, str):
            slug = repo.strip().strip("/")
            label = f"GitHub Releases: {slug}"
        elif isinstance(repo, dict):
            if repo.get("enabled", True) is False:
                continue
            slug = str(repo.get("repo") or "").strip().strip("/")
            label = str(repo.get("name") or f"GitHub Releases: {slug}").strip()
            if repo.get("tier") is not None and str(repo.get("tier")).strip() != "":
                r_tier = repo.get("tier")
            if repo.get("category") is not None and str(repo.get("category")).strip() != "":
                r_cat = repo.get("category")
        else:
            warnings.append(f"Profile {chosen_id!r}: skipped invalid github_repos entry {repo!r}.")
            continue
        segs = slug.split("/")
        if len(segs) == 2 and all(re.fullmatch(r"[A-Za-z0-9_.-]+", seg) and seg not in (".", "..") for seg in segs):
            feeds.append({
                "name": label,
                "url": f"https://github.com/{slug}/releases.atom",
                "tier": r_tier,
                "category": r_cat,
            })
        else:
            warnings.append(f"Profile {chosen_id!r}: skipped invalid github_repos slug {slug!r}.")

    include_kw = _parse_terms(profile.get("news_include_keywords"))
    exclude_kw = _parse_terms(profile.get("news_exclude_keywords"))

    window_days: int | None = None
    raw_wd = profile.get("window_days")
    if raw_wd is not None and raw_wd != "":
        if isinstance(raw_wd, int) and not isinstance(raw_wd, bool) and raw_wd > 0:
            window_days = raw_wd
        elif isinstance(raw_wd, str) and raw_wd.strip().isdigit() and int(raw_wd.strip()) > 0:
            window_days = int(raw_wd.strip())
        else:
            warnings.append(f"Profile {chosen_id!r}: ignored invalid window_days {raw_wd!r}.")
    return feeds, include_kw, exclude_kw, window_days, warnings


def load_feeds_from_config(config_path: Path, profile_id: str = "") -> tuple[list[dict[str, Any]], list[str], list[str]]:
    feeds, include_kw, exclude_kw, _, _ = _load_config_bundle(config_path, profile_id)
    return feeds, include_kw, exclude_kw


def load_seen_from_ledger(
    ledger_path: Path | None,
    *,
    warnings: list[str] | None = None,
) -> tuple[set[str], set[str]]:
    urls: set[str] = set()
    titles: set[str] = set()
    if not ledger_path or not ledger_path.exists():
        return urls, titles
    try:
        obj = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        if warnings is not None:
            warnings.append(f"Ignored unreadable ledger {ledger_path}: {exc}")
        return urls, titles
    if not isinstance(obj, dict):
        if warnings is not None:
            warnings.append(f"Ignored malformed ledger {ledger_path} (expected JSON object).")
        return urls, titles
    news_seen = obj.get("news_seen")
    if not isinstance(news_seen, list):
        if news_seen is not None and warnings is not None:
            warnings.append(f"Ignored malformed 'news_seen' in {ledger_path} (expected list).")
        return urls, titles
    for item in news_seen:
        if not isinstance(item, dict):
            continue
        cu = canonicalize_url(item.get("canonical_url") or item.get("url"))
        if cu:
            urls.add(cu)
        nt = normalize_title(item.get("title"))
        if _is_distinctive_title(nt):
            titles.add(nt)
    return urls, titles


def _resolve_date_bounds(
    from_date: str | None,
    to_date: str | None,
    days: int | None,
    *,
    today: dt.date | None = None,
) -> tuple[str | None, str | None]:
    def _chk(val: str | None) -> str | None:
        if not val:
            return None
        s = val.strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            raise ValueError(f"Invalid ISO date {val!r}; expected YYYY-MM-DD.")
        d = dt.date.fromisoformat(s)
        return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"

    f_d = _chk(from_date)
    t_d = _chk(to_date)
    if days is not None:
        if days <= 0:
            raise ValueError(f"--days must be > 0, got {days!r}.")
        if not f_d:
            anchor = dt.date.fromisoformat(t_d) if t_d else (today or dt.datetime.now(dt.timezone.utc).date())
            try:
                start = anchor - dt.timedelta(days=days)
            except OverflowError as exc:
                raise ValueError(f"--days {days!r} is out of date range.") from exc
            f_d = f"{start.year:04d}-{start.month:02d}-{start.day:02d}"
    if f_d and t_d and f_d > t_d:
        raise ValueError(f"from_date ({f_d}) > to_date ({t_d}).")
    return f_d, t_d


def _classify_fetch_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403):
            return f"HTTP {exc.code} (blocked/auth required — skipped)"
        if exc.code == 429:
            retry_note = ""
            if exc.headers:
                ra = exc.headers.get("Retry-After")
                if ra is not None and str(ra).strip():
                    retry_note = f", Retry-After: {str(ra).strip()}"
            return f"HTTP 429 (rate limited{retry_note} — skipped)"
        return f"HTTP {exc.code}: {exc.reason}"
    if isinstance(exc, ET.ParseError):
        return f"XML parse error: {exc}"
    return str(exc)


def _dedupe_feed_specs(
    feeds: list[dict[str, Any]],
    *,
    prefer_later_on_tie: bool = False,
) -> list[dict[str, Any]]:
    by_url: dict[str, int] = {}
    out: list[dict[str, Any]] = []
    for spec in feeds:
        if not isinstance(spec, dict):
            continue
        url = str(spec.get("url") or "").strip()
        if not url:
            out.append(spec)
            continue
        tier, _ = _normalize_tier_and_category(spec, url)
        new_p = TIER_PRIORITY.get(tier, 0)
        if url not in by_url:
            by_url[url] = len(out)
            out.append(spec)
        else:
            idx = by_url[url]
            cur = out[idx]
            cur_tier, _ = _normalize_tier_and_category(cur, url)
            cur_p = TIER_PRIORITY.get(cur_tier, 0)
            if new_p > cur_p or (new_p == cur_p and prefer_later_on_tie):
                out[idx] = spec
    return out


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def fetch_news(
    feeds: list[dict[str, Any]],
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    include_keywords: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    seen_urls: set[str] | None = None,
    seen_titles: set[str] | None = None,
    keep_seen: bool = False,
    keep_undated: bool = False,
    cache_state: dict[str, dict[str, Any]] | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    workers: int = 4,
    limit: int = 40,
    initial_warnings: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Fetch, parse, filter, and deduplicate signals from a list of RSS/Atom feeds."""
    if timeout is None or timeout <= 0:
        raise ValueError(f"--timeout must be > 0, got {timeout!r}.")
    if limit is not None and limit <= 0:
        raise ValueError(f"--limit must be > 0, got {limit!r}.")

    inc_matchers = [_compile_keyword_matcher(t) for t in _parse_terms(include_keywords)]
    exc_matchers = [_compile_keyword_matcher(t) for t in _parse_terms(exclude_keywords)]
    s_urls = seen_urls or set()
    s_titles = seen_titles or set()

    warnings: list[str] = []
    seen_warnings: set[str] = set()

    def _warn(msg: str) -> None:
        if msg and msg not in seen_warnings:
            seen_warnings.add(msg)
            warnings.append(msg)

    for msg in initial_warnings or []:
        _warn(msg)

    safe_cache_in = cache_state if isinstance(cache_state, dict) else {}
    if cache_state is not None and not isinstance(cache_state, dict):
        _warn("Ignored malformed cache state (expected JSON object).")
    new_cache: dict[str, dict[str, Any]] = {
        k: v for k, v in safe_cache_in.items() if isinstance(k, str) and isinstance(v, dict)
    }

    unique_feeds = _dedupe_feed_specs(feeds)

    raw_items: list[dict[str, Any]] = []
    source_errors: dict[str, str] = {}
    not_modified_sources: list[str] = []
    fetched_sources: list[str] = []

    def _run_one(
        spec: dict[str, Any],
    ) -> tuple[str, str, list[dict[str, Any]], dict[str, Any] | None, str | None, bool, list[str]]:
        local_warnings: list[str] = []
        url = str(spec.get("url") or "").strip()
        spec_name = str(spec.get("name") or "").strip()
        label = spec_name or url or "unknown"
        if not is_safe_http_url(url):
            return label, url, [], None, f"Rejected non-HTTP(S) URL: {url!r}", False, local_warnings
        tier, default_cat = _normalize_tier_and_category(spec, label, local_warnings)
        raw_cached = safe_cache_in.get(url)
        cached = raw_cached if isinstance(raw_cached, dict) else {}
        has_cached_items = isinstance(cached.get("items"), list)
        req_etag = cached.get("etag") if (has_cached_items and isinstance(cached.get("etag"), str) and cached.get("etag")) else None
        req_lm = cached.get("last_modified") if (has_cached_items and isinstance(cached.get("last_modified"), str) and cached.get("last_modified")) else None
        try:
            resp = http_get_feed(
                url,
                timeout=timeout,
                etag=req_etag,
                last_modified=req_lm,
            )
            if resp.get("status") == 304:
                replayed: list[dict[str, Any]] = []
                for it in cached.get("items") or []:
                    if not isinstance(it, dict):
                        continue
                    cp = dict(it)
                    if spec_name:
                        cp["source_name"] = spec_name
                    elif not str(cp.get("source_name") or "").strip():
                        cp["source_name"] = label
                    cp["feed_url"] = url
                    cp["source_tier"] = tier
                    cp["category"] = default_cat
                    cp["requires_primary_verification"] = tier == "N3"
                    replayed.append(cp)
                resp_etag = resp.get("etag")
                resp_lm = resp.get("last_modified")
                c_entry = {
                    "etag": resp_etag if isinstance(resp_etag, str) and resp_etag else (req_etag or ""),
                    "last_modified": resp_lm if isinstance(resp_lm, str) and resp_lm else (req_lm or ""),
                    "items": replayed[:100],
                }
                return label, url, replayed, c_entry, None, True, local_warnings
            norm_spec = dict(spec)
            norm_spec["tier"] = tier
            norm_spec["category"] = default_cat
            final_url = resp.get("final_url") or url
            parsed = parse_feed_xml(resp["body"], norm_spec, base_url=final_url)
            cached_items = sorted(
                parsed,
                key=lambda it: (str(it.get("published_date") or ""), str(it.get("published_at") or "")),
                reverse=True,
            )[:100]
            c_entry = {
                "etag": resp.get("etag") or "",
                "last_modified": resp.get("last_modified") or "",
                "items": cached_items,
            }
            return label, url, parsed, c_entry, None, False, local_warnings
        except Exception as exc:
            err_msg = _classify_fetch_error(exc)
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    exc.close()
                except Exception:
                    pass
            return label, url, [], None, err_msg, False, local_warnings

    max_w = max(1, min(int(workers or 1), len(unique_feeds) or 1, 8))
    if max_w == 1 or len(unique_feeds) <= 1:
        outcomes = [_run_one(spec) for spec in unique_feeds]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as pool:
            outcomes = list(pool.map(_run_one, unique_feeds))

    for idx, (label, url, parsed, c_entry, err, was_304, local_warnings) in enumerate(outcomes, start=1):
        for w in local_warnings:
            _warn(w)
        if err:
            err_key = label
            if err_key in source_errors:
                err_key = f"{label} ({url})" if url else f"{label} #{idx}"
                n = 2
                while err_key in source_errors:
                    err_key = f"{label} ({url} #{n})" if url else f"{label} #{idx}-{n}"
                    n += 1
            source_errors[err_key] = err
            continue
        if was_304:
            not_modified_sources.append(label)
        else:
            fetched_sources.append(label)
        if c_entry is not None and url:
            new_cache[url] = c_entry
        raw_items.extend(parsed)

    # Deduplicate across feeds: prefer higher source tier (N1 > N2 > N3)
    by_url: dict[str, dict[str, Any]] = {}
    by_title: dict[str, str] = {}
    by_release_title: dict[tuple[str, str], str] = {}

    def _remap_title_indexes(old_key: str, new_key: str) -> None:
        if old_key == new_key:
            return
        for k, v in list(by_title.items()):
            if v == old_key:
                by_title[k] = new_key
        for k, v in list(by_release_title.items()):
            if v == old_key:
                by_release_title[k] = new_key

    def _also_set(entry: dict[str, Any]) -> set[str]:
        raw_also = entry.get("also_seen_in")
        if isinstance(raw_also, list):
            return {str(x) for x in raw_also if x}
        return set()

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        cu = canonicalize_url(item.get("canonical_url") or item.get("url"))
        if not cu:
            continue
        nt = normalize_title(item.get("title"))
        distinct = _is_distinctive_title(nt)
        is_rel = _is_release_item(item)
        f_url = str(item.get("feed_url") or "").strip()

        existing_key = ""
        if cu in by_url:
            existing_key = cu
        elif distinct:
            if is_rel:
                if f_url:
                    cand = by_release_title.get((f_url, nt), "")
                    if cand and cand in by_url:
                        existing_key = cand
            else:
                cand = by_title.get(nt, "")
                if cand and cand in by_url:
                    cur_cand = by_url[cand]
                    if not (_is_release_item(cur_cand) and str(cur_cand.get("feed_url") or "").strip() != f_url):
                        existing_key = cand

        if existing_key and existing_key in by_url:
            cur = by_url[existing_key]
            cur_p = TIER_PRIORITY.get(str(cur.get("source_tier")), 0)
            new_p = TIER_PRIORITY.get(str(item.get("source_tier")), 0)
            if new_p > cur_p:
                winner = dict(item)
                winner["canonical_url"] = cu
                also = _also_set(cur) | _also_set(item)
                cur_sn = str(cur.get("source_name") or "")
                if cur_sn:
                    also.add(cur_sn)
                win_sn = str(winner.get("source_name") or "")
                also_list = sorted(x for x in also if x and x != win_sn)
                if also_list:
                    winner["also_seen_in"] = also_list
                else:
                    winner.pop("also_seen_in", None)
                del by_url[existing_key]
                by_url[cu] = winner
                _remap_title_indexes(existing_key, cu)
                if distinct:
                    if is_rel:
                        if f_url:
                            by_release_title[(f_url, nt)] = cu
                    else:
                        by_title[nt] = cu
            else:
                also = _also_set(cur) | _also_set(item)
                sn = str(item.get("source_name") or "")
                cur_sn = str(cur.get("source_name") or "")
                if sn:
                    also.add(sn)
                also_list = sorted(x for x in also if x and x != cur_sn)
                if also_list:
                    cur["also_seen_in"] = also_list
        else:
            copy_item = dict(item)
            copy_item["canonical_url"] = cu
            by_url[cu] = copy_item
            if distinct:
                if is_rel:
                    if f_url:
                        by_release_title[(f_url, nt)] = cu
                else:
                    by_title[nt] = cu

    deduped = list(by_url.values())
    filtered: list[dict[str, Any]] = []
    dropped_date = 0
    dropped_undated = 0
    dropped_kw = 0
    dropped_seen = 0

    for item in deduped:
        pub_d = str(item.get("published_date") or "").strip()
        if (from_date or to_date) and not pub_d:
            if not keep_undated:
                dropped_undated += 1
                continue
        if from_date and pub_d and pub_d < from_date:
            dropped_date += 1
            continue
        if to_date and pub_d and pub_d > to_date:
            dropped_date += 1
            continue

        raw_tags = item.get("tags")
        tags_str = " ".join(str(t) for t in raw_tags) if isinstance(raw_tags, list) else ""
        haystack = f"{item.get('title', '')} {item.get('summary', '')} {tags_str}".lower()
        if exc_matchers and any(m.search(haystack) for m in exc_matchers):
            dropped_kw += 1
            continue
        if inc_matchers and not any(m.search(haystack) for m in inc_matchers):
            dropped_kw += 1
            continue

        cu = item["canonical_url"]
        nt = normalize_title(item.get("title"))
        is_seen = (cu in s_urls) or (_is_distinctive_title(nt) and nt in s_titles)
        if is_seen:
            if keep_seen:
                item["already_seen"] = True
            else:
                dropped_seen += 1
                continue
        filtered.append(item)

    # Deterministic sort: (-published_date, -published_at, -tier, +title, +canonical_url)
    filtered.sort(key=lambda it: (str(it.get("title") or ""), str(it.get("canonical_url") or "")))
    filtered.sort(
        key=lambda it: (
            str(it.get("published_date") or ""),
            str(it.get("published_at") or ""),
            TIER_PRIORITY.get(str(it.get("source_tier")), 0),
        ),
        reverse=True,
    )
    if limit is not None:
        filtered = filtered[:limit]

    if not source_errors:
        status = "ok"
    elif fetched_sources or not_modified_sources:
        status = "partial_error"
    else:
        status = "error"

    payload = {
        "status": status,
        "from_date": from_date,
        "to_date": to_date,
        "feeds_requested": len(unique_feeds),
        "fetched_sources": fetched_sources,
        "not_modified_sources": not_modified_sources,
        "source_errors": source_errors,
        "warnings": warnings,
        "raw_count": len(raw_items),
        "deduped_count": len(deduped),
        "dropped_outside_window": dropped_date,
        "dropped_undated": dropped_undated,
        "dropped_by_keywords": dropped_kw,
        "dropped_already_seen": dropped_seen,
        "returned_count": len(filtered),
        "notice": (
            "N3 community signals (requires_primary_verification=true) MUST be traced to an N1/N2 primary source "
            "before inclusion in a brief. Separate event date from repost date, and verified facts from claims/roadmaps."
        ),
        "items": filtered,
    }
    return payload, new_cache


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Zero-dependency RSS 2.0 / Atom academic news & signal fetcher."
    )
    parser.add_argument("--config", help="Optional path to radar.config.local.json.")
    parser.add_argument("--profile", default="", help="Profile ID inside --config (default: default_profile).")
    parser.add_argument(
        "--no-config",
        action="store_true",
        help="Ignore default radar.config.local.json and RESEARCH_LETS_GO_RADAR_CONFIG.",
    )
    parser.add_argument(
        "--feed",
        action="append",
        default=[],
        help="Repeatable feed spec: 'Name|URL|N1|category' or plain 'URL'.",
    )
    parser.add_argument("--from-date", help="Minimum publication date (YYYY-MM-DD).")
    parser.add_argument("--to-date", help="Maximum publication date (YYYY-MM-DD).")
    parser.add_argument("--days", type=int, help="Trailing lookback window in days (defaults to profile window_days).")
    parser.add_argument(
        "--keep-undated",
        action="store_true",
        help="Keep items without a parseable published date when --from-date/--to-date/--days is set.",
    )
    parser.add_argument("--include", nargs="+", help="Keep items matching at least one keyword (| or , separated).")
    parser.add_argument("--exclude", nargs="+", help="Drop items matching any keyword (| or , separated).")
    parser.add_argument("--ledger", help="Optional radar ledger.json to suppress previously reported news URLs/titles.")
    parser.add_argument("--keep-seen", action="store_true", help="Annotate `already_seen: true` instead of dropping.")
    parser.add_argument("--cache", help="Optional JSON file path to persist HTTP ETag / Last-Modified headers.")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Per-feed HTTP timeout in seconds (> 0).")
    parser.add_argument("--workers", type=int, default=4, help="Max concurrent feed requests (1-8).")
    parser.add_argument("--limit", type=int, default=40, help="Max returned items after dedup & filtering (> 0).")
    parser.add_argument("--out", help="Optional path to write JSON output.")
    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)

    if args.timeout is None or args.timeout <= 0:
        raise SystemExit(f"Error: --timeout must be > 0, got {args.timeout!r}.")
    if args.limit is None or args.limit <= 0:
        raise SystemExit(f"Error: --limit must be > 0, got {args.limit!r}.")

    cli_warnings: list[str] = []
    cfg_feeds: list[dict[str, Any]] = []
    cfg_inc: list[str] = []
    cfg_exc: list[str] = []
    cfg_window_days: int | None = None
    config_loaded = False

    cfg_path: Path | None = None
    if not args.no_config:
        explicit_cfg = (args.config or "").strip()
        env_cfg = os.environ.get("RESEARCH_LETS_GO_RADAR_CONFIG", "").strip()
        if explicit_cfg:
            cfg_path = Path(explicit_cfg).expanduser()
            if not cfg_path.is_file():
                raise SystemExit(f"Error: Config file not found: {cfg_path}")
        elif env_cfg:
            cfg_path = Path(env_cfg).expanduser()
            if not cfg_path.is_file():
                raise SystemExit(f"Error: Config file from RESEARCH_LETS_GO_RADAR_CONFIG not found: {cfg_path}")
        elif not args.feed:
            default_local = SKILL_ROOT / "radar.config.local.json"
            if default_local.is_file():
                cfg_path = default_local

    if args.profile and cfg_path is None:
        raise SystemExit(f"Error: --profile {args.profile!r} requires a config file, but none was loaded.")

    if cfg_path is not None:
        try:
            cfg_feeds, cfg_inc, cfg_exc, cfg_window_days, w = _load_config_bundle(cfg_path, args.profile)
            cli_warnings.extend(w)
            config_loaded = True
        except (ValueError, OSError) as exc:
            raise SystemExit(f"Error: {exc}")

    # Deduplicate config feeds first (first-seen on tie), then merge CLI --feed (CLI wins on tie)
    merged_feeds = _dedupe_feed_specs(cfg_feeds)
    cli_specs = [parse_feed_cli_spec(raw_f) for raw_f in (args.feed or [])]
    if cli_specs:
        merged_feeds = _dedupe_feed_specs(merged_feeds + cli_specs, prefer_later_on_tie=True)

    if not merged_feeds:
        if config_loaded:
            cli_warnings.append(f"No enabled feeds found in {cfg_path}; returning empty result.")
        else:
            raise SystemExit(
                "Error: Provide at least one --feed or a --config containing enabled news_feeds / github_repos."
            )

    eff_days = args.days
    if eff_days is None and not args.from_date and not args.to_date and cfg_window_days is not None:
        eff_days = cfg_window_days
    try:
        f_date, t_date = _resolve_date_bounds(args.from_date, args.to_date, eff_days)
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}")

    seen_urls, seen_titles = load_seen_from_ledger(
        Path(args.ledger).expanduser() if args.ledger else None,
        warnings=cli_warnings,
    )
    cache_path = Path(args.cache).expanduser() if args.cache else None
    cache_state: dict[str, dict[str, Any]] = {}
    if cache_path and cache_path.is_file():
        try:
            loaded_cache = json.loads(cache_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded_cache, dict):
                cache_state = loaded_cache
            else:
                cli_warnings.append(f"Ignored malformed cache {cache_path} (expected JSON object).")
        except Exception as exc:
            cli_warnings.append(f"Ignored unreadable cache {cache_path}: {exc}")
            cache_state = {}

    payload, new_cache = fetch_news(
        merged_feeds,
        from_date=f_date,
        to_date=t_date,
        include_keywords=(cfg_inc + _parse_terms(args.include)),
        exclude_keywords=(cfg_exc + _parse_terms(args.exclude)),
        seen_urls=seen_urls,
        seen_titles=seen_titles,
        keep_seen=bool(args.keep_seen),
        keep_undated=bool(args.keep_undated),
        cache_state=cache_state,
        timeout=args.timeout,
        workers=args.workers,
        limit=args.limit,
        initial_warnings=cli_warnings,
    )

    if cache_path:
        _write_text_atomic(cache_path, json.dumps(new_cache, ensure_ascii=False, indent=2) + "\n")

    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        out_p = Path(args.out).expanduser()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
