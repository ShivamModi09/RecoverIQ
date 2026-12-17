"""Deterministic identity matching between an inspected bordereaux and Contract Intelligence.

This stage confirms treaty identity using the exact UMR. It deliberately does not
infer coverage, occurrence grouping, layer response, or recoveries.
"""
import re
from datetime import date

FIELD_IDS = [
    "contract.umr", "contract.reinsured", "contract.type", "contract.period",
    "contract.currency", "coverage.layer_1_or_sec_a", "coverage.layer_2_or_sec_b",
    "coverage.layer_3_or_sec_c", "coverage.layer_4_plus",
    "coverage.aggregate_deductible", "reinstatements.terms",
    "hours.named_windstorm", "hours.earthquake", "loss_occurrence.definition",
    "financial.lae_and_cash_loss", "inuring_and_exclusions", "endorsements.summary",
]


def normalize_umr(value):
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def _field_map(extraction):
    return {
        item.get("field_id", item.get("id")): item
        for item in (extraction or {}).get("fields", [])
        if item.get("field_id", item.get("id"))
    }


def _date_from_period(value):
    if not value:
        return None, None
    text = str(value)
    found = re.findall(r"\b(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b", text)
    dates = []
    for y, m, d in found:
        try:
            dates.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    return (dates[0], dates[1]) if len(dates) >= 2 else (None, None)


def match_bordereaux_to_contract(bordereaux_result, extraction):
    if not bordereaux_result or bordereaux_result.get("status") != "success":
        raise ValueError("Inspect a bordereaux file successfully before matching.")
    if not extraction or not extraction.get("fields"):
        raise ValueError("No Contract Intelligence extraction is available. Upload/extract the treaty PDF first.")

    fields = _field_map(extraction)
    umr_field = fields.get("contract.umr", {})
    contract_umr = (umr_field.get("value") or (extraction.get("document") or {}).get("umr"))
    if not contract_umr:
        return {
            "status": "needs_review", "match_status": "CONTRACT_UMR_MISSING",
            "message": "Contract Intelligence did not extract a UMR. Human review is required; no fuzzy match was attempted.",
            "contract": extraction.get("document", {}), "treaty_groups": [],
            "matched_claims": 0, "unmatched_claims": len(bordereaux_result.get("preview", [])),
            "contract_fields": _selected_fields(fields),
        }

    contract_key = normalize_umr(contract_umr)
    preview = bordereaux_result.get("preview", [])
    treaty_ids = sorted({str(row.get("treaty_id") or "").strip() for row in preview if row.get("treaty_id")})
    groups = []
    matched_claims = 0
    unmatched_claims = 0
    for treaty_id in treaty_ids:
        matched = normalize_umr(treaty_id) == contract_key
        claims = [row for row in preview if str(row.get("treaty_id") or "").strip() == treaty_id]
        matched_claims += len(claims) if matched else 0
        unmatched_claims += 0 if matched else len(claims)
        groups.append({
            "bordereaux_treaty_id": treaty_id,
            "contract_umr": str(contract_umr),
            "match_status": "EXACT_UMR_MATCH" if matched else "NO_MATCH",
            "claim_count": len(claims),
            "gross_loss_total": round(sum(float(r.get("gross_loss_usd") or 0) for r in claims), 2),
        })

    doc = extraction.get("document", {})
    overall = "MATCHED" if groups and unmatched_claims == 0 else ("PARTIAL_MATCH" if matched_claims else "NO_MATCH")
    period_value = (fields.get("contract.period") or {}).get("value")
    start, end = _date_from_period(period_value)
    date_checks = []
    for row in preview:
        loss_date = row.get("loss_date")
        if not loss_date or not start or not end:
            continue
        try:
            d = date.fromisoformat(str(loss_date)[:10])
            if not start <= d <= end:
                date_checks.append({"claim_id": row.get("claim_id"), "loss_date": str(loss_date), "status": "OUTSIDE_EXTRACTED_CONTRACT_PERIOD_REVIEW"})
        except ValueError:
            date_checks.append({"claim_id": row.get("claim_id"), "loss_date": str(loss_date), "status": "INVALID_DATE_REVIEW"})

    return {
        "status": "success", "match_status": overall,
        "message": "Exact UMR identity check completed. This confirms treaty identity only; it is not a coverage or recovery decision.",
        "contract": {"filename": doc.get("filename"), "umr": str(contract_umr), "cedant": doc.get("cedant"), "document_type": doc.get("document_type"), "extraction_status": doc.get("status"), "endorsements_detected": doc.get("endorsements_detected")},
        "matched_claims": matched_claims, "unmatched_claims": unmatched_claims,
        "treaty_groups": groups, "date_review_flags": date_checks,
        "contract_fields": _selected_fields(fields),
    }


def _selected_fields(fields):
    selected = []
    for field_id in FIELD_IDS:
        item = fields.get(field_id)
        if not item:
            continue
        selected.append({
            "field_id": field_id,
            "label": item.get("label", field_id),
            "value": item.get("value"),
            "confidence": item.get("confidence", 0),
            "has_endorsement_override": item.get("has_endorsement_override", False),
            "evidence": item.get("evidence", [])[:2],
        })
    return selected
