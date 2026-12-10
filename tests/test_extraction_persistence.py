"""Tests for per-field provenance, persisted extraction records, the local JSON store,
and the server persistence wiring. Fully offline: LLM calls are replaced by stub clients."""

import base64
import copy
import io
import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from contract_intelligence import provenance as prov
from contract_intelligence.extractor import MODEL_CASCADE, ContractExtractionEngine
from contract_intelligence.record import UI_ONLY_KEYS, compute_document_id, sha256_file
from contract_intelligence.store import LocalJsonStore, persist_extraction, validate_record

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "test_contracts")
MARINE = os.path.join(DATA_DIR, "Synthetic_Marine_Energy_CatXL_Reinsurance_Contract_2026.pdf")
SEC = os.path.join(DATA_DIR, "SEC_EDGAR_a2171731zs-1a.pdf")


class FailingClient:
    model = "offline"

    def chat_completion(self, **_kw):
        return {"success": False, "error": "offline", "content": None}


class StubClient:
    def __init__(self, model, content):
        self.model, self.content = model, content

    def chat_completion(self, **_kw):
        return {
            "success": True,
            "content": copy.deepcopy(self.content),
            "model": self.model,
            "usage": {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140},
        }


def _contains_key(obj, keys):
    if isinstance(obj, dict):
        return any(k in keys for k in obj) or any(_contains_key(v, keys) for v in obj.values())
    if isinstance(obj, list):
        return any(_contains_key(v, keys) for v in obj)
    return False


class TestFieldProvenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        probe = ContractExtractionEngine(MARINE, client_factory=lambda m: FailingClient())
        cls.real_quote = probe.pages_norm[0][200:250]
        cls.llm_content = {
            "summary": {"umr": "N/A", "cedant": "Harbourline", "type": "Marine Cat XL"},
            "fields": [
                {"id": "contract.currency", "val": "USD", "pg": 1, "q": cls.real_quote, "ov": False, "ov_note": None},
                {"id": "contract.broker", "val": "Fake Broker Ltd", "pg": 2, "q": "this sentence is not in the pdf at all"},
                {"id": "hours.earthquake", "val": None, "pg": None, "q": None},
                {"id": "contract.invented_field", "val": "x", "pg": 1, "q": "y"},
                {"id": "contract.currency", "val": "EUR", "pg": 1, "q": cls.real_quote},
            ],
        }
        cls.stub_res = ContractExtractionEngine(
            MARINE, client_factory=lambda m: StubClient(m, cls.llm_content)
        ).extract_contract(trigger="test")
        cls.offline_res = ContractExtractionEngine(
            MARINE, client_factory=lambda m: FailingClient()
        ).extract_contract(trigger="test")
        cls.by_id = {f["field_id"]: f for f in cls.stub_res["fields"]}

    def test_grounded_llm_value_has_llm_provenance(self):
        f = self.by_id["contract.currency"]
        p = f["provenance"]
        self.assertEqual(f["value"], "USD")
        self.assertEqual(p["source"], prov.SOURCE_LLM)
        self.assertEqual(p["model"], MODEL_CASCADE[0][0])
        self.assertEqual(p["grounding"]["method"], prov.GROUND_EXACT)
        self.assertEqual(p["grounding"]["matched_page"], 1)
        self.assertEqual(p["llm_raw"]["val"], "USD")
        reasons = {(c["source"], c["reason"]) for c in p["rejected_candidates"]}
        self.assertIn((prov.SOURCE_LLM, prov.REJECT_DUPLICATE), reasons)

    def test_ungrounded_llm_value_is_rejected_and_rule_backfills(self):
        f = self.by_id["contract.broker"]
        p = f["provenance"]
        self.assertNotEqual(f["value"], "Fake Broker Ltd")
        self.assertEqual(p["source"], prov.SOURCE_RULE)
        self.assertRegex(p["rule"]["rule_id"], r"^contract\.broker#\d+$")
        rej = p["rejected_candidates"][0]
        self.assertEqual(rej["reason"], prov.REJECT_UNGROUNDED)
        self.assertEqual(rej["raw_val"], "Fake Broker Ltd")

    def test_llm_null_is_recorded_even_when_rule_fills_field(self):
        p = self.by_id["hours.earthquake"]["provenance"]
        self.assertEqual(p["source"], prov.SOURCE_RULE)
        self.assertEqual(p["rejected_candidates"][0]["reason"], prov.REJECT_NULL)

    def test_unknown_field_id_is_discarded_at_run_level(self):
        discarded = self.stub_res["llm"]["discarded_items"]
        self.assertEqual(discarded, [{"index": 3, "raw_id": "contract.invented_field", "reason": prov.REJECT_UNKNOWN_ID}])

    def test_every_field_is_explained(self):
        for res in (self.stub_res, self.offline_res):
            self.assertEqual(len(res["fields"]), 25)
            for f in res["fields"]:
                p = f["provenance"]
                if f["value"] is None:
                    self.assertEqual(p["source"], prov.SOURCE_NONE, f["field_id"])
                    self.assertTrue(p["null_reason"], f["field_id"])
                    self.assertEqual(f["evidence"], [])
                else:
                    self.assertIn(p["source"], (prov.SOURCE_LLM, prov.SOURCE_RULE), f["field_id"])
                    self.assertIsNone(p["null_reason"])
                    self.assertEqual(p["grounding"]["matched_page"], f["evidence"][0]["page"])

    def test_offline_run_records_every_failed_attempt(self):
        llm = self.offline_res["llm"]
        self.assertIsNone(llm["model_used"])
        self.assertEqual(len(llm["attempts"]), len(MODEL_CASCADE))
        self.assertTrue(all(not a["success"] and a["error"] == "offline" for a in llm["attempts"]))
        self.assertEqual(self.offline_res["kpis"]["fields_by_source"][prov.SOURCE_LLM], 0)
        null_reasons = {f["provenance"]["null_reason"] for f in self.offline_res["fields"] if f["value"] is None}
        self.assertTrue(null_reasons <= {prov.NULL_LLM_UNAVAILABLE_NO_RULE, prov.NULL_POST_PROCESSING})

    def test_cascade_fallback_records_both_attempts_and_usage(self):
        def factory(model_id):
            return FailingClient() if model_id == MODEL_CASCADE[0][0] else StubClient(model_id, self.llm_content)

        res = ContractExtractionEngine(MARINE, client_factory=factory).extract_contract()
        llm = res["llm"]
        self.assertEqual(llm["model_used"], MODEL_CASCADE[1][0])
        self.assertEqual([a["success"] for a in llm["attempts"]], [False, True])
        self.assertEqual(llm["total_usage"]["total_tokens"], 140)
        self.assertEqual(len(res["llm_trace"]["responses"]), 2)
        currency = next(f for f in res["fields"] if f["field_id"] == "contract.currency")
        self.assertEqual(currency["provenance"]["model"], MODEL_CASCADE[1][0])

    def test_summary_and_participant_provenance(self):
        self.assertEqual(self.stub_res["summary_provenance"]["cedant"], "llm_summary")
        self.assertIn(self.stub_res["summary_provenance"]["umr"], ("llm_summary", "field:contract.umr", "field:contract.reference", "default"))
        ced = self.stub_res["participants"]["provenance"]["cedant_fields"]
        self.assertEqual(ced["currency"], "field:contract.currency")


class TestRecordAndStore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid_res = ContractExtractionEngine(MARINE, client_factory=lambda m: FailingClient()).extract_contract(trigger="test")
        cls.rejected_res = ContractExtractionEngine(SEC, client_factory=lambda m: FailingClient()).extract_contract(trigger="test")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = LocalJsonStore(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_record_validates_and_excludes_ui_only_data(self):
        record, uris = persist_extraction(self.valid_res, MARINE, store=self.store)
        self.assertEqual(validate_record(record), [])
        self.assertNotIn("schema_violations", record)
        self.assertFalse(_contains_key(record, UI_ONLY_KEYS))
        self.assertEqual(record["document"]["sha256"], sha256_file(MARINE))
        self.assertEqual(record["document"]["document_id"], uris["document_id"])
        self.assertEqual(record["run"]["trigger"], "test")
        self.assertIn("llm_unavailable:deterministic_rules_only", record["warnings"])

    def test_schema_rejects_inconsistent_provenance(self):
        record, _ = persist_extraction(self.valid_res, MARINE, store=self.store)
        bad = copy.deepcopy(record)
        filled = next(f for f in bad["fields"] if f["value"] is not None)
        filled["provenance"]["source"] = "none"
        self.assertTrue(validate_record(bad))

    def test_non_reinsurance_document_is_persisted(self):
        record, _ = persist_extraction(self.rejected_res, SEC, store=self.store)
        self.assertEqual(validate_record(record), [])
        self.assertEqual(record["run"]["status"], "NON_REINSURANCE_DOCUMENT")
        self.assertFalse(record["llm"]["invoked"])
        self.assertTrue(all(f["provenance"]["null_reason"] == prov.NULL_GATEKEEPER for f in record["fields"]))

    def test_same_pdf_creates_versioned_runs_under_one_document(self):
        rec1, u1 = persist_extraction(self.valid_res, MARINE, store=self.store)
        rec2, u2 = persist_extraction(self.valid_res, MARINE, "renamed_copy.pdf", store=self.store)
        self.assertEqual(u1["document_id"], u2["document_id"])
        self.assertEqual(u1["document_id"], compute_document_id(sha256_file(MARINE)))
        self.assertNotEqual(u1["run_id"], u2["run_id"])

        doc_id = u1["document_id"]
        self.assertEqual(sorted(self.store.list_runs(doc_id)), sorted([u1["run_id"], u2["run_id"]]))
        self.assertEqual(self.store.get_latest(doc_id)["run"]["run_id"], u2["run_id"])
        self.assertEqual(self.store.get_run(doc_id, u1["run_id"])["run"]["run_id"], u1["run_id"])
        self.assertTrue(os.path.exists(os.path.join(self._tmp.name, doc_id, "source.pdf")))

        entry = self.store.list_documents()[0]
        self.assertEqual(entry["run_count"], 2)
        self.assertEqual(entry["latest_run_id"], u2["run_id"])
        self.assertEqual(entry["original_filenames"], [os.path.basename(MARINE), "renamed_copy.pdf"])

        trace = self.store.get_llm_trace(doc_id, u2["run_id"])
        self.assertTrue(trace["system_prompt"])
        self.assertTrue(trace["user_prompt"])
        self.assertEqual(len(trace["responses"]), len(MODEL_CASCADE))

    def test_store_rejects_bad_ids_and_path_escape(self):
        with self.assertRaises(ValueError):
            self.store.get_latest("../etc")
        with self.assertRaises(ValueError):
            self.store.get_run("doc_0123456789abcdef", "run_bad")
        with self.assertRaises(ValueError):
            self.store.read_json("../outside.json")
        self.assertIsNone(self.store.get_latest("doc_0123456789abcdef"))


class TestServerPersistence(unittest.TestCase):
    def setUp(self):
        import server
        self.server = server
        self._tmp = tempfile.TemporaryDirectory()
        self._old_store = server._EXTRACTION_STORE
        server._EXTRACTION_STORE = LocalJsonStore(self._tmp.name)

        self.handler = server.RecoverIQHandler.__new__(server.RecoverIQHandler)
        self.handler.send_response = MagicMock()
        self.handler.send_header = MagicMock()
        self.handler.end_headers = MagicMock()
        self.handler.wfile = MagicMock()
        self.handler.headers = {}

    def tearDown(self):
        self.server._EXTRACTION_STORE = self._old_store
        self._tmp.cleanup()

    def _json_written(self):
        return json.loads(self.handler.wfile.write.call_args[0][0].decode("utf-8"))

    def test_sanitize_upload_filename(self):
        s = self.server.sanitize_upload_filename
        self.assertEqual(s("../../evil.pdf"), "evil.pdf")
        self.assertEqual(s("..\\..\\win\\evil.pdf"), "evil.pdf")
        self.assertEqual(s(""), "uploaded_contract.pdf")
        self.assertEqual(s("contract"), "contract.pdf")

    def test_upload_persists_record_and_lists_it(self):
        offline_engine = lambda path: ContractExtractionEngine(path, client_factory=lambda m: FailingClient())
        upload_name = "test_persist_upload_tmp.pdf"
        with open(MARINE, "rb") as f:
            payload = json.dumps({"filename": upload_name, "file_base64": base64.b64encode(f.read()).decode()}).encode()

        self.handler.path = "/api/contract/upload"
        self.handler.headers = {"Content-Length": str(len(payload))}
        self.handler.rfile = io.BytesIO(payload)
        saved_state = (self.server.ACTIVE_PDF_PATH, self.server.ACTIVE_FITZ_DOC, self.server.CACHED_EXTRACTION)
        try:
            with patch.object(self.server, "ContractExtractionEngine", side_effect=offline_engine):
                self.handler.do_POST()
        finally:
            # Release the server's handle on the uploaded PDF (Windows file locking), then restore state
            if self.server.ACTIVE_FITZ_DOC is not saved_state[1] and self.server.ACTIVE_FITZ_DOC is not None:
                self.server.ACTIVE_FITZ_DOC.close()
            self.server.ACTIVE_PDF_PATH, self.server.ACTIVE_FITZ_DOC, self.server.CACHED_EXTRACTION = saved_state
            uploaded = os.path.join("data", "uploaded_contracts", upload_name)
            if os.path.exists(uploaded):
                os.remove(uploaded)

        res = self._json_written()
        self.assertNotIn("llm_trace", res)
        self.assertEqual(len(res["fields"]), 25)
        persistence = res["persistence"]
        self.assertTrue(persistence["persisted"], persistence)
        doc_id, run_id = persistence["document_id"], persistence["run_id"]

        self.handler.path = "/api/extractions"
        self.handler.do_GET()
        listed = self._json_written()["documents"]
        self.assertEqual(listed[0]["document_id"], doc_id)
        self.assertEqual(listed[0]["original_filenames"], [upload_name])

        self.handler.path = f"/api/extractions/{doc_id}/runs/{run_id}"
        self.handler.do_GET()
        self.assertEqual(self._json_written()["run"]["trigger"], "upload")

        self.handler.path = "/api/extractions/not-a-doc-id"
        self.handler.do_GET()
        self.handler.send_response.assert_called_with(400)


if __name__ == "__main__":
    unittest.main()
