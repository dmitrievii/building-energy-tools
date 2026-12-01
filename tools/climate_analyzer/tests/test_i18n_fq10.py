"""F-Q10 public interface contracts: locale-only presentation, canonical state."""
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock,patch

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n import get_translator,set_locale,tr
from epw_climate_analyzer.i18n.public_surface import message,shown,table_display,overlay_display,dashboard_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display,option_label
from epw_climate_analyzer.i18n.chart_identity import identity_metadata
from epw_climate_analyzer.i18n.widgets import localized_selectbox
from epw_climate_analyzer.timeseries import OverlaySeries,build_overlay_figure,build_meteogram_figure

LOCALES=("en","de","es","ru")

def state(locale):
    s={};set_locale(s,locale);return s

class PublicSurface(unittest.TestCase):
    def test_catalogue_and_public_notice(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertEqual(len([k for k in t.catalog if k.startswith("public.")]),174)
            self.assertEqual(message(state(loc),"monthly_count",count="123"),tr("public.monthly_count",locale=loc,count="123"))
            self.assertNotIn("currently remain in English",t.catalog["app.partial_notice"])
        for loc in LOCALES[1:]:
            self.assertNotEqual(shown(state(loc),"Overlaid axes"),"Overlaid axes")
            self.assertEqual(shown(state(loc),"Opaque weather file 2021.epw"),"Opaque weather file 2021.epw")

    def test_monthly_display_preserves_source_data(self):
        raw=pd.DataFrame({"Provider":["tl_mittel","so_h"],"Variable":["Original provider name","Sonnenschein"],
            "Available months":[12,10],"Coverage [%]":[100.,83.3],"Unit":["°C","h"],"Source column":[3,4]})
        before=raw.copy(deep=True)
        for loc in LOCALES:
            out=table_display(state(loc),raw)
            self.assertEqual(list(out.columns)[:2],[tr("public.provider",locale=loc),tr("public.variable",locale=loc)])
            self.assertEqual(out.columns[-1],"Source column")
            pd.testing.assert_frame_equal(out.set_axis(raw.columns,axis=1),raw)
        pd.testing.assert_frame_equal(raw,before)

    def test_overlay_builders_locale_presentation_only(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":np.arange(48,dtype=float)},
                        index=pd.date_range("2025-01-01",periods=48,freq="h"))
        specs=[OverlaySeries("Dry-bulb temperature","dry_bulb_temperature_c","°C","Native")]
        a,b=df.index[0],df.index[-1]+pd.Timedelta(hours=1)
        for builder,title,key in ((build_overlay_figure,"Climate time-series overlay","overlay_title"),
                                  (build_meteogram_figure,"Climate meteogram","meteogram_title")):
            canonical,tables=builder(df,specs,a,b,title=title)
            for loc in LOCALES:
                f,localized_tables=builder(df,specs,a,b,title=title)
                for x,y in zip(tables,localized_tables):pd.testing.assert_frame_equal(x,y)
                if loc=="en":self.assertEqual(overlay_display(f,state(loc)).to_json(),canonical.to_json())
                else:
                    overlay_display(f,state(loc))
                    apply_explorer_display(f)
                    self.assertEqual(identity_metadata(f)["title"],title)
                    self.assertEqual(f.layout.title.text,tr("public."+key,locale=loc))
                    self.assertEqual(f.data[0].name,option_label("Dry-bulb temperature",loc)+" · "+option_label("Native",loc))
                    self.assertNotIn("Dry-bulb temperature",f.data[0].hovertemplate)
                    if key=="meteogram_title":self.assertEqual(f.layout.annotations[0].text,f.data[0].name)
                self.assertEqual(tuple(f.data[0].x),tuple(canonical.data[0].x))
                self.assertEqual(tuple(f.data[0].y),tuple(canonical.data[0].y))

    def test_dashboard_figure_and_custom_title_preservation(self):
        f=go.Figure(go.Bar(x=[1,2],y=[10,20],name="Natural ventilation"),
                    layout={"title":"Natural ventilation · monthly availability","yaxis_title":"Hours"})
        for loc in LOCALES:
            result=dashboard_display(deepcopy(f),state(loc))
            if loc!="en":
                apply_explorer_display(result)
                self.assertEqual(result.layout.title.text,tr("public.availability_title",locale=loc,strategy=tr("public.natural_ventilation",locale=loc)))
                self.assertEqual(identity_metadata(result)["title"],f.layout.title.text)
                self.assertEqual(result.data[0].name,tr("public.natural_ventilation",locale=loc))
            self.assertEqual(tuple(result.data[0].y),(10,20))

    def test_dashboard_selector_keeps_canonical_choice(self):
        from epw_climate_analyzer import p6_dashboard as d
        s={};captured=[]
        class Area:
            session_state=s
            def selectbox(self,label,options,**kwargs):
                captured.append((label,options,kwargs))
                return s[kwargs["key"]]
        for loc in LOCALES:
            set_locale(s,loc)
            with patch.object(d,"st",Area()):
                self.assertFalse(d.select_overview(pd.DataFrame(),None,location="Graz",source="file.epw"))
            self.assertEqual(s["p6_overview_view"],"Climate summary")
            text,options,kwargs=captured[-1]
            self.assertEqual(text,tr("public.analysis",locale=loc))
            self.assertEqual(options,["Climate summary","Annual climate dashboard","Building design dashboard"])
            self.assertEqual(kwargs["format_func"]("Annual climate dashboard"),tr("public.annual_dashboard",locale=loc))
            self.assertEqual(kwargs["key"],"p6_overview_view__i18n_"+loc)

if __name__=="__main__":unittest.main()
