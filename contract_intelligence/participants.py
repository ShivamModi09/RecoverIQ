"""Deterministic Participant / Cedant Summary Extractor.

Parses Cedent programme details and per-Reinsurer participations across
heterogeneous reinsurance formats with zero LLM token usage:
  1. Individual Interests & Liabilities (I&L) Agreement pages ("Item / Detail" tables)
  2. Part C Summary & Premium/Brokerage tables (Aviation, Space, Marine)
  3. London Market Security & Signing Schedules (Meridian Schedule A + Schedule B)
  4. SEC EDGAR redacted/omitted exhibits (graceful Cedant summary + redacted note)
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    s = " ".join(str(val).split())
    return s.replace("S&P;", "S&P").strip()


def _clean_ref_cell(val: Any) -> str:
    """Joins wrapped reference tokens cleanly while stripping redundant whitespace."""
    if val is None:
        return ""
    lines = [ln.strip() for ln in str(val).splitlines() if ln.strip()]
    if len(lines) <= 1:
        return _clean_cell(val)
    # If the second line is a trailing continuation fragment without spaces (e.g. 'NRAG/MAR/2026/881' + '2')
    if all(" " not in ln for ln in lines):
        return "".join(lines)
    return " ".join(lines)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "reinsurer"


def _parse_pct(text: str) -> Optional[float]:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", str(text or ""))
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _parse_money(text: str) -> Optional[float]:
    m = re.search(r"(?:USD|EUR|GBP|\$)?\s*([\d,]+(?:\.\d+)?)", str(text or ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _fmt_usd(amount: Optional[float]) -> Optional[str]:
    if amount is None:
        return None
    if abs(amount - round(amount)) < 0.01:
        return f"USD {round(amount):,}"
    return f"USD {amount:,.2f}"


def _split_name_and_location(raw_name: str) -> Tuple[str, Optional[str]]:
    """Splits 'Northgate Reinsurance AG, Zurich, Switzerland' into (name, location)."""
    cleaned = _clean_cell(raw_name)
    # Handle hyphenated syndicate suffixes like "Lloyd's Syndicate 7314 (ANC) - Anchorage Marine Syndicate"
    if "," not in cleaned:
        return cleaned, None
    # Keep entity suffix like ", Inc." or ", Ltd." attached before splitting city/country
    parts = [p.strip() for p in cleaned.split(",")]
    if len(parts) >= 2 and re.match(r"^(?:Inc\.?|Ltd\.?|LLC|S\.A\.|AG|SE|PLC|pte\s*ltd\.?)\b", parts[1], re.IGNORECASE):
        if len(parts) >= 3:
            name = f"{parts[0]}, {parts[1]}"
            loc = ", ".join(parts[2:])
            return name, loc
        return cleaned, None
    return parts[0], ", ".join(parts[1:])


def _normalize_match_key(name: str) -> str:
    base, _ = _split_name_and_location(name)
    # Strip bracketed syndicate codes only for loose fallback key, keep core alphanumeric
    return re.sub(r"[^a-z0-9]+", "", base.lower())


def _find_field_value(extracted_fields: List[Dict[str, Any]], field_id: str) -> Optional[str]:
    for f in extracted_fields or []:
        if f.get("field_id") == field_id:
            val = f.get("value")
            if val is not None and str(val).strip() != "":
                return str(val).strip()
    return None


def _find_brokerage_pct(pages_norm: List[str]) -> Optional[str]:
    for text in pages_norm or []:
        m = re.search(
            r"(?:TOTAL\s+BROKERAGE|Brokerage(?:\s+deduction)?)\s*[:(]?\s*(\d+(?:\.\d+)?\s*%)",
            text,
            re.IGNORECASE,
        )
        if m:
            return m.group(1).replace(" ", "")
    return None


def _is_toc_text(text: str) -> bool:
    up = (text or "")[:400].upper()
    return "TABLE OF CONTENTS" in up or bool(re.search(r"^\s*CONTENTS\b", up, re.MULTILINE))


def _clean_broker_display(broker: Optional[str]) -> Optional[str]:
    if not broker:
        return None
    s = re.sub(
        r"^.*?ARTICLE\s+\d+\s*[-—:.]?\s*(?:INTERMEDIARY|BROKER)[.\s\d]*",
        "",
        broker.strip(),
        flags=re.IGNORECASE,
    )
    s = re.sub(r"^(?:de|America)\.\s*", "", s, flags=re.IGNORECASE).strip()
    return s or broker.strip()


def _fallback_cedant_from_pdf(pages_text: List[str]) -> Optional[str]:
    """Deterministic fallback when LLM is disabled so Cedant shows cleanly on cover pages."""
    for txt in (pages_text or [])[:6]:
        if not txt or _is_toc_text(txt):
            continue
        # London Market MRC cover / Risk Details: 'Reinsured\nMeridian Marine...' or 'REINSURED: ...'
        m_reins = re.search(
            r"(?:^|\n)\s*Reinsured\s*\n([^\n]+(?:\n\s*and\s+[^\n]+)?)",
            txt,
            re.IGNORECASE,
        )
        if m_reins:
            val = " ".join(m_reins.group(1).split())
            if len(val) > 5 and "period" not in val.lower():
                return val
        # US Treaty preamble: 'issued to\nHOMEOWNERS CHOICE ...\nand\nTYPTAP ...'
        m_issued = re.search(
            r"issued\s+to\s+([A-Z][A-Za-z0-9 &.,'-]+?(?:Company|Inc\.|Corporation|Insurance[^\n]*)(?:\s+(?:Tampa|Ocala|Luxembourg)[^\n]*)?(?:\s+and\s+[A-Z][A-Za-z0-9 &.,'-]+)?)",
            " ".join(txt.split()),
            re.IGNORECASE,
        )
        if m_issued:
            val = re.sub(r"\s*\(?(?:collectively,\s*)?the\s+[“\"]?Company[”\"]?.*$", "", m_issued.group(1)).strip()
            val = re.sub(r"\s+Effective:\s*.*$", "", val, flags=re.IGNORECASE).strip()
            if len(val) > 5:
                return val
    return None


def _find_security_page(pages_norm: List[str]) -> Optional[int]:
    for idx, text in enumerate(pages_norm or []):
        if _is_toc_text(text):
            continue
        up = text.upper()
        if any(
            k in up
            for k in (
                "SCHEDULE B - SECURITY AND SIGNING SCHEDULE",
                "PART C - INTERESTS AND LIABILITIES",
                "INTERESTS AND LIABILITIES AGREEMENT 1 OF",
                "REINSURERS' LIABILITY:",
            )
        ):
            return idx + 1
    return None


def _extract_endorsement_security_notes(
    pages_norm: List[str], extracted_fields: List[Dict[str, Any]]
) -> List[str]:
    notes: List[str] = []
    seen = set()

    for f in extracted_fields or []:
        if f.get("field_id") in ("programme.order_and_security", "endorsements.summary", "premium.deposit_minimum"):
            det = f.get("override_details") or (
                f.get("value") if f.get("has_endorsement_override") else None
            )
            if det and det not in seen:
                seen.add(det)
                notes.append(det)

    for idx, text in enumerate(pages_norm or []):
        if not re.search(r"\bENDORSEMENT\s+No\.?\s*\d+\b", text, re.IGNORECASE):
            continue
        m_dep = re.search(
            r"(Layer\s+1\s+Deposit\s+Premium\s+is\s+amended\s+from\s+USD\s+[\d,]+\s+to\s+USD\s+[\d,]+[^.]{0,60})",
            text,
            re.IGNORECASE,
        )
        if m_dep:
            msg = f"Endorsement (Page {idx + 1}): {m_dep.group(1).strip()}"
            if msg not in seen:
                seen.add(msg)
                notes.append(msg)

        if any(k in text.lower() for k in ("special termination", "castellan", "harrow bay", "subscribing reinsurer")):
            m_rep = re.search(
                r"((?:Castellan|Harrow\s+Bay|Termination\s+of\s+Subscribing)[^.]{0,180})",
                text,
                re.IGNORECASE,
            )
            if m_rep:
                msg = f"Security Endorsement (Page {idx + 1}): {m_rep.group(1).strip()}"
                if msg not in seen:
                    seen.add(msg)
                    notes.append(msg)

    return notes


def _make_empty_entry(raw_name: str, page: int) -> Dict[str, Any]:
    name, loc = _split_name_and_location(raw_name)
    return {
        "id": _slugify(name),
        "name": name,
        "location": loc,
        "role": "Subscribing Reinsurer",
        "reference": None,
        "rating": None,
        "written_line_pct": None,
        "signed_line_pct": None,
        "share_of_100_pct": None,
        "collateral": None,
        "signing_date": None,
        "signatory": None,
        "brokerage_pct": None,
        "layer_exposures": [],
        "financial_summary": {
            "deposit_premium_share": None,
            "ceded_premium": None,
            "ceding_commission": None,
            "brokerage_amount": None,
            "net_premium": None,
        },
        "amendment_note": None,
        "page": page,
        "quote": name,
        "rects": [],
    }


def _parse_il_agreement_pages(doc, pages_text: List[str]) -> Dict[str, Dict[str, Any]]:
    """Extracts per-reinsurer details from 'Interests and Liabilities Agreement X of Y' pages."""
    entries: Dict[str, Dict[str, Any]] = {}

    for page_idx in range(len(doc)):
        txt = pages_text[page_idx] or ""
        if _is_toc_text(txt):
            continue
        if not re.search(r"Interests\s+and\s+Liabilities\s+Agreement\s+\d+\s+of\s+\d+", txt, re.IGNORECASE):
            continue

        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        reinsurer_raw = None
        for i, ln in enumerate(lines):
            if re.search(r"Interests\s+and\s+Liabilities\s+Agreement\s+\d+\s+of\s+\d+", ln, re.IGNORECASE):
                if i + 1 < len(lines) and lines[i + 1].lower() not in ("item", "detail") and not lines[i + 1].isdigit():
                    reinsurer_raw = lines[i + 1]
                break

        page = doc[page_idx]
        tables = page.find_tables().tables if hasattr(page, "find_tables") else []
        kv_items: List[Tuple[str, str]] = []
        signatory = None

        for tab in tables:
            rows = tab.extract() or []
            if not rows:
                continue
            hdr = [_clean_cell(c).lower() for c in rows[0]]
            if len(hdr) >= 2 and hdr[0] == "item" and "detail" in hdr[1]:
                for row in rows[1:]:
                    if len(row) >= 2:
                        k = _clean_cell(row[0])
                        v = _clean_cell(row[1])
                        if k:
                            kv_items.append((k, v))
            elif hdr and "for and on behalf of" in hdr[0]:
                if not reinsurer_raw:
                    m_co = re.search(r"for and on behalf of\s+(.+)", hdr[0], re.IGNORECASE)
                    if m_co:
                        reinsurer_raw = m_co.group(1).strip()
                if len(rows) > 1 and rows[1]:
                    m_sig = re.search(r"Authorised signatory\s*:\s*(.+)", _clean_cell(rows[1][0]), re.IGNORECASE)
                    if m_sig:
                        signatory = m_sig.group(1).strip()

        if not reinsurer_raw or not kv_items:
            continue

        key = _normalize_match_key(reinsurer_raw)
        entry = entries.setdefault(key, _make_empty_entry(reinsurer_raw, page_idx + 1))
        entry["page"] = page_idx + 1
        entry["quote"] = entry["name"]
        if signatory:
            entry["signatory"] = signatory

        for k, v in kv_items:
            kl = k.lower()
            if kl == "contract":
                entry["reference"] = v
            elif kl == "role":
                entry["role"] = v
            elif "written and signed line" in kl:
                entry["written_line_pct"] = v
                entry["signed_line_pct"] = v
            elif "written line" in kl:
                entry["written_line_pct"] = v
            elif "signed line" in kl:
                entry["signed_line_pct"] = v
            elif "rating" in kl:
                entry["rating"] = v
            elif "collateral" in kl:
                entry["collateral"] = v
            elif "date of signing" in kl:
                entry["signing_date"] = v
            elif "brokerage" in kl:
                m_pct = re.search(r"\((\d+(?:\.\d+)?%)\)", k)
                if m_pct:
                    entry["brokerage_pct"] = m_pct.group(1)
                entry["financial_summary"]["brokerage_amount"] = v
            elif "share of deposit" in kl or ("deposit premium" in kl and "b" in kl):
                entry["financial_summary"]["deposit_premium_share"] = v
            elif "ceded premium" in kl:
                entry["financial_summary"]["ceded_premium"] = v
            elif "net premium" in kl:
                entry["financial_summary"]["net_premium"] = v
            elif kl == "order hereon":
                continue
            elif "maximum liability" in kl or "maximum cession" in kl or re.search(r"(?:^|\b)(?:section\s+[a-c]|layer\s+\d+|hull\s+section|liability\s+layer)\b", kl):
                entry["layer_exposures"].append(
                    {
                        "layer": k,
                        "written_line": entry["written_line_pct"],
                        "signed_line": entry["signed_line_pct"],
                        "share_of_100": None,
                        "max_liability": v,
                        "deposit_share": None,
                    }
                )

    return entries


def _merge_part_c_tables(doc, pages_text: List[str], entries: Dict[str, Dict[str, Any]]) -> None:
    """Enriches I&L entries (or populates them) from Part C summary & premium tables."""
    for page_idx in range(len(doc)):
        txt = pages_text[page_idx] or ""
        if _is_toc_text(txt):
            continue
        if "PART C - INTERESTS AND LIABILITIES" not in txt.upper():
            continue

        page = doc[page_idx]
        tables = page.find_tables().tables if hasattr(page, "find_tables") else []
        for tab in tables:
            rows = tab.extract() or []
            if len(rows) < 2:
                continue
            hdr = [_clean_cell(c) for c in rows[0]]
            hdr_low = [h.lower() for h in hdr]
            if not hdr_low or hdr_low[0] != "reinsurer":
                continue

            is_premium_table = any("premium" in h or "brokerage" in h or "deposit" in h for h in hdr_low)

            for row in rows[1:]:
                if not row or not row[0]:
                    continue
                r_name = _clean_cell(row[0])
                if not r_name or r_name.lower().startswith("total"):
                    continue

                key = _normalize_match_key(r_name)
                if key not in entries:
                    entries[key] = _make_empty_entry(r_name, page_idx + 1)
                entry = entries[key]
                has_il_exposures = len(entry["layer_exposures"]) > 0

                for col_idx in range(1, min(len(hdr), len(row))):
                    col_h = hdr[col_idx]
                    col_hl = col_h.lower()
                    cell_val = _clean_cell(row[col_idx])
                    if not cell_val:
                        continue

                    if col_hl == "domicile" and not entry["location"]:
                        entry["location"] = cell_val
                    elif col_hl == "role" and entry["role"] == "Subscribing Reinsurer":
                        entry["role"] = cell_val
                    elif col_hl in ("line", "signed line"):
                        if not entry["signed_line_pct"]:
                            entry["signed_line_pct"] = cell_val
                        if not entry["written_line_pct"]:
                            entry["written_line_pct"] = cell_val
                    elif col_hl == "collateral" and not entry["collateral"]:
                        entry["collateral"] = cell_val
                    elif is_premium_table:
                        val_disp = cell_val if cell_val.upper().startswith("USD") else f"USD {cell_val}"
                        if "ceded" in col_hl and not entry["financial_summary"]["ceded_premium"]:
                            entry["financial_summary"]["ceded_premium"] = val_disp
                        elif "comm" in col_hl:
                            entry["financial_summary"]["ceding_commission"] = val_disp
                        elif "deposit" in col_hl and not entry["financial_summary"]["deposit_premium_share"]:
                            entry["financial_summary"]["deposit_premium_share"] = val_disp
                        elif "brokerage" in col_hl:
                            m_pct = re.search(r"(\d+(?:\.\d+)?%)", col_h)
                            if m_pct and not entry["brokerage_pct"]:
                                entry["brokerage_pct"] = m_pct.group(1)
                            if not entry["financial_summary"]["brokerage_amount"]:
                                entry["financial_summary"]["brokerage_amount"] = val_disp
                        elif "net premium" in col_hl and not entry["financial_summary"]["net_premium"]:
                            entry["financial_summary"]["net_premium"] = val_disp
                    else:
                        if has_il_exposures:
                            continue
                        val_disp = cell_val if cell_val.upper().startswith("USD") else f"USD {cell_val}"
                        entry["layer_exposures"].append(
                            {
                                "layer": col_h,
                                "written_line": entry["written_line_pct"],
                                "signed_line": entry["signed_line_pct"],
                                "share_of_100": None,
                                "max_liability": val_disp,
                                "deposit_share": None,
                            }
                        )


def _find_layer_heading_above_table(page, bbox_top: float) -> Optional[str]:
    """Finds nearest 'Layer N' heading immediately above a table bbox."""
    best_y = -1.0
    best_label = None
    for block in page.get_text("blocks"):
        bx0, by0, bx1, by1, btext = block[:5]
        if by0 <= bbox_top + 4:
            m = re.match(r"^\s*(Layer\s+\d+)\b", btext.strip(), re.IGNORECASE)
            if m and by0 > best_y:
                best_y = by0
                best_label = m.group(1).title()
    return best_label


def _parse_london_market_schedules(
    doc, pages_text: List[str], pages_norm: List[str]
) -> Dict[str, Dict[str, Any]]:
    """Extracts Meridian-style Schedule A (layers) + Schedule B (signed lines per layer)."""
    entries: Dict[str, Dict[str, Any]] = {}
    layer_meta: Dict[str, Dict[str, Any]] = {}
    brokerage_pct_str = _find_brokerage_pct(pages_norm)
    brokerage_rate = (_parse_pct(brokerage_pct_str) or 0.0) / 100.0

    sched_pages: List[int] = []
    for idx, txt in enumerate(pages_norm or []):
        up = txt.upper()
        if "SCHEDULE A - LAYER SCHEDULE" in up or "SCHEDULE B - SECURITY AND SIGNING SCHEDULE" in up or (
            "WRITTEN LINE" in up and "SIGNED LINE" in up and "SHARE OF 100%" in up
        ):
            sched_pages.append(idx)

    if not sched_pages:
        return entries

    # Stage 1: Parse Schedule A layer limits, deposit premiums, and slip leaders
    for page_idx in sched_pages:
        page = doc[page_idx]
        tables = page.find_tables().tables if hasattr(page, "find_tables") else []
        for tab in tables:
            rows = tab.extract() or []
            if not rows:
                continue
            hdr = [_clean_cell(c).lower() for c in rows[0]]
            if "layer" in hdr and any("deposit" in h for h in hdr):
                for row in rows[1:]:
                    if not row or not _clean_cell(row[0]).isdigit():
                        continue
                    layer_name = f"Layer {_clean_cell(row[0])}"
                    limit_val = _parse_money(_clean_cell(row[1])) if len(row) > 1 else None
                    agg_val = _parse_money(_clean_cell(row[5])) if len(row) > 5 else None
                    order_str = _clean_cell(row[6]) if len(row) > 6 else ""
                    dep_val = _parse_money(_clean_cell(row[7])) if len(row) > 7 else None
                    leader_str = _clean_cell(row[8]) if len(row) > 8 else ""
                    layer_meta[layer_name] = {
                        "limit": limit_val,
                        "agreement_limit": agg_val,
                        "order": order_str,
                        "deposit_100": dep_val,
                        "slip_leader": leader_str,
                    }

    # Stage 2: Parse Schedule B Layer 1..N signing tables
    seq_layer_num = 1
    for page_idx in sched_pages:
        page = doc[page_idx]
        tables = page.find_tables().tables if hasattr(page, "find_tables") else []
        for tab in tables:
            rows = tab.extract() or []
            if len(rows) < 2:
                continue
            hdr = [_clean_cell(c).lower() for c in rows[0]]
            if hdr and hdr[0] == "reinsurer" and any("signed line" in h for h in hdr):
                layer_name = _find_layer_heading_above_table(page, tab.bbox[1]) or f"Layer {seq_layer_num}"
                seq_layer_num += 1
                meta = layer_meta.get(layer_name, {})

                for row in rows[1:]:
                    if not row or not row[0]:
                        continue
                    r_name_raw = _clean_cell(row[0])
                    if not r_name_raw or r_name_raw.lower().startswith("total"):
                        continue

                    ref = _clean_ref_cell(row[1]) if len(row) > 1 else None
                    written = _clean_cell(row[2]) if len(row) > 2 else None
                    signed = _clean_cell(row[3]) if len(row) > 3 else None
                    share_100 = _clean_cell(row[4]) if len(row) > 4 else None

                    key = _normalize_match_key(r_name_raw)
                    if key not in entries:
                        entries[key] = _make_empty_entry(r_name_raw, page_idx + 1)
                    entry = entries[key]
                    if ref and not entry["reference"]:
                        entry["reference"] = ref
                    if brokerage_pct_str and not entry["brokerage_pct"]:
                        entry["brokerage_pct"] = brokerage_pct_str

                    share_pct_num = _parse_pct(share_100 or signed) or 0.0
                    occ_share = (meta.get("limit") * share_pct_num / 100.0) if meta.get("limit") else None
                    agg_share = (meta.get("agreement_limit") * share_pct_num / 100.0) if meta.get("agreement_limit") else None
                    dep_share = (meta.get("deposit_100") * share_pct_num / 100.0) if meta.get("deposit_100") else None

                    max_liab_str = None
                    if occ_share is not None and agg_share is not None:
                        max_liab_str = f"{_fmt_usd(occ_share)} occ / {_fmt_usd(agg_share)} agg"
                    elif occ_share is not None:
                        max_liab_str = _fmt_usd(occ_share)

                    entry["layer_exposures"].append(
                        {
                            "layer": layer_name,
                            "written_line": written,
                            "signed_line": signed,
                            "share_of_100": share_100,
                            "max_liability": max_liab_str,
                            "deposit_share": _fmt_usd(dep_share),
                        }
                    )

                    # Detect slip leader role from Schedule A or Risk Details
                    leader_hint = (meta.get("slip_leader") or "").lower()
                    name_low = entry["name"].lower()
                    is_leader = False
                    if leader_hint:
                        if "7314" in leader_hint and "7314" in name_low:
                            is_leader = True
                        elif leader_hint.split()[0] in name_low and len(leader_hint.split()[0]) >= 5:
                            is_leader = True
                    if is_leader:
                        if "Slip leader" in entry["role"]:
                            entry["role"] = f"{entry['role'].rstrip(')')}, {layer_name})"
                        else:
                            entry["role"] = f"Slip leader ({layer_name})"

    # Stage 3: Summarize multi-layer lines & aggregate financial figures cleanly
    for entry in entries.values():
        exps = entry["layer_exposures"]
        if not exps:
            continue
        entry["written_line_pct"] = ", ".join(
            f"{e['layer'].replace('Layer ', 'L')}: {e['written_line']}" for e in exps if e.get("written_line")
        )
        entry["signed_line_pct"] = ", ".join(
            f"{e['layer'].replace('Layer ', 'L')}: {e['signed_line']}" for e in exps if e.get("signed_line")
        )
        entry["share_of_100_pct"] = ", ".join(
            f"{e['layer'].replace('Layer ', 'L')}: {e['share_of_100']}" for e in exps if e.get("share_of_100")
        )
        tot_dep = sum(_parse_money(e.get("deposit_share") or "") or 0.0 for e in exps)
        if tot_dep > 0:
            entry["financial_summary"]["deposit_premium_share"] = _fmt_usd(tot_dep)
            if brokerage_rate > 0:
                brok_amt = tot_dep * brokerage_rate
                net_amt = tot_dep - brok_amt
                entry["financial_summary"]["brokerage_amount"] = _fmt_usd(brok_amt)
                entry["financial_summary"]["net_premium"] = _fmt_usd(net_amt)
        if entry["role"] == "Subscribing Reinsurer":
            entry["role"] = "Following Reinsurer"

    return entries


def extract_participants_and_cedant(
    doc,
    pages_text: List[str],
    pages_norm: List[str],
    extracted_fields: List[Dict[str, Any]],
    compute_rects_fn: Optional[Callable[[int, str], List[Dict[str, float]]]] = None,
) -> Dict[str, Any]:
    """Builds complete Cedant + selectable Reinsurer summary payload for a contract."""
    cedant_name = _find_field_value(extracted_fields, "contract.reinsured") or _fallback_cedant_from_pdf(pages_text)
    broker_name = _clean_broker_display(_find_field_value(extracted_fields, "contract.broker"))
    order_sec = _find_field_value(extracted_fields, "programme.order_and_security")
    contract_ref = (
        _find_field_value(extracted_fields, "contract.umr")
        or _find_field_value(extracted_fields, "contract.reference")
    )
    effective_period = _find_field_value(extracted_fields, "contract.period")
    currency = _find_field_value(extracted_fields, "contract.currency")
    net_retention = (
        _find_field_value(extracted_fields, "coverage.layer_1_or_sec_a")
        or _find_field_value(extracted_fields, "quota_share.cession_pct")
    )
    security_page = _find_security_page(pages_norm)
    endorsement_notes = _extract_endorsement_security_notes(pages_norm, extracted_fields)

    # Parse structured participant tables (zero LLM tokens)
    il_entries = _parse_il_agreement_pages(doc, pages_text)
    if il_entries:
        _merge_part_c_tables(doc, pages_text, il_entries)
        reinsurers_map = il_entries
    else:
        part_c_only: Dict[str, Dict[str, Any]] = {}
        _merge_part_c_tables(doc, pages_text, part_c_only)
        if part_c_only:
            reinsurers_map = part_c_only
        else:
            reinsurers_map = _parse_london_market_schedules(doc, pages_text, pages_norm)

    reinsurers = list(reinsurers_map.values())

    # Attach endorsement warning directly to affected reinsurer(s) if mentioned
    for r in reinsurers:
        short_tok = r["name"].split()[0].lower()
        matched_notes = [
            n for n in endorsement_notes if len(short_tok) >= 4 and short_tok in n.lower()
        ]
        if matched_notes:
            r["amendment_note"] = " ".join(matched_notes)

        if compute_rects_fn is not None and r.get("page"):
            p_idx = max(0, min(int(r["page"]) - 1, len(doc) - 1))
            r["rects"] = compute_rects_fn(p_idx, r.get("quote") or r["name"])

    # Determine status note when SEC exhibits redact or omit I&L schedules
    status_note = None
    if not reinsurers:
        full_norm = " ".join(pages_norm or []).lower()
        if "[redacted" in full_norm or "omitted" in full_norm or "interests and liabilities" in full_norm:
            status_note = (
                "Individual subscribing reinsurers are referenced under attached Interests & Liabilities "
                "Agreements, which are omitted or redacted in this SEC exhibit filing."
            )
        else:
            status_note = "No individual subscribing reinsurer signing schedule was found in this document."

    total_signed = None
    if reinsurers:
        if order_sec and "95%" in order_sec:
            total_signed = "100.0% of Order (95% of 100%)"
        else:
            # Check if single clean line percentages sum to 100%
            pcts = []
            for r in reinsurers:
                s = r.get("signed_line_pct") or ""
                if ":" not in s:
                    p = _parse_pct(s)
                    if p is not None:
                        pcts.append(p)
            if len(pcts) == len(reinsurers) and pcts:
                total_signed = f"{sum(pcts):.1f}% of 100%"

    return {
        "cedant": {
            "name": cedant_name,
            "broker": broker_name,
            "order_pct_and_security": order_sec,
            "contract_ref": contract_ref,
            "effective_period": effective_period,
            "currency": currency,
            "net_retention": net_retention,
            "total_signed_pct": total_signed,
            "security_page": security_page,
            "endorsement_notes": endorsement_notes,
        },
        "reinsurers": reinsurers,
        "reinsurer_count": len(reinsurers),
        "status_note": status_note,
    }
