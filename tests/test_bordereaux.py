import unittest

from src.bordereaux.service import process_bordereaux_file


class TestBordereauxPipeline(unittest.TestCase):
    def test_csv_mapping_validation_and_rollup(self):
        csv_bytes = (
            b"Claim Number,Treaty Reference,Event ID,Gross Incurred,Loss Date,Peril\n"
            b"CL-1,TR-1,CAT-1,125000,2025-01-01,Windstorm\n"
            b"CL-2,TR-1,CAT-1,75000,2025-01-02,Windstorm\n"
        )
        result = process_bordereaux_file("sample.csv", csv_bytes)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["summary"]["source_rows"], 2)
        self.assertEqual(result["summary"]["valid_rows"], 2)
        self.assertEqual(result["rollup"][0]["claim_count"], 2)
        self.assertEqual(result["rollup"][0]["gross_loss_total"], 200000.0)
        self.assertEqual(result["column_mapping"]["claim_id"], "Claim Number")

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            process_bordereaux_file("sample.pdf", b"not a pdf")


if __name__ == "__main__":
    unittest.main()
