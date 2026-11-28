import csv
import io
import json
import re
import unittest
from datetime import datetime
from io import StringIO
from pathlib import Path
from urllib.parse import urlencode

from app import Handler, _evaluate_values, render
from exporter import export_csv, export_filename, export_pdf

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class ExporterTests(unittest.TestCase):
    def _sample_tables(self):
        sample = json.loads((FIXTURES / "sample_input.json").read_text(encoding="utf-8"))
        tables, _, _ = _evaluate_values(sample)
        return tables, sample

    def test_csv_contents_for_sample_input(self):
        tables, _ = self._sample_tables()
        raw = export_csv(tables).decode("utf-8")
        rows = list(csv.reader(StringIO(raw)))

        self.assertEqual(rows[0], ["Follow-up exceptions"])
        self.assertEqual(
            rows[1],
            ["Payment", "Expected (paise)", "Settled (paise)", "Difference (paise)", "Result"],
        )
        self.assertEqual(rows[2], ["A", "1000", "1000", "0", "matched"])
        self.assertEqual(rows[3], ["B", "800", "750", "50", "short"])
        self.assertEqual(rows[4], [])
        self.assertEqual(rows[5], ["All payments"])
        self.assertIn(["Refund review"], rows)
        self.assertIn(["B", "partial"], rows)

        # No rupee symbol or decimal point in money values
        self.assertNotIn("₹", raw)
        self.assertNotIn(".", raw)

    def test_pdf_structure_and_long_table_pagination(self):
        # Create a long table with 90 rows so it spans multiple pages
        long_rows = [(f"PAY{i:03d}", 1000 + i, 1000, i, "short") for i in range(1, 91)]
        headers = ["Payment", "Expected (paise)", "Settled (paise)", "Difference (paise)", "Result"]
        tables = [
            ("Follow-up exceptions", headers, long_rows),
            ("All payments", headers, long_rows),
            ("Refund review", ["Payment", "Refund state"], [("PAY001", "captured")]),
        ]
        run_time = datetime(2026, 11, 28, 15, 10, 0)
        pdf_bytes = export_pdf(tables, run_time=run_time)

        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf_bytes.endswith(b"%%EOF\n"))

        text = pdf_bytes.decode("latin-1")
        # Verify xref offset points to 'xref'
        m_xref = re.search(r"startxref\n(\d+)\n%%EOF", text)
        self.assertIsNotNone(m_xref)
        xref_off = int(m_xref.group(1))
        self.assertEqual(pdf_bytes[xref_off : xref_off + 4], b"xref")

        # Extract page count from /Pages object
        m_count = re.search(r"/Type /Pages /Kids \[[^\]]+\] /Count (\d+)", text)
        self.assertIsNotNone(m_count)
        page_count = int(m_count.group(1))
        self.assertGreaterEqual(page_count, 4)

        # Extract content streams for each page
        streams = re.findall(r"stream\n(.*?)\nendstream", text, flags=re.DOTALL)
        self.assertEqual(len(streams), page_count)

        # Heading with run time on page 1
        self.assertIn("2026-11-28 15:10:00", streams[0])

        # Repeated header row on every page and footer page numbers
        for idx, stream in enumerate(streams, start=1):
            unescaped = stream.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
            self.assertIn(f"Page {idx} of {page_count}", unescaped)
            self.assertIn("Expected (paise)", unescaped)

        # No rupee symbols or decimal points in money values
        self.assertNotIn("₹", text)
        self.assertNotIn("Rs", text)
        for stream in streams:
            for line in stream.splitlines():
                if "PAY" in line:
                    self.assertNotRegex(line, r"\d+\.\d+")

    def test_empty_rows_export_cleanly(self):
        tables = [
            ("Follow-up exceptions", ["Payment", "Expected (paise)"], []),
            ("All payments", ["Payment", "Expected (paise)"], []),
            ("Refund review", ["Payment", "Refund state"], []),
        ]
        csv_text = export_csv(tables).decode("utf-8")
        self.assertIn("Follow-up exceptions", csv_text)
        self.assertIn("Refund review", csv_text)

        pdf_bytes = export_pdf(tables, run_time=datetime(2026, 11, 28, 15, 0, 0))
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        pdf_text = pdf_bytes.decode("latin-1").replace("\\(", "(").replace("\\)", ")")
        self.assertIn("(No items to show.)", pdf_text)
        self.assertIn("Page 1 of 1", pdf_text)

    def test_filename_format(self):
        dt = datetime(2026, 11, 28, 9, 5, 7)
        self.assertEqual(export_filename("csv", dt), "ledgermatch-results-20261128-090507.csv")
        self.assertEqual(export_filename("pdf", dt), "ledgermatch-results-20261128-090507.pdf")

    def _invoke_handler(self, method, path, body=b""):
        class DummyHandler(Handler):
            def __init__(self, req_body):
                self.path = path
                self.headers = {"Content-Length": str(len(req_body))}
                self.rfile = io.BytesIO(req_body)
                self.wfile = io.BytesIO()
                self.status_code = None
                self.sent_headers = {}

            def send_response(self, code, message=None):
                self.status_code = code

            def send_header(self, keyword, value):
                self.sent_headers[keyword] = value

            def end_headers(self):
                pass

            def send_error(self, code, message=None, explain=None):
                self.status_code = code

        h = DummyHandler(body)
        if method == "GET":
            h.do_GET()
        else:
            h.do_POST()
        return h.status_code, h.sent_headers, h.wfile.getvalue()

    def test_http_export_routes_and_buttons(self):
        html = render({})
        self.assertIn("Download CSV", html)
        self.assertIn("Download PDF", html)
        self.assertIn('formaction="/export/csv"', html)
        self.assertIn('formaction="/export/pdf"', html)

        _, sample = self._sample_tables()
        body = urlencode(sample).encode("utf-8")

        status, headers, csv_data = self._invoke_handler("POST", "/export/csv", body)
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertRegex(headers["Content-Disposition"], r'ledgermatch-results-\d{8}-\d{6}\.csv')
        self.assertIn(b"Follow-up exceptions", csv_data)

        status, headers, pdf_data = self._invoke_handler("POST", "/export/pdf", body)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/pdf")
        self.assertRegex(headers["Content-Disposition"], r'ledgermatch-results-\d{8}-\d{6}\.pdf')
        self.assertTrue(pdf_data.startswith(b"%PDF-1.4"))

        # Invalid input on export renders alert without traceback
        bad_body = urlencode({"events": "bad", "settled": "S1,A,100", "refunds": "A,100,0"}).encode("utf-8")
        status, headers, err_html = self._invoke_handler("POST", "/export/pdf", bad_body)
        self.assertEqual(status, 200)
        self.assertIn(b'role="alert"', err_html)
        self.assertNotIn(b"Traceback", err_html)
