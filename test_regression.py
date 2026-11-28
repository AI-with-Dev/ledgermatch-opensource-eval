import unittest
from datetime import datetime

from exporter import export_csv, export_filename
from product import evaluate
from workflows import match, net, state


class WorkflowRegressionTests(unittest.TestCase):
    def test_net_counts_duplicate_capture_and_refund_once(self):
        events = [
            ("capture", 2500),
            ("capture", 2500),
            ("refund", -400),
            ("refund", -400),
        ]

        self.assertEqual(net(events), 2100)

    def test_net_keeps_zero_and_mixed_signed_events_distinct_by_id(self):
        events = [
            ("zero", 0),
            ("capture", 125),
            ("refund", -25),
        ]

        self.assertEqual(net(events), 100)

    def test_state_accepts_full_reversal_at_capture_boundary(self):
        self.assertEqual(state(1, 1), "refunded")
        self.assertEqual(state(1, 0), "captured")

    def test_state_rejects_zero_capture_and_negative_refund(self):
        self.assertEqual(state(0, 0), "invalid")
        self.assertEqual(state(100, -1), "invalid")

    def test_match_normalizes_case_hyphens_and_outer_whitespace(self):
        rows = [
            (" pay-100 ", 600),
            ("PAY100", 400),
        ]

        self.assertEqual(match("  PaY-100  ", 1000, rows), "matched")

    def test_match_sums_matching_rows_and_distinguishes_missing(self):
        rows = [
            ("TX-1", 300),
            ("tx-1", 200),
            ("TX-2", 999),
        ]

        self.assertEqual(match(" TX1 ", 500, rows), "matched")
        self.assertEqual(match("TX3", 500, rows), "missing")


class ProductAndExporterRegressionTests(unittest.TestCase):
    def test_evaluate_handles_duplicate_events_and_normalized_settlement_refs(self):
        data = {
            "events": [
                ["  a-pay  ", "EVT-1", "1000"],
                ["  A-PAY  ", "EVT-1", "1000"],
                ["A-PAY", "EVT-2", "-200"],
            ],
            "settled": [
                ["S-1", "apay", "800"],
            ],
            "refunds": [
                ["A-PAY", "1000", "200"],
            ],
        }

        tables = evaluate(data)

        self.assertEqual(
            tables[0][2],
            [("APAY", 800, 800, 0, "matched")],
        )
        self.assertEqual(tables[2][2], [("A-PAY", "partial")])

    def test_csv_and_filename_regression_boundaries(self):
        tables = [
            ("Refund review", ["Payment", "Refund state"], [("A", "refunded")]),
        ]

        csv_bytes = export_csv(tables)
        filename = export_filename(
            "csv",
            run_time=datetime(2026, 11, 28, 9, 5, 7),
        )

        self.assertIn(b"Refund review", csv_bytes)
        self.assertIn(b"A,refunded", csv_bytes)
        self.assertEqual(filename, "ledgermatch-results-20261128-090507.csv")


if __name__ == "__main__":
    unittest.main()
