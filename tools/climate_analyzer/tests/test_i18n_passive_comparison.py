import unittest,json
from types import SimpleNamespace
import numpy as np
import pandas as pd
from epw_climate_analyzer.passive_comparison import grouped_result,ranking_result,ranking_ledger,METRICS
from epw_climate_analyzer.decisions import passive_strategy_table
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def fixture(minutes):
    n=60//minutes;idx=pd.date_range("2024-01-01",periods=48*n,freq=f"{minutes}min")
    t=np.repeat([10.,20.,30.,np.nan],12*n)
    df=pd.DataFrame({"dry_bulb_temperature_c":t,"humidity_ratio_g_kg":8.,"moist_air_enthalpy_kj_kg":40.,"global_horizontal_radiation_wh_m2":300./n},index=idx)
    df.attrs["canonical_native_interval_minutes"]=minutes
    return df

def physical(fig):
    return [{k:t[k] for k in ("x","y","customdata","marker","orientation") if k in t} for t in json.loads(fig.to_json())["data"]]

class TestPassiveComparison(unittest.TestCase):
    def setUp(self):
        missing=fixture(30);missing["humidity_ratio_g_kg"]=np.nan
        self.climates=[SimpleNamespace(display_name="A",data=fixture(60)),SimpleNamespace(display_name="B",data=fixture(15)),SimpleNamespace(display_name="C",data=missing)]
    def test_grouped_and_missing(self):
        f,n,_=grouped_result(self.climates)
        self.assertEqual(f.layout.barmode,"group")
        for trace in f.data:
            for climate,value in zip(trace.x,trace.y):
                data=next(c.data for c in self.climates if c.display_name==climate)
                expected=passive_strategy_table(data).set_index("strategy").loc[trace.name,"hours"]
                if np.isnan(expected):self.assertTrue(np.isnan(value))
                else:self.assertEqual(value,expected)
        comfort=next(t for t in f.data if t.name=="Comfort without conditioning")
        self.assertTrue(np.isnan(comfort.y[2]))
        self.assertIn("cannot be added",n)
    def test_degree_and_ledger(self):
        for metric in METRICS:
            table=ranking_ledger(self.climates,metric)
            self.assertEqual(table.value.iloc[0],table.value.iloc[1])
            np.testing.assert_allclose(table.valid_hours+table.unknown_hours,table.selected_hours)
        self.assertEqual(ranking_ledger(self.climates,"hdd").value.iloc[0],96.)
        self.assertEqual(ranking_ledger(self.climates,"cdd").value.iloc[0],48.)
        self.assertTrue(np.isnan(ranking_ledger(self.climates,"humid").value.iloc[2]))
    def test_locale_arrays_and_capture(self):
        for builder in [lambda loc:grouped_result(self.climates,locale=loc),*[lambda loc,k=k:ranking_result(self.climates,k,locale=loc) for k in METRICS]]:
            ref,note,_=builder("en");apply_explorer_display(ref)
            for loc in ("en","de","es","ru"):
                f,n,_=builder(loc);apply_explorer_display(f)
                self.assertEqual(physical(ref),physical(f))
                if loc!="en":self.assertNotEqual(n,note)
                self.assertTrue(validate_snapshot_content(snapshot(f,{"source":"E7 comparison fixture","page":"Compare climates","capture locale":loc},n)))
