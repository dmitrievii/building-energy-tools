"""F5C identity, scientific scale and presentation-only metadata contracts."""
import unittest
from copy import deepcopy
import plotly.graph_objects as go
import plotly.io as pio
import json
from epw_climate_analyzer.i18n.explorer import mark_explorer,apply_explorer_display
from epw_climate_analyzer.i18n.chart_identity import freeze_chart_identity,identity_metadata
from epw_climate_analyzer.chart_overrides import chart_identity,range_allowed,bind_chart_overrides,COUNTERS
from epw_climate_analyzer.heatmap_controls import semantic_key
from epw_climate_analyzer.i18n.temperature_specific import mark_specific

def chart():
    f=go.Figure(go.Heatmap(x=[1,2],y=[0,1],z=[[1,2],[3,4]],name="Temperature",
                           colorbar={"title":"Temperature [°C]"},legendgroup="Temperature",
                           meta={"heatmap_quantity":"dry_bulb_temperature_c","heatmap_semantics":"continuous"}))
    f.update_layout(title="Temperature",xaxis_title="Month",yaxis_title="Hour",
                    meta={"scientific_contract":{"source":"native"}})
    return f

def key(f):return chart_identity(f,{COUNTERS:{}})

class ChartIdentity(unittest.TestCase):
    def test_identity_across_four_locales_and_legacy(self):
        original=chart()
        for title,month,hour in (("Temperature","Month","Hour"),("Temperatur","Monat","Stunde"),("Temperatura","Mes","Hora"),("Температура","Месяц","Час")):
            f=deepcopy(original)
            freeze_chart_identity(f)
            self.assertEqual(key(original),key(f))
            self.assertEqual(semantic_key(original,"Temperature"),semantic_key(f,"Temperature"))
            f.update_layout(title=title,xaxis_title=month,yaxis_title=hour)
            f.data[0].name=title
            f.data[0].legendgroup=title
            f.data[0].colorbar.title.text=title+" [°C]"
            freeze_chart_identity(f)
            self.assertEqual(key(original),key(f))
            self.assertEqual(semantic_key(original,"Temperature"),semantic_key(f,"Temperature"))
            self.assertEqual(f.layout.meta["scientific_contract"],original.layout.meta["scientific_contract"])
            self.assertEqual(list(f.data[0].z),list(original.data[0].z))
    def test_calendar_guard_and_user_override(self):
        f=go.Figure(go.Scatter(x=[1,2,3],y=[10,20,30]),layout={"title":"Temperature","xaxis_title":"Month","yaxis_title":"Temperature"})
        freeze_chart_identity(f)
        initial=key(f)
        f.update_xaxes(title_text="Месяц")
        self.assertFalse(range_allowed(f,"xaxis"))
        bind_chart_overrides(f,{"title":"User title","axes":{"xaxis":{"range":[0,5]}}})
        self.assertEqual(key(f),initial)
        self.assertIsNone(f.layout.xaxis.range)
        self.assertEqual(f.layout.title.text,"User title")
    def test_distinct_charts_and_duplicate_slots(self):
        f=chart();g=chart();g.update_layout(title="Humidity")
        freeze_chart_identity(f);freeze_chart_identity(g)
        self.assertNotEqual(key(f),key(g))
        state={COUNTERS:{}}
        self.assertNotEqual(chart_identity(f,state),chart_identity(f,state))
    def test_mark_specific_captures_before_display(self):
        original=chart()
        for loc in ("en","de","es","ru"):
            f=deepcopy(original)
            before=json.loads(pio.to_json(f))
            mark_specific(f,locale=loc,title_key="ground.mode.heatmap")
            if loc=="en":
                self.assertEqual(json.loads(pio.to_json(f)),before)
                self.assertEqual(identity_metadata(f),{})
                # Same explicit capture as the global renderer, not the
                # localization adapter. Compare old identity before/after.
                freeze_chart_identity(f)
            self.assertEqual(identity_metadata(f)["title"],"Temperature")
            self.assertEqual(key(original),key(f))
            self.assertEqual(semantic_key(original,"Temperature"),semantic_key(f,"Temperature"))
            self.assertEqual(f.layout.meta["scientific_contract"],original.layout.meta["scientific_contract"])

    def test_english_serialization_and_renderer_metadata_boundary(self):
        original=chart()
        before=json.loads(pio.to_json(original))
        mark_explorer(original,locale="en",quantity="Dry-bulb temperature",chart_type="Heat map",
                      period="Month",comparison="Hour of day",statistic="Mean")
        apply_explorer_display(original)
        self.assertEqual(json.loads(pio.to_json(original)),before)
        old_key=key(original)
        old_heatmap_key=semantic_key(original,"Temperature")
        freeze_chart_identity(original)
        after=json.loads(pio.to_json(original))
        captured=after["layout"]["meta"].pop("ige_i18n_chart_identity")
        self.assertEqual(captured["title"],"Temperature")
        self.assertEqual(after,before)
        self.assertEqual(key(original),old_key)
        self.assertEqual(semantic_key(original,"Temperature"),old_heatmap_key)
        self.assertEqual(identity_metadata(original)["axis_titles"]["xaxis"],"Month")

    def test_opaque_plotly_metadata_not_replaced(self):
        for raw in ("provider metadata",["source","native"],7):
            f=go.Figure(go.Scatter(x=[1,2],y=[3,4]),layout={"meta":raw})
            before=json.loads(pio.to_json(f))
            freeze_chart_identity(f)
            self.assertEqual(json.loads(pio.to_json(f)),before)
            self.assertEqual(identity_metadata(f),{})
