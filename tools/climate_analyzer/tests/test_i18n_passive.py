import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer.decisions import _passive_strategy_masks,passive_strategy_table,passive_strategy_annual,passive_strategy_monthly_ledger
from epw_climate_analyzer.residual_findings import passive_matrix_figure,passive_annual_result
from epw_climate_analyzer.temporal_filtering import with_time_basis,CALENDAR_PROFILE
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.passive import msg
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC
from epw_climate_analyzer.p66_render import make_figure
T="dry_bulb_temperature_c";W="humidity_ratio_g_kg";H="moist_air_enthalpy_kj_kg";G="global_horizontal_radiation_wh_m2"
def fixture(minutes):
    n=60//minutes;idx=pd.date_range("2024-06-01",periods=48*n,freq=f"{minutes}min")
    t=np.tile(np.repeat([20.,27.,np.nan,17.],6*n),2)
    w=np.tile(np.repeat([8.,11.,np.nan,2.],6*n),2)
    df=pd.DataFrame({T:t,W:w,H:40.,G:300.*minutes/60},index=idx)
    df.attrs["canonical_native_interval_minutes"]=minutes
    return df
def physical(f):
    return [{k:t[k] for k in ("x","y","z","customdata","marker","colorscale","zmin","zmax","meta") if k in t} for t in json.loads(f.to_json())["data"]]
class TestPassive(unittest.TestCase):
    def test_native_cadence_and_conservation(self):
        ref=None
        for minutes in (60,30,15):
            df=fixture(minutes);a=passive_strategy_table(df).set_index("strategy").sort_index()
            if ref is None:ref=a
            else:pd.testing.assert_frame_equal(ref,a,check_exact=False,atol=1e-10)
            np.testing.assert_allclose(a.hours.fillna(0)+a.unsuitable_hours+a.unknown_hours,a.selected_hours)
            np.testing.assert_allclose(a.valid_hours+a.unknown_hours,a.selected_hours)
            self.assertEqual(a.loc["Heating likely required","hours"],12.)
            self.assertEqual(a.loc["Heating likely required","valid_hours"],36.)
            self.assertEqual(a.loc["Solar shading likely useful","hours"],12.)
            m=passive_strategy_monthly_ledger(df)
            self.assertEqual(m["hours"]["Heating"].iloc[0],12.)
            np.testing.assert_allclose(m["hours"].fillna(0)+m["unsuitable_hours"]+m["unknown_hours"],m["selected_hours"])
    def test_missing_and_zero(self):
        df=fixture(30);df[W]=np.nan
        m=passive_strategy_monthly_ledger(df)
        self.assertTrue(m["hours"]["Comfort"].isna().all())
        self.assertTrue(m["valid_hours"]["Comfort"].eq(0).all())
        self.assertTrue(m["unknown_hours"]["Comfort"].eq(48).all())
        self.assertNotIn("Comfort",passive_strategy_monthly_ledger(df.drop(columns=W))["hours"])
        df[T]=20.
        self.assertEqual(passive_strategy_monthly_ledger(df)["hours"]["Cooling"].iloc[0],0.)
        fig,note=passive_matrix_figure(df)
        self.assertEqual(len(fig.data),2)
        self.assertTrue(fig.data[1].meta["presentation_only_trace"])
        self.assertIn("no admissible observations",note)
    def test_calendar_profile_and_year_boundary(self):
        first=fixture(60)
        second=first.copy();second.index=second.index+pd.DateOffset(years=1);second[T]=np.nan
        df=pd.concat([first,second]);df.attrs.update(first.attrs)
        m=passive_strategy_monthly_ledger(with_time_basis(df,CALENDAR_PROFILE))
        self.assertEqual(m["hours"]["Heating"].iloc[0],6.)
        self.assertEqual(m["valid_hours"]["Heating"].iloc[0],18.)
        self.assertEqual(m["selected_hours"]["Heating"].iloc[0],48.)
        self.assertEqual(m["coverage_pct"]["Heating"].iloc[0],37.5)
        annual=passive_strategy_annual(df,by_year=True)
        missing=annual[(annual.year=="2025")&(annual.strategy=="Heating likely required")].iloc[0]
        self.assertTrue(np.isnan(missing.hours))
        idx=pd.date_range("2023-12-31",periods=48,freq="h")
        cross=pd.DataFrame({T:np.where((idx.hour>=12)&(idx.hour<18),28.,18.)},index=idx)
        cross.attrs["canonical_native_interval_minutes"]=60
        mask=_passive_strategy_masks(cross)["Night flushing"]
        self.assertTrue(mask.loc["2024-01-01 00:00"])
        self.assertTrue(pd.isna(mask.loc["2023-12-31 00:00"]))
        a=passive_strategy_annual(cross,by_year=True)
        self.assertGreater(a.loc[(a.year=="2024")&(a.strategy=="Night flushing"),"hours"].iloc[0],0.)
    def test_localization_atlas_parity(self):
        df=fixture(30);reference={}
        for locale in ("en","de","es","ru"):
            for kind,title in (("passive","Monthly passive strategy hours"),("passive_annual","Passive and HVAC strategy hours — selected period")):
                if kind=="passive":f,note=passive_matrix_figure(df,locale=locale)
                else:f,note,_=passive_annual_result(df,locale=locale)
                g,on=make_figure(Diagram(kind,HVAC,title,kind),df,{"ige_locale":locale})
                apply_explorer_display(f);apply_explorer_display(g)
                self.assertEqual(physical(f),physical(g))
                self.assertEqual(note,on)
                if locale=="en":reference[kind]=physical(f)
                else:self.assertEqual(reference[kind],physical(f))
                self.assertIn(msg("scope_note",locale),note)
