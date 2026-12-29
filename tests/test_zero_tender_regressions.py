"""Contract tests for the existing scripts/filing_parser.py. No production code changed.
Run from repository root: py -3 -m unittest discover -s tests -p 'test_*.py' -v
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    from filing_parser import parse
except ImportError as exc:
    raise RuntimeError('Copy tests into repository root alongside scripts/ and install existing parser dependencies') from exc

FIXTURE = json.loads((ROOT / 'tests/fixtures/crescent_2026_12_28.json').read_text(encoding='utf-8'))


def run(text):
    return parse(('<html><body>' + text + '</body></html>').encode(), 'SC TO-I/A', '2026-12-28')


def headlines(findings):
    return ' | '.join(f.get('headline', '') for f in findings).lower()


def metric_values(findings, key):
    return [str(f.get('metrics', {}).get(key)) for f in findings if key in f.get('metrics', {})]


class ZeroTenderRegression(unittest.TestCase):
    def test_crescent_zero_tenders(self):
        findings = run(FIXTURE['text'])
        self.assertIn('0', metric_values(findings, 'requested_shares'), findings)
        # A commitment not to buy shares is a prospective outcome, not a completed purchase.
        self.assertIn('0', metric_values(findings, 'expected_purchase_shares'), findings)
        self.assertNotIn('tender offer amended', headlines(findings))
        self.assertNotIn('fund changed offer terms', headlines(findings))
        self.assertTrue(any('zero shares' in (f.get('evidence', '') + ' ' + f.get('detail', '')).lower() for f in findings), findings)

    def test_equivalent_zero_tender_phrasings(self):
        for phrase in (
            'No shares were validly tendered under the offer.',
            'Zero shares were tendered pursuant to the offer.',
            'A total of zero shares were validly tendered pursuant to the offer.',
            'The company received no valid tenders before the offer expired.',
            'No repurchase requests were received under the tender offer.',
        ):
            with self.subTest(phrase=phrase):
                findings = run('The tender offer expired on December 24, 2026. ' + phrase)
                self.assertIn('0', metric_values(findings, 'requested_shares'), findings)

    def test_no_purchase_is_not_completed_repurchase(self):
        findings = run(FIXTURE['text'])
        self.assertNotIn('repurchase results reported', headlines(findings))
        self.assertNotIn('fund changed offer terms', headlines(findings))
        self.assertNotIn('0', metric_values(findings, 'repurchased_shares'),
                         'Future non-purchase must not be presented as already completed repurchase')

    def test_checkbox_boilerplate_never_proves_terms_changed(self):
        text = ('Check the appropriate boxes below to designate any transactions to which the statement relates: '
                'issuer tender offer subject to Rule 13e-4. amendment to Schedule 13D under Rule 13d-2. '
                'The Offer expired at 11:59 p.m., Eastern Time, on December 24, 2026.')
        self.assertNotIn('fund changed offer terms', headlines(run(text)))

    def test_zero_requests_not_confused_with_offer_limit(self):
        findings = run('The Fund offered to repurchase up to 5% of outstanding shares. '
                       'A total of zero shares were validly tendered pursuant to the offer.')
        self.assertIn('0', metric_values(findings, 'requested_shares'))
        self.assertNotIn('5%', metric_values(findings, 'requested_percent'))

    def test_positive_tenders_not_mislabeled_zero(self):
        findings = run('The Company received valid tenders for 1,250,000 shares under the offer. '
                       'The offer expired December 24, 2026.')
        self.assertNotIn('0', metric_values(findings, 'requested_shares'))


if __name__ == '__main__':
    unittest.main()
