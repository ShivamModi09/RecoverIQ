"""Integration & regression tests for Contract Element Filters (Phase 1)
and Participant / Cedant Summary Extraction & UI wiring (Phases 2 & 3).
Runs deterministically with zero LLM token consumption.
"""

import os
import unittest

from contract_intelligence.elements import ELEMENT_DEFINITIONS
from contract_intelligence.extractor import ContractExtractionEngine
from src.agents.groq_client import GroqClient


DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "test_contracts")
INDEX_HTML = os.path.join(os.path.dirname(__file__), "..", "static", "index.html")


class TestContractElementsAndParticipants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.offline_llm = GroqClient(api_key="")
        cls.cache = {}

    def _extract(self, filename: str):
        if filename not in self.cache:
            path = os.path.join(DATA_DIR, filename)
            self.assertTrue(os.path.exists(path), f"Missing test fixture: {path}")
            self.cache[filename] = ContractExtractionEngine(path, self.offline_llm).extract_contract()
        return self.cache[filename]

    def test_nine_elements_matrix_across_all_test_pdfs(self):
        expected_inactive = {
            "Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf": set(),
            "Synthetic_Marine_Energy_CatXL_Reinsurance_Contract_2026.pdf": {"stop_loss"},
            "Synthetic_Aviation_Hull_Liability_XL_Reinsurance_Contract_2026.pdf": {"stop_loss"},
            "Synthetic_Space_Launch_InOrbit_Reinsurance_Contract_2026.pdf": {"facultative", "per_risk_xol"},
            "EX-10.20.pdf": {"quota_share", "facultative", "per_risk_xol", "stop_loss"},
            "EX-10.27.pdf": {"quota_share", "facultative", "per_risk_xol", "stop_loss"},
            "EX-10.5.pdf": {
                "attachment", "limits", "aggregation", "facultative", "per_risk_xol", "exclusions", "stop_loss"
            },
            "SEC_EDGAR_a2171731zs-1a.pdf": {eid for eid, _, _, _ in ELEMENT_DEFINITIONS},
        }
        for fname, exp_inact in expected_inactive.items():
            res = self._extract(fname)
            elements = res.get("elements", [])
            self.assertEqual(len(elements), 9, f"{fname} must always expose all 9 filter elements")
            got_inact = {e["id"] for e in elements if not e["active"]}
            self.assertEqual(got_inact, exp_inact, f"Element mismatch for {fname}")

            for e in elements:
                if e["active"]:
                    ev = e["evidence"]
                    self.assertIsNotNone(ev, f"{fname} active element {e['id']} missing evidence")
                    self.assertGreaterEqual(ev["page"], 1)
                    self.assertTrue(ev["quote"])
                    self.assertGreaterEqual(len(ev["rects"]), 1, f"{fname} {e['id']} missing highlight rects")
                else:
                    self.assertIsNone(e["evidence"])

    def test_meridian_participants_and_layers(self):
        res = self._extract("Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf")
        part = res["participants"]
        self.assertIn("Meridian Marine & Energy", part["cedant"]["name"])
        self.assertEqual(part["cedant"]["broker"], "Halyard Re Brokers Limited")
        self.assertEqual(part["reinsurer_count"], 12)

        by_name = {r["name"]: r for r in part["reinsurers"]}
        anc = by_name["Lloyd's Syndicate 7314 (ANC) - Anchorage Marine Syndicate"]
        self.assertIn("Slip leader", anc["role"])
        self.assertEqual(anc["reference"], "ANC26XL0117")
        self.assertEqual([e["layer"] for e in anc["layer_exposures"]], ["Layer 1", "Layer 2", "Layer 3"])
        self.assertEqual(anc["financial_summary"]["net_premium"], "USD 2,319,786")
        self.assertGreater(len(anc["rects"]), 0)

        northgate = by_name["Northgate Reinsurance AG"]
        self.assertEqual(northgate["location"], "Zurich, Switzerland")
        self.assertEqual(northgate["reference"], "NRAG/MAR/2026/8812")
        self.assertEqual(len(northgate["layer_exposures"]), 4)

    def test_synthetic_marine_participants(self):
        res = self._extract("Synthetic_Marine_Energy_CatXL_Reinsurance_Contract_2026.pdf")
        part = res["participants"]
        self.assertIn("HARBOURLINE MARINE", part["cedant"]["name"])
        self.assertEqual(part["reinsurer_count"], 5)
        self.assertEqual(part["cedant"]["total_signed_pct"], "100.0% of 100%")

        lead = part["reinsurers"][0]
        self.assertEqual(lead["name"], "Halcyon Re Ltd")
        self.assertEqual(lead["role"], "Lead Reinsurer")
        self.assertEqual(lead["signed_line_pct"], "35.0% of 100%")
        self.assertEqual(lead["rating"], "A (AM Best) / A+ (S&P)")
        self.assertEqual(len(lead["layer_exposures"]), 3)
        self.assertEqual(lead["financial_summary"]["net_premium"], "USD 3,123,750")

    def test_synthetic_aviation_participants(self):
        res = self._extract("Synthetic_Aviation_Hull_Liability_XL_Reinsurance_Contract_2026.pdf")
        part = res["participants"]
        self.assertEqual(part["reinsurer_count"], 5)
        self.assertEqual(part["cedant"]["total_signed_pct"], "100.0% of 100%")

        lead = part["reinsurers"][0]
        self.assertEqual(lead["name"], "Altair Reinsurance Ltd")
        self.assertEqual(lead["signed_line_pct"], "30.0% of 100%")
        self.assertEqual(len(lead["layer_exposures"]), 4)
        self.assertEqual(lead["financial_summary"]["net_premium"], "USD 3,111,750")

    def test_synthetic_space_participants_and_collateral(self):
        res = self._extract("Synthetic_Space_Launch_InOrbit_Reinsurance_Contract_2026.pdf")
        part = res["participants"]
        self.assertEqual(part["reinsurer_count"], 5)
        by_name = {r["name"]: r for r in part["reinsurers"]}
        vanguard = by_name["Vanguard Celestial Re AG"]
        self.assertEqual(vanguard["collateral"], "No")
        self.assertEqual(len(vanguard["layer_exposures"]), 3)
        self.assertEqual(vanguard["financial_summary"]["net_premium"], "USD 9,566,700")
        self.assertEqual(by_name["Helios Mutual Re Ltd"]["collateral"], "Yes")

    def test_sec_redacted_and_rejected_docs(self):
        for sec_doc in ("EX-10.20.pdf", "EX-10.27.pdf", "EX-10.5.pdf"):
            res = self._extract(sec_doc)
            part = res["participants"]
            self.assertEqual(part["reinsurer_count"], 0)
            self.assertIsNotNone(part["cedant"]["name"], f"{sec_doc} missing fallback Cedant")
            self.assertIn("omitted or redacted", part["status_note"])

        rejected = self._extract("SEC_EDGAR_a2171731zs-1a.pdf")
        self.assertEqual(rejected["status"], "NON_REINSURANCE_DOCUMENT")
        self.assertEqual(rejected["participants"]["reinsurer_count"], 0)

    def test_frontend_html_contains_elements_and_participant_summary_hooks(self):
        with open(INDEX_HTML, "r", encoding="utf-8") as f:
            html = f.read()
        for required_id in (
            'id="fields-toolbar"',
            '.filter-btn.deactivated',
            'id="btn-participant-summary"',
            'id="participant-summary-view"',
            'id="cedant-summary-banner"',
            'id="reinsurer-selector-list"',
            'id="reinsurer-detail-panel"',
            'function toggleElementFilter',
            'function renderParticipantSummary',
            'function selectReinsurer',
        ):
            self.assertIn(required_id, html, f"Frontend missing required UI hook: {required_id}")


if __name__ == "__main__":
    unittest.main()
