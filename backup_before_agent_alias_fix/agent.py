"""Transparent deterministic investigation layer for broker bordereaux."""
from collections import defaultdict
from statistics import median
import re


def _norm(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _amount(value):
    try:
        return float(str(value).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None


def analyze_bordereaux(records, validation_issues=None):
    records = records or []
    validation_issues = validation_issues or []
    findings = []
    seen_ids, signatures, similar = defaultdict(list), defaultdict(list), defaultdict(list)
    optional = {
        "loss_date": "Needed for treaty-period and occurrence review.",
        "peril": "Needed for treaty peril eligibility checks.",
        "insured_name": "Needed to validate the risk against contract information.",
        "policy_number": "Helps trace the underlying insured risk.",
        "currency": "Needed before comparing or aggregating monetary values.",
        "event_id": "Helps with catastrophe and occurrence analysis.",
    }
    for r in records:
        cid = str(r.get("claim_id") or "").strip()
        row = r.get("source_row") or r.get("_source_row")
        for field, reason in optional.items():
            if r.get(field) in (None, ""):
                findings.append({"category":"missing_information","severity":"warning",
                    "title":f"Missing {field.replace('_',' ')}",
                    "message":f"{field.replace('_',' ').capitalize()} is not populated for claim {cid or '(unknown claim)' }.",
                    "reason":reason,"claim_ids":[cid] if cid else [],"rows":[row] if row is not None else [],
                    "confidence":"high","action":"Request or verify the missing value against the broker source."})
        if cid:
            seen_ids[_norm(cid)].append((cid,row,r))
        insured, loss_date, peril = _norm(r.get("insured_name")), _norm(r.get("loss_date")), _norm(r.get("peril"))
        amount, treaty = _amount(r.get("gross_loss_usd")), _norm(r.get("treaty_id"))
        if insured and loss_date and amount is not None:
            signatures[(insured,loss_date,round(amount,2),treaty)].append((cid,row,r))
        if insured and loss_date and peril:
            similar[(insured,loss_date,peril)].append((cid,row,r))

    for entries in seen_ids.values():
        if len(entries)>1:
            findings.append({"category":"duplicate_detection","severity":"warning","title":"Repeated claim ID",
                "message":f"Claim ID {entries[0][0]} appears in more than one source row.",
                "reason":"A repeated reference may be duplicate reporting or a valid split transaction.",
                "claim_ids":[e[0] for e in entries],"rows":[e[1] for e in entries if e[1] is not None],
                "confidence":"high","action":"Compare source rows and confirm whether both records should remain."})
    for entries in signatures.values():
        ids={e[0] for e in entries if e[0]}
        if len(entries)>1 and len(ids)>1:
            findings.append({"category":"duplicate_detection","severity":"warning","title":"Potential duplicate loss records",
                "message":"Different claim IDs share the same insured, loss date, gross loss and treaty.",
                "reason":"This is a strong similarity signal, but it is not proof of a duplicate.",
                "claim_ids":sorted(ids),"rows":[e[1] for e in entries if e[1] is not None],"confidence":"medium",
                "action":"Review claim references and supporting documents before excluding either record."})
    for entries in similar.values():
        ids={e[0] for e in entries if e[0]}
        amounts={_amount(e[2].get("gross_loss_usd")) for e in entries}
        if len(entries)>1 and len(ids)>1 and len(amounts)>1:
            findings.append({"category":"claim_relationship","severity":"info","title":"Related claim records",
                "message":"Claims share insured, loss date and peril details but have different claim IDs or amounts.",
                "reason":"They may be separate claims from one incident or split reporting for a single loss.",
                "claim_ids":sorted(ids),"rows":[e[1] for e in entries if e[1] is not None],"confidence":"medium",
                "action":"Check broker notes and occurrence references; do not merge automatically."})

    values=[(r,_amount(r.get("gross_loss_usd"))) for r in records]
    usable=[v for _,v in values if v is not None and v>=0]
    if len(usable)>=5:
        baseline=median(usable)
        if baseline>0:
            for r,value in values:
                if value is not None and value>=baseline*5:
                    cid=str(r.get("claim_id") or "")
                    row=r.get("source_row") or r.get("_source_row")
                    findings.append({"category":"anomaly","severity":"warning","title":"Unusually large reported loss",
                        "message":f"Claim {cid or '(unknown)'} is at least five times the portfolio median gross loss.",
                        "reason":f"Reported gross loss {value:,.2f}; dataset median {baseline:,.2f}. Screening signal only.",
                        "claim_ids":[cid] if cid else [],"rows":[row] if row is not None else [],"confidence":"low",
                        "action":"Verify amount, currency and source documentation."})
    for issue in validation_issues:
        findings.append({"category":"data_quality","severity":"error" if issue.get("severity")=="ERROR" else "warning",
            "title":f"Validation: {issue.get('field','field')}","message":issue.get("message","Validation issue detected."),
            "reason":"Raised by deterministic bordereaux validation rules.","claim_ids":[],
            "rows":[issue.get("row")] if issue.get("row") is not None else [],"confidence":"high",
            "action":"Correct or confirm the source value before downstream analysis."})
    order={"error":0,"warning":1,"info":2}
    findings.sort(key=lambda f:(order.get(f["severity"],3),f["category"],f["title"]))
    summary={"total_findings":len(findings),"errors":sum(f["severity"]=="error" for f in findings),
        "warnings":sum(f["severity"]=="warning" for f in findings),"information":sum(f["severity"]=="info" for f in findings),
        "missing_information":sum(f["category"]=="missing_information" for f in findings),
        "potential_duplicates":sum(f["category"]=="duplicate_detection" for f in findings),
        "anomalies":sum(f["category"]=="anomaly" for f in findings)}
    return {"status":"success","agent_name":"Bordereaux Intelligence Agent","analysis_mode":"deterministic_screening",
        "records_analyzed":len(records),"summary":summary,"findings":findings[:300],
        "limitations":["Findings are screening signals and require analyst review.",
        "Similarity does not prove that two claims are duplicates.",
        "No treaty coverage decision, occurrence determination or recovery calculation is performed."]}
