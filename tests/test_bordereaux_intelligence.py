import unittest
from src.bordereaux.intelligence import build_bordereaux_intelligence

class BordereauxIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            {"Claim_Reference_CR0104":"MC-001", "UMR":"B0917ME2604512", "Original_Policy_CR0029":"POL-1", "Insured_Name":"Meridian One", "Loss_Date_CR0119":"2026-03-01", "Peril":"Windstorm", "Occurrence_Reference":"EVT-1", "Original_Currency_CR0109":"USD", "Gross_Indemnity_Paid_USD":100000, "Indemnity_Reserve_USD":25000, "LAE_Paid_USD":1000, "LAE_Reserve_USD":500, "_source_row":1},
            {"Claim_Reference_CR0104":"MC-002", "UMR":"B0917ME2604512", "Original_Policy_CR0029":"POL-2", "Insured_Name":"Meridian Two", "Loss_Date_CR0119":"2026-04-01", "Peril":"Fire", "Occurrence_Reference":"EVT-2", "Original_Currency_CR0109":"EUR", "Gross_Indemnity_Paid_USD":200000, "Indemnity_Reserve_USD":0, "LAE_Paid_USD":0, "LAE_Reserve_USD":0, "_source_row":2},
        ]
        self.bdx={"status":"success","filename":"test.xlsx","worksheet":"Claims","headers":list(self.records[0]),"analysis_records":self.records,"issues":[]}
        self.contract={"document":{"umr":"B0917ME2604512"},"fields":[
            {"field_id":"contract.umr","value":"B0917ME2604512"},
            {"field_id":"contract.period","label":"Policy Period","value":"1 January 2026 to 31 December 2026"},
            {"field_id":"contract.currency","label":"Contract Currency","value":"USD"},
            {"field_id":"hours.named_windstorm","label":"Named Windstorm Hours","value":"96 hours"},
        ]}

    def test_profiles_only_relevant_fields_and_recognizes_sop_headers(self):
        result=build_bordereaux_intelligence(self.bdx)
        profile=result["profile"]
        fields={f["field"]:f for f in profile["fields"]}
        self.assertIn("loss_date",fields)
        self.assertEqual(fields["loss_date"]["source_column"],"Loss_Date_CR0119")
        self.assertEqual(fields["original_currency"]["status"],"present")
        self.assertEqual(fields["loss_date"]["populated_rows"],2)
        self.assertNotIn("Submission_ID",[f["source_column"] for f in profile["fields"]])

    def test_compares_excel_fields_to_existing_contract_extraction(self):
        result=build_bordereaux_intelligence(self.bdx,self.contract)
        comparison=result["treaty_comparison"]
        self.assertEqual(comparison["status"],"matched")
        checks={c["contract_field_id"]:c for c in comparison["checks"]}
        self.assertIn("contract.period",checks)
        self.assertEqual(checks["contract.period"]["related_excel_fields"][0]["status"],"present")
        self.assertIn("hours.named_windstorm",checks)

    def test_missing_contract_is_explicit_not_a_failure(self):
        result=build_bordereaux_intelligence(self.bdx,None)
        self.assertEqual(result["treaty_comparison"]["status"],"contract_not_extracted")

    def test_missing_values_are_distinguished_from_missing_columns(self):
        bdx=dict(self.bdx)
        rows=[dict(r) for r in self.records]
        rows[1]["Loss_Date_CR0119"]=""
        bdx["analysis_records"]=rows
        result=build_bordereaux_intelligence(bdx)
        field=next(f for f in result["profile"]["fields"] if f["field"]=="loss_date")
        self.assertEqual(field["status"],"partial")
        self.assertEqual(field["missing_rows"],1)

if __name__=="__main__": unittest.main()
