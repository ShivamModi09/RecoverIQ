"""
RecoverIQ Field Provenance Vocabulary
Shared constants + builders describing exactly where every extracted value came from
(LLM semantic extraction, deterministic regex rule, or nothing) and why candidates were rejected.
"""

from typing import Any, Dict, List, Optional

# ---- Value sources -------------------------------------------------------
SOURCE_LLM = "llm"
SOURCE_RULE = "deterministic_rule"
SOURCE_NONE = "none"

# ---- Grounding methods (how a value's evidence was located in the PDF) ---
GROUND_EXACT = "exact_quote"
GROUND_ANCHOR_PREFIX = "anchor_window_"  # + window length in words, e.g. anchor_window_6
GROUND_REGEX = "regex_match"

# ---- Candidate rejection reasons -----------------------------------------
REJECT_NULL = "null_or_absent"
REJECT_REDACTED_DOC = "redacted_without_markers_in_doc"
REJECT_REDACTED_PAGE = "redacted_without_markers_on_page"
REJECT_UNGROUNDED = "quote_not_found_in_pdf"
REJECT_DUPLICATE = "duplicate_field_id"
REJECT_UNKNOWN_ID = "unknown_field_id"
REJECT_NOT_A_DICT = "malformed_item"
REJECT_DUP_OF_UMR = "removed_duplicate_of:contract.umr"
REJECT_NO_UMR_LABEL = "no_umr_label_in_pdf"
REJECT_REMAPPED_TO_REF = "remapped_to:contract.reference"
REJECT_LOWER_PRIORITY = "superseded_by_llm_value"

# ---- Post-processing notes (applied to an accepted value) -----------------
POST_REMAPPED_FROM_UMR = "remapped_from:contract.umr"
POST_REDACTION_REPLACED = "value_replaced:redaction_markers_near_match"

# ---- Null reasons ----------------------------------------------------------
NULL_GATEKEEPER = "document_rejected_by_gatekeeper"
NULL_LLM_NULL_NO_RULE = "llm_returned_null_and_no_rule_matched"
NULL_LLM_REJECTED_NO_RULE = "llm_value_rejected_and_no_rule_matched"
NULL_LLM_OMITTED_NO_RULE = "llm_omitted_field_and_no_rule_matched"
NULL_LLM_UNAVAILABLE_NO_RULE = "llm_unavailable_and_no_rule_matched"
NULL_POST_PROCESSING = "removed_by_post_processing"


def llm_provenance(
    model: Optional[str],
    llm_raw: Dict[str, Any],
    grounding: Dict[str, Any],
    override_flag: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "source": SOURCE_LLM,
        "model": model,
        "llm_raw": llm_raw,
        "rule": None,
        "grounding": grounding,
        "override_flag": override_flag,
        "post_processing": [],
        "rejected_candidates": [],
        "null_reason": None,
    }


def rule_provenance(rule_id: str, pattern: str, matched_page: int, highlighted: bool) -> Dict[str, Any]:
    return {
        "source": SOURCE_RULE,
        "model": None,
        "llm_raw": None,
        "rule": {"rule_id": rule_id, "pattern": pattern, "matched_page": matched_page},
        "grounding": {
            "method": GROUND_REGEX,
            "claimed_page": None,
            "matched_page": matched_page,
            "page_drift": None,
            "highlighted": highlighted,
        },
        "override_flag": None,
        "post_processing": [],
        "rejected_candidates": [],
        "null_reason": None,
    }


def null_provenance(null_reason: str, rejected: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    return {
        "source": SOURCE_NONE,
        "model": None,
        "llm_raw": None,
        "rule": None,
        "grounding": None,
        "override_flag": None,
        "post_processing": [],
        "rejected_candidates": list(rejected or []),
        "null_reason": null_reason,
    }


def rejected_candidate(source: str, reason: str, raw_val: Any = None, **extra: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {"source": source, "reason": reason, "raw_val": raw_val}
    entry.update({k: v for k, v in extra.items() if v is not None})
    return entry
