import unittest
from dataclasses import dataclass
import numpy as np
import pandas as pd
from epw_climate_analyzer.comparison_design import nv_mask,duration_ledger,nv_result,difference_result
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

@dataclass
class Climate:
    display_name:str
    data:pd.DataFrame

def fixture(minutes):
    n=60//minutes
    index=pd.date_range("2024-01-01",periods=48*n,freq=f"{minutes}min")
    df=pd.DataFrame({"dry_bulb_temperature_c":np.repeat([20.,30.,20.,np.nan],12*n),"humidity_ratio_g_kg":8.,"global_horizontal_radiation_wh_m2":100./n},index=index)
    df.attrs["canonical_native_interval_minutes"]=minutes
    return df

class TestComparisonDesign(unittest.TestCase):
    def setUp(self):
        missing=fixture(30);missing["humidity_ratio_g_kg"]=np.nan
        self.climates=[Climate("A",fixture(60)),Climate("B",fixture(15)),Climate("C",missing)]
    def test_native_duration_and_unknown(self):
        tab=duration_ledger(self.climates)
        self.assertEqual(list(tab.hours[:2]),[24.,24.])
        self.assertTrue(np.isnan(tab.hours.iloc[2]))
        np.testing.assert_allclose(tab.valid_hours+tab.unknown_hours,tab.selected_hours)
        self.assertEqual(tab.unknown_hours.iloc[0],12.)
        self.assertEqual(tab.unknown_hours.iloc[2],48.)
        self.assertEqual(nv_mask(self.climates[0].data).isna().sum(),12)
    def test_locale_and_capture(self):
        for loc in ("en","de","es","ru"):
            fig,note,tab=nv_result(self.climates,"monthly","A",locale=loc)
            self.assertTrue(validate_snapshot_content(snapshot(fig,{"source":"fixture","page":"Compare climates","capture locale":loc},note)))
            fig,note=difference_result(self.climates,"compare.ghi","A","B",locale=loc)
            self.assertAlmostEqual(float(fig.data[0].y[0]),0.)
            self.assertTrue(validate_snapshot_content(snapshot(fig,{"source":"fixture","page":"Compare climates","capture locale":loc},note)))
    def test_night_unknown(self):
        tab=duration_ledger(self.climates,night=True)
        np.testing.assert_allclose(tab.valid_hours+tab.unknown_hours,tab.selected_hours)
        self.assertGreater(tab.unknown_hours.iloc[0],0)
