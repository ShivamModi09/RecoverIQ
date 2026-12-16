"""
RecoverIQ Extraction Store
Persists Contract Intelligence runs as versioned JSON records, one folder per document:

    <root>/index.json
    <root>/<document_id>/source.pdf
    <root>/<document_id>/latest.json
    <root>/<document_id>/runs/<run_id>/extraction.json
    <root>/<document_id>/runs/<run_id>/llm_raw.json

`ExtractionStore` is the storage-agnostic interface; `LocalJsonStore` implements it on the local
filesystem. Keys are identical to future S3 object keys, so an `S3Store` only has to implement
the same small set of primitives.
"""

import json
import os
import re
import shutil
import tempfile
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from contract_intelligence.record import (
    build_record,
    describe_pdf,
    new_run_id,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_STORE_ROOT = os.path.join(REPO_ROOT, "data", "extractions")
STORE_ROOT_ENV = "RECOVERIQ_EXTRACTION_STORE"
RECORD_SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contract_extraction.schema.json")

DOCUMENT_ID_RE = re.compile(r"^doc_[0-9a-f]{16}$")
RUN_ID_RE = re.compile(r"^run_\d{8}T\d{6}Z_[0-9a-f]{6}$")

INDEX_KEY = "index.json"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def is_valid_document_id(document_id: str) -> bool:
    return bool(DOCUMENT_ID_RE.match(document_id or ""))


def is_valid_run_id(run_id: str) -> bool:
    return bool(RUN_ID_RE.match(run_id or ""))


def _check_ids(document_id: str, run_id: Optional[str] = None) -> None:
    if not is_valid_document_id(document_id):
        raise ValueError(f"Invalid document_id: {document_id!r}")
    if run_id is not None and not is_valid_run_id(run_id):
        raise ValueError(f"Invalid run_id: {run_id!r}")


class ExtractionStore(ABC):
    """Storage-agnostic persistence for contract extraction records."""

    # ---- key layout (shared by every backend) ----
    @staticmethod
    def source_key(document_id: str) -> str:
        return f"{document_id}/source.pdf"

    @staticmethod
    def latest_key(document_id: str) -> str:
        return f"{document_id}/latest.json"

    @staticmethod
    def run_record_key(document_id: str, run_id: str) -> str:
        return f"{document_id}/runs/{run_id}/extraction.json"

    @staticmethod
    def run_trace_key(document_id: str, run_id: str) -> str:
        return f"{document_id}/runs/{run_id}/llm_raw.json"

    # ---- backend primitives ----
    @abstractmethod
    def uri(self, key: str) -> str: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def write_json(self, key: str, data: Any) -> None: ...

    @abstractmethod
    def read_json(self, key: str) -> Optional[Any]: ...

    @abstractmethod
    def put_file(self, key: str, local_path: str) -> None: ...

    @abstractmethod
    def list_prefixes(self, prefix: str) -> List[str]: ...

    # ---- high-level API ----
    def put_source_pdf(self, document_id: str, pdf_path: str) -> str:
        """Stores the PDF once (content-addressed — identical bytes share a document_id)."""
        _check_ids(document_id)
        key = self.source_key(document_id)
        if not self.exists(key):
            self.put_file(key, pdf_path)
        return self.uri(key)

    def save_run(self, record: Dict[str, Any], llm_trace: Dict[str, Any]) -> Dict[str, str]:
        """Writes the run's record + LLM trace, refreshes latest.json and the index."""
        document_id = record["document"]["document_id"]
        run_id = record["run"]["run_id"]
        _check_ids(document_id, run_id)

        record_key = self.run_record_key(document_id, run_id)
        trace_key = self.run_trace_key(document_id, run_id)
        if self.exists(record_key):
            raise FileExistsError(f"Run already persisted: {record_key}")

        self.write_json(trace_key, llm_trace)
        self.write_json(record_key, record)
        self.write_json(self.latest_key(document_id), record)
        self._update_index(record)
        return {
            "record_uri": self.uri(record_key),
            "llm_trace_uri": self.uri(trace_key),
            "latest_uri": self.uri(self.latest_key(document_id)),
        }

    def get_latest(self, document_id: str) -> Optional[Dict[str, Any]]:
        _check_ids(document_id)
        return self.read_json(self.latest_key(document_id))

    def get_run(self, document_id: str, run_id: str) -> Optional[Dict[str, Any]]:
        _check_ids(document_id, run_id)
        return self.read_json(self.run_record_key(document_id, run_id))

    def get_llm_trace(self, document_id: str, run_id: str) -> Optional[Dict[str, Any]]:
        _check_ids(document_id, run_id)
        return self.read_json(self.run_trace_key(document_id, run_id))

    def list_runs(self, document_id: str) -> List[str]:
        _check_ids(document_id)
        return sorted(r for r in self.list_prefixes(f"{document_id}/runs/") if is_valid_run_id(r))

    def get_index(self) -> Dict[str, Any]:
        return self.read_json(INDEX_KEY) or {
            "record_type": "contract_extraction_index",
            "updated_at": None,
            "documents": {},
        }

    def list_documents(self) -> List[Dict[str, Any]]:
        docs = self.get_index().get("documents", {})
        return sorted(
            ({"document_id": k, **v} for k, v in docs.items()),
            key=lambda d: d.get("updated_at") or "",
            reverse=True,
        )

    _index_lock = threading.Lock()

    def _update_index(self, record: Dict[str, Any]) -> None:
        with self._index_lock:
            index = self.get_index()
            doc = record["document"]
            run = record["run"]
            entry = index["documents"].get(doc["document_id"], {})
            filenames = list(entry.get("original_filenames", []))
            if doc.get("original_filename") and doc["original_filename"] not in filenames:
                filenames.append(doc["original_filename"])
            now = _utc_now_iso()
            index["documents"][doc["document_id"]] = {
                "sha256": doc["sha256"],
                "original_filenames": filenames,
                "page_count": doc.get("page_count"),
                "source_uri": doc.get("source_uri"),
                "first_seen_at": entry.get("first_seen_at") or now,
                "updated_at": now,
                "run_count": int(entry.get("run_count", 0)) + 1,
                "latest_run_id": run["run_id"],
                "latest_status": run["status"],
                "latest_umr": (record.get("summary") or {}).get("umr", {}).get("value"),
                "latest_cedant": (record.get("summary") or {}).get("cedant", {}).get("value"),
            }
            index["updated_at"] = now
            self.write_json(INDEX_KEY, index)


class LocalJsonStore(ExtractionStore):
    """Local-filesystem backend with atomic writes (temp file + os.replace)."""

    def __init__(self, root: Optional[str] = None):
        self.root = os.path.abspath(root or os.environ.get(STORE_ROOT_ENV) or DEFAULT_STORE_ROOT)
        os.makedirs(self.root, exist_ok=True)

    def _path(self, key: str) -> str:
        path = os.path.abspath(os.path.join(self.root, *key.split("/")))
        if os.path.commonpath([path, self.root]) != self.root:
            raise ValueError(f"Key escapes store root: {key!r}")
        return path

    def uri(self, key: str) -> str:
        path = self._path(key)
        try:
            rel = os.path.relpath(path, REPO_ROOT)
            if not rel.startswith(".."):
                return rel.replace(os.sep, "/")
        except ValueError:  # different drive on Windows
            pass
        return path.replace(os.sep, "/")

    def exists(self, key: str) -> bool:
        return os.path.exists(self._path(key))

    def write_json(self, key: str, data: Any) -> None:
        path = self._path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise

    def read_json(self, key: str) -> Optional[Any]:
        path = self._path(key)
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def put_file(self, key: str, local_path: str) -> None:
        path = self._path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        shutil.copyfile(local_path, tmp)
        os.replace(tmp, path)

    def list_prefixes(self, prefix: str) -> List[str]:
        path = self._path(prefix.rstrip("/"))
        if not os.path.isdir(path):
            return []
        return [n for n in os.listdir(path) if os.path.isdir(os.path.join(path, n))]


# ---------------------------------------------------------------------------
# Validation & one-call persistence
# ---------------------------------------------------------------------------

_SCHEMA_CACHE: Dict[str, Any] = {}


def schema_validation_available() -> bool:
    try:
        import jsonschema  # noqa: F401
        return True
    except ImportError:
        return False


def validate_record(record: Dict[str, Any]) -> List[str]:
    """
    Returns a list of JSON-Schema violations (empty = valid).
    Returns [] when jsonschema is not installed; callers should check schema_validation_available().
    """
    try:
        import jsonschema
    except ImportError:
        return []
    if "schema" not in _SCHEMA_CACHE:
        with open(RECORD_SCHEMA_PATH, "r", encoding="utf-8") as f:
            _SCHEMA_CACHE["schema"] = json.load(f)
    validator = jsonschema.Draft202012Validator(_SCHEMA_CACHE["schema"])
    return [
        f"{'/'.join(str(p) for p in err.absolute_path) or '<root>'}: {err.message}"
        for err in validator.iter_errors(record)
    ]


def persist_extraction(
    engine_result: Dict[str, Any],
    pdf_path: str,
    original_filename: Optional[str] = None,
    store: Optional[ExtractionStore] = None,
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """
    Builds + validates + stores one run. Returns (record, uris).
    Schema violations do not block persistence — they are recorded in `warnings` so no run is lost.
    """
    store = store or LocalJsonStore()
    pdf_info = describe_pdf(pdf_path, original_filename)
    document_id = pdf_info["document_id"]
    run_id = new_run_id()

    source_uri = store.put_source_pdf(document_id, pdf_path)
    trace_uri = store.uri(store.run_trace_key(document_id, run_id))
    record, llm_trace = build_record(engine_result, pdf_info, run_id, source_uri, trace_uri)

    if not schema_validation_available():
        record["warnings"].append("record_schema_validation_skipped:jsonschema_not_installed")
    violations = validate_record(record)
    if violations:
        record["warnings"].append(f"record_schema_validation_failed:{len(violations)}_violation(s)")
        record["schema_violations"] = violations[:50]

    uris = store.save_run(record, llm_trace)
    return record, {"document_id": document_id, "run_id": run_id, "source_uri": source_uri, **uris}
