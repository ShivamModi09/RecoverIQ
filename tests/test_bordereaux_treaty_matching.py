import unittest
from src.bordereaux.treaty_matching import match_bordereaux_to_contract, normalize_umr

class TreatyMatchingTests(unittest.TestCase):
    def setUp(self):
        self.bdx = {"status":"success", "preview":[
            {"claim_id":"C1","treaty_id":"B0917-ME-2604512","gross_loss_usd":100.0,"loss_date":"2026-03-01"},
            {"claim_id":"C2","treaty_id":"OTHER-1","gross_loss_usd":50.0,"loss_date":"2026-04-01"}
        ]}
        self.contract = {"document":{"umr":"B0917ME2604512","filename":"test.pdf"},"fields":[
            {"field_id":"contract.umr","value":"B0917ME2604512","confidence":0.99},
            {"field_id":"contract.period","value":"1 January 2026 to 31 December 2026","confidence":0.95}
        ]}
    def test_normalize_umr(self):
        self.assertEqual(normalize_umr("b0917-me 2604512"), "B0917ME2604512")
    def test_exact_and_nonmatching_treaties(self):
        result=match_bordereaux_to_contract(self.bdx,self.contract)
        self.assertEqual(result["match_status"],"PARTIAL_MATCH")
        self.assertEqual(result["matched_claims"],1)
        self.assertEqual(result["unmatched_claims"],1)
    def test_missing_contract_umr_needs_review(self):
        contract={"document":{},"fields":[{"field_id":"contract.umr","value":None}]}
        result=match_bordereaux_to_contract(self.bdx,contract)
        self.assertEqual(result["match_status"],"CONTRACT_UMR_MISSING")

if __name__ == "__main__": unittest.main()
