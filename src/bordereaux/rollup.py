"""Descriptive roll-up only. No treaty recovery calculation is performed here."""

from collections import defaultdict


def build_rollup(records):
    groups = defaultdict(lambda: {"treaty_id": "", "event_id": "", "claim_count": 0, "gross_loss_total": 0.0, "_seen_claims": set()})
    for record in records:
        treaty_id = record.get("treaty_id") or "UNMAPPED"
        event_id = record.get("event_id") or "NO_EVENT_ID"
        key = (treaty_id, event_id)
        group = groups[key]
        group["treaty_id"] = treaty_id
        group["event_id"] = event_id

        # Broker bordereaux can contain several transactions for one claim
        # (e.g. billing notice and later cash remittance). Count the claim and
        # its gross loss once, not once per transaction row.
        claim_id = str(record.get("claim_id") or "").strip()
        unique_key = claim_id if claim_id else "_source_row_" + str(record.get("source_row"))
        if unique_key in group["_seen_claims"]:
            continue
        group["_seen_claims"].add(unique_key)
        group["claim_count"] += 1
        if record.get("gross_loss_usd") is not None:
            group["gross_loss_total"] += record["gross_loss_usd"]

    output = list(groups.values())
    for group in output:
        group["gross_loss_total"] = round(group["gross_loss_total"], 2)
        del group["_seen_claims"]
    return sorted(output, key=lambda item: (item["treaty_id"], item["event_id"]))
