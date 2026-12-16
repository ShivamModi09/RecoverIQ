"""Regression tests for deterministic marine XL schedule and endorsement extraction."""
import os
import unittest

from contract_intelligence.extractor import ContractExtractionEngine


class MarineScheduleSupplementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf_path = os.path.join(
            "data", "test_contracts", "Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
        )
        if not os.path.exists(cls.pdf_path):
            raise unittest.SkipTest("Meridian treaty fixture is not available")
        cls.engine = ContractExtractionEngine(pdf_path=cls.pdf_path)
        cls.fields = cls.engine._marine_schedule_supplement()

    def test_all_four_layers_are_extracted_with_page_evidence(self):
        expected = {
            "coverage.layer_1_or_sec_a": ("15,000,000", "10,000,000"),
            "coverage.layer_2_or_sec_b": ("25,000,000", "25,000,000"),
            "coverage.layer_3_or_sec_c": ("50,000,000", "50,000,000"),
            "coverage.layer_4_plus": ("75,000,000", "100,000,000"),
        }
        for field_id, (limit, retention) in expected.items():
            with self.subTest(field_id=field_id):
                field = self.fields[field_id]
                self.assertIn(f"limit USD {limit}", field["value"])
                self.assertIn(f"retention USD {retention}", field["value"])
                self.assertTrue(field["evidence"])
                self.assertEqual(field["evidence"][0]["page"], 3)

    def test_layer_one_endorsement_is_separately_flagged(self):
        field = self.fields["coverage.layer_1_or_sec_a"]
        self.assertTrue(field["has_endorsement_override"])
        self.assertIn("12,500,000", field["override_details"])
        self.assertIn("37,500,000", field["override_details"])
        self.assertIn(30, [e["page"] for e in field["evidence"]])

    def test_aad_and_participation_are_extracted(self):
        self.assertIn("5,000,000", self.fields["coverage.aggregate_deductible"]["value"])
        self.assertIn("95%", self.fields["programme.order_and_security"]["value"])

    def test_endorsement_one_hours_and_cash_loss_overrides(self):
        wind = self.fields["hours.named_windstorm"]
        self.assertTrue(wind["has_endorsement_override"])
        self.assertIn("96 consecutive hours", wind["value"])
        cash = self.fields["financial.lae_and_cash_loss"]
        self.assertTrue(cash["has_endorsement_override"])
        self.assertIn("5,000,000", cash["value"])

    def test_reinsured_and_contract_type_have_page_three_evidence(self):
        self.assertIn("Meridian Marine", self.fields["contract.reinsured"]["value"])
        self.assertIn("Excess of Loss", self.fields["contract.type"]["value"])
        self.assertEqual(self.fields["contract.reinsured"]["evidence"][0]["page"], 3)


if __name__ == "__main__":
    unittest.main()
