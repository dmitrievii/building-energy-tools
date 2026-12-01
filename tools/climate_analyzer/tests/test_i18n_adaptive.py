import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer import p3_comfort as p
from epw_climate_analyzer.p3_adaptive_chart import adaptive_source_table,adaptive_statistics,adaptive_result,STRICT_MODE,RESEARCH_MODE
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC
from epw_climate_analyzer.p66_render import make_figure,NotApplicable
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.i18n.adaptive import shown,msg
from epw_climate_analyzer.i18n.explorer import apply_explorer_display

def fixture(minutes):
    # Cross a year boundary with ordered daily weather, including out-of-domain values.
    daily=np.array([5.]*9+[20.]*10+[36.]*10+[20.]*9)
    n=1440//minutes;idx=pd.date_range("2023-12-20",periods=len(daily)*n,freq=f"{minutes}min")
    df=pd.DataFrame({p.T:np.repeat(daily,n)},index=idx)
    df.attrs["canonical_native_interval_minutes"]=minutes
    return df

def physical(fig):
    raw=json.loads(fig.to_json())
    return [{k:t[k] for k in ("x","y","customdata","line","marker","fill","fillcolor","connectgaps","legendrank") if k in t} for t in raw["data"]]

class TestAdaptive(unittest.TestCase):
    def test_exact_rational_weights(self):
        from fractions import Fraction
        from unittest.mock import patch
        exact=[Fraction(4,5)**i for i in range(7)]
        expected=np.array([float(w/sum(exact)) for w in exact])
        with patch.object(np,"power",side_effect=AssertionError("vector power not permitted")):
            actual=p.adaptive_weights()
        np.testing.assert_array_equal(actual,expected)
        np.testing.assert_allclose(actual,.8**np.arange(7)/(.8**np.arange(7)).sum(),rtol=2e-15,atol=0)

    def test_running_mean_history_and_cadence(self):
        ref=None
        for minutes in (60,30,15):
            df=fixture(minutes);a=p.adaptive_bands(df)
            if ref is None:ref=a
            else:pd.testing.assert_frame_equal(a,ref,check_exact=False,atol=1e-12)
            self.assertTrue(a["Running mean"].iloc[:7].isna().all())
            weights=.8**np.arange(7);weights/=weights.sum()
            daily=p.full_daily_temperature(df)
            for k in range(7,len(a)):
                self.assertAlmostEqual(a["Running mean"].iloc[k],np.dot(daily.iloc[k-7:k].to_numpy()[::-1],weights),places=11)
            change=df.copy();change.loc[change.index.normalize()==a.index[15],p.T]=80.
            self.assertAlmostEqual(p.adaptive_bands(change)["Running mean"].iloc[15],a["Running mean"].iloc[15])
            missing=df.drop(df.index[8*(1440//minutes)])
            gap=p.adaptive_bands(missing)
            self.assertTrue(gap["Running mean"].iloc[9:16].isna().all())
            self.assertTrue(np.isfinite(gap["Running mean"].iloc[16]))

    def test_exact_domain_and_categories(self):
        rm=pd.Series([9.999,10.,20.,30.,30.001,np.nan,np.inf],index=pd.date_range("2024-01-01",periods=7))
        table=p.adaptive_bands_from_running_mean(rm)
        a=adaptive_statistics(table)
        self.assertEqual((a["standard_days"],a["below_days"],a["above_days"],a["unknown_days"],a["research_days"]),(3,1,1,2,2))
        self.assertEqual(a["standard_days"]+a["research_days"]+a["unknown_days"],a["selected_days"])
        for cat,lower,upper in (("I",3.,2.),("II",4.,3.),("III",5.,4.)):
            np.testing.assert_allclose(table[cat+" lower"],table.Neutral-lower,equal_nan=True)
            np.testing.assert_allclose(table[cat+" upper"],table.Neutral+upper,equal_nan=True)
        for loc in ("en","de","es","ru"):
            strict,note=adaptive_result(table,locale=loc);extra,on=adaptive_result(table,locale=loc,extrapolate=True)
            apply_explorer_display(strict);apply_explorer_display(extra)
            self.assertEqual(strict.layout.meta["adaptive_standard_days"],3)
            self.assertEqual(strict.layout.meta["adaptive_extrapolated_days"],0)
            self.assertEqual(extra.layout.meta["adaptive_extrapolated_days"],2)
            self.assertIn("3/7",note);self.assertIn("2/7",on)
            self.assertEqual(extra.data[-1].line.dash,"dash")

    def test_prefilter_history_and_atlas_exact_parity(self):
        full=fixture(30);attached=p.attach_adaptive(full)
        selected=attached.loc[(attached.index.year==2024)&(attached.index.hour==12)]
        table=adaptive_source_table(selected)
        expected=adaptive_source_table(selected,full)
        pd.testing.assert_frame_equal(table,expected)
        self.assertTrue(table["Running mean"].notna().all())
        reference={};english={}
        for locale in ("en","de","es","ru"):
            self.assertNotEqual(shown(STRICT_MODE,locale),shown(RESEARCH_MODE,locale))
            for extra in (False,True):
                f,note=adaptive_result(table,locale=locale,extrapolate=extra)
                d=Diagram("adaptive",HVAC,"Adaptive comfort · Categories I–III","adaptive",args=("research_extrapolation",) if extra else ())
                g,on=make_figure(d,selected,{"ige_locale":locale},reference_df=full)
                apply_explorer_display(f);apply_explorer_display(g)
                self.assertEqual(physical(f),physical(g));self.assertEqual(note,on)
                self.assertEqual(f.layout.title.text,g.layout.title.text)
                if locale=="en":reference[extra]=physical(f);english[extra]=note
                else:
                    self.assertEqual(reference[extra],physical(f))
                    self.assertNotEqual(english[extra],note)
                    self.assertEqual(f.layout.meta["ige_i18n_interpretation_locale"],locale)
                    self.assertEqual(f.layout.title.text,msg("title_research" if extra else "title",locale))
                printed=report_figure(f,width_pt=500,height_pt=230)
                for t,u in zip(f.data,printed.data):
                    self.assertEqual(list(t.x),list(u.x))
                    np.testing.assert_allclose(np.asarray(t.y,dtype=float),np.asarray(u.y,dtype=float),equal_nan=True)
                    self.assertEqual(t.line.dash,u.line.dash)

    def test_missing_history_no_false_extrapolation(self):
        df=fixture(60).iloc[:72]
        table=adaptive_source_table(df)
        for locale in ("en","de","es","ru"):
            for extra in (False,True):
                f,note=adaptive_result(table,locale=locale,extrapolate=extra)
                self.assertIsNone(f)
                self.assertIn(msg("history_empty",locale),note)
                with self.assertRaises(NotApplicable) as cm:
                    make_figure(Diagram("adaptive",HVAC,"Adaptive","adaptive",args=("research_extrapolation",) if extra else ()),df,{"ige_locale":locale})
                self.assertEqual(str(cm.exception),note)
