"""
RecoverIQ Contract Element Analyzer (Phase 1)
Detects presence/absence of the 9 core reinsurance structural elements (zero LLM tokens)
and links each element to extracted canonical fields + verified PDF highlight evidence.
"""

import re
from typing import Any, Callable, Dict, List, Optional, Tuple


# (element_id, display_label, pdf_patterns, linked_canonical_field_ids)
ELEMENT_DEFINITIONS: List[Tuple[str, str, List[str], List[str]]] = [
    (
        "attachment",
        "Attachment Layer",
        [
            r"\bRETENTION AND LIMIT SCHEDULE\b",
            r"\bRETENTION:\s*Layer\s*1",
            r"Company['’]s\s+Retention",
            r"\bin\s+excess\s+of\s+(?:USD|\$)\s*[0-9,]+",
            r"\battachment\s+point\b",
        ],
        [
            "coverage.layer_1_or_sec_a",
            "coverage.layer_2_or_sec_b",
            "coverage.layer_3_or_sec_c",
            "coverage.layer_4_plus",
            "coverage.aggregate_deductible",
        ],
    ),
    (
        "occurrence",
        "Occurrence",
        [
            r"“?Loss Occurrence”?\s+(?:shall\s+)?means?",
            r"\beach\s+(?:and\s+every\s+)?Loss\s+Occurrence\b",
            r"\bper\s+occurrence\s+excess\s+of\s+loss\b",
            r"\beach\s+Occurrence\b",
        ],
        [
            "loss_occurrence.definition",
            "hours.named_windstorm",
            "hours.earthquake",
        ],
    ),
    (
        "limits",
        "Limits",
        [
            r"Reinsurer['’]s\s+Limit\s+of\s+Liability",
            r"\bLimit\s+each\s+and\s+every\s+Loss\s+Occurrence\b",
            r"\bAgreement\s+Limit\b",
            r"\bMaximum\s+liability,\s+Layer\b",
            r"\bSection\s+[A-C]\s+limit\b",
            r"\bMax\s+cession\s+per\s+satellite\b",
        ],
        [
            "coverage.layer_1_or_sec_a",
            "coverage.layer_2_or_sec_b",
            "coverage.layer_3_or_sec_c",
            "coverage.layer_4_plus",
            "reinstatements.terms",
        ],
    ),
    (
        "aggregation",
        "Aggregation",
        [
            r"\bAnnual\s+Aggregate\s+Deductible\b",
            r"\baggregate\s+deductible\b",
            r"\bannual\s+aggregate\b",
            r"\bHours\s+Clause\b",
            r"\b(?:72|96|168)\s+consecutive\s+hours\b",
        ],
        [
            "coverage.aggregate_deductible",
            "hours.named_windstorm",
            "hours.earthquake",
            "coverage.layer_1_or_sec_a",
            "coverage.layer_2_or_sec_b",
            "coverage.layer_3_or_sec_c",
        ],
    ),
    (
        "quota_share",
        "Quota Share",
        [
            r"\b\d+%\s+quota\s+share\b",
            r"\bQUOTA\s+SHARE\s+REINSURANCE\b",
            r"\bQuota\s+Share\s+Treaty\b",
            r"\bceding\s+commission\b",
            r"\bquota\s+share\b",
        ],
        [
            "quota_share.cession_pct",
            "quota_share.ceding_commission",
            "inuring_and_exclusions",
        ],
    ),
    (
        "facultative",
        "Facultative",
        [
            r"\bfacultative\s+reinsurances?\b",
            r"\bfacultative\s+business\b",
            r"\bfacultative\b",
        ],
        [
            "inuring_and_exclusions",
        ],
    ),
    (
        "per_risk_xol",
        "Per-Risk XoL",
        [
            r"\bRisk\s+Excess\s+of\s+Loss\b",
            r"\bper[- ]risk\s+excess\s+of\s+loss\b",
            r"\beach\s+and\s+every\s+risk\b",
            r"\beach\s+loss\s+each\s+aircraft\b",
        ],
        [
            "contract.type",
            "coverage.layer_1_or_sec_a",
            "inuring_and_exclusions",
        ],
    ),
    (
        "exclusions",
        "Exclusions",
        [
            r"\bARTICLE\s+\d+\s*[-–]?\s*EXCLUSIONS\b",
            r"\bdoes\s+not\s+cover\s+(?:any\s+)?loss\b",
            r"\bExclusions\s+This\s+Contract\b",
            r"\bCyber\s+(?:Attack|Loss)\s+(?:Limited\s+)?Exclusion\b",
            r"\bNuclear\s+Incident\s+Exclusion\b",
        ],
        [
            "inuring_and_exclusions",
        ],
    ),
    (
        "stop_loss",
        "Stop Loss",
        [
            r"\bAggregate\s+Stop\s+Loss\b",
            r"\bstop[- ]loss\b",
            r"\baggregate\s+excess,\s+on\s+Net\s+Retained\b",
            r"\baggregate\s+excess\s+\(partial\s+losses\)",
        ],
        [
            "coverage.layer_3_or_sec_c",
            "inuring_and_exclusions",
        ],
    ),
]


def _is_toc_page(text: str, page_idx: int) -> bool:
    """Skips Table of Contents pages so elements match actual operative clauses."""
    low = text.lower()
    dot_leaders = low.count(".  .  .") + low.count("...") + low.count(". . .")
    toc_refs = low.count("article ") + low.count("schedule ") + low.count("endorsement no")
    return (
        ("table of contents" in low and (dot_leaders >= 2 or toc_refs >= 4))
        or (page_idx < 4 and dot_leaders >= 3)
        or (page_idx < 4 and toc_refs >= 8)
    )


def analyze_contract_elements(
    pages_norm: List[str],
    extracted_fields: List[Dict[str, Any]],
    compute_rects_fn: Optional[Callable[[int, str], List[Dict[str, float]]]] = None,
    context_window_fn: Optional[Callable[[int, int, int], Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Computes Activated/Deactivated state for all 9 requested domain elements.
    Returns exact match status, linked canonical field IDs, and verified PDF evidence.
    """
    non_null_ids = {f["field_id"] for f in extracted_fields if f.get("value") is not None}
    elements_out: List[Dict[str, Any]] = []

    for elem_id, label, patterns, candidate_fids in ELEMENT_DEFINITIONS:
        matched_evidence: Optional[Dict[str, Any]] = None

        # Search non-TOC operative pages first for concrete clause evidence
        for p_idx, txt in enumerate(pages_norm):
            if _is_toc_page(txt, p_idx):
                continue
            for pat in patterns:
                m = re.search(pat, txt, re.IGNORECASE)
                if m:
                    snip_start = max(0, m.start() - 20)
                    snip_end = min(len(txt), m.end() + 75)
                    quote = txt[m.start():min(len(txt), m.end() + 45)].strip()
                    rects = compute_rects_fn(p_idx, quote) if compute_rects_fn else []
                    matched_evidence = {
                        "page": p_idx + 1,
                        "quote": quote,
                        "context": txt[snip_start:snip_end].strip(),
                        "rects": rects,
                    }
                    if context_window_fn is not None:
                        matched_evidence["context_window"] = context_window_fn(
                            p_idx, m.start(), min(len(txt), m.end() + 45)
                        )
                    break
            if matched_evidence:
                break

        linked_present = [fid for fid in candidate_fids if fid in non_null_ids]
        # Exclude inuring_and_exclusions from falsely activating unrelated elements unless PDF text matched
        is_active = matched_evidence is not None

        elements_out.append({
            "id": elem_id,
            "label": label,
            "active": is_active,
            "linked_field_ids": linked_present if is_active else [],
            "evidence": matched_evidence,
        })

    return elements_out
