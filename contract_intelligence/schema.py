"""
RecoverIQ Canonical 25-Field Reinsurance Schema
Single Source of Truth shared by the Extraction Engine, CSV Ground Truth Suite, Evaluator, and Web UI.
"""

from typing import List, Dict, Tuple

# (field_id, category, label, llm_instruction)
CANONICAL_SCHEMA: List[Tuple[str, str, str, str]] = [
    ("contract.umr", "Identification", "Unique Market Reference (UMR)", "UMR code if explicitly stated, else null"),
    ("contract.reference", "Identification", "Contract Reference Number", "Contract/slip/addendum ref (e.g. SAMI/XOL/..., U8GR0001), else null"),
    ("contract.reinsured", "Identification", "Reinsured Entities / Cedant", "Reinsured / Company (Cedant) legal entity name(s)"),
    ("contract.type", "Identification", "Contract Type & Coverage Basis", "Type & basis (e.g. Marine Cat XOL, Aviation Hull/Liability XL, Auto Quota Share Addendum)"),
    ("contract.period", "Identification", "Policy Period / Effective Date", "Policy term dates or Effective Date if standalone addendum"),
    ("contract.currency", "Identification", "Contract Currency", "Currency (e.g. United States Dollars / USD), else null"),
    ("contract.broker", "Identification", "Placing Broker / Intermediary", "Broker / Intermediary company name, else null"),
    ("contract.governing_law", "Identification", "Governing Law & Arbitration Forum", "Governing law jurisdiction and arbitration forum, else null"),
    ("coverage.layer_1_or_sec_a", "Coverage & Layers", "Layer 1 / Section A Retention & Limit", "Layer 1 or Section A limit, retention, and agreement limit (or Redacted in Source Filing), else null"),
    ("coverage.layer_2_or_sec_b", "Coverage & Layers", "Layer 2 / Section B Retention & Limit", "Layer 2 or Section B limit and retention (or Redacted in Source Filing), else null"),
    ("coverage.layer_3_or_sec_c", "Coverage & Layers", "Layer 3 / Section C Retention & Limit", "Layer 3 or Section C limit and retention (or Redacted in Source Filing), else null"),
    ("coverage.layer_4_plus", "Coverage & Layers", "Layer 4+ / Higher Layers Retention & Limit", "Layer 4 / 5 / 6 limit and retention (or Redacted in Source Filing), else null"),
    ("coverage.aggregate_deductible", "Coverage & Layers", "Annual Aggregate Deductible (AAD)", "Annual aggregate deductible amount (or Redacted), else null"),
    ("quota_share.cession_pct", "Quota Share & Commission", "Quota Share Cession / Net Retention %", "THIS contract's own quota share cession % or net retention warranty %, else null (ignore underlying inuring treaties)"),
    ("quota_share.ceding_commission", "Quota Share & Commission", "Ceding Commission / Sliding Scale", "Provisional / min / max ceding commission terms, else null"),
    ("reinstatements.terms", "Reinstatements & Premium", "Reinstatements Count & Rate", "Number of reinstatements and % rate per layer/section, else null"),
    ("reinstatements.premium_basis", "Reinstatements & Premium", "Reinstatement Premium Calculation Basis", "Pro rata as to amount only vs amount & time, or ROL terms, else null"),
    ("premium.deposit_minimum", "Reinstatements & Premium", "Deposit / Minimum / Subject Premium", "Deposit, minimum, maximum, or estimated subject premium (or Redacted), else null"),
    ("programme.order_and_security", "Participation & Security", "Programme Order % & Subscribing Security", "Order % or subscribing reinsurer count / replacement / interests summary, else null"),
    ("hours.named_windstorm", "Event & Hours Clauses", "Named Windstorm / Hurricane Hours Clause", "Named windstorm / storm hours window (e.g. 72h, 96h) — reflect Endorsement override if amended, else null"),
    ("hours.earthquake", "Event & Hours Clauses", "Earthquake / Seaquake Hours Clause", "Earthquake / seaquake hours window (e.g. 168h), else null"),
    ("loss_occurrence.definition", "Event & Hours Clauses", "Loss Occurrence / Ultimate Net Loss Basis", "Loss Occurrence or Ultimate Net Loss / Losses Incurred definition, else null"),
    ("financial.lae_and_cash_loss", "Financial & Loss Rules", "LAE Treatment & Cash Loss Threshold", "Loss Adjustment Expense (LAE/ALAE/ULAE) rules and Cash Loss call threshold, else null"),
    ("inuring_and_exclusions", "Inuring & Exclusions", "Inuring Reinsurances & Key Exclusions", "Inuring / disregarded protections (e.g. FHCF, QS, ILW) and key exclusions (Cyber/CL380/War/Nuclear), else null"),
    ("endorsements.summary", "Endorsements & Overrides", "Endorsement / Addendum Amendments", "Summary of Endorsement No. 1..N or Addendum amendments overriding base terms, else null"),
]

CANONICAL_FIELD_IDS: List[str] = [row[0] for row in CANONICAL_SCHEMA]
SCHEMA_META: Dict[str, Tuple[str, str]] = {fid: (cat, lbl) for fid, cat, lbl, _ in CANONICAL_SCHEMA}
