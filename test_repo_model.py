import unittest
import numpy as np
from repo_model import build_book, calculate, funding, margin_cash, stress

class MechanicsTests(unittest.TestCase):
    def test_margin_hand_calculation(self):
        self.assertAlmostEqual(float(funding(100,.1)),90)
        self.assertAlmostEqual(float(margin_cash(90,80,.2)),26)
        self.assertEqual(float(margin_cash(90,110,.1)),0)

    def test_inventory_and_cash_identity(self):
        b = calculate(build_book(), {'1 Mo':4.0})
        self.assertTrue((b.reused_value <= b.reverse_market_value).all())
        np.testing.assert_allclose(b.net_cash_raised,b.repo_cash+b.reuse_cash-b.reverse_cash_lent)
        self.assertTrue((b.reuse_haircut >= b.haircut).all())

    def test_stress_boundaries_and_rollover(self):
        b = calculate(build_book(), {'1 Mo':4.0})
        s = stress(b,'base',0,0,0,0)
        np.testing.assert_allclose(s.gross_cash_need,0)
        s = stress(b,'roll',0,100,1,0)
        np.testing.assert_allclose(s.loc[b.term.eq('overnight'),'gross_cash_need'], (b.repo_cash+b.reuse_cash)[b.term.eq('overnight')])
        np.testing.assert_allclose(s.loc[b.term.eq('term'),'gross_cash_need'],0)
        low = stress(b,'low',.5,0,0,0)
        high = stress(b,'high',1,0,0,0)
        self.assertTrue((high.gross_cash_need >= low.gross_cash_need).all())
        recall = stress(b,'recall',0,0,0,1)
        np.testing.assert_allclose(recall.gross_cash_need,b.reuse_cash)

if __name__ == '__main__':
    unittest.main()
