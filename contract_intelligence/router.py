"""
RecoverIQ Structural Gatekeeper & Smart Page Router (Phase 1)
Deterministic, zero-LLM-token document classification and high-signal page selection.
"""

import re
from typing import Dict, Any, List, Tuple


# Structural signals checked primarily in the opening pages (title / preamble / TOC)
NON_CONTRACT_FILING_MARKERS = [
    (r"form\s+s-?1(?:/a)?\b", "SEC Form S-1 Registration Statement"),
    (r"form\s+10-[kq]\b", "SEC Periodic Financial Filing (10-K/10-Q)"),
    (r"form\s+20-f\b", "SEC Foreign Issuer Annual Report (20-F)"),
    (r"registration\s+statement\s+under\s+the\s+securities\s+act", "SEC Securities Registration Prospectus"),
    (r"\bprospectus\s+summary\b", "Investment Prospectus"),
    (r"\bselling\s+shareholders\b", "Equity Offering Prospectus"),
    (r"\buse\s+of\s+proceeds\b", "Capital Raising Prospectus"),
    (r"\bunderwriting\s+discount\b", "Securities Offering Document"),
]

TRAVEL_DOC_MARKERS = [
    "boarding pass", "flight no", "pnr:", "seat no", "boarding time",
    "departure time", "check-in counters", "e-ticket", "itinerary receipt"
]

OPERATIVE_CONTRACT_SIGNALS = [
    r"\breinsurance\s+(?:contract|agreement|treaty)\b",
    r"\bmarket\s+reform\s+contract\b",
    r"\brisk\s+details\b",
    r"\bunique\s+market\s+reference\b",
    r"\baddendum\s+no\.?\s*\d+",
    r"\bendorsement\s+no\.?\s*\d+",
    r"\bissued\s+to\b",
    r"\barticle\s+(?:1|i)\b",
    r"\binterests\s+and\s+liabilities\b",
    r"\bthe\s+reinsured\b",
    r"\bthe\s+company\b.*\bthe\s+reinsurer",
    r"\bexcess\s+of\s+loss\b",
    r"\bquota\s+share\b",
    r"\bceding\s+commission\b",
]

REINSURANCE_DOMAIN_MARKERS = [
    "reinsurance", "reinsured", "reinsurer", "cedant", "excess of loss",
    "quota share", "loss occurrence", "hours clause", "retention",
    "ultimate net loss", "reinstatement", "inuring", "bordereau",
    "ceding commission", "subscribing reinsurer", "treaty"
]

# Bucketed keyword weights for Smart Page Routing (no hardcoded company/amount values)
PAGE_BUCKETS: Dict[str, List[Tuple[str, int]]] = {
    "cover_slip": [
        ("risk details", 5),
        ("particular", 4),
        ("unique market reference", 5),
        ("umr", 4),
        ("contract reference", 4),
        ("issued to", 4),
        ("company (cedant)", 5),
        ("reinsured:", 5),
        ("intermediary", 4),
        ("broker", 3),
        ("period", 3),
        ("currency", 3),
        ("type of reinsurance", 5),
        ("treaty year", 4),
    ],
    "coverage_layers": [
        ("excess of loss", 4),
        ("quota share", 5),
        ("retention", 4),
        ("retention and limit", 6),
        ("limit of liability", 5),
        ("company's retention", 5),
        ("attachment", 3),
        ("limit", 3),
        ("layer 1", 4),
        ("layer 2", 4),
        ("section a", 4),
        ("section b", 4),
        ("section c", 4),
        ("aggregate limit", 4),
        ("annual aggregate deductible", 4),
        ("ceding commission", 5),
        ("provisional", 3),
        ("deposit premium", 3),
        ("each loss occurrence", 4),
        ("each occurrence", 3),
    ],
    "reinstatements_financial": [
        ("reinstatement", 5),
        ("pro rata", 3),
        ("additional premium", 4),
        ("deposit premium", 4),
        ("minimum premium", 4),
        ("ultimate net loss", 4),
        ("loss adjustment expense", 4),
        ("cash loss", 4),
        ("order:", 4),
        ("salvage", 2),
    ],
    "hours_events": [
        ("hours clause", 5),
        ("consecutive hours", 5),
        ("loss occurrence", 3),
        ("named windstorm", 4),
        ("hurricane", 3),
        ("earthquake", 4),
        ("series loss", 4),
    ],
    "exclusions_inuring": [
        ("inuring", 5),
        ("disregarded", 5),
        ("cyber", 4),
        ("cl380", 5),
        ("nuclear", 2),
        ("terrorism", 2),
        ("communicable disease", 3),
        ("exclusion", 2),
    ],
    "endorsements_schedules": [
        ("endorsement no", 6),
        ("addendum no", 6),
        ("deleted and replaced", 6),
        ("amended as follows", 5),
        ("special termination", 5),
        ("signed lines", 5),
        ("schedule a", 4),
        ("schedule b", 4),
        ("schedule c", 4),
        ("schedule 1", 4),
        ("interests and liabilities agreement", 3),
    ],
}

BOILERPLATE_PENALTY_MARKERS = [
    "table of contents",
    "access to records",
    "confidentiality",
    "errors and omissions",
    "service of suit",
    "insolvency",
    "mode of execution",
    "non-waiver",
    "entire agreement",
    "no third party rights",
    "severability",
]


class DocumentGatekeeper:
    """Determines whether a PDF is a genuine reinsurance contract/addendum vs non-contract."""

    @staticmethod
    def classify(pages_norm: List[str]) -> Dict[str, Any]:
        """Classifies document using opening pages, operative structure, and domain markers."""
        if not pages_norm:
            return {
                "is_reinsurance": False,
                "document_type": "Empty / Unreadable PDF",
                "details": "No readable text found in document.",
                "markers_found": [],
                "reason": "The uploaded PDF contains no extractable text layer."
            }

        opening_text = " ".join(pages_norm[:5]).lower()
        cover_text = " ".join(pages_norm[:2]).lower()
        full_text = " ".join(pages_norm).lower()

        domain_hits = [k for k in REINSURANCE_DOMAIN_MARKERS if k in full_text]
        operative_hits = [
            pat for pat in OPERATIVE_CONTRACT_SIGNALS
            if re.search(pat, opening_text)
        ]

        # 1. Check travel / personal document markers (never misclassify aviation/travel insurance treaties)
        travel_hits = [k for k in TRAVEL_DOC_MARKERS if k in opening_text]
        has_strong_travel_anchor = ("boarding pass" in cover_text) or ("pnr:" in cover_text)
        if (has_strong_travel_anchor or len(travel_hits) >= 2) and len(operative_hits) < 2:
            return DocumentGatekeeper._build_travel_rejection(pages_norm, opening_text, travel_hits)

        # 2. Check for SEC Registration Statements / Prospectuses / Annual Reports (vs Exhibit Contracts)
        is_exhibit_contract = bool(
            re.search(r"^\s*(?:ex-?10\.\d+|exhibit\s+10\.\d+)", cover_text)
            and re.search(r"reinsurance\s+(?:contract|agreement)|addendum\s+no", cover_text)
        )
        filing_hits = [
            label for pat, label in NON_CONTRACT_FILING_MARKERS
            if re.search(pat, opening_text)
        ]
        if len(filing_hits) >= 2 and not is_exhibit_contract:
            return {
                "is_reinsurance": False,
                "document_type": filing_hits[0],
                "details": f"Detected non-contract financial filing sections: {', '.join(filing_hits[:3])}",
                "markers_found": filing_hits,
                "reason": (
                    "This document is a corporate securities/financial filing (e.g. Form S-1/10-K prospectus) "
                    "that references insurance/reinsurance in narrative text, not an operative reinsurance treaty or slip."
                ),
            }

        # 3. Verify genuine reinsurance domain markers + operative contract structure in opening pages
        # Must have both domain vocabulary AND contract structure in the opening 5 pages
        if len(domain_hits) >= 3 and len(operative_hits) >= 2:
            sub_type = DocumentGatekeeper._detect_contract_subtype(opening_text, full_text)
            return {
                "is_reinsurance": True,
                "document_type": sub_type,
                "markers_found": domain_hits,
                "operative_signals": len(operative_hits),
            }

        return {
            "is_reinsurance": False,
            "document_type": "General Non-Reinsurance Document",
            "details": "Document lacks operative reinsurance treaty structure on opening pages.",
            "markers_found": domain_hits,
            "reason": "No operative reinsurance treaty agreement, slip particulars, or addendum structure detected.",
        }

    @staticmethod
    def _detect_contract_subtype(opening_text: str, full_text: str) -> str:
        """Identifies specific reinsurance contract category for downstream routing and UI display."""
        if "addendum" in opening_text[:500] and ("reinsurance" in opening_text[:600] or "agreement" in opening_text[:600]):
            return "Reinsurance Treaty Addendum / Amendment"
        if "market reform contract" in opening_text or ("risk details" in opening_text and "unique market reference" in opening_text):
            return "London Market MRC Slip & Treaty Wording"
        if "quota share" in opening_text[:1200] and "excess of loss" not in opening_text[:1200]:
            return "Quota Share Reinsurance Treaty"
        if "quota share" in opening_text[:1500] and "excess of loss" in opening_text[:1500]:
            return "Hybrid Proportional & Excess of Loss Treaty"
        if "catastrophe excess of loss" in opening_text[:1000] or "cat xl" in opening_text[:1000]:
            return "Property / Marine Catastrophe XOL Treaty"
        if "excess of loss" in full_text[:4000]:
            return "Excess of Loss Reinsurance Treaty"
        return "Reinsurance Treaty / Agreement"

    @staticmethod
    def _build_travel_rejection(pages_norm: List[str], opening_text: str, travel_hits: List[str]) -> Dict[str, Any]:
        passenger_m = (
            re.search(r"boarding pass\s+([A-Za-z\s]+?)\s+pnr", opening_text)
            or re.search(r"([A-Z][a-z]+\s+[A-Z][a-z]+)\s+pnr", " ".join(pages_norm[:2]))
        )
        passenger = passenger_m.group(1).strip() if passenger_m else "Passenger"
        pnr_m = re.search(r"pnr:?\s*([A-Z0-9]+)", opening_text)
        pnr = pnr_m.group(1).strip().upper() if pnr_m else "N/A"
        flight_m = re.search(r"flight\s*(?:no)?\s*([A-Z0-9]{2}\s*\d+)", opening_text, re.IGNORECASE)
        flight = flight_m.group(1).strip().upper() if flight_m else "N/A"
        return {
            "is_reinsurance": False,
            "document_type": "Airline Boarding Pass / Travel Document",
            "details": f"Passenger: {passenger} · PNR: {pnr} · Flight: {flight}",
            "markers_found": travel_hits,
            "reason": "This document contains airline travel details and no reinsurance treaty terms.",
        }


class SmartPageRouter:
    """Selects a compact, high-signal subset of pages so LLM extraction stays fast and token-lean."""

    @staticmethod
    def score_pages(pages_norm: List[str]) -> List[Dict[str, Any]]:
        """Scores every page across domain buckets while penalizing TOC/boilerplate pages."""
        scored = []
        for idx, text in enumerate(pages_norm):
            low = text.lower()
            bucket_scores: Dict[str, int] = {}
            matched_buckets: List[str] = []

            for bucket, kw_list in PAGE_BUCKETS.items():
                b_score = 0
                for kw, weight in kw_list:
                    if kw in low:
                        b_score += weight
                bucket_scores[bucket] = b_score
                if b_score >= 4:
                    matched_buckets.append(bucket)

            # Detect Table of Contents (cover TOC + continuation pages) or pure legal boilerplate
            dot_leaders = low.count(".  .  .") + low.count("...") + low.count(". . .")
            toc_refs = low.count("article ") + low.count("schedule ") + low.count("endorsement no")
            is_toc = (
                ("table of contents" in low and (dot_leaders >= 2 or toc_refs >= 4))
                or (idx < 4 and dot_leaders >= 3)
                or (idx < 4 and toc_refs >= 8)
                or (idx < 4 and toc_refs >= 5 and len(text) < 2000)
            )
            boilerplate_hits = sum(1 for m in BOILERPLATE_PENALTY_MARKERS if m in low)

            total_score = sum(bucket_scores.values())
            if idx == 0:
                total_score += 25  # Always keep Cover / Page 1
            if is_toc:
                total_score -= 12  # De-prioritize TOC vs actual clause text
            if boilerplate_hits >= 2 and total_score < 20:
                total_score -= boilerplate_hits * 3

            # Penalize redacted-only or sparse pages slightly so dense pages win ties
            if len(text.strip()) < 150:
                total_score -= 5

            scored.append({
                "page": idx + 1,
                "total_score": total_score,
                "bucket_scores": bucket_scores,
                "matched_buckets": matched_buckets,
                "char_count": len(text),
                "is_toc": is_toc,
            })
        return scored

    @staticmethod
    def _build_quick_jumps(scored: List[Dict[str, Any]], pages_norm: List[str]) -> List[Dict[str, Any]]:
        """Derives clean contract-specific Quick Jump navigation buttons from bucket scores."""
        jumps: List[Dict[str, Any]] = [{"page": 1, "label": "p.1 Cover", "highlight": False}]
        used_pages = {1}

        # 1. Cover / Risk Details (opening 5 pages only)
        slip = max(
            [s for s in scored if s["page"] <= 5 and s["page"] not in used_pages and not s["is_toc"] and s["bucket_scores"]["cover_slip"] >= 5],
            key=lambda x: x["bucket_scores"]["cover_slip"],
            default=None,
        )
        if slip:
            used_pages.add(slip["page"])
            jumps.append({"page": slip["page"], "label": f"p.{slip['page']} Slip / Details", "highlight": False})

        # 2. Coverage & Limits / Exclusions
        for bucket, short_lbl in [("coverage_layers", "Limits / Layers"), ("exclusions_inuring", "Exclusions / Inuring")]:
            best = max(
                [
                    s for s in scored
                    if s["bucket_scores"][bucket] >= 5
                    and s["page"] not in used_pages
                    and not s["is_toc"]
                    and "endorsement" not in pages_norm[s["page"] - 1].lower()[:250]
                ],
                key=lambda x: x["bucket_scores"][bucket],
                default=None,
            )
            if best:
                used_pages.add(best["page"])
                jumps.append({"page": best["page"], "label": f"p.{best['page']} {short_lbl}", "highlight": False})

        # 3. Actual Endorsement / Addendum page if present
        endt = max(
            [
                s for s in scored
                if s["page"] not in used_pages
                and not s["is_toc"]
                and ("endorsement" in pages_norm[s["page"] - 1].lower()[:350] or "addendum" in pages_norm[s["page"] - 1].lower()[:350])
            ],
            key=lambda x: x["bucket_scores"]["endorsements_schedules"],
            default=None,
        )
        if endt:
            used_pages.add(endt["page"])
            jumps.append({"page": endt["page"], "label": f"p.{endt['page']} Endorsements", "highlight": True})

        return sorted(jumps, key=lambda x: x["page"])

    @staticmethod
    def select_pages(
        pages_norm: List[str],
        max_pages: int = 12,
        max_chars: int = 28000,
    ) -> Dict[str, Any]:
        """Picks highest-signal pages across all buckets within a strict token/char budget."""
        total_pages = len(pages_norm)
        total_doc_chars = sum(len(p) for p in pages_norm)
        scored = SmartPageRouter.score_pages(pages_norm)

        if total_pages <= max_pages and total_doc_chars <= max_chars:
            selected_nums = list(range(1, total_pages + 1))
            return {
                "selected_pages": selected_nums,
                "total_pages": total_pages,
                "selected_chars": total_doc_chars,
                "total_doc_chars": total_doc_chars,
                "estimated_tokens": max(1, total_doc_chars // 4),
                "reduction_pct": 0.0,
                "quick_jumps": SmartPageRouter._build_quick_jumps(scored, pages_norm),
                "page_details": [s for s in scored],
            }

        chosen = {1}  # Page 1 is mandatory anchor

        # 1. Guarantee high-value Endorsements & Cover/Limits pages FIRST before middle wording fills budget
        priority_quotas = [
            ("endorsements_schedules", 2),
            ("cover_slip", 1),
            ("coverage_layers", 2),
            ("exclusions_inuring", 1),
            ("hours_events", 1),
            ("reinstatements_financial", 1),
        ]
        for bucket, quota in priority_quotas:
            candidates = sorted(
                [
                    s for s in scored
                    if s["bucket_scores"][bucket] >= 5
                    and not s["is_toc"]
                    and s["char_count"] >= 40
                ],
                key=lambda x: x["bucket_scores"][bucket],
                reverse=True,
            )
            added = 0
            for cand in candidates:
                if cand["page"] in chosen:
                    continue
                if len(chosen) >= max_pages or added >= quota:
                    break
                chosen.add(cand["page"])
                added += 1

        # 2. Fill remaining budget by overall highest total score (skipping TOC & sparse/blank pages)
        remaining_ranked = sorted(
            [s for s in scored if not s["is_toc"] and s["char_count"] >= 40],
            key=lambda x: x["total_score"],
            reverse=True,
        )
        current_chars = sum(len(pages_norm[p - 1]) for p in chosen)

        for cand in remaining_ranked:
            p = cand["page"]
            if p in chosen:
                continue
            if len(chosen) >= max_pages:
                break
            c_len = len(pages_norm[p - 1])
            if current_chars + c_len > max_chars and len(chosen) >= 4:
                continue
            chosen.add(p)
            current_chars += c_len

        selected_sorted = sorted(chosen)
        selected_chars = sum(len(pages_norm[p - 1]) for p in selected_sorted)
        reduction = round((1.0 - (selected_chars / total_doc_chars)) * 100, 1) if total_doc_chars > 0 else 0.0

        return {
            "selected_pages": selected_sorted,
            "total_pages": total_pages,
            "selected_chars": selected_chars,
            "total_doc_chars": total_doc_chars,
            "estimated_tokens": max(1, selected_chars // 4),
            "reduction_pct": reduction,
            "quick_jumps": SmartPageRouter._build_quick_jumps(scored, pages_norm),
            "page_details": [s for s in scored if s["page"] in chosen],
        }
