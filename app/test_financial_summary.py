import unittest
from financial_summary import acquisition_return


class FinancialReturnTests(unittest.TestCase):
    def test_gross_basis(self):
        self.assertEqual(acquisition_return(10_000_000, 2_000_000)['roi_percent'], 400.)

    def test_receipts_costs_and_target_ceiling(self):
        result = acquisition_return(10_000_000, 2_000_000, 25.)
        self.assertEqual(result['gross_multiple'], 5.)
        self.assertEqual(result['max_acquisition_spend'], 8_000_000)
        # Spending at the calculated ceiling must produce the requested return.
        at_limit = acquisition_return(10_000_000, result['max_acquisition_spend'], 25.)
        self.assertAlmostEqual(at_limit['roi_percent'], 25.)

    def test_loss_zero_receipts_and_impossible_target(self):
        result = acquisition_return(0., 500_000, 25.)
        self.assertEqual(result['roi_percent'], -100.)
        self.assertEqual(result['max_acquisition_spend'], 0)
        self.assertEqual(acquisition_return(1_000_000, 2_000_000)['roi_percent'], -50.)
        self.assertEqual(acquisition_return(1_000_000, 1_000_000)['roi_percent'], 0.)

    def test_invalid_assumptions(self):
        for args in [(1.,0.), (-1.,1.), (1.,1.,-1.), (float('nan'),1.), (1.,float('inf'))]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                acquisition_return(*args)


if __name__ == '__main__':
    unittest.main()
