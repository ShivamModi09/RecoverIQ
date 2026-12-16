"""Treaty-aware profiling of useful bordereaux fields (no coverage decisions)."""
from __future__ import annotations
import re
from datetime import date
from typing import Any
from .agent import _canonical_record, _present, analyze_bordereaux
from .treaty_matching import normalize_umr

# canonical field, label, category, core?, why it matters
FIELD_CATALOG = [
("claim_id","Claim reference","Identification",True,"Identifies each claim or claim movement."),
("treaty_id","Treaty UMR / reference","Identification",True,"Links the bordereaux to the extracted contract."),
("policy_number","Original policy number","Identification",True,"Traces the underlying insured policy."),
("insured_name","Insured name","Identification",True,"Identifies the insured risk."),
("loss_date","Loss date","Loss & event",True,"Tests treaty period and endorsement effective dates."),
("peril","Peril / cause of loss","Loss & event",True,"Supports peril eligibility and exclusion review."),
("event_id","Event / occurrence reference","Loss & event",False,"Supports event grouping and hours-clause investigation."),
("location_country","Loss location / country","Loss & event",False,"Supports territorial and risk-location checks."),
("risk_installation_id","Risk / installation reference","Loss & event",False,"Helps identify related risks and event records."),
("gross_indemnity_paid","Gross indemnity paid","Financial",False,"Paid indemnity component of the loss."),
("indemnity_reserve","Indemnity reserve","Financial",False,"Outstanding indemnity exposure."),
("lae_paid","LAE paid","Financial",False,"Paid loss-adjustment expenses, subject to treaty treatment."),
("lae_reserve","LAE reserve","Financial",False,"Outstanding loss-adjustment expenses, subject to treaty treatment."),
("gross_loss_usd","Gross loss / incurred amount","Financial",True,"Mapped loss amount for screening; confirm its composition."),
("original_currency","Original currency","Financial",True,"Currency in which the original loss is reported."),
("settlement_currency","Settlement currency","Financial",False,"Currency used for settlement/payment."),
("fx_rate","FX rate","Financial",False,"Supports review of conversion to contract currency."),
("salvage_subrogation","Salvage / subrogation","Recoveries",False,"Potential loss deductions, subject to treaty wording."),
("inuring_qs_recovery","Inuring / quota-share recovery","Recoveries",False,"Identifies recoveries that may inure to the treaty."),
("other_inuring_recovery","Other inuring recoveries","Recoveries",False,"Identifies other protections/recoveries relevant to net loss."),
("transaction_id","Transaction reference","Audit trail",False,"Helps distinguish claim movements from duplicate records."),
]
ALIASES = {
"claim_id":("claim_id","claim_reference_cr0104","claim_reference","claim_ref","claim_number","claim_no"),
"treaty_id":("treaty_id","umr","treaty_reference","contract_umr"),
"policy_number":("policy_number","original_policy_cr0029","original_policy","policy_ref","policy_reference","policy_no"),
"insured_name":("insured_name","insured","insured_entity","named_insured"),
"loss_date":("loss_date","loss_date_cr0119","date_of_loss","date_loss_occurred","occurrence_date"),
"peril":("peril","cause_of_loss","peril_code"),
"event_id":("event_id","occurrence_reference","event_name","event_reference","cat_event"),
"location_country":("location_country","country","risk_country","loss_country","location"),
"risk_installation_id":("risk_installation_id","installation_id","risk_id","asset_id"),
"gross_indemnity_paid":("gross_indemnity_paid_usd","gross_indemnity_paid","indemnity_paid","paid_indemnity"),
"indemnity_reserve":("indemnity_reserve_usd","indemnity_reserve","outstanding_indemnity"),
"lae_paid":("lae_paid_usd","lae_paid","expense_paid"),
"lae_reserve":("lae_reserve_usd","lae_reserve","expense_reserve"),
"gross_loss_usd":("gross_loss_usd","gross_loss","gross_incurred","total_incurred","gross_amount","loss_amount"),
"original_currency":("original_currency_cr0109","original_currency","currency","loss_currency","claim_currency"),
"settlement_currency":("settlement_currency_cr0110","settlement_currency","payment_currency"),
"fx_rate":("fx_to_usd","fx_rate","exchange_rate","booked_fx_rate"),
"salvage_subrogation":("salvage_subrogation_usd","salvage_subrogation","salvage","subrogation"),
"inuring_qs_recovery":("inuring_qs_recovery_usd","inuring_qs_recovery","qs_recovery"),
"other_inuring_recovery":("other_inuring_recovery_usd","other_inuring_recovery","other_recovery"),
"transaction_id":("transaction_id","transaction_reference","transaction_ref"),
}
def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())
def _values(records, field):
    aliases={_key(x) for x in ALIASES.get(field,(field,))}; source=None; vals=[]
    for row in records:
        c=_canonical_record(row); vals.append(c.get(field))
        if source is None: source=next((str(k) for k in row if _key(k) in aliases),None)
    return source, vals
def _sample(values, limit=3):
    out=[]
    for v in values:
        if _present(v) and str(v).strip() not in out: out.append(str(v).strip()[:90])
        if len(out)>=limit: break
    return out
def _contract_map(extraction):
    return {str(x.get("field_id",x.get("id"))):x for x in (extraction or {}).get("fields",[]) if x.get("field_id",x.get("id"))}
def _period_dates(value):
    if not value:
        return None, None
    text=str(value)
    patterns=[r"\b(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b"]
    found=[]
    for pattern in patterns:
        for y,m,d in re.findall(pattern,text):
            try: found.append(date(int(y),int(m),int(d)))
            except ValueError: pass
    if len(found)>=2: return found[0],found[1]
    # Common treaty wording: 1 January 2026 to 31 December 2026
    import calendar
    months={name.lower():i for i,name in enumerate(calendar.month_name) if name}
    matches=re.findall(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(20\d{2})\b",text)
    for d,month,y in matches:
        m=months.get(month.lower())
        if m:
            try: found.append(date(int(y),m,int(d)))
            except ValueError: pass
    return (found[0],found[1]) if len(found)>=2 else (None,None)

def _treaty_comparison(records, extraction):
    if not extraction or not extraction.get("fields"):
        return {"status":"contract_not_extracted","message":"Extract the treaty in Contract Intelligence to run treaty-aware field matching.","checks":[]}
    fields=_contract_map(extraction); doc=extraction.get("document") or {}
    umr=(fields.get("contract.umr") or {}).get("value") or doc.get("umr")
    rows=[_canonical_record(r) for r in records]
    umrs=sorted({str(r.get("treaty_id")).strip() for r in rows if _present(r.get("treaty_id"))})
    if not umr: identity="needs_review"
    elif umrs and all(normalize_umr(x)==normalize_umr(umr) for x in umrs): identity="matched"
    elif any(normalize_umr(x)==normalize_umr(umr) for x in umrs): identity="partial_match"
    else: identity="no_match"
    labels={x[0]:x[1] for x in FIELD_CATALOG}; checks=[]
    def add(fid, related, purpose, conditional=False):
        item=fields.get(fid)
        if not item or not _present(item.get("value")): return
        resolved=[]
        for f in related:
            source, vals=_values(records,f); populated=sum(_present(v) for v in vals); total=len(vals)
            resolved.append({"field":f,"label":labels.get(f,f),"source_column":source,"populated_rows":populated,"total_rows":total,"status":"present" if populated==total and populated else ("partial" if populated else "missing")})
        checks.append({"contract_field_id":fid,"contract_label":item.get("label",fid),"contract_value":item.get("value"),"related_excel_fields":resolved,"purpose":purpose,"status":"data_review" if any(x["status"]!="present" for x in resolved) else "information_present","requirement":"conditional" if conditional else "treaty_relevant","evidence":(item.get("evidence") or [])[:1]})
    add("contract.period",["loss_date"],"Check loss dates against contract period and endorsement effective dates.")
    period_item=fields.get("contract.period") or {}
    period_start,period_end=_period_dates(period_item.get("value"))
    if period_start and period_end:
        for row in rows:
            loss_date=row.get("loss_date")
            if not _present(loss_date): continue
            try:
                loss_day=date.fromisoformat(str(loss_date)[:10])
                if not period_start <= loss_day <= period_end:
                    checks.append({"contract_field_id":"contract.period.claim_check","contract_label":"Claim loss date vs treaty period","contract_value":str(period_start)+" to "+str(period_end),"related_excel_fields":[{"field":"loss_date","label":"Loss date","source_column":_values(records,"loss_date")[0],"populated_rows":1,"total_rows":1,"status":"outside_period"}],"purpose":"Claim-level period check; out-of-period claims require analyst review.","status":"data_review","requirement":"treaty_relevant","claim_id":row.get("claim_id"),"loss_date":str(loss_date)})
            except ValueError:
                checks.append({"contract_field_id":"contract.period.claim_check","contract_label":"Invalid claim loss date","contract_value":str(period_start)+" to "+str(period_end),"related_excel_fields":[{"field":"loss_date","label":"Loss date","source_column":_values(records,"loss_date")[0],"populated_rows":1,"total_rows":1,"status":"invalid"}],"purpose":"Loss date could not be parsed for period comparison.","status":"data_review","requirement":"treaty_relevant","claim_id":row.get("claim_id"),"loss_date":str(loss_date)})
    add("contract.currency",["original_currency","settlement_currency","fx_rate"],"Review original/settlement currencies and conversion information.",True)
    add("hours.named_windstorm",["peril","loss_date","event_id"],"Support named-windstorm peril and hours-clause investigation.",True)
    add("hours.earthquake",["peril","loss_date","event_id"],"Support earthquake peril and hours-clause investigation.",True)
    add("loss_occurrence.definition",["loss_date","event_id","peril"],"Support contractual occurrence grouping; event labels alone do not prove an occurrence.",True)
    add("financial.lae_and_cash_loss",["lae_paid","lae_reserve","gross_indemnity_paid"],"Check financial components referenced by treaty wording.",True)
    add("inuring_and_exclusions",["peril","salvage_subrogation","inuring_qs_recovery","other_inuring_recovery"],"Support peril/exclusion review and inuring recovery assessment.",True)
    for fid in ("coverage.layer_1_or_sec_a","coverage.layer_2_or_sec_b","coverage.layer_3_or_sec_c","coverage.layer_4_plus","coverage.aggregate_deductible","reinstatements.terms"):
        item=fields.get(fid)
        if item and _present(item.get("value")):
            related=[]
            for f in ("gross_indemnity_paid","indemnity_reserve","lae_paid","lae_reserve","salvage_subrogation","inuring_qs_recovery","other_inuring_recovery"):
                source,vals=_values(records,f); populated=sum(_present(v) for v in vals)
                related.append({"field":f,"label":labels.get(f,f),"source_column":source,"populated_rows":populated,"total_rows":len(vals),"status":"present" if populated==len(vals) and populated else ("partial" if populated else "missing")})
            checks.append({"contract_field_id":fid,"contract_label":item.get("label",fid),"contract_value":item.get("value"),"related_excel_fields":related,"purpose":"These claim financial components support later deterministic layer, aggregate, reinstatement and net-loss calculations; availability alone does not establish recoverability.","status":"data_review" if any(x["status"]!="present" for x in related) else "information_present","requirement":"treaty_relevant","evidence":(item.get("evidence") or [])[:1]})
    return {"status":identity,"contract_umr":umr,"bordereaux_umrs":umrs,"message":{"matched":"Bordereaux UMR matches the extracted treaty identity.","partial_match":"Some bordereaux treaty references match; unmatched references need review.","no_match":"Bordereaux treaty reference does not match the extracted contract UMR.","needs_review":"Contract UMR was not extracted; identity cannot be confirmed."}[identity],"checks":checks}
def build_bordereaux_intelligence(bordereaux_result, extraction=None):
    if not bordereaux_result or bordereaux_result.get("status")!="success": raise ValueError("Upload and inspect a bordereaux file before running Excel Intelligence.")
    records=bordereaux_result.get("analysis_records") or bordereaux_result.get("preview") or []; headers=bordereaux_result.get("headers") or []
    field_rows=[]
    for field,label,category,core,purpose in FIELD_CATALOG:
        source,vals=_values(records,field)
        if source is None and not any(_present(v) for v in vals): continue
        count=sum(_present(v) for v in vals); total=len(vals)
        field_rows.append({"field":field,"label":label,"category":category,"source_column":source,"status":"present" if count==total and count else ("partial" if count else "blank"),"populated_rows":count,"total_rows":total,"missing_rows":total-count,"sample_values":_sample(vals),"importance":"core" if core else "important","purpose":purpose})
    screening=analyze_bordereaux(records,bordereaux_result.get("issues",[]))
    return {"status":"success","agent_name":"Treaty-Aware Bordereaux Intelligence","analysis_mode":"source_column_profile_and_deterministic_treaty_comparison","profile":{"filename":bordereaux_result.get("filename"),"worksheet":bordereaux_result.get("worksheet"),"records":len(records),"source_column_count":len(headers),"relevant_fields_detected":len(field_rows),"fields":field_rows},"treaty_comparison":_treaty_comparison(records,extraction),"screening":screening,"limitations":["Field presence does not prove values are accurate or contractually sufficient.","Treaty comparisons identify relevant data; they do not make coverage decisions.","Occurrence grouping, layer allocation, reinstatement and recovery calculations remain separate deterministic steps."]}
