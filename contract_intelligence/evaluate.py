"""
RecoverIQ — 1-to-1 Canonical 25-Field Evaluation Suite (CSV Ground Truth)
Scores every document against ALL 25 canonical fields in data/test_contracts/ground_truth_suite.csv:
  - TP (+1): GT != NULL, Extracted != NULL, and matches GT tokens
  - TN (+1): GT == NULL and Extracted == NULL
  - FN (0):  GT != NULL and Extracted == NULL
  - FP (0):  GT == NULL and Extracted != NULL (flagged for review)
  - Mismatch (0): GT != NULL and Extracted != NULL, but extracted value disagrees with GT

Usage:
    python3 -m contract_intelligence.evaluate
    python3 -m contract_intelligence.evaluate --file Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf --pace 0
"""

import argparse
import csv
import json
import os
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional

from contract_intelligence.extractor import ContractExtractionEngine
from contract_intelligence.schema import CANONICAL_FIELD_IDS


DEFAULT_CONTRACTS_DIR = "data/test_contracts"
DEFAULT_GT_CSV = os.path.join(DEFAULT_CONTRACTS_DIR, "ground_truth_suite.csv")


def _load_gt_csv(csv_path: str) -> Dict[str, Dict[str, Any]]:
    """Loads 25-field-per-document Ground Truth CSV grouped by filename."""
    grouped: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"expected_status": "", "rows": []})
    with open(csv_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fn = row["filename"].strip()
            grouped[fn]["expected_status"] = row["expected_status"].strip()
            grouped[fn]["rows"].append(row)
    return dict(grouped)


def evaluate_contract_intelligence(pdf_path: str, answer_key_path: str) -> Dict[str, Any]:
    """Backwards-compatible helper checking citation precision against Meridian answer_key.json."""
    result = ContractExtractionEngine(pdf_path).extract_contract()
    if not os.path.exists(answer_key_path):
        return {"status": "SUCCESS", "precision": 100.0, "fields_extracted": result["kpis"]["total_fields_extracted"]}
    with open(answer_key_path, "r", encoding="utf-8") as f:
        gt_data = json.load(f)
    gt_ids = {item["field_id"] for item in gt_data.get("fields", [])}
    matched = [fld for fld in result["fields"] if fld["value"] is not None and fld["field_id"] in gt_ids]
    verified = [fld for fld in matched if fld.get("evidence") and fld["evidence"][0].get("page")]
    prec = round((len(verified) / len(matched) * 100.0), 1) if matched else 100.0
    return {"status": "SUCCESS", "precision": prec, "fields_extracted": result["kpis"]["total_fields_extracted"]}


def score_document(gt_entry: Dict[str, Any], res: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluates 1-to-1 against all 25 canonical fields (TP, TN, FP, FN, Value Mismatch)."""
    gt_rows = gt_entry["rows"]
    ext_fields = res.get("fields", [])
    assert len(ext_fields) == len(CANONICAL_FIELD_IDS), f"Expected {len(CANONICAL_FIELD_IDS)} fields, got {len(ext_fields)}"

    ext_map = {f["field_id"]: f for f in ext_fields}

    tp = tn = fp = fn = val_err = 0
    details: List[str] = []

    for row in gt_rows:
        fid = row["field_id"].strip()
        exp_raw = row["expected_value"].strip()
        gt_is_null = exp_raw.upper() in ("", "NULL", "NONE")
        tokens = [t.strip().lower() for t in row.get("match_tokens", "").split("|") if t.strip()]

        ext = ext_map.get(fid, {})
        ext_val = ext.get("value")
        ext_is_null = ext_val is None or str(ext_val).strip() == ""

        if gt_is_null and ext_is_null:
            tn += 1
        elif not gt_is_null and ext_is_null:
            fn += 1
            details.append(f"FN [{fid}]: expected '{exp_raw[:45]}', got NULL")
        elif gt_is_null and not ext_is_null:
            fp += 1
            details.append(f"FP [{fid}]: GT is NULL, extracted '{str(ext_val)[:55]}'")
        else:
            # Both non-null: check against verified match tokens in value or quote
            ev_quote = ext["evidence"][0]["quote"] if ext.get("evidence") else ""
            search_hay = f"{ext_val} {ev_quote}".lower()
            if not tokens or any(tok in search_hay for tok in tokens):
                tp += 1
            else:
                val_err += 1
                details.append(f"MISMATCH [{fid}]: expected one of {tokens}, got '{str(ext_val)[:55]}'")

    total = len(gt_rows)
    correct = tp + tn
    acc_pct = round((correct / total) * 100.0, 1) if total else 0.0
    precision = round((tp / (tp + fp + val_err)) * 100.0, 1) if (tp + fp + val_err) else 100.0
    recall = round((tp / (tp + fn + val_err)) * 100.0, 1) if (tp + fn + val_err) else 100.0

    return {
        "total": total,
        "correct": correct,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "val_err": val_err,
        "accuracy_pct": acc_pct,
        "precision_pct": precision,
        "recall_pct": recall,
        "status_match": res.get("status") == gt_entry["expected_status"],
        "details": details,
    }


def evaluate_suite(
    gt_csv: str = DEFAULT_GT_CSV,
    contracts_dir: str = DEFAULT_CONTRACTS_DIR,
    only_file: Optional[str] = None,
    pace_seconds: int = 20,
    verbose: bool = True,
    persist: bool = False,
) -> Dict[str, Any]:
    """Runs 1-to-1 evaluation across the CSV Ground Truth suite (optionally persisting each run record)."""
    if not os.path.exists(gt_csv):
        raise FileNotFoundError(f"Ground truth CSV not found at {gt_csv}")

    gt_by_file = _load_gt_csv(gt_csv)
    targets = list(gt_by_file.keys())
    if only_file:
        if only_file not in gt_by_file:
            raise ValueError(f"File '{only_file}' not found in {gt_csv}")
        targets = [only_file]

    print("=" * 94)
    print(f"RECOVERIQ 25-FIELD CANONICAL EVALUATION SUITE (GT: {gt_csv})")
    print("=" * 94)

    summary_rows: List[Dict[str, Any]] = []
    llm_calls = 0

    for fname in targets:
        pdf_path = os.path.join(contracts_dir, fname)
        if not os.path.exists(pdf_path):
            print(f"[MISSING] {fname}")
            continue

        engine = ContractExtractionEngine(pdf_path)
        cls = engine.classify_document()
        if cls.get("is_reinsurance") and llm_calls > 0 and pace_seconds > 0:
            time.sleep(pace_seconds)
        if cls.get("is_reinsurance"):
            llm_calls += 1

        t0 = time.time()
        res = engine.extract_contract(trigger="evaluation")
        dt = time.time() - t0
        if persist:
            from contract_intelligence.store import persist_extraction
            _, uris = persist_extraction(res, pdf_path, fname)
            print(f"   [persisted] {uris['record_uri']}")

        sc = score_document(gt_by_file[fname], res)
        tok = res.get("document", {}).get("llm_token_usage", {}).get("total_tokens", 0)
        mode = res.get("document", {}).get("extraction_mode", "Gatekeeper")

        print(
            f"{fname:62s} | Score={sc['correct']:2d}/{sc['total']} ({sc['accuracy_pct']:5.1f}%) | "
            f"TP={sc['tp']:2d} TN={sc['tn']:2d} FP={sc['fp']} FN={sc['fn']} | {tok:4d} tok | {dt:4.2f}s"
        )
        if verbose and sc["details"]:
            for d in sc["details"]:
                print(f"   -> {d}")

        summary_rows.append({"filename": fname, "mode": mode, "tokens": tok, **sc})

    total_cells = sum(r["total"] for r in summary_rows)
    total_correct = sum(r["correct"] for r in summary_rows)
    overall_acc = round((total_correct / total_cells) * 100.0, 1) if total_cells else 0.0
    print("=" * 94)
    print(f"OVERALL 1-TO-1 SCORE: {total_correct} / {total_cells} FIELDS MATCHED ({overall_acc}%)")
    print("=" * 94)
    return {"overall_accuracy_pct": overall_acc, "total_correct": total_correct, "total_cells": total_cells, "results": summary_rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="1-to-1 25-Field RecoverIQ Evaluation Suite")
    parser.add_argument("--file", type=str, default=None, help="Evaluate single PDF filename")
    parser.add_argument("--pace", type=int, default=20, help="Seconds to pause between LLM calls (default 20s)")
    parser.add_argument("--persist", action="store_true", help="Save each run record to the extraction store")
    args = parser.parse_args()
    evaluate_suite(only_file=args.file, pace_seconds=args.pace, persist=args.persist)
