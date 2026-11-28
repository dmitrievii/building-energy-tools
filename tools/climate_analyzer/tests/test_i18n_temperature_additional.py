"""D3B: cumulative observed contributions and event representations."""
import unittest
import json
import pandas as pd
import plotly.io as pio
from epw_climate_analyzer.cumulative_resources import degree_profile
from epw_climate_analyzer.p4_extremes import temperature_events
from epw_climate_analyzer.p4_ui import event_timeline_figure
from epw_climate_analyzer.event_severity import bubble_figure
from epw_climate_analyzer.i18n.temperature_specific import event_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def data(fig):
    return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in json.loads(pio.to_json(fig))["data"]]

class AdditionalTemperatureTests(unittest.TestCase):
    def test_degree_cumulative(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,19.,25.,30.]*48},
                        index=pd.date_range("2024-01-01",periods=192,freq="h"))
        params=dict(heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=20.,cooling_limit_c=18.3)
        base,en=degree_profile(df,**params)
        self.assertEqual([float(t.y[0]) for t in base.data],[480.,672.])
        for locale in ("de","es","ru"):
            f,note=degree_profile(df,locale=locale,**params)
            apply_explorer_display(f)
            self.assertEqual(data(f),data(base))
            self.assertNotEqual(note,en)
            self.assertTrue(validate_snapshot_content(snapshot(f,{"page":"Temperature"},note)))
    def test_temperature_event_displays(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":[32.]*96+[15.]*48},
                        index=pd.date_range("2024-01-01",periods=144,freq="h"))
        d,table=temperature_events(df,threshold=30.,above=True,minimum=3,stat="max")
        self.assertEqual(len(table),1)
        self.assertEqual(float(table.duration.iloc[0]),4.)
        quantity="Daily maximum temperature [°C]"
        for style,builder in (("Event timeline",lambda:event_timeline_figure(table,d["max"],unit="days",threshold=30.,above=True,quantity=quantity)),
                              ("Duration and intensity",lambda:bubble_figure(table,unit="days",threshold=30.,above=True,quantity=quantity))):
            original=builder()
            for locale in ("de","es","ru"):
                f,note=event_display(builder(),table,style,quantity,30.,True,locale)
                apply_explorer_display(f)
                self.assertEqual(data(f),data(original))
                self.assertTrue(note)
                self.assertTrue(validate_snapshot_content(snapshot(f,{"page":"Temperature"},note)))
if __name__=="__main__":
    unittest.main()
