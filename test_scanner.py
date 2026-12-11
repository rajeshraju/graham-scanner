import unittest
from scanner import evaluate, annual_eps
class ScannerTests(unittest.TestCase):
    def test_green(self):
        info=dict(currentPrice=40,trailingEps=5,bookValue=40,trailingPE=8,priceToBook=1,currentRatio=2.5,dividendYield=2)
        r=evaluate('TEST',info,{y: 2+(y-2016)*.4 for y in range(2016,2026)})
        self.assertEqual(r['score'],8); self.assertEqual(r['signal'],'GREEN'); self.assertAlmostEqual(r['graham_number'],4500**.5)
        self.assertEqual(evaluate('TEST',info,{},75)['signal'],'RED')
    def test_missing(self):
        self.assertEqual(evaluate('TEST',{}, {})['signal'],'N/A')
        self.assertIsNone(evaluate('TEST',{}, {y:1 for y in range(2000,2020,2)})['checks']['10 consecutive profitable years'])
    def test_annual(self):
        r=dict(form='10-K',start='2023-01-01',end='2023-12-31',val=2,filed='2024-02-01')
        f={'facts':{'us-gaap':{'EarningsPerShareDiluted':{'units':{'USD/shares':[r,dict(r,val=3,filed='2025-02-01'),dict(r,start='2023-10-01',val=99)]}}}}}
        self.assertEqual(annual_eps(f),{2023:3})
    def test_split_restates_pre_split_filing(self):
        r=dict(form='10-K',start='2016-10-01',end='2017-09-30',val=9.21,filed='2017-11-03')
        f={'facts':{'us-gaap':{'EarningsPerShareDiluted':{'units':{'USD/shares':[r]}}}}}
        self.assertAlmostEqual(annual_eps(f,[('2020-08-31',4.0)])[2017],9.21/4)
    def test_split_keeps_post_split_filing(self):
        r=dict(form='10-K',start='2017-09-30',end='2018-09-29',val=2.98,filed='2020-10-30')
        f={'facts':{'us-gaap':{'EarningsPerShareDiluted':{'units':{'USD/shares':[r]}}}}}
        self.assertAlmostEqual(annual_eps(f,[('2020-08-31',4.0)])[2018],2.98)
    def test_reverse_split_restates_pre_split_filing(self):
        r=dict(form='10-K',start='2018-01-01',end='2018-12-31',val=0.5,filed='2019-02-01')
        f={'facts':{'us-gaap':{'EarningsPerShareDiluted':{'units':{'USD/shares':[r]}}}}}
        self.assertAlmostEqual(annual_eps(f,[('2020-01-01',0.1)])[2018],5.0)
