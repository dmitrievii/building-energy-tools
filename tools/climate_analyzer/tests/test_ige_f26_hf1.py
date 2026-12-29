"""Regression with the exact user-provided original Graz TMYx bytes."""
from hashlib import sha256
import csv
import gzip
import io
from pathlib import Path
import unittest

import numpy as np
from epw_climate_analyzer.engine.f1_base import admit_base, epw_reference, MK, COLLOCATED
from epw_climate_analyzer.engine.f26_epw_reference import inspect_reference
from epw_climate_analyzer.engine.f1_sources import SignalRequest

FIXTURE=Path(__file__).parent/"fixtures/f26_hf1/graz_tmyx.epw.gz"
PIN="8cb0ffa660b155f616fe249e0b6ea01714c4a8090af4c1ef7ce61a8758e307c1"

def original():
    raw=gzip.decompress(FIXTURE.read_bytes())
    if sha256(raw).hexdigest()!=PIN: raise AssertionError("F26_GRAZ_ORIGINAL_CHANGED")
    return raw

def rows(raw=None):
    return list(csv.reader(io.StringIO((raw or original()).decode("utf-8-sig"))))

def variant(mutator):
    r=rows();mutator(r)
    out=io.StringIO(newline="");csv.writer(out,lineterminator="\n").writerows(r)
    return out.getvalue().encode()

def admit(raw,**kw):
    return admit_base(raw,calendar_kind=kw.pop("calendar_kind","REPRESENTATIVE_YEAR"),
                      pressure_contract=COLLOCATED,water_curve=MK,**kw)

def synthetic_hourly_sidecar():
    """Only a test control, NOT a provider RAIN file or source verification."""
    return ("\n".join(str(float(r[33])/1000) for r in rows()[8:])+"\n").encode()

class F26HF1(unittest.TestCase):
    def test_exact_original_documented_period_and_all_calendar_rows(self):
        raw=original();r=rows(raw);meta=inspect_reference(raw)
        self.assertTrue(meta["representative"]);self.assertEqual(meta["reference_window"],[2004,2018])
        self.assertEqual(len(meta["selected_month_years"]),12)
        self.assertEqual(len(r)-8,8760)
        self.assertEqual({x[4] for x in r[8:]},{"0"})
        self.assertEqual(sum(float(x[33])>0 and float(x[34])==0 for x in r[8:]),265)
        with self.assertRaisesRegex(ValueError,"F1_LIQUID_RAIN_REQUIRES_ONE_HOUR_ACCUMULATION_PERIOD line=226; 265"):
            admit(raw)
        with self.assertRaisesRegex(ValueError,"TMY_IS_NOT"):
            admit(raw,calendar_kind="ACTUAL_YEAR")

    def test_uniform_minute_zero_and_sixty_exact_same_hourly_physics(self):
        companion=synthetic_hourly_sidecar()
        a=admit(original(),rain_sidecar=companion)
        b=admit(variant(lambda r:[x.__setitem__(4,"60") for x in r[8:]]),rain_sidecar=companion)
        self.assertEqual(a.identity["EPW_clock_admission"],"UNIFORM_MINUTE_ZERO_HOUR_1_TO_24_NO_SHIFT")
        self.assertEqual(a.epw,original())
        np.testing.assert_array_equal(a.data.to_numpy(),b.data.to_numpy())
        self.assertTrue(a.data.index.equals(b.data.index))
        self.assertEqual(a.identity["rain_period_admission"]["positive_zero_period_rows"],265)
        self.assertEqual(a.identity["source_provenance"]["reference_window"],[2004,2018])
        self.assertEqual(len(a.data),8760)
        ref,e=epw_reference(a,a,(2004,2018),a.identity["source_provenance"]["period_evidence"])
        self.assertEqual(len(ref),12);self.assertEqual(e["reference_window"],[2004,2018])
        req=SignalRequest(*a.identity["signal_site"],(2004,2018),(2040,2059))
        self.assertEqual(len(req.jobs),315)
        self.assertIn(("historical",2014,"tas"),req.jobs)
        self.assertIn(("ssp245",2015,"tas"),req.jobs)
        with self.assertRaisesRegex(ValueError,"MUST_MATCH_DOCUMENTED_PERIOD"):
            epw_reference(a,a,(2002,2014),"different period")

    def test_wrong_minute_mixed_hour_duplicate_and_reorder_fail_with_line(self):
        changes=(lambda r:r[8].__setitem__(4,"30"),
                 lambda r:r[9].__setitem__(4,"60"),
                 lambda r:r[9].__setitem__(3,"1"),
                 lambda r:r.__setitem__(9,r[8].copy()),
                 lambda r:r.__setitem__(slice(8,10),r[8:10][::-1]))
        for change in changes:
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,"WRONG_EPW_HOUR line="):
                admit(variant(change),rain_sidecar=synthetic_hourly_sidecar())

    def test_conflicting_reference_evidence_is_never_guessed(self):
        for old,new in (("#years=[15]","#years=[14]"),("Jan=2011","Jan=2001"),("Jan=2011","Jan=2010")):
            with self.subTest(new=new),self.assertRaisesRegex(ValueError,"F26_EPW_"):
                inspect_reference(variant(lambda r:r[5].__setitem__(1,r[5][1].replace(old,new))))
        undec=variant(lambda r:r[5].__setitem__(1,"TMY; no period documentation"))
        self.assertIsNone(inspect_reference(undec)["reference_window"])

    def test_rain_companion_is_not_a_waiver(self):
        with self.assertRaisesRegex(ValueError,"SIDECAR_HOURLY_CENSUS_OR_AMOUNTS_MISMATCH"):
            admit(original(),rain_sidecar=b"0\n"*8760)
        with self.assertRaisesRegex(ValueError,"SIDECAR_HOURLY_CENSUS_OR_AMOUNTS_MISMATCH"):
            admit(original(),rain_sidecar=synthetic_hourly_sidecar().splitlines()[0])
        with self.assertRaisesRegex(ValueError,"ONE_HOUR_ACCUMULATION"):
            admit(variant(lambda r:r[225].__setitem__(34,"3")),rain_sidecar=synthetic_hourly_sidecar())
        # Physical checks remain active after a matching rain companion.
        with self.assertRaisesRegex(ValueError,"F1_BASE_MISSING_OR_OUT_OF_RANGE"):
            admit(variant(lambda r:r[8].__setitem__(6,"99.9")),rain_sidecar=synthetic_hourly_sidecar())

if __name__=="__main__":unittest.main()
