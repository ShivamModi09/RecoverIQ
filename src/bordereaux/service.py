"""Orchestrates bordereaux upload preview, mapping, validation and roll-up."""

import os
import re
import uuid

from .ingestion import read_uploaded_file
from .column_mapping import suggest_column_mapping
from .validation import validate_records
from .rollup import build_rollup

UPLOAD_DIR = os.path.join("data", "uploaded_bordereaux")


def process_bordereaux_file(filename, file_bytes, sheet_name=""):
    headers, source_records, selected_sheet = read_uploaded_file(filename, file_bytes, sheet_name)
    mapping = suggest_column_mapping(headers)
    records, issues = validate_records(source_records, mapping)

    # Persist the original upload locally for traceability; this directory is git-ignored.
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(filename))[:120]
    stored_name = uuid.uuid4().hex[:10] + "_" + safe_name
    stored_path = os.path.join(UPLOAD_DIR, stored_name)
    with open(stored_path, "wb") as output:
        output.write(file_bytes)

    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARNING")
    return {
        "status": "success",
        "filename": os.path.basename(filename),
        "stored_file": stored_name,
        "worksheet": selected_sheet,
        "headers": headers,
        "column_mapping": mapping,
        "unmapped_required_fields": [field for field in ("claim_id", "treaty_id", "gross_loss_usd") if field not in mapping],
        "summary": {
            "source_rows": len(source_records),
            "valid_rows": sum(1 for row in records if row.get("claim_id") and row.get("treaty_id") and row.get("gross_loss_usd") is not None),
            "error_count": errors,
            "warning_count": warnings,
            "rollup_groups": len(build_rollup(records)),
        },
        "rollup": build_rollup(records),
        "issues": issues[:200],
        "preview": records[:20],
        "analysis_records": records,
        "notice": "This is an ingestion and data-quality preview. Treaty matching and recovery calculations are not run in this phase.",
    }
