import json, csv
from gt import *
from scenarios import run
d = json.load(open("_fields.json"))
pm = json.load(open("pagemap.json"))
scen, _ = run()
doc = {
  "document": {"file": "Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf", "pages": 32, "umr": UMR,
               "line_of_business": "Marine & Energy (whole account) excess of loss treaty, London market MRC format",
               "scanned_pages_no_text_layer": [pm["scan_execution"], pm["scan_endt3_p1"], pm["scan_endt3_p2"]],
               "section_start_pages": {k: v for k, v in pm.items() if not k.startswith("art_") and not k.startswith("scan")},
               "article_pages": {k: v for k, v in pm.items() if k.startswith("art_")},
               "disclaimer": "Synthetic. All parties, references, figures and events are fictitious."},
  "conventions": {"amounts": "USD at 100% of layer unless stated", "signed_lines": "percent of the 95% order",
                  "evidence.quote": "exact text present in the PDF (whitespace-normalised); scanned pages verified via OCR",
                  "time_varying_values": "list of {value, applies_to}"},
  "fields": d["fields"], "distractors": d["distractors"], "loss_scenarios": scen,
}
json.dump(doc, open("answer_key.json", "w"), indent=2, default=str)
with open("answer_key_flat.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["field_id", "category", "label", "value", "difficulty", "trap", "evidence_pages", "evidence_quotes"])
    for x in d["fields"]:
        w.writerow([x["field_id"], x["category"], x["label"], json.dumps(x["value"], default=str), x["difficulty"], x["trap"] or "",
                    "; ".join(str(e["page"]) for e in x["evidence"]), " || ".join(e["quote"] for e in x["evidence"])])
print(len(d["fields"]), [ (s["id"], s["total_recoverable_order_95"]) for s in scen])
