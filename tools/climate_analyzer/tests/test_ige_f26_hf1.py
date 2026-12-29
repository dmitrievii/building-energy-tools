"""Regression with the exact user-provided original Graz TMYx bytes."""
from hashlib import sha256
import csv
import gzip
import io
import math
from pathlib import Path
import unittest

import numpy as np
from epw_climate_analyzer.engine.f1_base import admit_base, admit_uploaded_epw, epw_reference, MK, COLLOCATED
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
        base=admit_uploaded_epw(raw,calendar_kind="REPRESENTATIVE_YEAR")
        self.assertEqual(base.epw,raw)
        self.assertEqual(base.identity["rain_period_admission"]["source_annual_liquid_mm"],989.3)
        self.assertEqual(base.identity["rain_period_admission"]["positive_zero_period_rows"],265)
        self.assertEqual(base.identity["rain_period_admission"]["source_monthly_liquid_mm"],
                         [math.fsum(float(x[33]) for x in r[8:] if int(x[1])==m) for m in range(1,13)])
        np.testing.assert_array_equal(base.data["liquid_precipitation_depth_mm"],[float(x[33]) for x in r[8:]])
        np.testing.assert_array_equal(base.vapour_state()[1],base.data["atmospheric_station_pressure_pa"])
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

    def test_hf2_full_morph_original_with_synthetic_climate_change(self):
        from epw_climate_analyzer.engine.f1 import morph_selected
        from epw_climate_analyzer.engine.future import P, PR
        base=admit_uploaded_epw(original(),calendar_kind="REPRESENTATIVE_YEAR")
        ref,e=epw_reference(base,base,(2004,2018),base.identity["source_provenance"]["period_evidence"])
        req=SignalRequest(*base.identity["signal_site"],(2004,2018),(2040,2059))
        # Deliberately synthetic: the retained NASA packet is for a different point/period.
        sig={m: {"midrange_delta_K":1., "dtr_ratio":1., "huss_ratio":1.,
            "historical_midrange_sorted_c":[-3.,0.,3.], "future_midrange_sorted_c":[-2.,1.,4.],
            "rsds_ratio":1., "rlds_ratio":1., "sfcWind_ratio":1., "pr_ratio":1.1,
            "NASA_hurs_delta_pp_DIAGNOSTIC_NOT_ENFORCED":0.} for m in range(1,13)}
        kwargs=dict(reference_evidence=e,nex_evidence={"source_packet_sha256":"0"*64,"grid":[46.875,15.375],"kind":"SYNTHETIC_CONTROL"})
        with self.assertRaisesRegex(ValueError,"LIQUID_RAIN_PROXY_REQUIRED"):
            morph_selected(base,ref,sig,req,**kwargs)
        out,epw,ledger,screen=morph_selected(base,ref,sig,req,allow_liquid_precipitation_proxy=True,**kwargs)
        rain="liquid_precipitation_depth_mm"
        self.assertEqual(len(out.data),8760)
        self.assertEqual(screen["F1_monthly_EPW_readback"],"PASS")
        self.assertEqual(screen["hard_failure_count"],0)
        self.assertNotIn(PR,out.data)
        self.assertFalse(out.diagnostics["total_precipitation_available"])
        self.assertEqual(base.epw,original())
        np.testing.assert_array_equal(out.data[P],base.data[P])
        for m in range(1,13):
            ix=base.request.local_starts.month==m
            self.assertAlmostEqual(out.data.loc[ix,rain].sum(),base.data.loc[ix,rain].sum()*1.1,places=9)
        self.assertAlmostEqual(out.data[rain].sum(),1088.23,places=9)

    def test_hf2_bad_depth_and_duration_remain_rejected(self):
        for col,value in ((33,"-1"),(33,"999"),(33,"nan"),(34,"nan"),(34,"-1"),(34,"99"),(34,"2")):
            with self.subTest(col=col,value=value),self.assertRaises(ValueError):
                admit(variant(lambda r:r[225].__setitem__(col,value)))
        with self.assertRaisesRegex(ValueError,"ONE_HOUR_ACCUMULATION"):
            admit(original(),source_kind="IGE_H1_STATION_YEAR")
        b=admit(original(),rain_sidecar=synthetic_hourly_sidecar())
        self.assertEqual(b.identity["rain_period_admission"]["kind"],"USER_PROVIDED_MATCHING_HOURLY_RAIN_M_PER_HOUR")

if __name__=="__main__":unittest.main()
