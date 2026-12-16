import unittest

from src.bordereaux.agent import analyze_bordereaux


class BordereauxAgentAliasTests(unittest.TestCase):
    def test_meridian_sop_headers_are_recognized(self):
        rows = [{
            "Claim_Reference_CR0104": "MC-001",
            "Original_Currency_CR0109": "USD",
            "Loss_Date_CR0119": "2026-02-11",
            "Original_Policy_CR0029": "POL-ME-001",
            "Insured_Name": "Pelican Ridge Energy LLC",
            "UMR": "B0917ME2604512",
            "gross_loss_usd": 10_000_000,
        }]
        result = analyze_bordereaux(rows)
        self.assertEqual(result["summary"]["missing_information"], 0)

    def test_canonical_aliases_are_recognized_case_and_punctuation_insensitively(self):
        rows = [{
            "claim_id": "C-1",
            "loss date": "2026-01-01",
            "Original Currency CR0109": "EUR",
            "Policy Ref": "P-1",
        }]
        result = analyze_bordereaux(rows)
        self.assertEqual(result["summary"]["missing_information"], 0)

    def test_truly_missing_mandatory_fields_are_reported(self):
        result = analyze_bordereaux([{"claim_id": "C-1"}])
        self.assertEqual(result["summary"]["missing_information"], 3)
        fields = {f["source_field"] for f in result["findings"]}
        self.assertEqual(fields, {"loss_date", "original_currency", "policy_number"})

    def test_outlier_remains_a_low_confidence_screening_signal(self):
        rows = [
            {"claim_id": f"C-{i}", "gross_loss_usd": amount}
            for i, amount in enumerate([1, 2, 3, 4, 5, 100], start=1)
        ]
        result = analyze_bordereaux(rows)
        anomaly = [f for f in result["findings"] if f["type"] == "anomaly"]
        self.assertEqual(len(anomaly), 1)
        self.assertEqual(anomaly[0]["confidence"], "low")

    def test_no_automatic_merge_or_deletion(self):
        result = analyze_bordereaux([{"claim_id": "C-1"}, {"claim_id": "C-2"}])
        self.assertNotIn("merged_records", result)
        self.assertNotIn("deleted_records", result)


if __name__ == "__main__":
    unittest.main()
