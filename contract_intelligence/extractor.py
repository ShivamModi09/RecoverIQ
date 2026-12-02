"""
RecoverIQ Contract Intelligence Engine (Phase 2 — Generalized Semantic Extractor)
Universal Reinsurance Treaty & MRC Slip Extractor with:
  1. Zero-token Structural Gatekeeper & Smart Page Router
  2. Single-pass Groq Semantic Extraction (Zero template lock-in or hardcoded values)
  3. Deterministic PyMuPDF Citation Grounder & Bounding-Box Verifier
"""

import os
import re
from typing import Dict, Any, List, Optional, Tuple
import fitz  # PyMuPDF

from contract_intelligence.router import DocumentGatekeeper, SmartPageRouter
from src.agents.groq_client import GroqClient


EXTRACTION_SYSTEM_PROMPT = """You are a senior reinsurance contract analyst.
Extract all substantive commercial, financial, and legal terms explicitly present in the provided pages.

RULES:
1. ZERO ASSUMPTIONS: Extract ONLY terms explicitly written in THESE pages. Never invent defaults or missing fields.
2. REDACTIONS: ONLY set `"val": "Redacted in Source Filing"` if a clause explicitly masks a number/name with `[***]`, `[omitted]`, `[...]`, or `****`. NEVER mark missing clauses or Table of Contents dot-leaders (`. . .`) as redacted.
3. VERBATIM QUOTE: `"q"` MUST be an exact 20-75 char substring from page `"pg"` for PDF highlighting.
4. DYNAMIC STRUCTURE: Emit ONLY the layers, sections (Section A/B/C), or quota share terms actually present. Never skip an intermediate layer (e.g. emit Layer 1, Layer 2, AND Layer 3 if all 3 exist).
5. OVERRIDES: When an Endorsement or Addendum amends a base term (e.g. changing retention, limit, or hours), put the active change in `"val"` (e.g. `"USD 10,000,000 -> USD 12,500,000 (Endt 2)"`), set `"pg"` & `"q"` to the Endorsement clause, set `"ov": true`, and explain in `"ov_note"`.
6. IDENTIFICATION COMPLETENESS: Always extract UMR/Reference, Cedant, Broker/Intermediary, Period/Effective Date, and Currency when stated on Cover/Page 1.

Return strictly valid JSON:
{
  "summary": {"umr": "ref/UMR or N/A", "cedant": "short name", "type": "contract type"},
  "fields": [
    {
      "id": "dot.id",
      "cat": "Identification | Coverage & Layers | Reinstatements & Premium | Participation & Security | Event & Hours Clauses | Financial & Loss Rules | Inuring & Exclusions | Endorsements & Overrides",
      "lbl": "Human Label",
      "val": "Concise extracted value",
      "pg": 1,
      "q": "exact 20-75 char quote from pg",
      "ov": false,
      "ov_note": null
    }
  ]
}

Use standard ids where applicable: contract.umr, contract.reference, contract.reinsured, contract.type, contract.period, contract.currency, contract.broker, contract.governing_law, contract.territory, layer_1.retention, layer_1.limit, layer_1.agreement_limit, layer_1.reinstatements, layer_2.retention, layer_2.limit, section_a.programme, section_b.programme, section_c.programme, quota_share.cession_pct, quota_share.ceding_commission, deductibles.aad, limits.sublimit, premium.deposit, reinstatements.premium_basis, programme.order, participation.reinsurer_count, participation.security_change, hours.named_windstorm, hours.earthquake, hours.clause, loss_occurrence.definition, expenses.lae_treatment, claims.cash_loss_threshold, claims.notice_of_loss, inuring.list, inuring.disregarded, exclusions.cyber_cl380, exclusions.key_list.
Aim for 12-25 fields on treaties (5-12 on short addendums). Return ONLY valid JSON."""


MODEL_CASCADE: List[Tuple[str, str]] = [
    ("qwen/qwen3.8-27b", "none"),
    ("openai/gpt-oss-120b", "low"),
    ("openai/gpt-oss-20b", "low"),
]


class ContractExtractionEngine:
    """Universal Reinsurance Contract Intelligence Engine."""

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

    def route_pages(self, max_pages: int = 8, max_chars: int = 12500) -> Dict[str, Any]:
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

        # Distribute budget cleanly: give non-priority pages >=1,450 chars, priority pages up to 3,200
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
        """Normalizes punctuation spacing and dashes for reliable substring grounding."""
        s = re.sub(r"\s+", " ", text or "").strip()
        s = s.replace("–", "-").replace("—", "-").replace("“", '"').replace("”", '"').replace("’", "'")
        return s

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
        # Also try middle slices and shorter 3-word spans if quote wraps across lines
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
        """
        Deterministically verifies an LLM-supplied quote against actual PDF pages.
        Returns (evidence_dict, grounded_confidence) or (None, 0.0) if unverifiable.
        """
        if not quote or len(quote.strip()) < 6:
            return None, 0.0

        clean_quote = self._clean_text_for_match(quote).strip('"\'')
        total_pages = len(self.pages_norm)

        # Build prioritized page check list: claimed -> adjacent -> routed -> rest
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

        # 1. Exact normalized substring pass
        q_low = clean_quote.lower()
        for p_idx in search_order:
            norm_page = self._clean_text_for_match(self.pages_norm[p_idx])
            pos = norm_page.lower().find(q_low)
            if pos != -1:
                actual_quote = norm_page[pos:pos + len(clean_quote)]
                ctx_start = max(0, pos - 40)
                ctx_end = min(len(norm_page), pos + len(clean_quote) + 60)
                rects = self._compute_rects(p_idx, actual_quote)
                conf = 0.98 if rects else 0.94
                return {
                    "page": p_idx + 1,
                    "quote": actual_quote,
                    "context": norm_page[ctx_start:ctx_end].strip(),
                    "rects": rects,
                }, conf

        # 2. Sliding n-word anchor pass (handles line-wrap hyphens or LLM ellipsis)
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
                        conf = 0.92 if rects else 0.87
                        return {
                            "page": p_idx + 1,
                            "quote": actual_quote,
                            "context": norm_page[ctx_start:ctx_end].strip(),
                            "rects": rects,
                        }, conf

        return None, 0.0

    def _generic_fallback_extract(self, routed_pages: List[int]) -> List[Dict[str, Any]]:
        """
        Zero-hardcode deterministic regex fallback when LLM API is offline.
        Extracts only values dynamically captured via regex groups (never hardcoded defaults).
        """
        generic_rules = [
            ("contract.umr", "Identification", "Unique Market Reference (UMR)", [
                r"(?:Unique Market Reference(?:\s*\(UMR\))?|UMR)\s*[:\-]?\s*([A-Z0-9]{6,20})"
            ]),
            ("contract.reference", "Identification", "Contract Reference", [
                r"Contract reference\s*[:\-]?\s*([A-Z0-9/\-]{4,30})"
            ]),
            ("contract.reinsured", "Identification", "Reinsured / Cedent", [
                r"(?:issued to|Company \(Cedent\)|REINSURED:)\s*([A-Z][A-Za-z0-9&.,'()\-\s]{4,80}?)(?:\s+by\b|\s+Intermediary|\s+Period|\n|$)"
            ]),
            ("contract.broker", "Identification", "Intermediary / Broker", [
                r"(?:Intermediary|BROKER:)\s*([A-Z][A-Za-z0-9&.,'()\-\s]{4,75}?)(?:\s+Period|\s+Treaty|\n|$)"
            ]),
            ("contract.period", "Identification", "Policy Period of Cover", [
                r"Period\s*[:\-]?\s*((?:From\s+)?0?0:01[^\n]{10,95}|Losses occurring during[^\n]{10,95})"
            ]),
            ("contract.effective_date", "Identification", "Effective Date", [
                r"Effective(?:\s+Date)?[,:\s]+(?:12:01\s+[AP]\.?M\.?[^0-9A-Za-z]{1,30}\bon\s+)?([A-Z][a-z]+\s+\d{1,2},\s+\d{4})"
            ]),
            ("contract.currency", "Identification", "Contract Currency", [
                r"Currency\s*[:\-]?\s*([A-Za-z\s]{3,35}\([A-Z]{3}\)|United States Dollars|USD|EUR|GBP)"
            ]),
        ]

        results = []
        pages_to_scan = routed_pages if routed_pages else list(range(1, min(6, len(self.pages_norm) + 1)))
        for fid, cat, label, patterns in generic_rules:
            for p_num in pages_to_scan:
                txt = self.pages_norm[p_num - 1]
                matched = False
                for pat in patterns:
                    m = re.search(pat, txt, re.IGNORECASE)
                    if m and m.group(1).strip():
                        val = m.group(1).strip()
                        quote = txt[m.start():min(len(txt), m.end() + 20)].strip()
                        rects = self._compute_rects(p_num - 1, quote)
                        results.append({
                            "field_id": fid,
                            "category": cat,
                            "label": label,
                            "value": val,
                            "confidence": 0.90 if rects else 0.85,
                            "has_endorsement_override": False,
                            "override_details": None,
                            "evidence": [{
                                "page": p_num,
                                "quote": quote,
                                "context": txt[max(0, m.start() - 30):min(len(txt), m.end() + 50)].strip(),
                                "rects": rects,
                            }],
                        })
                        matched = True
                        break
                if matched:
                    break
        return results

    @staticmethod
    def _is_absent_placeholder(val: str) -> bool:
        """Filters out unhelpful 'not stated' filler items while keeping legitimate redactions."""
        low = val.strip().lower()
        absent_prefixes = (
            "not explicitly stated", "not stated", "not present", "not specified",
            "not detailed", "not included", "not applicable", "none stated",
        )
        return low in ("n/a", "none", "null", "not found", "unknown") or low.startswith(absent_prefixes)

    @staticmethod
    def _page_has_redaction(page_text: str) -> bool:
        """Verifies real redaction markers appear on a page before accepting a Redacted value."""
        return bool(re.search(r"\*{4,}|\[\s*(?:\*+|\.{3}|omitted|redacted)?\s*\]|indicated with brackets", page_text, re.IGNORECASE))

    def extract_contract(self) -> Dict[str, Any]:
        """Full 4-stage pipeline: Classify -> Route Pages -> Semantic LLM Extract -> Ground Citations."""
        if not self.pages_text:
            raise ValueError("No PDF loaded")

        classification = self.classify_document()

        # Gatekeeper rejection: 0 LLM tokens, 0 fake fields
        if not classification["is_reinsurance"]:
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
                    "total_fields_extracted": 0,
                    "endorsement_overrides": 0,
                    "average_confidence_pct": 0.0,
                    "validation_status": "Rejected — Non-Reinsurance Document",
                },
                "fields": [],
            }

        # Stage 1: Smart Page Router (capped at 8 pages / 13.5k chars so each selected page stays intact)
        routing = self.route_pages(max_pages=8, max_chars=13500)
        routed_pages = routing["selected_pages"]
        routed_context = self._build_routed_context(routed_pages, per_page_cap=2600, total_cap=15200)

        # Stage 2: Single-pass Semantic LLM Extraction with Model Cascade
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
                timeout=40,
                max_tokens=3000,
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

        grounded_fields: List[Dict[str, Any]] = []
        doc_summary: Dict[str, Any] = {}
        extraction_mode = f"Semantic LLM ({active_model}) + PyMuPDF Grounded"
        token_usage = llm_resp.get("usage", {})

        if llm_resp.get("success") and isinstance(llm_resp.get("content"), dict):
            raw_content = llm_resp["content"]
            doc_summary = raw_content.get("summary") or raw_content.get("document_summary") or {}
            raw_items = raw_content.get("fields", []) or []

            seen_ids = set()
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                fid = str(item.get("id") or item.get("field_id") or "").strip() or f"clause.{len(grounded_fields) + 1}"
                if fid in seen_ids:
                    continue
                val = str(item.get("val") if item.get("val") is not None else item.get("value", "")).strip()
                if not val or self._is_absent_placeholder(val):
                    continue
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
                    # Reject ungrounded hallucinations cleanly
                    continue

                if "redacted" in val.lower():
                    ev_page_txt = self.pages_norm[evidence["page"] - 1]
                    if not self._page_has_redaction(ev_page_txt):
                        continue

                is_override = bool(item.get("ov") if item.get("ov") is not None else item.get("has_endorsement_override")) and doc_has_amendment_markers
                raw_note = item.get("ov_note") if item.get("ov_note") is not None else item.get("override_details")
                override_details = str(raw_note).strip() if (is_override and raw_note) else None

                seen_ids.add(fid)
                grounded_fields.append({
                    "field_id": fid,
                    "category": str(item.get("cat") or item.get("category") or "General").strip(),
                    "label": str(item.get("lbl") or item.get("label") or fid).strip(),
                    "value": val,
                    "confidence": conf,
                    "has_endorsement_override": is_override,
                    "override_details": override_details,
                    "evidence": [evidence],
                })

            # Backfill deterministic Cover/Header anchors if omitted by LLM pass
            existing_blobs = " ".join(f"{f['field_id']} {f['label']}".lower() for f in grounded_fields)
            for det_f in self._generic_fallback_extract(routed_pages):
                dfid = det_f["field_id"]
                if dfid in seen_ids:
                    continue
                if dfid == "contract.broker" and ("broker" in existing_blobs or "intermediary" in existing_blobs):
                    continue
                if dfid == "contract.effective_date" and "effective" in existing_blobs:
                    continue
                if dfid == "contract.reinsured" and ("reinsured" in existing_blobs or "cedant" in existing_blobs):
                    continue
                seen_ids.add(dfid)
                grounded_fields.insert(0, det_f)
        else:
            extraction_mode = f"Generic Regex Fallback (LLM unavailable: {llm_resp.get('error', 'unknown')})"
            grounded_fields = self._generic_fallback_extract(routed_pages)

        # Derive clean header metadata dynamically from extracted fields
        umr_val = doc_summary.get("umr") or doc_summary.get("umr_or_ref")
        if not umr_val or umr_val in ("N/A", "None"):
            umr_field = next((f for f in grounded_fields if f["field_id"] in ("contract.umr", "contract.reference")), None)
            umr_val = umr_field["value"] if umr_field else "N/A"

        cedant_val = doc_summary.get("cedant") or doc_summary.get("cedant_name")
        if not cedant_val or cedant_val in ("N/A", "None"):
            ced_field = next((f for f in grounded_fields if f["field_id"] == "contract.reinsured"), None)
            cedant_val = ced_field["value"] if ced_field else "Unspecified Cedant"

        overrides_count = sum(1 for f in grounded_fields if f.get("has_endorsement_override"))
        avg_confidence = (
            round(sum(f["confidence"] for f in grounded_fields) / len(grounded_fields) * 100, 1)
            if grounded_fields else 0.0
        )

        return {
            "status": "VALID_REINSURANCE_CONTRACT",
            "document": {
                "filename": os.path.basename(self.pdf_path) if self.pdf_path else "contract.pdf",
                "pages": len(self.pages_text),
                "umr": umr_val,
                "cedant": cedant_val,
                "document_type": doc_summary.get("type") or doc_summary.get("contract_type") or classification["document_type"],
                "status": "Verified" if grounded_fields else "Needs Review",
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
                "total_fields_extracted": len(grounded_fields),
                "endorsement_overrides": overrides_count,
                "average_confidence_pct": avg_confidence,
                "traps_resolved": overrides_count,
            },
            "fields": grounded_fields,
        }


if __name__ == "__main__":
    test_re = "data/test_contracts/Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
    if os.path.exists(test_re):
        eng = ContractExtractionEngine(test_re)
        res = eng.extract_contract()
        print("Status:", res["status"])
        print("Document:", res["document"])
        print("KPIs:", res["kpis"])
        for f in res["fields"][:8]:
            ev = f["evidence"][0]
            print(f" - [{f['category']}] {f['label']}: {f['value']} (p.{ev['page']}, rects={len(ev['rects'])})")
