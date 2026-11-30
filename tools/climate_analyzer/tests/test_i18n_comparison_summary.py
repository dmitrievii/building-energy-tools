"""E9A selected-duration, missing-data and localized ranking contracts."""
import unittest,json
from types import SimpleNamespace
import numpy as np
import pandas as pd
from epw_climate_analyzer.comparison_summary import summary_ledger,quality_table,ranking_result,validate_names
from epw_climate_analyzer.i18n.comparison import shown,table_display,msg
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def climate(name,minutes,missing=False):
    n=60//minutes;idx=pd.date_range("2024-01-01",periods=48*n,freq=f"{minutes}min")
    t=np.repeat([10.,30.],24*n)
    df=pd.DataFrame({"dry_bulb_temperature_c":t,"humidity_ratio_g_kg":8.,"moist_air_enthalpy_kj_kg":40.,"global_horizontal_radiation_wh_m2":300./n,"diffuse_horizontal_radiation_wh_m2":100./n,"wind_speed_m_s":2.},index=idx)
    if missing:df["global_horizontal_radiation_wh_m2"]=np.nan;df["humidity_ratio_g_kg"]=np.nan
    df.attrs["canonical_native_interval_minutes"]=minutes
    return SimpleNamespace(display_name=name,data=df,issues=[],epw=SimpleNamespace(location=SimpleNamespace(city=name,country="AT",latitude=47.,longitude=15.,elevation_m=300.)))

def physical(fig):
    return [{k:t[k] for k in ("x","y","marker","orientation") if k in t} for t in json.loads(fig.to_json())["data"]]

class E9ComparisonTests(unittest.TestCase):
    def setUp(self):self.climates=[climate("A",60),climate("B",15),climate("C",30,True)]
    def test_native_duration_and_missing(self):
        table,cov=summary_ledger(self.climates)
        for col in ("HDD18 [K·h]","CDD26 [K·h]","Annual GHI [kWh/m²]","Natural ventilation hours [h]","Hot hours >30 °C [h]"):
            self.assertAlmostEqual(table.loc[0,col],table.loc[1,col])
        self.assertEqual(table.loc[0,"HDD18 [K·h]"],192.)
        self.assertEqual(table.loc[0,"CDD26 [K·h]"],96.)
        self.assertTrue(np.isnan(table.loc[2,"Annual GHI [kWh/m²]"]))
        self.assertTrue(np.isnan(table.loc[2,"Natural ventilation hours [h]"]))
        self.assertEqual(cov.loc[2,"Annual GHI [kWh/m²]"],0.)
        self.assertEqual(cov.loc[1,"selected_hours"],48.)
        self.assertEqual(table.loc[0,"Tropical nights [d]"],1.)
        partial=climate("Partial",60);partial.data.drop(partial.data.index[:2],inplace=True)
        self.assertEqual(summary_ledger([partial])[1].loc[0,"Tropical nights [d]"],24.)
    def test_rank_and_quality_locale(self):
        table,cov=summary_ledger(self.climates)
        quality=quality_table(self.climates)
        self.assertEqual(quality.loc[1,"Rows"],192)
        self.assertEqual(quality.loc[2,"Missing global_horizontal_radiation_wh_m2"],96)
        for source,metric,isquality in ((table,"Annual GHI [kWh/m²]",False),(table,"Annual mean T [°C]",False),(quality,"Rows",True)):
            f,n,_=ranking_result(source,metric,"A",coverage=None if isquality else cov,quality=isquality)
            for loc in ("en","de","es","ru"):
                g,note,_=ranking_result(source,metric,"A",coverage=None if isquality else cov,quality=isquality,locale=loc)
                self.assertEqual(physical(f),physical(g))
                self.assertEqual(table_display(source,loc).shape,source.shape)
                self.assertIn(msg("quality_scope" if isquality else "selected_scope",loc),note)
                if loc!="en":self.assertNotEqual(n,note)
                self.assertTrue(validate_snapshot_content(snapshot(g,{"page":"Compare Climates","capture locale":loc},note)))
        self.assertTrue(validate_names(self.climates))
        self.assertFalse(validate_names([self.climates[0],self.climates[0]]))
        self.assertEqual(shown("A","de"),"A")
    def test_all_missing_and_reference_missing(self):
        table,cov=summary_ledger(self.climates)
        fig,note,_=ranking_result(table,"Annual DNI [kWh/m²]","C",coverage=cov)
        self.assertEqual(len(fig.data[0].x),0)
        self.assertIn("No valid values",note)
        self.assertIn("reference climate has no valid value",ranking_result(table,"Annual GHI [kWh/m²]","C",coverage=cov)[1])
