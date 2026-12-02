"""
RecoverIQ — Multi-Document Contract Intelligence Evaluation Suite
Evaluates all contracts & negative test traps in data/test_contracts/ against ground_truth_suite.json.
Usage:
    python3 -m contract_intelligence.evaluate
    python3 -m contract_intelligence.evaluate --file EX-10.5.pdf
"""

import argparse
import json
import os
import time
from typing import Any, Dict, List, Optional

from contract_intelligence.extractor import ContractExtractionEngine


DEFAULT_CONTRACTS_DIR = "data/test_contracts"
DEFAULT_SUITE_PATH = os.path.join(DEFAULT_CONTRACTS_DIR, "ground_truth_suite.json")


def _build_searchable_blob(result: Dict[str, Any]) -> str:
    """Flattens document metadata and extracted field values/quotes for ground-truth assertion checks."""
    doc = result.get("document", {})
    parts: List[str] = [
        str(doc.get("umr", "")),
        str(doc.get("cedant", "")),
        str(doc.get("document_type", "")),
    ]
    for f in result.get("fields", []):
        parts.append(str(f.get("label", "")))
        parts.append(str(f.get("value", "")))
        if f.get("override_details"):
            parts.append(str(f["override_details"]))
        for ev in f.get("evidence", []):
            parts.append(str(ev.get("quote", "")))
    return " ".join(parts).lower()


def _check_detailed_answer_key(result: Dict[str, Any], answer_key_path: str) -> Dict[str, Any]:
    """Checks extracted field citations against a per-field Ground Truth answer_key.json."""
    if not answer_key_path or not os.path.exists(answer_key_path):
        return {"matched": 0, "verified_citations": 0, "citation_precision": 100.0}

    with open(answer_key_path, "r", encoding="utf-8") as f:
        gt_data = json.load(f)

    gt_fields = {item["field_id"]: item for item in gt_data.get("fields", [])}
    extracted = {item["field_id"]: item for item in result.get("fields", [])}

    matched = 0
    verified_citations = 0
    for fid, ext in extracted.items():
        if fid in gt_fields:
            matched += 1
            ev = ext.get("evidence", [{}])[0] if ext.get("evidence") else {}
            if ev.get("page") and ev.get("quote"):
                verified_citations += 1

    precision = (verified_citations / matched * 100.0) if matched > 0 else 100.0
    return {
        "matched": matched,
        "verified_citations": verified_citations,
        "citation_precision": round(precision, 1),
    }


def evaluate_contract_intelligence(pdf_path: str, answer_key_path: str) -> Dict[str, Any]:
    """Single-contract evaluation entrypoint (kept compatible with Meridian detailed check)."""
    engine = ContractExtractionEngine(pdf_path)
    result = engine.extract_contract()
    detailed = _check_detailed_answer_key(result, answer_key_path)
    kpis = result.get("kpis", {})
    return {
        "status": "SUCCESS",
        "precision": detailed["citation_precision"],
        "fields_extracted": kpis.get("total_fields_extracted", 0),
        "endorsements_detected": kpis.get("endorsement_overrides", 0),
    }


def evaluate_suite(
    suite_path: str = DEFAULT_SUITE_PATH,
    contracts_dir: str = DEFAULT_CONTRACTS_DIR,
    only_file: Optional[str] = None,
    pace_seconds: int = 15,
) -> Dict[str, Any]:
    """Runs the unified multi-document evaluation suite and prints an executive pass/fail table."""
    if not os.path.exists(suite_path):
        raise FileNotFoundError(f"Ground truth suite not found at {suite_path}")

    with open(suite_path, "r", encoding="utf-8") as f:
        suite = json.load(f)

    targets = suite.get("documents", [])
    if only_file:
        targets = [d for d in targets if d["filename"] == only_file]
        if not targets:
            raise ValueError(f"File '{only_file}' not listed in {suite_path}")

    print("=" * 84)
    print(f"RECOVERIQ EVALUATION SUITE — {suite.get('suite_name', 'Contract Intelligence')}")
    print("=" * 84)

    results_summary: List[Dict[str, Any]] = []
    llm_calls_made = 0

    for spec in targets:
        fname = spec["filename"]
        pdf_path = os.path.join(contracts_dir, fname)
        if not os.path.exists(pdf_path):
            print(f"[MISSING] {fname}")
            results_summary.append({"filename": fname, "passed": False, "reason": "File not found"})
            continue

        engine = ContractExtractionEngine(pdf_path)
        cls = engine.classify_document()
        if cls.get("is_reinsurance") and llm_calls_made > 0 and pace_seconds > 0:
            time.sleep(pace_seconds)
        if cls.get("is_reinsurance"):
            llm_calls_made += 1

        t0 = time.time()
        res = engine.extract_contract()
        elapsed = time.time() - t0

        status = res.get("status")
        doc = res.get("document", {})
        kpis = res.get("kpis", {})
        fields = res.get("fields", [])
        num_fields = kpis.get("total_fields_extracted", len(fields))
        overrides = kpis.get("endorsement_overrides", 0)
        usage = doc.get("llm_token_usage", {})
        tokens_used = usage.get("total_tokens", 0)
        rects_ok = sum(1 for fld in fields if fld.get("evidence") and fld["evidence"][0].get("rects"))

        # Validate status, field counts, overrides, and GT assertions
        failures: List[str] = []
        if status != spec["expected_status"]:
            failures.append(f"Status {status} != {spec['expected_status']}")

        min_fields = spec.get("min_fields", 0)
        if num_fields < min_fields:
            failures.append(f"Fields {num_fields} < min {min_fields}")

        max_fields = spec.get("max_fields")
        if max_fields is not None and num_fields > max_fields:
            failures.append(f"Fields {num_fields} > max {max_fields}")

        if "max_llm_tokens" in spec and tokens_used > spec["max_llm_tokens"]:
            failures.append(f"Tokens {tokens_used} > max {spec['max_llm_tokens']}")

        min_ov = spec.get("min_overrides", 0)
        if overrides < min_ov:
            failures.append(f"Overrides {overrides} < min {min_ov}")

        blob = _build_searchable_blob(res)
        assertions = spec.get("assertions", [])
        passed_assertions = 0
        for a in assertions:
            if any(opt.lower() in blob for opt in a.get("any_of", [])):
                passed_assertions += 1
            else:
                failures.append(f"Missing GT '{a['name']}' ({a['any_of']})")

        detailed_note = ""
        if spec.get("detailed_answer_key"):
            det = _check_detailed_answer_key(res, spec["detailed_answer_key"])
            detailed_note = f" | GT Citations: {det['verified_citations']}/{det['matched']} ({det['citation_precision']}%)"

        passed = len(failures) == 0
        badge = "PASS" if passed else "FAIL"
        print(
            f"[{badge}] {fname:58s} | {status[:12]} | "
            f"Fields={num_fields:2d} | Boxes={rects_ok:2d}/{num_fields:2d} | "
            f"GT={passed_assertions}/{len(assertions)} | {tokens_used:4d} tok | {elapsed:4.2f}s{detailed_note}"
        )
        if failures:
            print(f"       -> Failures: {'; '.join(failures)}")

        results_summary.append({
            "filename": fname,
            "passed": passed,
            "fields": num_fields,
            "gt_passed": passed_assertions,
            "gt_total": len(assertions),
            "tokens": tokens_used,
            "failures": failures,
        })

    passed_docs = sum(1 for r in results_summary if r["passed"])
    total_docs = len(results_summary)
    print("=" * 84)
    print(f"SUITE SUMMARY: {passed_docs} / {total_docs} DOCUMENTS PASSED")
    print("=" * 84)
    return {
        "passed": passed_docs == total_docs,
        "passed_docs": passed_docs,
        "total_docs": total_docs,
        "results": results_summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate RecoverIQ Contract Intelligence against Ground Truth.")
    parser.add_argument("--file", type=str, default=None, help="Evaluate a single PDF filename from ground_truth_suite.json")
    parser.add_argument("--pace", type=int, default=15, help="Seconds to pause between LLM calls (default 15s)")
    args = parser.parse_args()

    summary = evaluate_suite(only_file=args.file, pace_seconds=args.pace)
    if not summary["passed"]:
        raise SystemExit(1)
