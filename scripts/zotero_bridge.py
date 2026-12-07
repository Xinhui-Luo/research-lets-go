#!/usr/bin/env python3
"""Read-only Zotero SSOT identity bridge & dual-dimension classifier for Research, Let's Go!

Guarantees:
  1. STRICTLY READ-ONLY against Zotero (`zotero.sqlite` opened with `?mode=ro` and
     `PRAGMA query_only = ON`, with automatic temp-snapshot fallback if locked by a
     running Zotero desktop process). NEVER writes to `zotero.sqlite` or `storage/`.
  2. Zotero parent item `zotero_key` (8-char `[A-Z0-9]{8}`) + attachment `pdf_key`
     serve as the Single Source of Truth (SSOT) for paper identity.
  3. Dual-dimension classification:
       - Dimension 1 (Research Direction / Domain): rule-based from title/abstract/body
         metadata (never from bibliography references), outputting primary + secondary domains.
       - Dimension 2 (Material Nature): `academic-paper` (学术论文, formal evidence),
         `pending-fulltext` (待全文, abstract/metadata only, NOT formal evidence), or
         `engineering-doc` (工程文档, datasheets/reports/patents/official docs, NOT academic evidence).
  4. Zotero collection sync uses Zotero's supported JS API (`generate-sync-js` for
     Tools -> Developer -> Run JavaScript) followed by read-only `verify-collection`.

Subcommands:
  check              Verify Zotero DB readability and report collections & item counts.
  fetch              Fetch complete metadata, PDF attachment, annotations & notes for one item.
  list               List non-deleted regular items (optionally filtered by collection).
  classify           Compute dual-dimension classification & check vault for existing Zotero key.
  generate-sync-js   Generate targeted Zotero Developer JS to add item(s) to direction collections.
  verify-collection  Read-only check confirming an item belongs to the expected Zotero collection.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

SKILL_ROOT = Path(__file__).resolve().parent.parent
ZOTERO_KEY_RE = re.compile(r"^[A-Z0-9]{8}$")
ARXIV_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|arxiv:|10\.48550/arxiv\.)"
    r"([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v\d+)?)",
    re.IGNORECASE,
)

MATERIAL_FOLDER_MAP = {
    "academic-paper": "学术论文",
    "pending-fulltext": "待全文",
    "engineering-doc": "工程文档",
}

ACADEMIC_ZOTERO_TYPES = {
    "journalArticle",
    "conferencePaper",
    "preprint",
    "thesis",
    "bookSection",
    "book",
    "manuscript",
}

ENGINEERING_ZOTERO_TYPES = {
    "report",
    "webpage",
    "patent",
    "standard",
    "document",
    "computerProgram",
    "blogPost",
    "forumPost",
}

CLASSIFY_FIELDS = (
    "title",
    "abstract",
    "theme",
    "study_area",
    "methodology",
    "core_variable",
    "key_finding",
    "relevance",
)


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def load_local_config(config_override: str | None = None) -> dict[str, Any]:
    cfg_path = (
        Path(config_override).expanduser().resolve()
        if config_override
        else (SKILL_ROOT / "obsidian.config.local.json")
    )
    if cfg_path.is_file():
        return json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    return {}


def discover_zotero_data_dir(
    cli_dir: str | None = None,
    cfg: dict[str, Any] | None = None,
) -> Path | None:
    candidates: list[Path] = []
    if cli_dir:
        candidates.append(Path(cli_dir).expanduser())
    env_dir = os.environ.get("RLG_ZOTERO_DATA_DIR") or os.environ.get("ZOTERO_DATA_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    if cfg and isinstance(cfg.get("zotero"), dict) and cfg["zotero"].get("data_dir"):
        candidates.append(Path(str(cfg["zotero"]["data_dir"])).expanduser())
    candidates.append(Path.home() / "Zotero")
    if platform.system() == "Windows":
        appdata = os.environ.get("APPDATA")
        if appdata:
            profiles = Path(appdata) / "Zotero" / "Zotero" / "Profiles"
            if profiles.is_dir():
                for prof in profiles.iterdir():
                    if prof.is_dir():
                        candidates.append(prof / "zotero")
    for cand in candidates:
        try:
            resolved = cand.resolve()
            if (resolved / "zotero.sqlite").is_file():
                return resolved
        except OSError:
            continue
    return None


def _table_has_column(db: sqlite3.Connection, table: str, column: str) -> bool:
    try:
        cols = {r["name"] for r in db.execute(f"PRAGMA table_info({table})").fetchall()}
        return column in cols
    except sqlite3.OperationalError:
        return False


def get_user_library_id(db: sqlite3.Connection) -> int | None:
    """Resolve Zotero's personal user libraryID when present (excludes Group Libraries/Feeds)."""
    if not _table_has_column(db, "items", "libraryID"):
        return None
    try:
        row = db.execute("SELECT libraryID FROM libraries WHERE type = 'user' LIMIT 1").fetchone()
        if row is not None:
            return int(row["libraryID"])
    except sqlite3.OperationalError:
        pass
    return 1


@contextlib.contextmanager
def open_zotero_ro(data_dir: Path) -> Iterator[tuple[sqlite3.Connection, str]]:
    """Open `zotero.sqlite` strictly read-only, falling back to a temp snapshot if locked."""
    db_file = data_dir / "zotero.sqlite"
    if not db_file.is_file():
        raise FileNotFoundError(f"zotero.sqlite not found in {data_dir}")

    db_uri = quote(str(db_file).replace("\\", "/"), safe=":/")
    uri = f"file:{db_uri}?mode=ro"
    tmp_ctx: tempfile.TemporaryDirectory[str] | None = None
    conn: sqlite3.Connection | None = None
    access_mode = "read-only SQLite (direct)"

    try:
        conn = sqlite3.connect(uri, uri=True, timeout=3)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        conn.execute("PRAGMA busy_timeout = 3000")
        # Probe readability immediately so a lock triggers snapshot fallback cleanly
        conn.execute("SELECT 1 FROM items LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        if conn is not None:
            conn.close()
            conn = None
        tmp_ctx = tempfile.TemporaryDirectory(prefix="rlg_zotero_snap_")
        tmp_dir = Path(tmp_ctx.name)
        snap_db = tmp_dir / "zotero.sqlite"
        shutil.copy2(db_file, snap_db)
        for sidecar in ("zotero.sqlite-wal", "zotero.sqlite-shm"):
            sc_src = data_dir / sidecar
            if sc_src.is_file():
                shutil.copy2(sc_src, tmp_dir / sidecar)
        snap_uri = quote(str(snap_db).replace("\\", "/"), safe=":/")
        try:
            conn = sqlite3.connect(f"file:{snap_uri}?mode=ro", uri=True, timeout=5)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only = ON")
            conn.execute("SELECT 1 FROM items LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            if conn is not None:
                conn.close()
            # WAL-mode snapshots on some OSes need normal open on the private temp copy for WAL read
            conn = sqlite3.connect(str(snap_db), timeout=5)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only = ON")
            conn.execute("SELECT 1 FROM items LIMIT 1").fetchone()
        access_mode = "read-only SQLite (temp snapshot; live DB was locked)"

    try:
        yield conn, access_mode
    finally:
        if conn is not None:
            conn.close()
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def build_collection_tree(db: sqlite3.Connection, library_id: int | None = None) -> dict[int, dict[str, Any]]:
    if library_id is not None and _table_has_column(db, "collections", "libraryID"):
        rows = db.execute(
            "SELECT collectionID, collectionName, key, parentCollectionID FROM collections WHERE libraryID = ?",
            (library_id,),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT collectionID, collectionName, key, parentCollectionID FROM collections"
        ).fetchall()
    by_id: dict[int, dict[str, Any]] = {}
    for r in rows:
        by_id[r["collectionID"]] = {
            "id": r["collectionID"],
            "name": r["collectionName"],
            "key": r["key"],
            "parent_id": r["parentCollectionID"],
        }

    def full_path(cid: int) -> str:
        parts: list[str] = []
        cur: int | None = cid
        seen: set[int] = set()
        while cur is not None and cur in by_id and cur not in seen:
            seen.add(cur)
            parts.append(by_id[cur]["name"])
            cur = by_id[cur]["parent_id"]
        return "/".join(reversed(parts))

    for cid, entry in by_id.items():
        entry["path"] = full_path(cid)
    return by_id


def _extract_year(raw_date: str) -> int | None:
    m = re.search(r"\b(19\d{2}|20\d{2}|2100)\b", raw_date or "")
    return int(m.group(1)) if m else None


def _extract_arxiv_from_values(values: dict[str, str]) -> str:
    for field in ("archiveID", "extra", "url", "DOI", "callNumber"):
        val = values.get(field) or ""
        m = ARXIV_RE.search(val)
        if m:
            return m.group(1).lower()
    return ""


def fetch_item_record(
    db: sqlite3.Connection,
    data_dir: Path,
    item_id: int,
    item_key: str,
    item_type: str,
    col_tree: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    values = {
        r["fieldName"]: r["value"]
        for r in db.execute(
            "SELECT f.fieldName, v.value FROM itemData d "
            "JOIN fields f ON f.fieldID=d.fieldID "
            "JOIN itemDataValues v ON v.valueID=d.valueID "
            "WHERE d.itemID=?",
            (item_id,),
        )
    }

    creators: list[str] = []
    try:
        rows = db.execute(
            "SELECT c.firstName, c.lastName FROM itemCreators ic "
            "JOIN creators c ON c.creatorID=ic.creatorID "
            "JOIN creatorTypes ct ON ct.creatorTypeID=ic.creatorTypeID "
            "WHERE ic.itemID=? AND ct.creatorType IN ('author', 'inventor', 'presenter') "
            "ORDER BY ic.orderIndex",
            (item_id,),
        ).fetchall()
        if not rows:
            rows = db.execute(
                "SELECT c.firstName, c.lastName FROM itemCreators ic "
                "JOIN creators c ON c.creatorID=ic.creatorID "
                "WHERE ic.itemID=? ORDER BY ic.orderIndex",
                (item_id,),
            ).fetchall()
        creators = [" ".join(filter(None, (r["firstName"], r["lastName"]))).strip() for r in rows]
        creators = [c for c in creators if c]
    except sqlite3.OperationalError:
        creators = []

    col_rows = db.execute(
        "SELECT collectionID FROM collectionItems WHERE itemID=?", (item_id,)
    ).fetchall()
    collections_detail: list[dict[str, str]] = []
    for cr in col_rows:
        info = col_tree.get(cr["collectionID"])
        if info:
            collections_detail.append(
                {"key": info["key"], "name": info["name"], "path": info["path"]}
            )
    collections_detail.sort(key=lambda c: c["path"])

    tags: list[str] = []
    try:
        tags = [
            r["name"]
            for r in db.execute(
                "SELECT t.name FROM itemTags it JOIN tags t ON t.tagID=it.tagID WHERE it.itemID=? ORDER BY t.name",
                (item_id,),
            ).fetchall()
        ]
    except sqlite3.OperationalError:
        tags = []

    # Note: `key` lives on `items` (`i.key`), NOT on `itemAttachments`!
    att_rows = db.execute(
        "SELECT i.itemID, i.key, a.path, a.contentType FROM items i "
        "JOIN itemAttachments a ON a.itemID=i.itemID "
        "WHERE a.parentItemID=? AND i.itemID NOT IN (SELECT itemID FROM deletedItems)",
        (item_id,),
    ).fetchall()

    pdfs: list[dict[str, Any]] = []
    for att in att_rows:
        path_val = att["path"] or ""
        ctype = (att["contentType"] or "").strip().lower()
        is_pdf = ctype == "application/pdf" or (
            ctype in ("", "application/octet-stream") and path_val.lower().endswith(".pdf")
        )
        if not is_pdf:
            continue
        att_key = att["key"]
        pdf_path: Path | None = None
        if path_val.startswith("storage:"):
            rel_name = path_val.split(":", 1)[1]
            cand = data_dir / "storage" / att_key / rel_name
            if cand.is_file():
                pdf_path = cand
            else:
                st_dir = data_dir / "storage" / att_key
                if st_dir.is_dir():
                    pdf_path = next(st_dir.glob("*.pdf"), None)
        elif path_val and not path_val.startswith("attachments:"):
            cand = Path(path_val)
            if cand.is_file():
                pdf_path = cand
        cache_dir = data_dir / "storage" / att_key
        cache = (
            next((str(p) for p in cache_dir.glob(".zotero-ft-cache*")), None)
            if cache_dir.is_dir()
            else None
        )
        pdfs.append(
            {
                "pdf_key": att_key,
                "pdf_path": str(pdf_path) if pdf_path else None,
                "attachment_path_field": path_val,
                "fulltext_cache": cache,
            }
        )

    annotations: list[dict[str, Any]] = []
    try:
        ann_cols = [r["name"] for r in db.execute("PRAGMA table_info(itemAnnotations)")]
        selected = [c for c in ("type", "authorName", "comment", "text", "pageLabel") if c in ann_cols]
        att_ids = [r["itemID"] for r in att_rows]
        if selected and att_ids:
            ph = ",".join("?" for _ in att_ids)
            annotations = [
                dict(r)
                for r in db.execute(
                    f"SELECT {', '.join(selected)} FROM itemAnnotations WHERE parentItemID IN ({ph})",
                    att_ids,
                ).fetchall()
            ]
    except sqlite3.OperationalError:
        annotations = []

    notes: list[str] = []
    try:
        note_cols = [r["name"] for r in db.execute("PRAGMA table_info(itemNotes)")]
        if "note" in note_cols:
            notes = [
                r[0]
                for r in db.execute(
                    "SELECT n.note FROM itemNotes n WHERE n.parentItemID=? "
                    "AND n.itemID NOT IN (SELECT itemID FROM deletedItems)",
                    (item_id,),
                ).fetchall()
            ]
    except sqlite3.OperationalError:
        notes = []

    primary_pdf = next((p for p in pdfs if p.get("pdf_path")), pdfs[0]) if pdfs else {}
    pdf_key = primary_pdf.get("pdf_key") or ""
    venue = (
        values.get("publicationTitle")
        or values.get("proceedingsTitle")
        or values.get("conferenceName")
        or values.get("repository")
        or values.get("institution")
        or values.get("websiteTitle")
        or values.get("publisher")
        or ""
    )

    raw_date = (
        values.get("date")
        or values.get("issueDate")
        or values.get("filingDate")
        or values.get("accessDate")
        or ""
    )

    return {
        "zotero_key": item_key,
        "pdf_key": pdf_key,
        "item_type": item_type,
        "title": values.get("title") or "",
        "authors": creators,
        "year": _extract_year(raw_date),
        "date_raw": raw_date,
        "venue": venue,
        "doi": values.get("DOI") or "",
        "arxiv_id": _extract_arxiv_from_values(values),
        "url": values.get("url") or "",
        "language": values.get("language") or "",
        "abstract": values.get("abstractNote") or "",
        "tags": tags,
        "collections": collections_detail,
        "collection_paths": [c["path"] for c in collections_detail],
        "collection_keys": [c["key"] for c in collections_detail],
        "pdf_path": primary_pdf.get("pdf_path"),
        "fulltext_cache": primary_pdf.get("fulltext_cache"),
        "pdf_attachments": pdfs,
        "zotero_uri": f"zotero://select/library/items/{item_key}",
        "zotero_pdf_uri": f"zotero://open-pdf/library/items/{pdf_key}" if pdf_key else "",
        "annotations": annotations,
        "notes": notes,
    }


def infer_material_type(item: dict[str, Any], explicit: str | None = None) -> tuple[str, str]:
    """Infer Dimension-2 material nature (`academic-paper`, `pending-fulltext`, `engineering-doc`)."""
    if explicit in MATERIAL_FOLDER_MAP:
        return explicit, "Explicitly provided via CLI/metadata."

    raw_mat = str(item.get("material_type") or "").strip().lower()
    if raw_mat in MATERIAL_FOLDER_MAP:
        return raw_mat, "Provided in input JSON `material_type`."

    raw_type = str(item.get("type") or item.get("note_type") or "").strip().lower()
    if raw_type in ("engineering-note", "engineering-doc", "engineering-fulltext"):
        return "engineering-doc", f"Matched explicit engineering type ({raw_type})."
    if raw_type in ("literature-candidate", "pending-fulltext"):
        return "pending-fulltext", f"Matched pending-fulltext candidate type ({raw_type})."

    z_type = str(item.get("item_type") or "").strip()
    tags_low = {str(t).strip().lower() for t in (item.get("tags") or [])}
    title_str = str(item.get("title") or "")
    has_pdf = bool(item.get("pdf_key") or item.get("pdf_path"))

    if "工程资料" in title_str or "工程文档" in tags_low or "engineering-note" in tags_low:
        return "engineering-doc", "Matched engineering tag/title marker."
    if z_type in ENGINEERING_ZOTERO_TYPES:
        return "engineering-doc", f"Zotero itemType={z_type!r} is non-academic engineering/technical documentation."
    if "待全文" in tags_low or "待全文" in title_str:
        return "pending-fulltext", "Marked as pending fulltext in tags/title."
    if z_type in ACADEMIC_ZOTERO_TYPES or z_type == "presentation":
        if not has_pdf and not item.get("fulltext_verified"):
            return "pending-fulltext", f"Academic itemType={z_type!r} without verified PDF/fulltext."
        return "academic-paper", f"Academic itemType={z_type!r} with PDF/fulltext."
    if has_pdf:
        return "academic-paper", "Defaulted to academic-paper (PDF present; verify against full text)."
    return "pending-fulltext", "No verified PDF/fulltext attached yet; defaulting to pending-fulltext."


def find_existing_zotero_key_in_vault(vault_path: Path | None, notes_rel: str, zotero_key: str) -> list[str]:
    if vault_path is None or not zotero_key:
        return []
    notes_root = vault_path / notes_rel
    if not notes_root.is_dir():
        return []
    hits: list[str] = []
    key_re = re.compile(rf'^zotero_key:\s*["\']?{re.escape(zotero_key)}["\']?\s*$', re.MULTILINE)
    for md in sorted(notes_root.rglob("*.md")):
        txt = md.read_text(encoding="utf-8-sig", errors="ignore")
        m = re.match(r"^---\r?\n(.*?)\r?\n---", txt, re.DOTALL)
        if m and key_re.search(m.group(1)):
            hits.append(md.relative_to(vault_path).as_posix())
    return hits


def classify_dual_dimension(
    paper: dict[str, Any],
    *,
    rules: dict[str, Any] | None = None,
    collection_map: dict[str, Any] | None = None,
    vault_path: Path | None = None,
    notes_rel: str = "01_AI_Papers/Notes",
    explicit_material_type: str | None = None,
) -> dict[str, Any]:
    zkey = str(paper.get("zotero_key") or "").strip().upper()
    if not ZOTERO_KEY_RE.fullmatch(zkey):
        raise ValueError(f"Valid 8-char Zotero parent key required (got {zkey!r}).")

    rules_obj = rules or {"version": 1, "fallback": "待分类", "categories": []}
    fallback = str(rules_obj.get("fallback") or "待分类")
    hits: list[dict[str, Any]] = []
    for cat in rules_obj.get("categories") or []:
        evidence: list[dict[str, str]] = []
        for field in CLASSIFY_FIELDS:
            val = str(paper.get(field) or "")
            if not val:
                continue
            for pat in cat.get("patterns") or []:
                m = re.search(pat, val, re.IGNORECASE)
                if m:
                    evidence.append({"field": field, "match": m.group(0)})
        if evidence:
            score = sum(10 if e["field"] == "title" else 1 for e in evidence)
            hits.append({"name": cat["name"], "score": score, "evidence": evidence})
    hits.sort(key=lambda h: h["score"], reverse=True)

    primary_domain = hits[0]["name"] if hits else fallback
    secondary_domains = [h["name"] for h in hits[1:]]
    needs_review = (not hits) or (len(hits) > 1 and hits[0]["score"] == hits[1]["score"])

    mat_type, mat_reason = infer_material_type(paper, explicit=explicit_material_type)
    mat_folder = MATERIAL_FOLDER_MAP[mat_type]
    counted_academic = mat_type == "academic-paper"

    existing_files = find_existing_zotero_key_in_vault(vault_path, notes_rel, zkey)
    cmap = collection_map or {}
    zotero_target = cmap.get(primary_domain)

    lang = str(paper.get("language") or "").strip().lower()
    is_zh = lang.startswith("zh") or bool(re.search(r"[\u4e00-\u9fff]", str(paper.get("title") or ""))) and not re.search(
        r"[A-Za-z]{4,}", str(paper.get("title") or "")
    )

    return {
        "status": "ok",
        "zotero_key": zkey,
        "pdf_key": str(paper.get("pdf_key") or ""),
        "dimension_1_domain": {
            "primary_domain": primary_domain,
            "secondary_domains": secondary_domains,
            "classification_status": "needs_fulltext_review" if needs_review else "rule_matched_verify_with_fulltext",
            "matched_evidence": hits,
            "rules_version": rules_obj.get("version", 1),
        },
        "dimension_2_material": {
            "material_type": mat_type,
            "material_folder": mat_folder,
            "counted_as_academic_evidence": counted_academic,
            "reason": mat_reason,
        },
        "target_notes_base": f"{notes_rel}/{primary_domain}/{mat_folder}",
        "existing_vault_files_for_key": existing_files,
        "reuse_existing": bool(existing_files),
        "zotero_target_collection": zotero_target,
        "translation_required": (not is_zh) and mat_type != "pending-fulltext",
        "evidence_isolation_rule": (
            "formal academic evidence"
            if counted_academic
            else "ISOLATED: must NOT be counted in academic paper evidence count or cross-paper academic synthesis"
        ),
    }


def generate_zotero_sync_js(
    *,
    parent_name: str,
    parent_key: str,
    assignments: list[tuple[str, str]],
) -> str:
    """Generate safe Zotero Developer Console JS (async mode) for exact parent/item keys."""
    if not ZOTERO_KEY_RE.fullmatch(parent_key):
        raise ValueError(f"Invalid parent collection key: {parent_key!r}")
    grouped: dict[str, list[str]] = {}
    for zkey, domain in assignments:
        zk = zkey.strip().upper()
        if not ZOTERO_KEY_RE.fullmatch(zk):
            raise ValueError(f"Invalid Zotero item key: {zkey!r}")
        dom = domain.strip()
        if not dom:
            raise ValueError(f"Empty domain for Zotero item key {zk}")
        grouped.setdefault(dom, [])
        if zk not in grouped[dom]:
            grouped[dom].append(zk)

    plan_json = json.dumps(
        [{"name": dom, "keys": keys} for dom, keys in grouped.items()],
        ensure_ascii=False,
        indent=2,
    )
    parent_name_js = json.dumps(parent_name, ensure_ascii=False)
    parent_key_js = json.dumps(parent_key, ensure_ascii=False)

    return f"""// Run within Zotero: Tools -> Developer -> Run JavaScript (check "Run as async function").
// Uses Zotero's supported object API; NEVER writes directly to zotero.sqlite or storage PDFs.
// Preserves all existing collection memberships and validates exact keys before writing.
var libraryID = Zotero.Libraries.userLibraryID;
var parent = Zotero.Collections.getByLibraryAndKey(libraryID, {parent_key_js});
if (!parent || parent.name !== {parent_name_js}) {{
  throw new Error('Parent collection mismatch: expected ' + {parent_name_js} + ' (' + {parent_key_js} + ')');
}}
var plan = {plan_json};
var report = [];
for (var direction of plan) {{
  direction.items = [];
  for (var key of direction.keys) {{
    var item = await Zotero.Items.getByLibraryAndKeyAsync(libraryID, key);
    if (!item || !item.isRegularItem() || item.deleted || item.key !== key) {{
      throw new Error('Invalid or deleted parent item: ' + key);
    }}
    direction.items.push(item);
  }}
}}
for (var direction of plan) {{
  var existing = Zotero.Collections.getByParent(parent.id).filter(c => c.name === direction.name);
  if (existing.length > 1) throw new Error('Duplicate child collection: ' + direction.name);
  var target = existing[0];
  if (!target) {{
    target = new Zotero.Collection();
    target.libraryID = libraryID;
    target.name = direction.name;
    target.parentID = parent.id;
    await target.saveTx();
  }}
  for (var item of direction.items) {{
    item.addToCollection(parent.id);
    item.addToCollection(target.id);
    await item.saveTx({{ skipDateModifiedUpdate: true }});
  }}
  report.push({{
    name: target.name,
    key: target.key,
    parentKey: parent.key,
    items: direction.items.map(i => ({{
      key: i.key,
      title: i.getField('title'),
      collections: i.getCollections()
    }}))
  }});
}}
return JSON.stringify({{ status: 'VERIFIED', collections: report }}, null, 2);
"""


# ---------------------------------------------------------------------------
# CLI subcommands
# ---------------------------------------------------------------------------


def cmd_check(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    data_dir = discover_zotero_data_dir(args.data_dir, cfg)
    if data_dir is None:
        print(
            json.dumps(
                {
                    "status": "error",
                    "ready": False,
                    "reason": "zotero.sqlite not found; pass --data-dir, set RLG_ZOTERO_DATA_DIR, or configure zotero.data_dir in obsidian.config.local.json.",
                },
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        raise SystemExit(2)

    with open_zotero_ro(data_dir) as (db, access_mode):
        lib_id = get_user_library_id(db)
        col_tree = build_collection_tree(db, library_id=lib_id)
        cnt_sql = (
            "SELECT COUNT(*) FROM items i JOIN itemTypes it ON it.itemTypeID=i.itemTypeID "
            "WHERE it.typeName NOT IN ('attachment', 'note', 'annotation') "
            "AND i.itemID NOT IN (SELECT itemID FROM deletedItems)"
        )
        cnt_params: list[Any] = []
        if lib_id is not None:
            cnt_sql += " AND i.libraryID = ?"
            cnt_params.append(lib_id)
        item_count = db.execute(cnt_sql, cnt_params).fetchone()[0]

    print(
        json.dumps(
            {
                "status": "ok",
                "ready": True,
                "data_dir": str(data_dir),
                "database_access": access_mode,
                "library_id": lib_id,
                "regular_item_count": item_count,
                "collections": sorted(
                    [{"key": c["key"], "name": c["name"], "path": c["path"]} for c in col_tree.values()],
                    key=lambda x: x["path"],
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_fetch(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    data_dir = discover_zotero_data_dir(args.data_dir, cfg)
    if data_dir is None:
        raise SystemExit("Error: zotero.sqlite not found; pass --data-dir or configure zotero.data_dir.")

    with open_zotero_ro(data_dir) as (db, access_mode):
        lib_id = get_user_library_id(db)
        col_tree = build_collection_tree(db, library_id=lib_id)
        if args.key:
            key_u = args.key.strip().upper()
            try:
                r = fetch_regular_item_row(db, key_u, library_id=lib_id)
            except (LookupError, ValueError) as exc:
                print(json.dumps({"status": "error", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
                raise SystemExit(1)
            rows = [r]
        else:
            base_sql = (
                "SELECT i.itemID, i.key, it.typeName FROM items i "
                "JOIN itemTypes it ON it.itemTypeID=i.itemTypeID "
                "WHERE it.typeName NOT IN ('attachment', 'note', 'annotation') "
                "AND i.itemID NOT IN (SELECT itemID FROM deletedItems) "
            )
            params: list[Any] = []
            if lib_id is not None:
                base_sql += "AND i.libraryID = ? "
                params.append(lib_id)
            if args.doi:
                doi_clean = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", args.doi.strip(), flags=re.IGNORECASE).lower()
                rows = db.execute(
                    base_sql
                    + "AND i.itemID IN (SELECT d.itemID FROM itemData d JOIN fields f ON f.fieldID=d.fieldID "
                    "JOIN itemDataValues v ON v.valueID=d.valueID WHERE f.fieldName='DOI' AND LOWER(v.value)=?)",
                    params + [doi_clean],
                ).fetchall()
            else:
                rows = db.execute(
                    base_sql
                    + "AND i.itemID IN (SELECT d.itemID FROM itemData d JOIN fields f ON f.fieldID=d.fieldID "
                    "JOIN itemDataValues v ON v.valueID=d.valueID WHERE f.fieldName='title' AND v.value=?)",
                    params + [args.title],
                ).fetchall()

        if not rows:
            print(json.dumps({"status": "error", "reason": "No matching non-deleted Zotero parent item found."}, ensure_ascii=False), file=sys.stderr)
            raise SystemExit(1)
        if len(rows) > 1:
            print(
                json.dumps(
                    {
                        "status": "error",
                        "reason": f"Matched {len(rows)} items; use --key to disambiguate.",
                        "matched_keys": [r["key"] for r in rows],
                    },
                    ensure_ascii=False,
                ),
                file=sys.stderr,
            )
            raise SystemExit(1)

        r = rows[0]
        rec = fetch_item_record(db, data_dir, r["itemID"], r["key"], r["typeName"], col_tree)
        rec["status"] = "ok"
        rec["database_access"] = access_mode

    out_str = json.dumps(rec, ensure_ascii=False, indent=2)
    if args.out:
        out_p = Path(args.out).expanduser()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(out_str + "\n", encoding="utf-8")
    print(out_str)


def cmd_list(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    data_dir = discover_zotero_data_dir(args.data_dir, cfg)
    if data_dir is None:
        raise SystemExit("Error: zotero.sqlite not found; pass --data-dir or configure zotero.data_dir.")

    with open_zotero_ro(data_dir) as (db, access_mode):
        lib_id = get_user_library_id(db)
        col_tree = build_collection_tree(db, library_id=lib_id)
        sql = (
            "SELECT i.itemID, i.key, it.typeName FROM items i "
            "JOIN itemTypes it ON it.itemTypeID=i.itemTypeID "
            "WHERE it.typeName NOT IN ('attachment', 'note', 'annotation') "
            "AND i.itemID NOT IN (SELECT itemID FROM deletedItems) "
        )
        params: list[Any] = []
        if lib_id is not None:
            sql += "AND i.libraryID = ? "
            params.append(lib_id)

        flt = (args.collection or "").strip().lower()
        rows: list[sqlite3.Row] = []
        if flt:
            matched_cids = [
                cid
                for cid, info in col_tree.items()
                if flt in (info["key"].lower(), info["name"].lower(), info["path"].lower())
            ]
            if matched_cids:
                ph = ",".join("?" for _ in matched_cids)
                sql += f"AND i.itemID IN (SELECT DISTINCT itemID FROM collectionItems WHERE collectionID IN ({ph})) "
                params.extend(matched_cids)
                sql += "ORDER BY i.key"
                rows = db.execute(sql, params).fetchall()
        else:
            sql += "ORDER BY i.key"
            rows = db.execute(sql, params).fetchall()

        if args.limit and args.limit > 0:
            rows = rows[: args.limit]

        items: list[dict[str, Any]] = []
        for r in rows:
            rec = fetch_item_record(db, data_dir, r["itemID"], r["key"], r["typeName"], col_tree)
            items.append(
                {
                    "zotero_key": rec["zotero_key"],
                    "pdf_key": rec["pdf_key"],
                    "item_type": rec["item_type"],
                    "title": rec["title"],
                    "year": rec["year"],
                    "doi": rec["doi"],
                    "collections": rec["collection_paths"],
                    "has_pdf": bool(rec["pdf_path"]),
                }
            )

    print(
        json.dumps(
            {
                "status": "ok",
                "database_access": access_mode,
                "count": len(items),
                "items": items,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def fetch_regular_item_row(
    db: sqlite3.Connection,
    key_u: str,
    library_id: int | None = None,
) -> sqlite3.Row:
    """Fetch a non-deleted regular parent item row; reject attachments/notes/annotations with a clear error."""
    sql = (
        "SELECT i.itemID, i.key, it.typeName FROM items i "
        "JOIN itemTypes it ON it.itemTypeID=i.itemTypeID "
        "WHERE i.key=? AND i.itemID NOT IN (SELECT itemID FROM deletedItems)"
    )
    params: list[Any] = [key_u]
    if library_id is not None:
        sql += " AND i.libraryID = ?"
        params.append(library_id)
    row = db.execute(sql, params).fetchone()
    if not row:
        raise LookupError(f"Zotero item not found (or deleted): {key_u}")
    if row["typeName"] in ("attachment", "note", "annotation"):
        parent_hint = ""
        if row["typeName"] == "attachment":
            p_row = db.execute(
                "SELECT p.key FROM itemAttachments a JOIN items p ON p.itemID=a.parentItemID WHERE a.itemID=?",
                (row["itemID"],),
            ).fetchone()
            if p_row:
                parent_hint = f" Use its parent item key {p_row['key']} instead."
        raise ValueError(
            f"Key {key_u} is a Zotero {row['typeName']!r}, not a regular parent item.{parent_hint}"
        )
    return row


def pick_best_zotero_collection(collection_paths: list[str], preferred_domain: str = "") -> str:
    """Pick the most specific Zotero collection path (preferring one matching `preferred_domain`)."""
    paths = [p.strip() for p in collection_paths if p and p.strip()]
    if not paths:
        return ""
    pref = preferred_domain.strip().lower()
    if pref:
        for p in sorted(paths, key=lambda s: (-s.count("/"), len(s), s)):
            segs = [seg.strip().lower() for seg in p.split("/")]
            if pref in segs or p.lower() == pref:
                return p
    return sorted(paths, key=lambda s: (-s.count("/"), -len(s), s))[0]


def cmd_classify(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    if args.input:
        data = json.loads(Path(args.input).expanduser().read_text(encoding="utf-8"))
        if isinstance(data, list):
            if len(data) != 1:
                raise SystemExit("Error: classify accepts exactly one paper object per call.")
            data = data[0]
    else:
        data_dir = discover_zotero_data_dir(args.data_dir, cfg)
        if data_dir is None:
            raise SystemExit("Error: zotero.sqlite not found; pass --data-dir or --input.")
        with open_zotero_ro(data_dir) as (db, _):
            lib_id = get_user_library_id(db)
            col_tree = build_collection_tree(db, library_id=lib_id)
            try:
                row = fetch_regular_item_row(db, args.key.strip().upper(), library_id=lib_id)
            except (LookupError, ValueError) as exc:
                print(json.dumps({"status": "error", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
                raise SystemExit(1)
            data = fetch_item_record(db, data_dir, row["itemID"], row["key"], row["typeName"], col_tree)

    rules_path: Path | None = None
    if args.rules:
        rules_path = Path(args.rules).expanduser().resolve()
    elif isinstance(cfg.get("classification"), dict) and cfg["classification"].get("rules_file"):
        cand = Path(str(cfg["classification"]["rules_file"])).expanduser()
        if cand.is_file():
            rules_path = cand.resolve()

    vault_str = args.vault or cfg.get("vault_path")
    vault_path = Path(vault_str).expanduser().resolve() if vault_str else None
    if rules_path is None and vault_path is not None:
        cand = vault_path / "00_Dashboard" / "classification-rules.json"
        if cand.is_file():
            rules_path = cand

    rules_obj = json.loads(rules_path.read_text(encoding="utf-8")) if rules_path and rules_path.is_file() else None
    cmap = cfg.get("zotero", {}).get("collection_map") if isinstance(cfg.get("zotero"), dict) else {}
    notes_rel = (cfg.get("folders") or {}).get("ai_notes", "01_AI_Papers/Notes")

    res = classify_dual_dimension(
        data,
        rules=rules_obj,
        collection_map=cmap,
        vault_path=vault_path,
        notes_rel=notes_rel,
        explicit_material_type=args.material_type,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_generate_sync_js(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    z_cfg = cfg.get("zotero") if isinstance(cfg.get("zotero"), dict) else {}
    parent_name = args.parent_name or str(z_cfg.get("parent_collection") or "")
    parent_key = args.parent_key or str(z_cfg.get("parent_collection_key") or "")
    if not parent_name or not parent_key:
        raise SystemExit(
            "Error: Provide --parent-name and --parent-key (or configure zotero.parent_collection / parent_collection_key)."
        )

    assignments: list[tuple[str, str]] = []
    if args.key and args.domain:
        assignments.append((args.key, args.domain))
    for pair in args.item or []:
        if ":" not in pair:
            raise SystemExit(f"Error: --item must be KEY:DOMAIN, got {pair!r}")
        k, d = pair.split(":", 1)
        assignments.append((k, d))
    if not assignments:
        raise SystemExit("Error: Provide --key + --domain or at least one --item KEY:DOMAIN.")

    js_code = generate_zotero_sync_js(
        parent_name=parent_name,
        parent_key=parent_key,
        assignments=assignments,
    )
    if args.out:
        out_p = Path(args.out).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(js_code, encoding="utf-8")
        print(
            json.dumps(
                {
                    "status": "ok",
                    "js_path": str(out_p),
                    "item_count": len(assignments),
                    "next_step": "Run in Zotero: Tools -> Developer -> Run JavaScript (async mode), then run `verify-collection`.",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(js_code)


def cmd_verify_collection(args: argparse.Namespace) -> None:
    cfg = load_local_config(args.config)
    data_dir = discover_zotero_data_dir(args.data_dir, cfg)
    if data_dir is None:
        raise SystemExit("Error: zotero.sqlite not found; pass --data-dir or configure zotero.data_dir.")

    key_u = args.key.strip().upper()
    if not ZOTERO_KEY_RE.fullmatch(key_u):
        raise SystemExit(f"Error: Invalid Zotero key {args.key!r}")

    with open_zotero_ro(data_dir) as (db, access_mode):
        lib_id = get_user_library_id(db)
        col_tree = build_collection_tree(db, library_id=lib_id)
        try:
            row = fetch_regular_item_row(db, key_u, library_id=lib_id)
        except (LookupError, ValueError) as exc:
            print(
                json.dumps(
                    {
                        "status": "error",
                        "sync_status": "ZOTERO_CLASSIFICATION_PENDING",
                        "reason": str(exc),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            raise SystemExit(1)
        rec = fetch_item_record(db, data_dir, row["itemID"], row["key"], row["typeName"], col_tree)

    expected = args.expected.strip()
    matched = any(
        expected in (c["key"], c["name"], c["path"])
        for c in rec["collections"]
    )
    sync_status = "verified" if matched else "ZOTERO_CLASSIFICATION_PENDING"
    payload = {
        "status": "ok" if matched else "pending",
        "sync_status": sync_status,
        "zotero_key": rec["zotero_key"],
        "pdf_key": rec["pdf_key"],
        "expected_collection": expected,
        "actual_collections": rec["collections"],
        "database_access": access_mode,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not matched and args.strict:
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only Zotero SSOT identity bridge & dual-dimension classifier."
    )
    parser.add_argument("--config", help="Optional path to obsidian.config.local.json.")
    parser.add_argument("--data-dir", help="Override Zotero data directory containing zotero.sqlite.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_chk = sub.add_parser("check", help="Verify read-only access to local zotero.sqlite.")
    p_chk.set_defaults(func=cmd_check)

    p_fetch = sub.add_parser("fetch", help="Fetch metadata, PDF attachment, annotations & notes for one Zotero item.")
    grp = p_fetch.add_mutually_exclusive_group(required=True)
    grp.add_argument("--key", help="8-char Zotero parent item key.")
    grp.add_argument("--title", help="Exact item title.")
    grp.add_argument("--doi", help="Item DOI.")
    p_fetch.add_argument("--out", help="Optional path to write JSON output.")
    p_fetch.set_defaults(func=cmd_fetch)

    p_list = sub.add_parser("list", help="List non-deleted regular Zotero items in the user library.")
    p_list.add_argument("--collection", help="Optional filter by collection key, name, or path.")
    p_list.add_argument("--limit", type=int, default=0, help="Optional max items to return (0 = all).")
    p_list.set_defaults(func=cmd_list)

    p_cls = sub.add_parser("classify", help="Suggest dual-dimension classification (Research Direction x Material Nature).")
    cgrp = p_cls.add_mutually_exclusive_group(required=True)
    cgrp.add_argument("--input", help="Path to single-paper metadata JSON.")
    cgrp.add_argument("--key", help="8-char Zotero parent key (fetched read-only from Zotero).")
    p_cls.add_argument("--rules", help="Path to classification-rules.json.")
    p_cls.add_argument("--vault", help="Optional Obsidian vault path to check existing zotero_key files.")
    p_cls.add_argument("--material-type", choices=sorted(MATERIAL_FOLDER_MAP), help="Override Dimension-2 material type.")
    p_cls.set_defaults(func=cmd_classify)

    p_js = sub.add_parser("generate-sync-js", help="Generate safe Zotero Developer JS for collection sync.")
    p_js.add_argument("--key", help="Single Zotero parent item key.")
    p_js.add_argument("--domain", help="Target research-direction child collection name.")
    p_js.add_argument("--item", action="append", help="Repeatable KEY:DOMAIN pair for batch sync.")
    p_js.add_argument("--parent-name", help="Parent collection name (defaults to config).")
    p_js.add_argument("--parent-key", help="Parent collection key (defaults to config).")
    p_js.add_argument("--out", help="Optional output .js file path.")
    p_js.set_defaults(func=cmd_generate_sync_js)

    p_ver = sub.add_parser("verify-collection", help="Read-only verification of Zotero collection membership.")
    p_ver.add_argument("--key", required=True, help="8-char Zotero parent key.")
    p_ver.add_argument("--expected", required=True, help="Expected collection key, name, or full path.")
    p_ver.add_argument("--strict", action="store_true", help="Exit non-zero if verification is pending.")
    p_ver.set_defaults(func=cmd_verify_collection)

    return parser


def main(argv: list[str] | None = None) -> None:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
