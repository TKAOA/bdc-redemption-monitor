import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from filing_parser import html_text, parse, results_8k
import inspect
import filing_parser

print("PARSER FILE:", filing_parser.__file__)
print("RESULTS_8K SOURCE:")
print(inspect.getsource(filing_parser.results_8k))
print("DIRECT TEST:", filing_parser.results_8k([
    {"headline": "no shares tendered"}
]))

class FilingParserTests(unittest.TestCase):
    def test_html_text_extracts_visible_content(self):
        content = b"<html><style>.hidden{}</style><body><p>No shares tendered.</p></body></html>"

        self.assertEqual(html_text(content), "No shares tendered.")

    def test_tender_offer_expiration_is_detected(self):
        content = (
            b"<html><body><p>This notice states that the tender offer has expired "
            b"and no shares were accepted for purchase under the terms described in the filing.</p></body></html>"
        )

        findings = parse(content, "SC TO-I", "2026-12-27")

        headlines = {finding["headline"] for finding in findings}
        self.assertIn("no shares accepted", headlines)

    def test_8k_tender_result_is_mapped_to_results_feed(self):
        findings = [{"headline": "no shares tendered"}]

        self.assertTrue(results_8k(findings))


if __name__ == "__main__":
    unittest.main()
