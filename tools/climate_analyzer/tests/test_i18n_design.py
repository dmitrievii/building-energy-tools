import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer import p4_extremes as p
from epw_climate_analyzer.hvac_findings import DESIGN_RANKINGS,design_tail_result,design_day_result,design_window_result
from epw_climate_analyzer.i18n.design import msg,table_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
def fixture(minutes=60):
    n=60//minutes;idx=pd.date_range("2024-12-27",periods=24*12*n,freq=f"{minutes}min")
    t=np.repeat(np.tile(np.repeat([5.,20.,30.,35.,12.,25.],4),12)+np.repeat(np.arange(12),24),n)
    df=pd.DataFrame({p.T:t,p.W:np.repeat(np.tile([4.,9.,14.,7.],72),n),p.H:t*2+10,p.RH:50.,p.V:2.},index=idx)
    df.attrs["canonical_native_interval_minutes"]=minutes
    return df
def physical(f):
    r=json.loads(f.to_json());return ([{k:t[k] for k in ("x","y","customdata","line","marker","connectgaps","opacity") if k in t} for t in r["data"]],r["layout"].get("shapes",[]))
class TestDesign(unittest.TestCase):
    def test_tail_ties_and_coincidence(self):
        for minutes in (60,30,15):
            df=fixture(minutes);df[p.T]=20.;df.iloc[0,df.columns.get_loc(p.W)]=np.nan
            _,_,a=design_tail_result(df,p.T)
            self.assertTrue(a.Quantile.eq(20.).all())
            self.assertTrue(a["Actual inclusive tail [%]"].eq(100.).all())
            self.assertTrue(a["Valid hours"].eq(288.).all())
            self.assertTrue(a["Closest timestamp"].eq(df.index[0]).all())
            self.assertTrue(a[p.W+" · coincident"].isna().all())
            self.assertTrue(a[p.W+" · paired hours"].eq(288-minutes/60).all())
    def test_complete_days_and_disjoint_windows(self):
        for minutes in (60,30,15):
            df=fixture(minutes);df=df.drop(df.index[24*60//minutes])
            for rank in DESIGN_RANKINGS:
                _,_,a=design_day_result(df,rank)
                self.assertEqual(len(a),11)
                self.assertNotIn(pd.Timestamp("2024-12-28"),a.index)
            for upper in (True,False):
                for h in (24,72,120):
                    f,_,a=design_window_result(df,p.T,upper=upper,hours=h)
                    self.assertIsNotNone(f)
                    step=pd.Timedelta(minutes=minutes)
                    for _,r in a.iterrows():
                        self.assertEqual(r.End-r.Start+step,pd.Timedelta(hours=h))
                        v=df.loc[r.Start:r.End,p.T]
                        self.assertEqual(len(v),h*60//minutes)
                        self.assertAlmostEqual(v.mean(),r.Mean)
                    b=a.sort_values("Start")
                    self.assertTrue((b.Start.iloc[1:].to_numpy()>b.End.iloc[:-1].to_numpy()).all())
    def test_four_locale_parity(self):
        df=fixture();reference={}
        cases=[("design_day",c,(r,)) for r,c in DESIGN_RANKINGS.items()]+[(k,c,(u,)) for k in ("design_tail","critical_windows") for c in (p.T,p.W,p.H) for u in (True,False)]
        for loc in ("en","de","es","ru"):
            for k,c,args in cases:
                if k=="design_day":f,n,a=design_day_result(df,args[0],locale=loc)
                elif k=="design_tail":f,n,a=design_tail_result(df,c,upper=args[0],locale=loc)
                else:f,n,a=design_window_result(df,c,upper=args[0],locale=loc)
                g,on=make_figure(Diagram(k,HVAC,k,k,c,"°C",args),df,{"ige_locale":loc})
                apply_explorer_display(f);apply_explorer_display(g)
                self.assertEqual(physical(f),physical(g));self.assertEqual(n,on)
                self.assertIn(msg("scope",loc),n)
                key=(k,c,args)
                if loc=="en":reference[key]=physical(f)
                else:self.assertEqual(reference[key],physical(f))
                self.assertEqual(a.shape,table_display(a,loc).shape)
    def test_standard_report_and_empty(self):
        df=fixture(30)
        for loc in ("en","de","es","ru"):
            for id,upper in (("hvac_design_hot",True),("hvac_design_cold",False),("hvac_critical",True)):
                entry=next(e for e in CATALOG if e[0]==id)
                f,n=standard_figure(entry,df,{"ige_locale":loc})
                g,on,_=design_window_result(df,p.T,locale=loc) if id=="hvac_critical" else design_tail_result(df,p.T,upper=upper,locale=loc)
                apply_explorer_display(f);apply_explorer_display(g)
                self.assertEqual(physical(f),physical(g));self.assertEqual(n,on)
            empty=df.copy();empty[p.T]=np.nan
            for result,key in ((design_tail_result(empty,p.T,locale=loc),"no_valid"),(design_day_result(empty,"Coldest days",locale=loc),"no_days"),(design_window_result(empty,p.T,locale=loc),"no_windows")):
                self.assertIsNone(result[0]);self.assertEqual(result[1],msg(key,loc))

    def test_multiyear_window_tick_labels(self):
        from epw_climate_analyzer.i18n.formatting import format_date
        df=fixture()
        reference=None
        for loc in ("en","de","es","ru"):
            fig,_,table=design_window_result(df,p.T,locale=loc)
            self.assertTrue(len(table))
            self.assertTrue(len(fig.layout.xaxis.tickvals))
            if loc=="en":reference=physical(fig)
            else:
                self.assertEqual(reference,physical(fig))
                self.assertEqual(list(fig.layout.xaxis.ticktext),
                    [format_date(pd.Timestamp(v),locale=loc,include_year=True) for v in fig.layout.xaxis.tickvals])
