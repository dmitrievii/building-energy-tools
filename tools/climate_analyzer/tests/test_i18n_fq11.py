"""F-Q11: exact scientific data parity, known-message presentation and state."""
import unittest
from copy import deepcopy
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n import tr,get_translator,set_locale
from epw_climate_analyzer.i18n.extended_surface import (
    message,shown,table_display,known_error,event_display,quality_note,quality_display,
    LABELS,anomaly_table)
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.chart_identity import identity_metadata
from epw_climate_analyzer.i18n.widgets import localized_radio
from epw_climate_analyzer.i18n.humidity import quantity_with_unit
from epw_climate_analyzer.relationship_findings import correlation_chart,joint_chart
from epw_climate_analyzer.climate_anomalies import figure,VIEWS

LOCALES=("en","de","es","ru")
def state(locale):
    s={};set_locale(s,locale);return s

def arrays(test,a,b):
    test.assertEqual(len(a.data),len(b.data))
    for ta,tb in zip(a.data,b.data):
        for attr in ("x","y","z","customdata"):
            x,y=getattr(ta,attr,None),getattr(tb,attr,None)
            if x is None or y is None:test.assertIs(x,y)
            else:np.testing.assert_array_equal(np.asarray(x),np.asarray(y))

class ExtendedSurface(unittest.TestCase):
    def test_catalogue_and_aliases(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertEqual(len([k for k in t.catalog if k.startswith("extended.")]),138)
            for key in LABELS.values():self.assertIn(key,t.catalog)
            self.assertEqual(shown(state(loc),"Untranslated external station 123"),"Untranslated external station 123")
            self.assertEqual(known_error(state(loc),ValueError("HTTP 429 external")), "HTTP 429 external")

    def test_correlation_and_density_preserve_arrays(self):
        x="dry_bulb_temperature_c";y="relative_humidity_pct"
        df=pd.DataFrame({x:np.linspace(0,30,48),y:np.linspace(80,30,48)},index=pd.date_range("2025-01-01",periods=48,freq="h"))
        canonical,note=correlation_chart(df,[x,y])
        dense,dnote=joint_chart(df,x,y,bins=10)
        for loc in LOCALES:
            f,n=correlation_chart(df,[x,y],locale=loc)
            arrays(self,canonical,f)
            j,jn=joint_chart(df,x,y,bins=10,locale=loc)
            arrays(self,dense,j)
            if loc=="en":self.assertEqual(n,note);self.assertEqual(jn,dnote)
            else:
                apply_explorer_display(f)
                self.assertEqual(f.layout.title.text,tr("extended.correlation_title",locale=loc))
                self.assertEqual(identity_metadata(f)["title"],canonical.layout.title.text)
                self.assertIn(tr("extended.correlation_method",locale=loc),n)
                self.assertEqual(f.layout.xaxis.ticktext[0],quantity_with_unit("Air temperature [°C]",loc))
                self.assertIn(tr("extended.probability_mass",locale=loc),j.data[0].hovertemplate)

    def test_historical_anomaly_views_and_relative_results(self):
        idx=pd.date_range("2015-01-01",periods=72,freq="MS")
        col="liquid_precipitation_depth_mm"
        df=pd.DataFrame({col:np.arange(72,dtype=float)+10},index=idx)
        df.attrs.update(canonical_calendar_mode="historical",canonical_native_resolution="monthly")
        for view in VIEWS:
            for relative in ([False] if view==VIEWS[1] else [False,True]):
                original,onote,ledger=figure(df,df,col,2015,2019,view,year=2020,relative=relative)
                for loc in LOCALES:
                    f,note,a=figure(df,df,col,2015,2019,view,year=2020,relative=relative,locale=loc)
                    arrays(self,original,f)
                    for key in ("monthly","anomalies","reference","coverage"):
                        pd.testing.assert_frame_equal(ledger[key],a[key])
                    pd.testing.assert_series_equal(ledger["annual_anomalies"],a["annual_anomalies"])
                    if loc=="en":self.assertEqual(note,onote)
                    else:
                        apply_explorer_display(f)
                        self.assertEqual(identity_metadata(f)["title"],original.layout.title.text)
                        self.assertIn(shown(state(loc),view),f.layout.title.text)
                        self.assertIn(tr("extended.anomaly_native",locale=loc),note)
                        self.assertNotEqual(note,onote)

    def test_event_chart_identity_and_shapes(self):
        quantity="Air temperature [°C]"
        fig=go.Figure(go.Scatter(x=[1,2],y=[20,21],name=quantity))
        fig.update_layout(title="Critical event · coincident source conditions",yaxis_title=quantity)
        fig.add_vrect(x0=1,x1=2)
        for loc in LOCALES:
            f=event_display(deepcopy(fig),state(loc));arrays(self,fig,f)
            self.assertEqual(f.layout.shapes,fig.layout.shapes)
            if loc!="en":
                apply_explorer_display(f)
                self.assertEqual(f.layout.title.text,tr("extended.critical_title",locale=loc))
                self.assertEqual(f.data[0].name,quantity_with_unit(quantity,loc))

    def test_station_and_quality_display_copy(self):
        raw=pd.DataFrame({"Field":["Station ID","Country","Catalog version"],"Value":["ID 123","AT","v1"]})
        before=raw.copy(deep=True)
        for loc in LOCALES:
            f=table_display(state(loc),raw,label_columns=("Field",))
            self.assertEqual(f.iloc[:,1].tolist(),raw.Value.tolist())
            self.assertEqual(f.iloc[0,0],tr("historical.station_id",locale=loc))
            self.assertEqual(f.iloc[2,0],tr("extended.catalog_version",locale=loc))
            self.assertEqual(quality_note(state(loc),0,0),tr("extended.no_quality_issue",locale=loc))
        pd.testing.assert_frame_equal(raw,before)
        fig=go.Figure(go.Bar(x=["raw_field"],y=[5],name="warning"))
        fig.update_layout(title="Data-quality issue counts")
        for loc in LOCALES:
            f=quality_display(deepcopy(fig),state(loc));arrays(self,fig,f)
            if loc!="en":
                apply_explorer_display(f)
                self.assertEqual(f.data[0].name,tr("extended.warning",locale=loc))

    def test_radio_canonical_state_and_frozen_formatter(self):
        s={"direction":"Low"}
        seen=[]
        class Area:
            def radio(self,label,options,**kw):
                seen.append(kw);return s[kw["key"]]
        for loc in LOCALES:
            set_locale(s,loc)
            self.assertEqual(localized_radio(Area(),s,"direction",["High","Low"],key="direction",format_func=lambda v:shown(s,v)),"Low")
            self.assertEqual(s["direction"],"Low")
        set_locale(s,"en")
        self.assertEqual(seen[1]["format_func"]("Low"),tr("extended.low",locale="de"))
        self.assertEqual(seen[2]["key"],"direction__i18n_es")

if __name__=="__main__":unittest.main()
