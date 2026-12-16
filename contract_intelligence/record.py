"""
RecoverIQ Contract Extraction Record Builder
Turns the ContractExtractionEngine result into the persisted, versioned record
(`extraction.json`) consumed by downstream agents, plus the separate LLM trace (`llm_raw.json`).

The record is storage-agnostic: identifiers and paths are written as relative keys so the
same document can live on local disk today and S3 later.
"""

import copy
import hashlib
import json
import os
import secrets
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from contract_intelligence.schema import CANONICAL_SCHEMA

RECORD_TYPE = "contract_extraction"
LLM_TRACE_RECORD_TYPE = "contract_extraction_llm_trace"
RECORD_SCHEMA_VERSION = "1.2.0"  # 1.1.0: evidence[].context_window; 1.2.0: multi-provider llm block
CANONICAL_SCHEMA_VERSION = "25F-v1"

# Presentation-only keys that are not persisted (highlight boxes, UI navigation buttons)
UI_ONLY_KEYS = frozenset({"rects", "quick_jumps"})

# Persisted-only keys that the UI never displays (kept out of the UI payload to keep it lean)
RECORD_ONLY_KEYS = frozenset({"context_window"})

PDF_METADATA_KEYS = (
    "format", "title", "author", "subject", "creator", "producer",
    "creationDate", "modDate", "encryption",
)


# ---------------------------------------------------------------------------
# Identifiers & hashing
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_document_id(sha256_hex: str) -> str:
    """Content-addressed ID: identical PDF bytes always map to the same document_id."""
    return f"doc_{sha256_hex[:16]}"


def new_run_id(now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    return f"run_{now.strftime('%Y%m%dT%H%M%SZ')}_{secrets.token_hex(3)}"


@lru_cache(maxsize=1)
def canonical_schema_hash() -> str:
    """Fingerprint of the 25-field schema (ids, categories, labels, LLM instructions)."""
    payload = json.dumps([list(row) for row in CANONICAL_SCHEMA], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def engine_git_info() -> Dict[str, Any]:
    """Git commit + dirty flag of the running code, or nulls when git is unavailable."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=repo_root, capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip()
        dirty_out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=repo_root, capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip()
        return {"git_commit": commit or None, "git_dirty": bool(dirty_out)}
    except Exception:
        return {"git_commit": None, "git_dirty": None}


def describe_pdf(pdf_path: str, original_filename: Optional[str] = None) -> Dict[str, Any]:
    """Collects file identity facts (hash, size, page count, embedded PDF metadata)."""
    sha = sha256_file(pdf_path)
    meta: Dict[str, Any] = {}
    page_count = None
    try:
        with fitz.open(pdf_path) as doc:
            page_count = len(doc)
            raw_meta = doc.metadata or {}
            meta = {k: (raw_meta.get(k) or None) for k in PDF_METADATA_KEYS}
    except Exception:
        pass
    return {
        "document_id": compute_document_id(sha),
        "sha256": sha,
        "original_filename": original_filename or os.path.basename(pdf_path),
        "file_size_bytes": os.path.getsize(pdf_path),
        "page_count": page_count,
        "pdf_metadata": meta,
    }


# ---------------------------------------------------------------------------
# Record construction
# ---------------------------------------------------------------------------

def _strip_keys(obj: Any, keys: frozenset) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_keys(v, keys) for k, v in obj.items() if k not in keys}
    if isinstance(obj, list):
        return [_strip_keys(v, keys) for v in obj]
    return obj


def strip_ui_only(obj: Any) -> Any:
    """Recursively drops presentation-only keys (rects, quick_jumps) from a JSON-like structure."""
    return _strip_keys(obj, UI_ONLY_KEYS)


def ui_response(engine_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Engine result for the browser: drops the LLM replay trace and record-only data
    (e.g. evidence context windows), which the UI never displays.
    """
    return _strip_keys({k: v for k, v in engine_result.items() if k != "llm_trace"}, RECORD_ONLY_KEYS)


def _build_warnings(engine_result: Dict[str, Any]) -> List[str]:
    warnings: List[str] = []
    llm = engine_result.get("llm") or {}
    if engine_result.get("status") == "VALID_REINSURANCE_CONTRACT" and not llm.get("model_used"):
        warnings.append("llm_unavailable:deterministic_rules_only")
    attempts = llm.get("attempts") or []
    skipped = [a for a in attempts if a.get("skipped")]
    for a in skipped:
        warnings.append(f"llm_provider_not_configured:{a.get('provider')}:{a.get('model')}")
    real_attempts = [a for a in attempts if not a.get("skipped")]
    if llm.get("model_used") and len(real_attempts) > 1:
        warnings.append(f"llm_cascade_fallback:{len(real_attempts) - 1}_failed_attempt(s)_before_success")
    if llm.get("discarded_items"):
        warnings.append(f"llm_discarded_items:{len(llm['discarded_items'])}")
    git = engine_git_info()
    if git.get("git_dirty"):
        warnings.append("engine_code_has_uncommitted_changes")
    return warnings


def build_record(
    engine_result: Dict[str, Any],
    pdf_info: Dict[str, Any],
    run_id: str,
    source_uri: Optional[str],
    llm_trace_uri: Optional[str],
    extra_warnings: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Returns (extraction_record, llm_trace_record).
    `engine_result` is not mutated.
    """
    res = copy.deepcopy(engine_result)
    eng_doc = res.get("document") or {}
    summary_prov = res.get("summary_provenance") or {}
    engine_run = res.get("run") or {}
    document_id = pdf_info["document_id"]

    elements = []
    for el in res.get("elements") or []:
        el = dict(el)
        el["provenance"] = {
            "source": "deterministic_rule",
            "module": "contract_intelligence.elements",
            "matched_page": (el.get("evidence") or {}).get("page"),
        }
        elements.append(el)

    llm_block = dict(res.get("llm") or {})
    llm_block["raw_trace_ref"] = llm_trace_uri

    record: Dict[str, Any] = {
        "record_type": RECORD_TYPE,
        "record_schema_version": RECORD_SCHEMA_VERSION,
        "canonical_schema": {
            "version": CANONICAL_SCHEMA_VERSION,
            "hash": canonical_schema_hash(),
            "field_count": len(CANONICAL_SCHEMA),
        },
        "document": {
            "document_id": document_id,
            "sha256": pdf_info["sha256"],
            "original_filename": pdf_info.get("original_filename"),
            "file_size_bytes": pdf_info.get("file_size_bytes"),
            "page_count": pdf_info.get("page_count") or eng_doc.get("pages"),
            "source_uri": source_uri,
            "pdf_metadata": pdf_info.get("pdf_metadata") or {},
        },
        "run": {
            "run_id": run_id,
            "status": res.get("status"),
            "trigger": engine_run.get("trigger"),
            "started_at": engine_run.get("started_at"),
            "completed_at": engine_run.get("completed_at"),
            "duration_ms": engine_run.get("duration_ms"),
            "extraction_mode": eng_doc.get("extraction_mode"),
            "engine": {"version": engine_run.get("engine_version"), **engine_git_info()},
            "pipeline_config": engine_run.get("pipeline_config") or {},
        },
        "classification": res.get("classification"),
        "routing": res.get("routing"),
        "llm": llm_block,
        "summary": {
            "umr": {"value": eng_doc.get("umr"), "source": summary_prov.get("umr")},
            "cedant": {"value": eng_doc.get("cedant"), "source": summary_prov.get("cedant")},
            "document_type": {"value": eng_doc.get("document_type"), "source": summary_prov.get("document_type")},
            "review_status": eng_doc.get("status"),
            "rejection_reason": eng_doc.get("reason"),
        },
        "fields": res.get("fields") or [],
        "elements": elements,
        "participants": res.get("participants"),
        "kpis": res.get("kpis"),
        "warnings": _build_warnings(res) + list(extra_warnings or []),
    }
    record = strip_ui_only(record)

    trace = res.get("llm_trace") or {}
    llm_trace_record = {
        "record_type": LLM_TRACE_RECORD_TYPE,
        "record_schema_version": RECORD_SCHEMA_VERSION,
        "document_id": document_id,
        "run_id": run_id,
        "system_prompt": trace.get("system_prompt"),
        "system_prompt_sha256": llm_block.get("system_prompt_sha256"),
        "user_prompt": trace.get("user_prompt"),
        "user_prompt_sha256": llm_block.get("user_prompt_sha256"),
        "responses": trace.get("responses") or [],
    }
    return record, llm_trace_record
