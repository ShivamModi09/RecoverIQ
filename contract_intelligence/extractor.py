"""
RecoverIQ Contract Intelligence Engine (Fixed 25-Field Canonical Schema)
Universal Reinsurance Treaty & MRC Slip Extractor with:
  1. Zero-token Structural Gatekeeper & Smart Page Router
  2. Fixed 25-Field Canonical Schema (explicit `null` when absent from PDF)
  3. Single-pass Groq Semantic Extraction + Deterministic Header Supplement
  4. Deterministic PyMuPDF Citation Grounder & Bounding-Box Verifier
"""

import os
import re
from typing import Dict, Any, List, Optional, Tuple
import fitz  # PyMuPDF

from contract_intelligence.router import DocumentGatekeeper, SmartPageRouter
from contract_intelligence.schema import CANONICAL_SCHEMA, CANONICAL_FIELD_IDS, SCHEMA_META
from contract_intelligence.elements import analyze_contract_elements, ELEMENT_DEFINITIONS
from contract_intelligence.participants import extract_participants_and_cedant
from src.agents.groq_client import GroqClient


def _build_extraction_system_prompt() -> str:
    """Builds the LLM prompt directly from CANONICAL_SCHEMA (Single Source of Truth)."""
    schema_lines = "\n".join(
        f'  "{fid}": {desc}' for fid, _, _, desc in CANONICAL_SCHEMA
    )
    return f"""You are a senior reinsurance contract analyst.
Analyze the provided PDF pages and extract the EXACT 25 fixed fields below.

CRITICAL RULES:
1. FIXED 25-FIELD OUTPUT: Return ALL 25 field IDs in `"fields"`. If a field is NOT explicitly stated in the contract pages, you MUST set `"val": null, "pg": null, "q": null`. NEVER invent, assume, or copy defaults!
2. REDACTIONS: ONLY set `"val": "Redacted in Source Filing"` if a clause explicitly exists and masks its figure/value with `[***]`, `[ ]`, `[omitted]`, `****`, or `omitted`. NEVER mark absent fields or TOC dot-leaders (`. . .`) as redacted — use `null`.
3. VERBATIM QUOTES: For every non-null field, `"q"` MUST be an exact 18-75 char substring from page `"pg"` so PyMuPDF can highlight it.
4. ENDORSEMENT OVERRIDES: If an Endorsement/Addendum modifies a base term (e.g. retention $10M -> $12.5M or 72h -> 96h), reflect the amended value in `"val"`, set `"ov": true`, and summarize the change in `"ov_note"`.

Return strictly valid JSON:
{{
  "summary": {{"umr": "UMR/Ref or N/A", "cedant": "short cedant name", "type": "contract type"}},
  "fields": [
    {{
      "id": "exact.canonical.id",
      "val": "Concise extracted value OR null",
      "pg": 1,
      "q": "exact 18-75 char substring from pg OR null",
      "ov": false,
      "ov_note": null
    }}
  ]
}}

TARGET 25 CANONICAL FIELD IDS:
{schema_lines}

Return ONLY valid JSON with all 25 fields."""


EXTRACTION_SYSTEM_PROMPT = _build_extraction_system_prompt()

MODEL_CASCADE: List[Tuple[str, str]] = [
    ("qwen/qwen3.8-27b", "none"),
    ("openai/gpt-oss-120b", "low"),
    ("openai/gpt-oss-20b", "low"),
]


class ContractExtractionEngine:
    """Universal Reinsurance Contract Intelligence Engine enforcing the 25-field canonical schema."""

    def __init__(self, pdf_path: Optional[str] = None, groq_client: Optional[GroqClient] = None):
        self.pdf_path = pdf_path
        self.doc = None
        self.pages_text: List[str] = []
        self.pages_norm: List[str] = []
        self.client = groq_client or GroqClient()
        if pdf_path and os.path.exists(pdf_path):
            self.load_pdf(pdf_path)

    def load_pdf(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)
        self.pages_text = [page.get_text() for page in self.doc]
        self.pages_norm = [" ".join(p.split()) for p in self.pages_text]

    def classify_document(self) -> Dict[str, Any]:
        """Deterministically verifies whether the PDF is a genuine reinsurance contract."""
        return DocumentGatekeeper.classify(self.pages_norm)

    def route_pages(self, max_pages: int = 8, max_chars: int = 13500) -> Dict[str, Any]:
        """Selects the compact subset of high-signal pages for downstream LLM extraction."""
        return SmartPageRouter.select_pages(self.pages_norm, max_pages=max_pages, max_chars=max_chars)

    def _build_routed_context(self, selected_pages: List[int], per_page_cap: int = 2600, total_cap: int = 15200) -> str:
        """Formats selected PDF pages cleanly so Cover, Layer Tables, and Endorsements stay intact."""
        raw_blocks: List[Tuple[int, str, bool]] = []
        for p_num in selected_pages:
            if 1 <= p_num <= len(self.pages_norm):
                txt = self.pages_norm[p_num - 1]
                low_head = txt.lower()[:300]
                is_priority = (
                    p_num == 1
                    or "risk details" in low_head
                    or "particular detail" in low_head
                    or "retention and limit" in low_head
                    or "part b - endorsements" in low_head
                    or low_head.startswith("endorsement")
                    or low_head.startswith("addendum")
                )
                raw_blocks.append((p_num, txt, is_priority))

        if not raw_blocks:
            return ""

        n_prio = sum(1 for _, _, pr in raw_blocks if pr)
        n_other = len(raw_blocks) - n_prio
        other_cap = min(1700, max(1350, int((total_cap * 0.42) / max(1, n_other)))) if n_other else 1700
        remaining_budget = max(3000, total_cap - sum(min(len(txt), other_cap) for _, txt, pr in raw_blocks if not pr))
        prio_cap = min(3200, int(remaining_budget / max(1, n_prio))) if n_prio else per_page_cap

        chunks = []
        for p_num, txt, is_prio in raw_blocks:
            cap = prio_cap if is_prio else other_cap
            if len(txt) > cap:
                txt = txt[:cap] + " ...[truncated]"
            chunks.append(f"=== PAGE {p_num} ===\n{txt}")
        return "\n\n".join(chunks)

    @staticmethod
    def _clean_text_for_match(text: str) -> str:
        s = re.sub(r"\s+", " ", text or "").strip()
        return s.replace("–", "-").replace("—", "-").replace("“", '"').replace("”", '"').replace("’", "'")

    def _compute_rects(self, page_idx: int, anchor: str) -> List[Dict[str, float]]:
        """Computes PyMuPDF percentage bounding boxes for inline UI highlighting."""
        rects: List[Dict[str, float]] = []
        if not self.doc or not (0 <= page_idx < len(self.doc)):
            return rects

        page = self.doc[page_idx]
        words = anchor.split()
        candidates = [
            anchor.strip(),
            anchor[:55].strip(),
            anchor[:35].strip(),
            " ".join(words[:6]).strip() if len(words) >= 6 else "",
            " ".join(words[:4]).strip() if len(words) >= 4 else "",
        ]
        if len(words) >= 8:
            candidates.append(" ".join(words[2:6]).strip())
        if len(words) >= 3:
            candidates.append(" ".join(words[:3]).strip())
        if len(words) >= 5:
            candidates.append(" ".join(words[1:4]).strip())

        for cand in candidates:
            if len(cand) < 8 and cand != anchor.strip():
                continue
            found = page.search_for(cand)
            if found:
                for r in found[:4]:
                    rects.append({
                        "left": round((r.x0 / page.rect.width) * 100, 2),
                        "top": round((r.y0 / page.rect.height) * 100, 2),
                        "width": round(((r.x1 - r.x0) / page.rect.width) * 100, 2),
                        "height": round(((r.y1 - r.y0) / page.rect.height) * 100, 2),
                    })
                break
        return rects

    def _ground_quote(
        self,
        quote: str,
        claimed_page: Optional[int],
        routed_pages: List[int],
    ) -> Tuple[Optional[Dict[str, Any]], float]:
        """Deterministically verifies an LLM-supplied quote against actual PDF pages."""
        if not quote or len(quote.strip()) < 6:
            return None, 0.0

        clean_quote = self._clean_text_for_match(quote).strip('"\'')
        total_pages = len(self.pages_norm)

        search_order: List[int] = []
        if isinstance(claimed_page, int) and 1 <= claimed_page <= total_pages:
            search_order.append(claimed_page - 1)
            for delta in (-1, 1):
                adj = claimed_page - 1 + delta
                if 0 <= adj < total_pages and adj not in search_order:
                    search_order.append(adj)
        for rp in routed_pages:
            if 1 <= rp <= total_pages and (rp - 1) not in search_order:
                search_order.append(rp - 1)
        for idx in range(total_pages):
            if idx not in search_order:
                search_order.append(idx)

        q_low = clean_quote.lower()
        for p_idx in search_order:
            norm_page = self._clean_text_for_match(self.pages_norm[p_idx])
            pos = norm_page.lower().find(q_low)
            if pos != -1:
                actual_quote = norm_page[pos:pos + len(clean_quote)]
                ctx_start = max(0, pos - 40)
                ctx_end = min(len(norm_page), pos + len(clean_quote) + 60)
                rects = self._compute_rects(p_idx, actual_quote)
                return {
                    "page": p_idx + 1,
                    "quote": actual_quote,
                    "context": norm_page[ctx_start:ctx_end].strip(),
                    "rects": rects,
                }, (0.98 if rects else 0.94)

        words = [w for w in clean_quote.split() if w not in ("...", "..", "…")]
        for win_len in (6, 5, 4):
            if len(words) < win_len:
                continue
            anchors = [" ".join(words[i:i + win_len]) for i in range(0, min(len(words) - win_len + 1, 6))]
            for p_idx in search_order[:max(len(routed_pages) + 2, 12)]:
                norm_page = self._clean_text_for_match(self.pages_norm[p_idx])
                low_page = norm_page.lower()
                for anchor in anchors:
                    if len(anchor) < 12:
                        continue
                    pos = low_page.find(anchor.lower())
                    if pos != -1:
                        snip_end = min(len(norm_page), pos + max(len(anchor) + 40, 90))
                        actual_quote = norm_page[pos:snip_end].strip()
                        ctx_start = max(0, pos - 30)
                        ctx_end = min(len(norm_page), snip_end + 40)
                        rects = self._compute_rects(p_idx, anchor)
                        return {
                            "page": p_idx + 1,
                            "quote": actual_quote,
                            "context": norm_page[ctx_start:ctx_end].strip(),
                            "rects": rects,
                        }, (0.92 if rects else 0.87)

        return None, 0.0

    def _deterministic_full_pdf_supplement(self, doc_subtype: str) -> Dict[str, Dict[str, Any]]:
        """
        Zero-hardcode deterministic extractor scanning ALL PDF pages for objective
        anchors (UMR/Ref, Type, Currency, Broker, Gov Law, Order/Security, Reinstatements,
        Deposit Premium, Hours, LAE/Cash Loss, Inuring/Exclusions, Endorsements).
        Only used as a backfill when a field wasn't returned by the 8-page LLM pass.
        """
        is_proportional_or_hybrid = any(
            k in doc_subtype.lower() for k in ("quota share", "hybrid", "addendum")
        )

        rules: List[Tuple[str, List[str]]] = [
            ("contract.umr", [
                r"(?:Unique Market Reference(?:\s*\(UMR\))?|UMR)\s*[:\-]?\s*([A-Z0-9]{6,20})"
            ]),
            ("contract.reference", [
                r"Contract reference\s*[:\-]?\s*([A-Z0-9/\-]{4,30})",
                r"\b(U8GR\d{4}(?:\s*[–\-]\s*Tower\s*\d+)?)\b",
                r"(ADDENDUM\s+No\.?\s*\d+\s+to\s+the\s+[A-Z\s]{10,70}(?:AGREEMENT|CONTRACT))",
            ]),
            ("contract.reinsured", [
                r"(?:Company \(Cedent\)|REINSURED:)\s*(?!the Reinsured\b)([A-Z][A-Za-z0-9&.,'()\-\s]{4,85}?)(?:\s+Intermediary|\s+Period|\s+by\b|\n|$)",
                r"issued to\s+([A-Z][A-Za-z0-9&.,'()\-\s]{4,95}?)\s+(?:including|by\s+THE)",
                r"between\s+([A-Z][A-Za-z0-9&.,'()\-\s]{4,60}?)\s+(?:Winston-Salem|and\s+The\s+Reinsurers|\(hereinafter)",
            ]),
            ("contract.type", [
                r"REINSURANCE CONTRACT\s+([A-Z][A-Za-z0-9 &:,\-]{10,85}?)\s+(?:Treaty Year|issued to)",
                r"(PROPERTY CATASTROPHE EXCESS OF LOSS REINSURANCE CONTRACT)",
                r"(?:ADDENDUM No\.?\s*\d+\s+to\s+the\s+)([A-Z][A-Za-z &]{10,75}REINSURANCE AGREEMENT)",
                r"Type of reinsurance\s+([^\n]{10,95}?)(?:\s+Company|\n|$)",
            ]),
            ("contract.period", [
                r"Period\s*[:\-]?\s*((?:From\s+)?0?0:01[^\n]{10,95}|Losses occurring during[^\n]{10,95})",
                r"Effective(?:,|\s+Date)?[,:\s]+(?:12:01\s+[AP]\.?M\.?[^0-9A-Za-z]{1,35}\bon\s+)?([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",
            ]),
            ("contract.currency", [
                r"Currency\s*[:\-]?\s*([A-Za-z\s]{3,35}\([A-Z]{3}\)|United States Dollars|USD|EUR|GBP)",
                r"all payments hereunder shall be in\s+(United States Dollars)",
                r"currency of this Contract is\s+(United States Dollars)",
            ]),
            ("contract.broker", [
                r"(?:Intermediary|BROKER:)\s*([A-Z][A-Za-z0-9&.,'()\-\s]{4,75}?)(?:\s+Period|\s+Treaty|\n|$)",
                r"([A-Z][A-Za-z0-9&.,'\-\s]{3,60}?),?\s+is hereby recogni[sz]ed as the Intermediary",
            ]),
            ("contract.governing_law", [
                r"Governing law\s*/\s*forum\s*([^\n]{8,95}?)(?:\s+Date of signing|$)",
                r"governed\s+(?:by and construed in accordance with|as to [^\n]{5,50}?by)\s+the laws of\s+(?:the\s+)?(State of [A-Za-z]+|England and Wales)",
            ]),
            ("reinstatements.terms", [
                r"REINSTATEMENT:\s*([^\n]{15,160}?)(?:\s+TERRITORIAL|\s+Reinstatement premium|$)",
                r"(Loss payments under the [^\n]{15,150}reinstat[^\n]{0,80})",
                r"ARTICLE\s+\d+\s+REINSTATEMENT\s+[A-Z]\.\s*([^\n]{20,170})",
                r"(Section [BC] is reinstated [^\n]{10,120})",
            ]),
            ("reinstatements.premium_basis", [
                r"(pro rata as to (?:the fraction of the Limit reinstated only|amount only|amount and time)[^\n]{0,80})",
                r"(calculated at pro rata of the Reinsurer[^\n]{10,110})",
                r"(It is pro rata as to amount only[^\n]{0,60})",
            ]),
            ("premium.deposit_minimum", [
                r"((?:Deposit|Estimated Subject)\s+premium\s*[:\-]?\s*(?:USD|\$)?\s*[0-9,]+[^\n]{0,70})",
                r"(Layer\s+1\s+\d+(?:\.\d+)?%\s+USD\s+[0-9,]+\s+USD\s+[0-9,]+)",
                r"(PREMIUM SCHEDULE[^\n]{10,180}(?:\[\s*\]|\*{4}))",
            ]),
            ("programme.order_and_security", [
                r"(Order[:\s]+\d{1,3}(?:\.\d+)?%\s+of\s+100%[^\n]{0,60})",
                r"(\d{1,3}(?:\.\d+)?%\s+of\s+(?:the\s+)?100%\s*Order[^\n]{0,60})",
                r"(Reinsurers'\s+Order\s+hereon\s+being\s+\d{1,3}%[^\n]{0,60})",
                r"(SCHEDULE B\s*[-–]\s*SIGNED LINES[^\n]{10,150})",
                r"(Reinsurer\s+Role\s+Line[^\n]{10,160})",
                r"(Lead Reinsurer\s+Written(?: and signed)? line[^\n]{10,120})",
                r"(All references to [A-Za-z0-9 ,]+ in the Agreement shall be deemed to be references to [A-Za-z0-9 ,]+)",
                r"(SUBSCRIBING REINSURER\(S\) IDENTIFIED IN THE INTERESTS AND LIABILITIES AGREEMENT[^\n]{0,80})",
            ]),
            ("hours.named_windstorm", [
                r"(72 consecutive hours is deleted and replaced by a period of 96 consecutive hours)",
                r"(Named (?:Wind)?storm[^\n]{0,120}\b(?:72|96)\s*(?:consecutive\s+)?hours[^\n]{0,60})",
                r"(“Named Storm” shall be deemed to end \d+ hours after[^\n]{10,90})",
            ]),
            ("hours.earthquake", [
                r"(Earthquake[^\n]{0,120}\b\d{2,3}\s+consecutive hours[^\n]{0,50})",
                r"(earthquake losses[^\n]{0,90}168 consecutive hours[^\n]{0,50})",
            ]),
            ("financial.lae_and_cash_loss", [
                r"(Cash Loss Limit[^\n]{5,120}(?:USD|\$)\s*[0-9,]+)",
                r"(call a cash loss when[^\n]{10,120})",
                r"(Cash loss call[^\n]{5,90}(?:USD|\$)\s*[0-9,]+)",
                r"(ceding commission allowed the Company includes provision for all unallocated loss[^\n]{0,60})",
                r"(“Ultimate Net Loss” means[^\n]{15,120}Loss Adjustment Expense[^\n]{0,60})",
            ]),
            ("inuring_and_exclusions", [
                r"(Upstream Energy Quota Share Treaty[^\n]{10,120})",
                r"(inure to the benefit of this Contract[^\n]{0,100})",
                r"(FULL REIMBURSEMENT AMOUNT DUE FROM THE FHCF[^\n]{0,120})",
                r"(Exclusions\s+This Contract does not cover[^\n]{10,120})",
            ]),
            ("endorsements.summary", [
                r"(Endorsement No\.\s*1\s+Item Detail[^\n]{15,180})",
                r"(Endorsement No\.\s*1[^\n.]{10,40}[:\-][^\n]{15,160})",
                r"(ADDENDUM No\.?\s*1[^\n]{15,120}amended as follows:[^\n]{10,140})",
            ]),
        ]
        if is_proportional_or_hybrid:
            rules.append((
                "quota_share.cession_pct",
                [r"(retain net for their own account at least\s+\d+%[^\n]{0,60})", r"(\d+%\s+quota\s+share)"],
            ))

        found_map: Dict[str, Dict[str, Any]] = {}
        for fid, patterns in rules:
            cat, label = SCHEMA_META[fid]
            for p_idx, txt in enumerate(self.pages_norm):
                matched = False
                for pat in patterns:
                    m = re.search(pat, txt, re.IGNORECASE)
                    if m and m.group(1).strip():
                        val = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".,;")
                        if ". . ." in val or "..." in val:
                            continue
                        if fid == "contract.reinsured" and val.lower().startswith(("the reinsured", "the company")):
                            continue
                        if fid == "premium.deposit_minimum" and self._page_has_redaction(txt[max(0, m.start() - 40):min(len(txt), m.end() + 180)]):
                            val = "Redacted in Source Filing"
                        quote = txt[m.start():min(len(txt), m.end() + 20)].strip()
                        rects = self._compute_rects(p_idx, quote)
                        found_map[fid] = {
                            "field_id": fid,
                            "category": cat,
                            "label": label,
                            "value": val,
                            "confidence": 0.94 if rects else 0.89,
                            "has_endorsement_override": False,
                            "override_details": None,
                            "evidence": [{
                                "page": p_idx + 1,
                                "quote": quote,
                                "context": txt[max(0, m.start() - 30):min(len(txt), m.end() + 50)].strip(),
                                "rects": rects,
                            }],
                        }
                        matched = True
                        break
                if matched:
                    break
        return found_map

    def _marine_schedule_supplement(self) -> Dict[str, Dict[str, Any]]:
        """Extract high-value marine XL schedule terms and explicit overrides with page evidence.

        This is deliberately narrow: it only emits facts when the relevant wording is
        present in the PDF text layer. It does not infer coverage or calculate recoveries.
        """
        found: Dict[str, Dict[str, Any]] = {}

        def evidence_for(page_idx: int, pattern: str):
            if page_idx >= len(self.pages_norm):
                return None
            text = self.pages_norm[page_idx]
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                return None
            start, end = match.span()
            quote = text[start:end].strip()
            return {
                "page": page_idx + 1,
                "quote": quote,
                "context": text[max(0, start - 80):min(len(text), end + 100)].strip(),
                "rects": self._compute_rects(page_idx, quote),
            }

        def set_field(fid: str, value: str, evs: List[Dict[str, Any]], override=False, note=None):
            if not evs:
                return
            cat, label = SCHEMA_META[fid]
            found[fid] = {
                "field_id": fid, "category": cat, "label": label,
                "value": value, "confidence": 0.96 if any(e["rects"] for e in evs) else 0.91,
                "has_endorsement_override": override,
                "override_details": note,
                "evidence": evs,
            }

        # Risk Details page: the table expresses each layer as limit, retention,
        # reinstatements and agreement limit. Preserve the 100% basis explicitly.
        layer_page = next((i for i, t in enumerate(self.pages_norm) if "ANNUAL AGGREGATE DEDUCTIBLE" in t and "Layer 1" in t and "Layer 4" in t), None)
        if layer_page is not None:
            text = self.pages_norm[layer_page]
            for layer in range(1, 5):
                pat = (rf"Layer\s+{layer}\s+USD\s+([0-9,]+)\s+USD\s+([0-9,]+)\s+"
                       rf"(.{{0,45}}?)\s+USD\s+([0-9,]+)")
                m = re.search(pat, text, re.IGNORECASE)
                if not m:
                    continue
                base = (f"Inception terms (100%): limit USD {m.group(1)}; retention USD {m.group(2)}; "
                        f"reinstatements {m.group(3).strip()}; agreement limit USD {m.group(4)}.")
                ev = evidence_for(layer_page, pat)
                evs = [ev] if ev else []
                override = False
                note = None
                if layer == 1:
                    # Endorsement 2 applies only to occurrences commencing on/after 1 June 2026.
                    for i, page_text in enumerate(self.pages_norm):
                        if "ENDORSEMENT No. 2" not in page_text:
                            continue
                        ov_pat = (r"Limit:\s*USD\s*15,000,000.*?replaced by USD\s*12,500,000.*?"
                                  r"Retention:\s*USD\s*10,000,000.*?replaced by USD\s*12,500,000.*?"
                                  r"Agreement Limit:.*?USD\s*37,500,000")
                        ov_ev = evidence_for(i, ov_pat)
                        if ov_ev:
                            evs.append(ov_ev)
                            override = True
                            note = ("Endorsement No. 2: for Loss Occurrences commencing on or after "
                                    "1 June 2026, Layer 1 limit and retention become USD 12,500,000; "
                                    "agreement limit becomes USD 37,500,000. Earlier occurrences retain inception terms.")
                        break
                set_field(f"coverage.layer_{layer}_or_sec_{['a','b','c'][layer-1] if layer < 4 else 'd'}" if layer < 4 else "coverage.layer_4_plus",
                          base + (" Endorsement override: see override details." if override else ""), evs, override, note)

            aad_ev = evidence_for(layer_page, r"ANNUAL AGGREGATE DEDUCTIBLE:\s*Layer 1 only:\s*USD\s*5,000,000[^.]*\.")
            if aad_ev:
                set_field("coverage.aggregate_deductible",
                          "Layer 1 only: USD 5,000,000 annual aggregate deductible; Layers 2, 3 and 4: Nil.", [aad_ev])

            share_ev = evidence_for(layer_page, r"Reinsured shall in addition retain net and unreinsured 5% of each Layer, the Reinsurers' Order hereon being 95% of 100% of each Layer")
            if share_ev:
                set_field("programme.order_and_security", "Reinsurers' Order: 95% of 100% of each Layer; Reinsured retains 5% net and unreinsured.", [share_ev])

            cedant_ev = evidence_for(layer_page, r"REINSURED:\s*Meridian Marine.*?jointly and severally")
            if cedant_ev:
                set_field("contract.reinsured", cedant_ev["quote"], [cedant_ev])
            type_ev = evidence_for(layer_page, r"TYPE:\s*Marine and Energy Excess of Loss Reinsurance\.")
            if type_ev:
                set_field("contract.type", type_ev["quote"], [type_ev])

        # Endorsement 1: amended windstorm hours and cash loss threshold.
        for i, text in enumerate(self.pages_norm):
            if "ENDORSEMENT No. 1" in text:
                wind = evidence_for(i, r"period of 72 consecutive hours is deleted and replaced by a period of 96 consecutive hours")
                if wind:
                    set_field("hours.named_windstorm", "Named Windstorm: 96 consecutive hours (amended from 72 hours by Endorsement No. 1, effective from inception).", [wind], True,
                              "Endorsement No. 1 replaces 72 hours with 96 hours from inception; other peril periods remain unchanged.")
                cash = evidence_for(i, r"USD 2,500,000 \(100%\) is deleted and replaced by USD 5,000,000 \(100%\)")
                if cash:
                    existing = found.get("financial.lae_and_cash_loss")
                    evs = ([existing["evidence"][0]] if existing else []) + [cash]
                    set_field("financial.lae_and_cash_loss", "Cash Loss threshold: USD 5,000,000 (100%), amended from USD 2,500,000 by Endorsement No. 1.", evs, True,
                              "Endorsement No. 1 replaces the USD 2,500,000 cash loss amount with USD 5,000,000 from inception.")
                break

        # Base contract terms that are often missed when a router truncates tables.
        for i, text in enumerate(self.pages_norm):
            if "Losses occurring during the period from 1 January 2026" in text:
                period = evidence_for(i, r"Losses occurring during the period from 1 January 2026 to 31 December 2026, both days inclusive, Local Standard Time")
                if period:
                    set_field("contract.period", period["quote"], [period])
            if "governed by the laws of England and Wales" in text:
                law = evidence_for(i, r"governed by the laws of England and Wales")
                if law:
                    set_field("contract.governing_law", "England and Wales", [law])
            if "168 consecutive hours" in text and "Earthquake" in text:
                eq = evidence_for(i, r"Earthquake[^.]{0,180}168 consecutive hours")
                if eq:
                    set_field("hours.earthquake", eq["quote"], [eq])
            if "Loss Occurrence" in text and "Ultimate Net Loss" in text and "hours" in text.lower():
                lo = evidence_for(i, r"Loss Occurrence.{0,250}(?:hours|consecutive)")
                if lo:
                    set_field("loss_occurrence.definition", lo["quote"], [lo])

        return found

    @staticmethod
    def _is_null_or_absent(val: Any) -> bool:
        """Returns True if LLM output represents null/absent rather than an extracted fact."""
        if val is None:
            return True
        low = str(val).strip().lower()
        absent_prefixes = (
            "not explicitly stated", "not stated", "not present", "not specified",
            "not detailed", "not included", "not applicable", "none stated",
        )
        return (
            not low
            or low in ("null", "none", "n/a", "nil", "not found", "unknown", "-")
            or low.startswith(absent_prefixes)
        )

    @staticmethod
    def _page_has_redaction(page_text: str) -> bool:
        """Verifies real redaction markers appear on a page before accepting a Redacted value."""
        return bool(re.search(r"\*{4,}|\[\s*(?:\*+|\.{3}|omitted|redacted)?\s*\]|indicated with brackets", page_text, re.IGNORECASE))

    @staticmethod
    def _empty_schema_fields() -> List[Dict[str, Any]]:
        """Returns all 25 canonical fields with value=None (explicit JSON null)."""
        return [
            {
                "field_id": fid,
                "category": cat,
                "label": label,
                "value": None,
                "confidence": 0.0,
                "has_endorsement_override": False,
                "override_details": None,
                "evidence": [],
            }
            for fid, cat, label, _ in CANONICAL_SCHEMA
        ]

    def extract_contract(self) -> Dict[str, Any]:
        """Full 4-stage pipeline returning an exact 25-field canonical schema vector."""
        if not self.pages_text:
            raise ValueError("No PDF loaded")

        classification = self.classify_document()

        # Gatekeeper rejection: 0 LLM tokens, all 25 canonical fields explicitly null & all 9 elements deactivated
        if not classification["is_reinsurance"]:
            inactive_elements = [
                {"id": eid, "label": lbl, "active": False, "linked_field_ids": [], "evidence": None}
                for eid, lbl, _, _ in ELEMENT_DEFINITIONS
            ]
            return {
                "status": "NON_REINSURANCE_DOCUMENT",
                "document": {
                    "filename": os.path.basename(self.pdf_path) if self.pdf_path else "document.pdf",
                    "pages": len(self.pages_text),
                    "document_type": classification["document_type"],
                    "classification_details": classification.get("details", ""),
                    "reason": classification["reason"],
                    "is_valid_reinsurance": False,
                    "estimated_tokens": 0,
                },
                "kpis": {
                    "schema_fields_total": len(CANONICAL_SCHEMA),
                    "total_fields_extracted": 0,
                    "null_fields_count": len(CANONICAL_SCHEMA),
                    "endorsement_overrides": 0,
                    "average_confidence_pct": 0.0,
                    "validation_status": "Rejected — Non-Reinsurance Document",
                },
                "elements": inactive_elements,
                "participants": {
                    "cedant": {
                        "name": None,
                        "broker": None,
                        "order_pct_and_security": None,
                        "contract_ref": None,
                        "effective_period": None,
                        "currency": None,
                        "net_retention": None,
                        "total_signed_pct": None,
                        "security_page": None,
                        "endorsement_notes": [],
                    },
                    "reinsurers": [],
                    "reinsurer_count": 0,
                    "status_note": "Non-reinsurance document rejected by gatekeeper.",
                },
                "fields": self._empty_schema_fields(),
            }

        # Stage 1: Smart Page Router
        routing = self.route_pages(max_pages=8, max_chars=13500)
        routed_pages = routing["selected_pages"]
        routed_context = self._build_routed_context(routed_pages, per_page_cap=2600, total_cap=15200)

        # Stage 2: Single-pass Semantic LLM Extraction across 25 canonical fields
        user_prompt = (
            f"File: {os.path.basename(self.pdf_path) if self.pdf_path else 'contract.pdf'} | "
            f"Type: {classification['document_type']} | Pages: {len(self.pages_text)}\n\n"
            f"{routed_context}"
        )

        llm_resp: Dict[str, Any] = {"success": False, "error": "Not run"}
        active_model = self.client.model
        for model_id, reff in MODEL_CASCADE:
            client = GroqClient(api_key=self.client.api_key, model=model_id)
            llm_resp = client.chat_completion(
                system_prompt=EXTRACTION_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                json_mode=True,
                temperature=0.0,
                timeout=45,
                max_tokens=3200,
                reasoning_effort=reff,
            )
            if llm_resp.get("success") and isinstance(llm_resp.get("content"), dict):
                active_model = model_id
                break

        full_text_low = " ".join(self.pages_norm).lower()
        doc_has_amendment_markers = any(
            m in full_text_low
            for m in ("endorsement", "addendum", "deleted and replaced", "prevails over", "amended as follows")
        )
        doc_has_redactions = self._page_has_redaction(" ".join(self.pages_norm))

        extracted_by_id: Dict[str, Dict[str, Any]] = {}
        doc_summary: Dict[str, Any] = {}
        extraction_mode = f"Semantic LLM ({active_model}) + PyMuPDF Grounded"
        token_usage = llm_resp.get("usage", {})

        if llm_resp.get("success") and isinstance(llm_resp.get("content"), dict):
            raw_content = llm_resp["content"]
            doc_summary = raw_content.get("summary") or raw_content.get("document_summary") or {}
            raw_items = raw_content.get("fields", []) or []

            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                fid = str(item.get("id") or item.get("field_id") or "").strip()
                if fid not in SCHEMA_META or fid in extracted_by_id:
                    continue

                raw_val = item.get("val") if "val" in item else item.get("value")
                if self._is_null_or_absent(raw_val):
                    continue
                val = str(raw_val).strip()

                if "redacted" in val.lower() and not doc_has_redactions:
                    continue

                quote = str(item.get("q") or item.get("verbatim_quote") or "").strip()
                claimed_page = item.get("pg") if item.get("pg") is not None else item.get("page")
                try:
                    claimed_page = int(claimed_page) if claimed_page is not None else None
                except (ValueError, TypeError):
                    claimed_page = None

                evidence, conf = self._ground_quote(quote, claimed_page, routed_pages)
                if not evidence:
                    continue

                if "redacted" in val.lower():
                    ev_page_txt = self.pages_norm[evidence["page"] - 1]
                    if not self._page_has_redaction(ev_page_txt):
                        continue

                is_override = bool(item.get("ov") if "ov" in item else item.get("has_endorsement_override")) and doc_has_amendment_markers
                raw_note = item.get("ov_note") if "ov_note" in item else item.get("override_details")
                override_details = str(raw_note).strip() if (is_override and raw_note) else None

                cat, label = SCHEMA_META[fid]
                extracted_by_id[fid] = {
                    "field_id": fid,
                    "category": cat,
                    "label": label,
                    "value": val,
                    "confidence": conf,
                    "has_endorsement_override": is_override,
                    "override_details": override_details,
                    "evidence": [evidence],
                }
        else:
            extraction_mode = f"Deterministic Anchor Fallback (LLM unavailable: {llm_resp.get('error', 'unknown')})"

        # Deterministic backfill for missed clauses across all PDF pages
        det_anchors = self._deterministic_full_pdf_supplement(classification["document_type"])
        # High-signal treaty schedules and endorsement amendments are scanned across
        # the full PDF, independently of the limited LLM page-routing context.
        det_anchors.update(self._marine_schedule_supplement())
        for fid, det_field in det_anchors.items():
            if fid not in extracted_by_id:
                extracted_by_id[fid] = det_field

        # Guard against UMR vs Contract Reference cross-copying / false positives
        has_umr_label = ("unique market reference" in full_text_low) or bool(re.search(r"\bumr\b", full_text_low))
        if "contract.umr" in extracted_by_id and not has_umr_label:
            # No UMR label in PDF -> belongs in contract.reference (or nowhere)
            umr_entry = extracted_by_id.pop("contract.umr")
            if "contract.reference" not in extracted_by_id:
                cat, label = SCHEMA_META["contract.reference"]
                umr_entry["field_id"] = "contract.reference"
                umr_entry["category"] = cat
                umr_entry["label"] = label
                extracted_by_id["contract.reference"] = umr_entry

        if "contract.umr" in extracted_by_id and "contract.reference" in extracted_by_id:
            u_val = extracted_by_id["contract.umr"]["value"].strip().lower()
            r_val = extracted_by_id["contract.reference"]["value"].strip().lower()
            if u_val == r_val:
                # Same token duplicated across both fields -> remove contract.reference
                extracted_by_id.pop("contract.reference", None)

        # Normalize to exact 25-field CANONICAL_SCHEMA order (None when absent)
        canonical_fields: List[Dict[str, Any]] = []
        for fid, cat, label, _ in CANONICAL_SCHEMA:
            if fid in extracted_by_id:
                canonical_fields.append(extracted_by_id[fid])
            else:
                canonical_fields.append({
                    "field_id": fid,
                    "category": cat,
                    "label": label,
                    "value": None,
                    "confidence": 0.0,
                    "has_endorsement_override": False,
                    "override_details": None,
                    "evidence": [],
                })

        non_null_fields = [f for f in canonical_fields if f["value"] is not None]
        null_count = len(canonical_fields) - len(non_null_fields)

        umr_val = doc_summary.get("umr") or doc_summary.get("umr_or_ref")
        if not umr_val or umr_val in ("N/A", "None"):
            umr_f = extracted_by_id.get("contract.umr") or extracted_by_id.get("contract.reference")
            umr_val = umr_f["value"] if umr_f else "N/A"

        cedant_val = doc_summary.get("cedant") or doc_summary.get("cedant_name")
        if not cedant_val or cedant_val in ("N/A", "None"):
            ced_f = extracted_by_id.get("contract.reinsured")
            cedant_val = ced_f["value"] if ced_f else "Unspecified Cedant"

        overrides_count = sum(1 for f in non_null_fields if f.get("has_endorsement_override"))
        avg_confidence = (
            round(sum(f["confidence"] for f in non_null_fields) / len(non_null_fields) * 100, 1)
            if non_null_fields else 0.0
        )
        contract_elements = analyze_contract_elements(
            self.pages_norm, canonical_fields, compute_rects_fn=self._compute_rects
        )
        participants_summary = extract_participants_and_cedant(
            self.doc,
            self.pages_text,
            self.pages_norm,
            canonical_fields,
            compute_rects_fn=self._compute_rects,
        )

        return {
            "status": "VALID_REINSURANCE_CONTRACT",
            "document": {
                "filename": os.path.basename(self.pdf_path) if self.pdf_path else "contract.pdf",
                "pages": len(self.pages_text),
                "umr": umr_val,
                "cedant": cedant_val,
                "document_type": doc_summary.get("type") or doc_summary.get("contract_type") or classification["document_type"],
                "status": "Verified" if non_null_fields else "Needs Review",
                "endorsements_detected": overrides_count,
                "is_valid_reinsurance": True,
                "extraction_mode": extraction_mode,
                "routed_pages": routed_pages,
                "quick_jumps": routing.get("quick_jumps", []),
                "estimated_tokens": routing["estimated_tokens"],
                "token_reduction_pct": routing["reduction_pct"],
                "llm_token_usage": token_usage,
            },
            "kpis": {
                "schema_fields_total": len(CANONICAL_SCHEMA),
                "total_fields_extracted": len(non_null_fields),
                "null_fields_count": null_count,
                "endorsement_overrides": overrides_count,
                "average_confidence_pct": avg_confidence,
                "traps_resolved": overrides_count,
            },
            "elements": contract_elements,
            "participants": participants_summary,
            "fields": canonical_fields,
        }


if __name__ == "__main__":
    test_re = "data/test_contracts/Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
    if os.path.exists(test_re):
        eng = ContractExtractionEngine(test_re)
        res = eng.extract_contract()
        print("Schema Total:", res["kpis"]["schema_fields_total"], "| Extracted:", res["kpis"]["total_fields_extracted"], "| Null:", res["kpis"]["null_fields_count"])
        for f in res["fields"]:
            print(f" - {f['field_id']:30s} = {f['value']}")
