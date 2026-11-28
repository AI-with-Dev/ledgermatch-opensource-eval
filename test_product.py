import unittest

from product import evaluate


class ProductTests(unittest.TestCase):
    def test_duplicate_payment_reference_is_counted_once(self):
        data = {
            'events': [
                ['PAY1', 'EVT1', '1000'],
                ['PAY1', 'EVT2', '1000'],
                ['PAY1', 'REF1', '-100'],
                ['PAY1', 'REF1', '-100'],
                ['PAY1', 'REF2', '-100'],
            ],
            'settled': [['S1', 'PAY1', '400'], ['S2', 'PAY1', '400']],
            'refunds': [['PAY1', '1000', '200']],
        }

        tables = evaluate(data)

        self.assertEqual(tables[0][2], [('PAY1', 800, 800, 0, 'matched')])
        self.assertEqual(tables[1][2], [('PAY1', 800, 800, 0, 'matched')])
