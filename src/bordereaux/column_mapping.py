"""Deterministic header matching for common bordereaux column names."""

import re

ALIASES = {
    "claim_id": ["claim id", "claim number", "claim no", "loss id", "reference claim", "claim reference", "unique claim id"],
    "treaty_id": ["treaty id", "treaty number", "contract id", "contract reference", "treaty reference", "umr"],
    "event_id": ["event id", "cat event", "catastrophe id", "occurrence id", "loss occurrence", "event reference"],
    "gross_loss_usd": ["gross loss", "gross incurred", "incurred loss", "total incurred", "gross amount", "gross loss reported", "loss amount", "ultimate loss", "total loss"],
    "loss_date": ["loss date", "date of loss", "date of occurrence", "occurrence date", "date"],
    "peril": ["peril", "cause of loss", "loss cause", "cat peril"],
    "policy_number": ["policy number", "policy no", "policy id", "policy reference"],
    "insured_name": ["insured", "insured name", "name of insured", "cedant insured"],
    "broker": ["broker", "broker name", "intermediary"],
    "currency": ["currency", "ccy", "currency code"],
}


def normalize_header(value):
    value = str(value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def suggest_column_mapping(headers):
    normalized = {normalize_header(header): header for header in headers if str(header).strip()}
    mapping = {}
    for canonical, aliases in ALIASES.items():
        candidates = [canonical.replace("_", " ")] + aliases
        for candidate in candidates:
            key = normalize_header(candidate)
            if key in normalized:
                mapping[canonical] = normalized[key]
                break
    return mapping
