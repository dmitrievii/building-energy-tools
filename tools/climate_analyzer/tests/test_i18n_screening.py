import unittest,json
import numpy as np
import pandas as pd
from epw_climate_analyzer.threshold_sensitivity import SPECS,figure,calculate
from epw_climate_analyzer.degree_metrics import degree_metric_table,degree_result
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC,TEMP,HUM,SHADE
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.screening import msg
from epw_climate_analyzer import threshold_sensitivity as s
def fixture():
    idx=pd.date_range("2024-01-01",periods=48*8,freq="30min")
    t=np.tile(np.repeat([5.,15.,20.,30.],12),8)
    df=pd.DataFrame({s.T:t,s.W:6.,s.H:t+20.,s.G:150.,s.VP:1100.,s.V:2.},index=idx)
    df.attrs["canonical_native_interval_minutes"]=30
    return df
def physical(f):
    return [{k:t[k] for k in ("x","y","z","customdata","line","marker","colorscale","zmin","zmax","legendgroup") if k in t} for t in json.loads(f.to_json())["data"]]
class TestScreening(unittest.TestCase):
    def test_sensitivity_locale_and_atlas(self):
        df=fixture()
        for kind in ("neutral","economizer","solar","surface"):
            spec=SPECS[kind];x=np.linspace(*spec.x_range,21);y=np.linspace(*spec.y_range,21)
            for mode in ("hours","share","change"):
                f,n=figure(df,kind,x,y,percentage=mode=="share",relative=mode=="change")
                ref=physical(f)
                for loc in ("en","de","es","ru"):
                    g,on=figure(df,kind,x,y,locale=loc,percentage=mode=="share",relative=mode=="change")
                    apply_explorer_display(g)
                    self.assertEqual(ref,physical(g))
                    if loc!="en":self.assertNotEqual(n,on)
                    if mode=="hours":
                        chapter={"surface":HUM,"solar":SHADE}.get(kind,HVAC)
                        h,hn=make_figure(Diagram(kind,chapter,spec.title,"threshold_sensitivity",args=(kind,)),df,{"ige_locale":loc})
                        apply_explorer_display(h)
                        self.assertEqual(physical(g),physical(h));self.assertEqual(on,hn)
    def test_direct_masks(self):
        df=fixture()
        for kind in ("neutral","economizer","solar"):
            spec=SPECS[kind];x,y=spec.reference
            a,den=calculate(df,kind,[x],[y])
            t=df[s.T]
            expect=t.between(x,y) if kind=="neutral" else t.between(5,x)&df[s.H].lt(y) if kind=="economizer" else t.ge(x)&df[s.G].div(.5).ge(y)
            self.assertEqual(den,192.)
            self.assertEqual(a[0,0],expect.sum()*.5)
    def test_degree_shared_result(self):
        df=fixture();params=dict(heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=26.,cooling_limit_c=26.,require_complete_days=True)
        for metric in ("Degree-days","Degree-hours"):
            for period in ("Daily","Weekly","Monthly","Seasonal","Annual"):
                table=degree_metric_table(df,metric=metric,aggregation=period,**params)
                f,n=degree_result(df,table)
                for loc in ("en","de","es","ru"):
                    g,on=degree_result(df,table,locale=loc)
                    h,hn=make_figure(Diagram("degree",TEMP,"Degree","degree",s.T,table.attrs["unit"],(metric,period)),df,{"ige_locale":loc})
                    self.assertEqual(physical(f),physical(g));self.assertEqual(physical(g),physical(h));self.assertEqual(on,hn)
                    self.assertIn(msg("degree_boundary",loc),on)
                    if metric=="Degree-days" and period=="Monthly":
                        entry=next(e for e in CATALOG if e[0]=="degree")
                        j,jn=standard_figure(entry,df,{"ige_locale":loc})
                        self.assertEqual(physical(g),physical(j));self.assertEqual(on,jn)
