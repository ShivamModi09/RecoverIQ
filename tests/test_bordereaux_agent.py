import unittest
from src.bordereaux.agent import analyze_bordereaux

class BordereauxAgentTests(unittest.TestCase):
    def test_missing_information_is_flagged(self):
        r=analyze_bordereaux([{"claim_id":"C1","treaty_id":"T1","gross_loss_usd":100,"source_row":2}])
        self.assertGreater(r["summary"]["missing_information"],0)
    def test_potential_duplicate_with_different_claim_ids(self):
        rows=[{"claim_id":"C1","treaty_id":"T1","insured_name":"Acme Ltd","loss_date":"2026-01-02","gross_loss_usd":1000,"peril":"Fire","source_row":2},{"claim_id":"C2","treaty_id":"T1","insured_name":" ACME LTD ","loss_date":"2026-01-02","gross_loss_usd":1000,"peril":"Fire","source_row":3}]
        r=analyze_bordereaux(rows); self.assertEqual(r["summary"]["potential_duplicates"],1)
    def test_anomaly_screening_requires_minimum_sample(self):
        rows=[{"claim_id":f"C{i}","treaty_id":"T","gross_loss_usd":v,"source_row":i+2} for i,v in enumerate([100,110,120,130,10000])]
        r=analyze_bordereaux(rows); self.assertEqual(r["summary"]["anomalies"],1)
    def test_duplicate_findings_do_not_merge_records(self):
        rows = [
            {"claim_id": "C1", "treaty_id": "T1", "insured_name": "Acme",
             "loss_date": "2026-01-02", "gross_loss_usd": 1000, "peril": "Fire"},
            {"claim_id": "C2", "treaty_id": "T1", "insured_name": "Acme",
             "loss_date": "2026-01-02", "gross_loss_usd": 1000, "peril": "Fire"}
        ]

        r = analyze_bordereaux(rows)
        self.assertEqual(r["records_analyzed"], 2)

        duplicates = [
            f for f in r["findings"]
            if f["type"] == "potential_duplicate"
        ]

        self.assertTrue(duplicates)
        self.assertEqual(len(duplicates[0]["claim_ids"]), 2)
if __name__=="__main__": unittest.main()
