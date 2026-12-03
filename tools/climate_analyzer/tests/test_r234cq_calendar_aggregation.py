"""R2.34C-Q synthetic conservation; independent closed-form expectations."""
from datetime import date, timedelta
from math import isclose, inf, nan
import unittest

from epw_climate_analyzer.calendar_aggregation import (
    Operator, AggregationRule, PeriodValue, aggregate_complete,
)


def records(start, stop, value=1., weight=None):
    return [PeriodValue(start+timedelta(days=i),value,weight)
            for i in range((stop-start).days)]


def aggregate(rows,start,stop,op,source="daily"):
    return aggregate_complete(rows,start=start,stop=stop,source_resolution=source,
                              rule=AggregationRule(op,"fixture-unit","synthetic verified statistic"))


class CalendarConservationTests(unittest.TestCase):
    def test_leap_and_nonleap_february(self):
        for y,n in [(1900,28),(2000,29),(2023,28),(2024,29)]:
            a,b=date(y,2,1),date(y,3,1)
            r=aggregate(records(a,b,2.),a,b,Operator.SUM)
            self.assertEqual((r.expected,r.valid,r.value),(n,n,2*n))

    def test_direct_and_two_stage_annual_conservation(self):
        a,b=date(2024,1,1),date(2025,1,1)
        rows=[PeriodValue(a+timedelta(days=i),float(i+1),float(i%3+1)) for i in range(366)]
        for op in Operator:
            direct=aggregate(rows,a,b,op)
            monthly=[]
            for month in range(1,13):
                m=date(2024,month,1)
                n=date(2024+(month==12),month%12+1,1)
                result=aggregate([r for r in rows if m<=r.label<n],m,n,op)
                monthly.append(PeriodValue(m,result.value,result.weight))
            annual=aggregate(monthly,a,b,op,"monthly")
            self.assertTrue(isclose(direct.value,annual.value,rel_tol=1e-14))
            if op==Operator.SUM:self.assertEqual(direct.value,366*367/2)
            if op==Operator.MIN:self.assertEqual(direct.value,1.)
            if op==Operator.MAX:self.assertEqual(direct.value,366.)
            if op==Operator.WEIGHTED_MEAN:self.assertEqual(direct.weight,732.)

    def test_missing_and_nonfinite_never_become_zero(self):
        a,b=date(2024,2,1),date(2024,3,1)
        rows=records(a,b,0.)
        self.assertEqual(aggregate(rows,a,b,Operator.SUM).value,0.)
        for value in (None,nan,inf,-inf):
            incomplete=rows[:-1]+[PeriodValue(rows[-1].label,value)]
            result=aggregate(incomplete,a,b,Operator.SUM)
            self.assertEqual((result.valid,result.expected,result.value),(28,29,None))
        self.assertIsNone(aggregate(rows[:-1],a,b,Operator.SUM).value)

    def test_weighted_mean_requires_explicit_weights(self):
        a,b=date(2024,1,1),date(2025,1,1)
        monthly=[PeriodValue(date(2024,m,1),float(m),float(m)) for m in range(1,13)]
        r=aggregate(monthly,a,b,Operator.WEIGHTED_MEAN,"monthly")
        self.assertTrue(isclose(r.value,650/78,rel_tol=1e-14))
        for w in (None,0.,-1.,nan,inf):
            rows=monthly[:-1]+[PeriodValue(monthly[-1].label,12.,w)]
            with self.assertRaises(ValueError):
                aggregate(rows,a,b,Operator.WEIGHTED_MEAN,"monthly")

    def test_duplicate_outside_and_partial_refused(self):
        a,b=date(2024,2,1),date(2024,3,1)
        rows=records(a,b)
        for invalid in (rows+[rows[0]],rows+[PeriodValue(b,1.)]):
            with self.assertRaises(ValueError):aggregate(invalid,a,b,Operator.SUM)
        with self.assertRaises(ValueError):aggregate(rows,a,b-timedelta(days=1),Operator.SUM)
        with self.assertRaises(ValueError):aggregate(rows,a,b,Operator.SUM,"hourly")

    def test_unknown_operator_or_missing_evidence_refused(self):
        for op,unit,evidence in (("sum","mm","fixture"),(Operator.SUM,"","fixture"),
                                 (Operator.SUM,"mm","")):
            with self.assertRaises(ValueError):AggregationRule(op,unit,evidence)

if __name__=="__main__":
    unittest.main()
