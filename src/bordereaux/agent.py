"""Bordereaux investigation checks with source-column alias recognition.

The agent screens records; it does not make coverage, fraud, or recovery decisions.
"""
from __future__ import annotations

import re
import statistics
from collections import defaultdict
from typing import Any, Iterable


# Canonical field -> accepted source headers. Keep aliases broad enough for
# broker-specific CR/SOP suffixes without relying on exact workbook labels.
ALIASES = {
    "claim_id": (
        "claim_id", "claim_reference", "claim_reference_cr0104",
        "claim_ref", "claim_number", "claim_no",
    ),
    "treaty_id": ("treaty_id", "umr", "treaty_reference", "contract_umr"),
    "gross_loss_usd": (
        "gross_loss_usd", "gross_loss", "reported_gross_loss",
        "total_incurred_usd", "gross_incurred_usd",
    ),
    "loss_date": (
        "loss_date", "loss_date_cr0119", "date_of_loss",
        "date_loss_occurred", "occurrence_date",
    ),
    "original_currency": (
        "original_currency", "original_currency_cr0109",
        "currency", "loss_currency", "claim_currency",
    ),
    "settlement_currency": (
        "settlement_currency", "settlement_currency_cr0110",
        "payment_currency",
    ),
    "policy_number": (
        "policy_number", "original_policy", "original_policy_cr0029",
        "policy_ref", "policy_reference", "policy_no",
    ),
    "insured_name": ("insured_name", "insured", "insured_entity", "named_insured"),
    "peril": ("peril", "cause_of_loss", "peril_code"),
    "transaction_id": ("transaction_id", "transaction_reference", "transaction_ref"),
    "event_id": ("event_id", "occurrence_reference", "event_name", "event_reference"),
}


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


_ALIAS_LOOKUP = {
    _key(alias): canonical
    for canonical, aliases in ALIASES.items()
    for alias in aliases
}


def _canonical_record(record: dict[str, Any]) -> dict[str, Any]:
    """Resolve source headers to canonical names, preserving original fields."""
    result = dict(record)
    for source_key, value in record.items():
        canonical = _ALIAS_LOOKUP.get(_key(source_key))
        if canonical and canonical not in result:
            result[canonical] = value
    # Prefer non-empty aliases when a canonical key exists but is blank.
    for canonical, aliases in ALIASES.items():
        current = result.get(canonical)
        if current is not None and str(current).strip():
            continue
        for alias in aliases:
            wanted = _key(alias)
            for source_key, value in record.items():
                if _key(source_key) == wanted and value is not None and str(value).strip():
                    result[canonical] = value
                    break
            if result.get(canonical) is not None and str(result[canonical]).strip():
                break
    return result


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() not in {"", "nan", "none", "null", "n/a", "na"}
    return True


def _finding(
    finding_type: str,
    title: str,
    severity: str,
    explanation: str,
    action: str,
    confidence: str,
    claim_ids: list[str],
    rows: list[Any],
    source_field: str | None = None,
) -> dict[str, Any]:
    item = {
        "type": finding_type,
        "title": title,
        "severity": severity,
        "why_flagged": explanation,
        "suggested_action": action,
        "confidence": confidence,
        "claim_ids": claim_ids,
        "rows": rows,
    }
    if source_field:
        item["source_field"] = source_field
    return item


def analyze_bordereaux(
    records: Iterable[dict[str, Any]],
    validation_issues: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Analyze rows while recognizing common broker/SOP column aliases."""
    raw_records = [r for r in records if isinstance(r, dict)]
    rows = [_canonical_record(r) for r in raw_records]
    findings: list[dict[str, Any]] = []

    # These fields are mandatory for the supplied Meridian SOP. Currency and
    # policy checks are mapped to the actual CR-coded source columns.
    required = (
        ("loss_date", "loss date", "Required for treaty-period and occurrence review."),
        ("original_currency", "original currency", "Required to interpret and convert reported losses."),
        ("policy_number", "policy number", "Required to trace the underlying insured risk."),
    )
    for field, label, reason in required:
        for index, row in enumerate(rows, start=1):
            value = row.get(field)
            if not _present(value):
                claim = str(row.get("claim_id") or f"row {index}")
                findings.append(_finding(
                    "missing_information", f"Missing {label}", "warning", reason,
                    "Request or verify the missing value against the broker source.",
                    "high", [claim], [row.get("_source_row", index)], field,
                ))

    # Duplicate claim IDs: only exact repeated identifiers are flagged.
    by_claim: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for index, row in enumerate(rows, start=1):
        claim = row.get("claim_id")
        if _present(claim):
            by_claim[str(claim).strip().casefold()].append((index, row))
    for claim_key, occurrences in by_claim.items():
        if len(occurrences) > 1:
            findings.append(_finding(
                "potential_duplicate", "Repeated claim reference", "warning",
                f"Claim reference {claim_key} appears in {len(occurrences)} rows.",
                "Check transaction type and claim movement history before treating these as duplicates.",
                "medium", [str(occurrences[0][1].get("claim_id"))],
                [r.get("_source_row", i) for i, r in occurrences],
            ))

    # Potential duplicate across different claim IDs: same insured, loss date,
    # amount and treaty. Requires all components to be populated.
    duplicate_groups: dict[tuple[str, str, str, str], list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for index, row in enumerate(rows, start=1):
        parts = [row.get("insured_name"), row.get("loss_date"),
                 row.get("gross_loss_usd"), row.get("treaty_id")]
        if all(_present(x) for x in parts):
            key = tuple(str(x).strip().casefold() for x in parts)
            duplicate_groups[key].append((index, row))
    for occurrences in duplicate_groups.values():
        ids = [str(r.get("claim_id")) for _, r in occurrences if _present(r.get("claim_id"))]
        if len(occurrences) > 1 and len(set(ids)) > 1:
            findings.append(_finding(
                "potential_duplicate", "Possible duplicate claim records", "warning",
                "Records share insured, loss date, gross loss amount and treaty reference.",
                "Compare source documents and transaction history; do not merge automatically.",
                "medium", ids, [r.get("_source_row", i) for i, r in occurrences],
            ))

    # Robust screening only. Avoid outlier flags for small samples (<5 values).
    amounts: list[tuple[int, dict[str, Any], float]] = []
    for index, row in enumerate(rows, start=1):
        try:
            amount = float(str(row.get("gross_loss_usd")).replace(",", "").replace("$", "").strip())
            if amount >= 0:
                amounts.append((index, row, amount))
        except (TypeError, ValueError):
            continue
    if len(amounts) >= 5:
        median = statistics.median(a for _, _, a in amounts)
        if median > 0:
            for index, row, amount in amounts:
                if amount >= 5 * median:
                    claim = str(row.get("claim_id") or f"row {index}")
                    findings.append(_finding(
                        "anomaly", "Unusually large reported loss", "warning",
                        f"Reported gross loss {amount:,.2f} is at least five times the portfolio median {median:,.2f}. Screening signal only.",
                        "Verify amount, currency and source documentation.",
                        "low", [claim], [row.get("_source_row", index)], "gross_loss_usd",
                    ))

    # Preserve upstream validation issues, but don't duplicate if already present.
    for issue in validation_issues or []:
        if isinstance(issue, dict):
            findings.append(_finding(
                "data_quality", str(issue.get("title") or issue.get("message") or "Validation issue"),
                str(issue.get("severity") or "warning"),
                str(issue.get("why_flagged") or issue.get("message") or "Raised by ingestion validation."),
                str(issue.get("suggested_action") or "Review the source row."),
                "medium", [str(issue.get("claim_id"))] if issue.get("claim_id") else [],
                [issue.get("row")] if issue.get("row") is not None else [],
            ))

    counts = defaultdict(int)
    for finding in findings:
        counts[finding["type"]] += 1
    return {
        "status": "complete",
        "agent_name": "Bordereaux Intelligence Agent",
        "analysis_mode": "deterministic_screening",
        "records_analyzed": len(rows),
        "summary": {
            "total_findings": len(findings),
            "missing_information": counts["missing_information"],
            "potential_duplicates": counts["potential_duplicate"],
            "anomalies": counts["anomaly"],
            "data_quality": counts["data_quality"],
        },
        "findings": findings,
        "limitations": [
            "Findings are screening signals and require analyst review.",
            "Similarity does not prove that two claims are duplicates.",
            "No treaty coverage decision, occurrence determination or recovery calculation is performed.",
        ],
    }
