"""Record-level validation; intentionally does not infer treaty coverage or recovery."""

from datetime import date, datetime

REQUIRED_FIELDS = ["claim_id", "treaty_id", "gross_loss_usd"]


def validate_records(records, mapping):
    issues = []
    normalized = []
    missing = [field for field in REQUIRED_FIELDS if field not in mapping]
    if missing:
        return [], [{"row": None, "field": field, "severity": "ERROR", "message": "No source column was mapped to required field: " + field} for field in missing]

    seen_claims = set()
    for record in records:
        row_number = record.get("_source_row")
        item = dict(record)
        for field, source_column in mapping.items():
            item[field] = record.get(source_column)
            item["source_row"] = row_number

        for field in REQUIRED_FIELDS:
            value = item.get(field)
            if value is None or str(value).strip() == "":
                issues.append({"row": row_number, "field": field, "severity": "ERROR", "message": "Required value is blank."})

        claim_id = str(item.get("claim_id") or "").strip()
        treaty_id = str(item.get("treaty_id") or "").strip()
        if claim_id and claim_id in seen_claims:
            issues.append({"row": row_number, "field": "claim_id", "severity": "WARNING", "message": "Duplicate claim ID in this upload."})
        if claim_id:
            seen_claims.add(claim_id)
        item["claim_id"] = claim_id
        item["treaty_id"] = treaty_id

        amount = item.get("gross_loss_usd")
        try:
            amount = float(str(amount).replace(",", "").replace("$", "").strip())
            if amount < 0:
                raise ValueError()
            item["gross_loss_usd"] = round(amount, 2)
        except (TypeError, ValueError):
            issues.append({"row": row_number, "field": "gross_loss_usd", "severity": "ERROR", "message": "Gross loss must be a non-negative number."})
            item["gross_loss_usd"] = None

        loss_date = item.get("loss_date")
        if loss_date not in (None, ""):
            try:
                if isinstance(loss_date, datetime):
                    loss_date = loss_date.date().isoformat()
                elif isinstance(loss_date, date):
                    loss_date = loss_date.isoformat()
                else:
                    loss_date = str(loss_date).strip()[:10]
                    date.fromisoformat(loss_date)
                item["loss_date"] = loss_date
            except ValueError:
                issues.append({"row": row_number, "field": "loss_date", "severity": "WARNING", "message": "Date is not ISO-compatible (YYYY-MM-DD); review before treaty matching."})

        for field in ("event_id", "peril", "policy_number", "insured_name", "broker", "currency"):
            if item.get(field) is not None:
                item[field] = str(item[field]).strip()
        normalized.append(item)

    return normalized, issues
