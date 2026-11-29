import unittest
import pandas as pd
import plotly.io as pio
import json
from test_psychrometric_representation_0_7_4_3 import sample_frame
from epw_climate_analyzer.charts import psychrometric_chart,givoni_milne_zone_table
from epw_climate_analyzer.i18n.humidity import psych_display,zone_report_table,zone_name
from epw_climate_analyzer.i18n.explorer import apply_explorer_display

class GivoniLocaleTests(unittest.TestCase):
    def test_zone_display(self):
        df=sample_frame()
        base=psychrometric_chart(df,chart_type="T-d",data_mode="Points",pressure_pa=94000.,show_comfort_zone=True)
        table=givoni_milne_zone_table(df)
        raw=json.loads(pio.to_json(base))
        for locale in ("de","es","ru"):
            import plotly.graph_objects as go
            f=go.Figure(base)
            apply_explorer_display(psych_display(f,locale,"T-d","Points"))
            now=json.loads(pio.to_json(f))
            for a,b in zip(raw["data"],now["data"]):
                self.assertEqual({k:v for k,v in a.items() if k not in ("name","hovertemplate")},{k:v for k,v in b.items() if k not in ("name","hovertemplate")})
            zones=[t for t in f.data if str(t.legendgroup or "").startswith("givoni_zone_") and t.showlegend]
            self.assertEqual(len(zones),14)
            for t in zones:
                i=int(t.legendgroup.split("_")[-1])
                self.assertEqual(t.name,zone_name(i,locale))
            localized=zone_report_table(table,locale)
            pd.testing.assert_frame_equal(table[["hours","share_pct"]],localized[["hours","share_pct"]])
            self.assertNotEqual(list(table.zone),list(localized.zone))
if __name__=="__main__":unittest.main()
