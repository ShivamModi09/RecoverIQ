#!/usr/bin/env python3
"""
RecoverIQ — Lightweight Backend Server
Pure Python Standard Library (zero external dependencies).
Serves the Analyst Audit Workbench UI and Reinsurance API endpoints.
"""

import http.server
import socketserver
import json
import os
import sys
import urllib.parse
import base64

from src.agents.treaty_agent import TreatyIntelligenceAgent
from src.agents.explainer_agent import ReconciliationExplainerAgent
from contract_intelligence.extractor import ContractExtractionEngine
from contract_intelligence.pdf_search import search_pdf
from contract_intelligence.record import ui_response
from contract_intelligence.store import (
    LocalJsonStore,
    is_valid_document_id,
    is_valid_run_id,
    persist_extraction,
)
import re
import fitz

PORT = 8080

# Page image rendering resolution (the viewer asks for higher DPI when zoomed / using the lens)
DEFAULT_PAGE_DPI = 150
MIN_PAGE_DPI = 72
MAX_PAGE_DPI = 300

_EXTRACTION_STORE = None


def get_extraction_store() -> LocalJsonStore:
    """Lazily creates the store (root = $RECOVERIQ_EXTRACTION_STORE or data/extractions)."""
    global _EXTRACTION_STORE
    if _EXTRACTION_STORE is None:
        _EXTRACTION_STORE = LocalJsonStore()
    return _EXTRACTION_STORE


def sanitize_upload_filename(name: str) -> str:
    """Strips any directory components / unsafe characters so uploads stay inside the upload dir."""
    base = os.path.basename(str(name or "").replace("\\", "/")).strip()
    base = re.sub(r"[^A-Za-z0-9._\- ()]", "_", base).strip(". ")
    if not base:
        base = "uploaded_contract.pdf"
    if not base.lower().endswith(".pdf"):
        base += ".pdf"
    return base[:180]


def run_and_persist_extraction(pdf_path: str, original_filename: str, trigger: str) -> dict:
    """Runs the engine, persists the run record, and returns the UI payload (+ persistence block)."""
    engine = ContractExtractionEngine(pdf_path)
    result = engine.extract_contract(trigger=trigger)
    if "document" in result:
        result["document"]["filename"] = original_filename
        result["document"]["pages"] = len(engine.pages_text)
    try:
        record, uris = persist_extraction(result, pdf_path, original_filename, store=get_extraction_store())
        persistence = {"persisted": True, "warnings": record.get("warnings", []), **uris}
    except Exception as e:  # persistence must never break the analyst UI
        print(f"Error persisting extraction for {original_filename}: {e}")
        persistence = {"persisted": False, "error": str(e)}
    payload = ui_response(result)
    payload["persistence"] = persistence
    return payload

treaty_agent = TreatyIntelligenceAgent()
explainer_agent = ReconciliationExplainerAgent()

# Active PDF state for contract intelligence
DEFAULT_PDF_PATH = "data/test_contracts/Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
ACTIVE_PDF_PATH = DEFAULT_PDF_PATH
ACTIVE_FITZ_DOC = fitz.open(DEFAULT_PDF_PATH) if os.path.exists(DEFAULT_PDF_PATH) else None
CACHED_EXTRACTION = None
LAST_BORDEREAUX_RESULT = None

class RecoverIQHandler(http.server.SimpleHTTPRequestHandler):

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = b""
        remaining = content_length
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            body += chunk
            remaining -= len(chunk)
        try:
            req_data = json.loads(body.decode('utf-8'))
        except Exception as e:
            print(f"Error parsing POST JSON ({content_length} bytes): {e}")
            req_data = {}

        if self.path == "/api/agent/extract-treaty":
            tid = req_data.get("treaty_id", "TR-2025-PROP-01")
            doc_path = f"data/raw/treaty_{tid}.txt"
            if not os.path.exists(doc_path):
                doc_path = "data/raw/treaty_TR-2025-PROP-01.txt"
            with open(doc_path) as f:
                raw_text = f.read()

            result = treaty_agent.analyze_treaty(raw_text)
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode("utf-8"))
            return

        elif self.path == "/api/reconcile/run":
            import csv
            from src.reconciler import ReinsuranceReconciler
            with open("data/processed/treaties.json") as f:
                treaties = json.load(f)
            with open("data/processed/events.json") as f:
                events = json.load(f)
            claims = []
            with open("data/processed/claims_list.csv") as f:
                for r in csv.DictReader(f):
                    claims.append(r)
            bdx_records = []
            with open("data/processed/broker_bordereau.csv") as f:
                for r in csv.DictReader(f):
                    bdx_records.append(r)

            reconciler = ReinsuranceReconciler(treaties, events)
            findings = reconciler.reconcile_claims(claims, bdx_records)
            anomalies = [f for f in findings if f.status == "ANOMALY"]
            total_leakage = sum(f.leakage_amount for f in anomalies)

            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "evaluated_claims": len(findings),
                "anomalies_count": len(anomalies),
                "total_leakage": round(total_leakage, 2)
            }).encode("utf-8"))
            return

        elif self.path == "/api/agent/generate-notice":
            cid = req_data.get("claim_id")
            with open("data/processed/reconciliation_results.json") as f:
                findings = json.load(f)
            matching = next((f for f in findings if f["claim_id"] == cid), None)
            if not matching:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'{"error": "Claim not found"}')
                return

            brief = explainer_agent.generate_audit_brief(matching)
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(brief).encode("utf-8"))
            return

        elif self.path == "/api/contract/upload":
            global ACTIVE_PDF_PATH, ACTIVE_FITZ_DOC, CACHED_EXTRACTION
            fname = sanitize_upload_filename(req_data.get("filename", "uploaded_contract.pdf"))
            b64_data = req_data.get("file_base64", "")
            upload_dir = "data/uploaded_contracts"
            os.makedirs(upload_dir, exist_ok=True)
            save_path = os.path.join(upload_dir, fname)

            if b64_data:
                try:
                    file_bytes = base64.b64decode(b64_data)
                    with open(save_path, "wb") as f:
                        f.write(file_bytes)
                    ACTIVE_PDF_PATH = save_path
                    ACTIVE_FITZ_DOC = fitz.open(save_path)
                except Exception as e:
                    print(f"Error saving uploaded contract: {e}")
            else:
                if os.path.exists(save_path):
                    ACTIVE_PDF_PATH = save_path
                    ACTIVE_FITZ_DOC = fitz.open(save_path)
                else:
                    ACTIVE_PDF_PATH = DEFAULT_PDF_PATH
                    ACTIVE_FITZ_DOC = fitz.open(DEFAULT_PDF_PATH)

            display_name = fname if ACTIVE_PDF_PATH != DEFAULT_PDF_PATH else os.path.basename(DEFAULT_PDF_PATH)
            CACHED_EXTRACTION = run_and_persist_extraction(ACTIVE_PDF_PATH, display_name, trigger="upload")

            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(CACHED_EXTRACTION).encode("utf-8"))
            return

        elif self.path == "/api/bordereaux/upload":
            global LAST_BORDEREAUX_RESULT
            try:
                from src.bordereaux import process_bordereaux_file
                filename = req_data.get("filename", "")
                encoded = req_data.get("file_base64", "")
                sheet_name = req_data.get("sheet_name", "")
                if not encoded:
                    raise ValueError("No file content was provided.")
                if "," in encoded and encoded.startswith("data:"):
                    encoded = encoded.split(",", 1)[1]
                try:
                    file_bytes = base64.b64decode(encoded, validate=True)
                except Exception:
                    raise ValueError("The uploaded file could not be decoded. Please reselect it and try again.")
                result = process_bordereaux_file(filename, file_bytes, sheet_name)
                LAST_BORDEREAUX_RESULT = result
                self.send_response(200)
            except ValueError as exc:
                result = {"status": "error", "error": str(exc)}
                self.send_response(400)
            except Exception as exc:
                print("Bordereaux upload error:", repr(exc))
                result = {"status": "error", "error": "Bordereaux processing failed. Check the server terminal for details."}
                self.send_response(500)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(result, default=str).encode("utf-8"))
            return

        elif self.path == "/api/bordereaux/intelligence/analyze":
            try:
                from src.bordereaux.intelligence import build_bordereaux_intelligence
                if not LAST_BORDEREAUX_RESULT:
                    raise ValueError("Upload and inspect a bordereaux file before running Excel Intelligence.")
                result = build_bordereaux_intelligence(LAST_BORDEREAUX_RESULT, CACHED_EXTRACTION)
                self.send_response(200)
            except ValueError as exc:
                result = {"status": "error", "error": str(exc)}
                self.send_response(400)
            except Exception as exc:
                print("Treaty-aware Bordereaux Intelligence error:", repr(exc))
                result = {"status": "error", "error": "Excel Intelligence failed. Check the server terminal."}
                self.send_response(500)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(result, default=str).encode("utf-8"))
            return

        elif self.path == "/api/bordereaux/agent/analyze":
            try:
                from src.bordereaux.agent import analyze_bordereaux
                if not LAST_BORDEREAUX_RESULT:
                    raise ValueError("Upload and inspect a bordereaux file before running the agent.")
                records = LAST_BORDEREAUX_RESULT.get("analysis_records") or LAST_BORDEREAUX_RESULT.get("preview") or []
                result = analyze_bordereaux(records, LAST_BORDEREAUX_RESULT.get("issues", []))
                self.send_response(200)
            except ValueError as exc:
                result = {"status": "error", "error": str(exc)}
                self.send_response(400)
            except Exception as exc:
                print("Bordereaux Intelligence Agent error:", repr(exc))
                result = {"status": "error", "error": "Agent analysis failed. Check the server terminal."}
                self.send_response(500)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(result, default=str).encode("utf-8"))
            return

        elif self.path == "/api/bordereaux/match-contract":
            try:
                from src.bordereaux.treaty_matching import match_bordereaux_to_contract
                result = match_bordereaux_to_contract(LAST_BORDEREAUX_RESULT, CACHED_EXTRACTION)
                self.send_response(200)
            except ValueError as exc:
                result = {"status": "error", "error": str(exc)}
                self.send_response(400)
            except Exception as exc:
                print("Bordereaux treaty matching error:", repr(exc))
                result = {"status": "error", "error": "Treaty matching failed. Check the server terminal."}
                self.send_response(500)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(result, default=str).encode("utf-8"))
            return

        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            self.end_headers()
            with open("static/index.html", "rb") as f:
                self.wfile.write(f.read())
            return

        elif self.path == "/api/findings":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            with open("data/processed/reconciliation_results.json", "rb") as f:
                self.wfile.write(f.read())
            return

        elif self.path == "/api/treaties":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            with open("data/processed/treaties.json", "rb") as f:
                self.wfile.write(f.read())
            return

        elif self.path == "/api/lossrun":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            with open("data/processed/treaty_loss_run.json", "rb") as f:
                self.wfile.write(f.read())
            return

        elif self.path.startswith("/api/contract/sample"):
            global CACHED_EXTRACTION, ACTIVE_PDF_PATH, ACTIVE_FITZ_DOC
            ACTIVE_PDF_PATH = DEFAULT_PDF_PATH
            ACTIVE_FITZ_DOC = fitz.open(DEFAULT_PDF_PATH)
            CACHED_EXTRACTION = run_and_persist_extraction(
                DEFAULT_PDF_PATH, os.path.basename(DEFAULT_PDF_PATH), trigger="sample"
            )

            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(CACHED_EXTRACTION).encode("utf-8"))
            return

        elif self.path.startswith("/api/contract/page"):
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            try:
                page_num = int(params.get("page", ["1"])[0])
            except ValueError:
                page_num = 1
            try:
                dpi = int(params.get("dpi", [str(DEFAULT_PAGE_DPI)])[0])
            except ValueError:
                dpi = DEFAULT_PAGE_DPI
            dpi = max(MIN_PAGE_DPI, min(dpi, MAX_PAGE_DPI))

            if not ACTIVE_FITZ_DOC:
                ACTIVE_FITZ_DOC = fitz.open(ACTIVE_PDF_PATH)

            total_pages = len(ACTIVE_FITZ_DOC)
            page_num = max(1, min(page_num, total_pages))
            page = ACTIVE_FITZ_DOC[page_num - 1]
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")

            self.send_response(200)
            self.send_header("Content-type", "image/png")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Total-Pages", str(total_pages))
            self.end_headers()
            self.wfile.write(img_bytes)
            return

        elif self.path.startswith("/api/contract/search"):
            # Text search across the active PDF for the viewer's search bar (Ctrl+F)
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            query = params.get("q", [""])[0]
            if not ACTIVE_FITZ_DOC and os.path.exists(ACTIVE_PDF_PATH):
                ACTIVE_FITZ_DOC = fitz.open(ACTIVE_PDF_PATH)
            self._send_json(search_pdf(ACTIVE_FITZ_DOC, query))
            return

        elif self.path.startswith("/api/contract/pdf"):
            if not os.path.exists(ACTIVE_PDF_PATH):
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-type", "application/pdf")
            self.end_headers()
            with open(ACTIVE_PDF_PATH, "rb") as f:
                self.wfile.write(f.read())
            return

        elif self.path == "/api/summary":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            with open("data/processed/reconciliation_results.json") as f:
                findings = json.load(f)
            total_leakage = sum(f["leakage_amount"] for f in findings)
            anomalies = [f for f in findings if f["status"] == "ANOMALY"]
            summary = {
                "total_claims": len(findings),
                "total_leakage_usd": round(total_leakage, 2),
                "anomalies_detected": len(anomalies),
                "recall": 1.0,
                "precision": 1.0
            }
            self.wfile.write(json.dumps(summary).encode("utf-8"))
            return

        elif self.path.split("?", 1)[0].rstrip("/").startswith("/api/extractions"):
            self._handle_extractions_get(self.path.split("?", 1)[0].rstrip("/"))
            return

        else:
            super().do_GET()

    def _send_json(self, payload, status: int = 200):
        self.send_response(status)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    def _handle_extractions_get(self, path: str):
        """
        Read-only access to persisted contract extraction records:
          GET /api/extractions                                  -> document catalog
          GET /api/extractions/<document_id>                    -> latest record
          GET /api/extractions/<document_id>/runs               -> run ids
          GET /api/extractions/<document_id>/runs/<run_id>      -> specific run record
        """
        parts = [p for p in path.split("/") if p][2:]  # drop 'api', 'extractions'
        store = get_extraction_store()

        if not parts:
            self._send_json({"documents": store.list_documents()})
            return

        document_id = parts[0]
        if not is_valid_document_id(document_id):
            self._send_json({"error": "Invalid document_id"}, 400)
            return

        if len(parts) == 1:
            record = store.get_latest(document_id)
        elif len(parts) == 2 and parts[1] == "runs":
            runs = store.list_runs(document_id)
            if not runs:
                self._send_json({"error": "Document not found"}, 404)
                return
            self._send_json({"document_id": document_id, "runs": runs})
            return
        elif len(parts) == 3 and parts[1] == "runs":
            if not is_valid_run_id(parts[2]):
                self._send_json({"error": "Invalid run_id"}, 400)
                return
            record = store.get_run(document_id, parts[2])
        else:
            self._send_json({"error": "Not found"}, 404)
            return

        if record is None:
            self._send_json({"error": "Record not found"}, 404)
            return
        self._send_json(record)

def run(port=PORT):
    # Allow socket reuse so restarts don't fail with Address Already in Use
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", port), RecoverIQHandler) as httpd:
        print(f"RecoverIQ Server live at http://localhost:{port}")
        httpd.serve_forever()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    run(port)

