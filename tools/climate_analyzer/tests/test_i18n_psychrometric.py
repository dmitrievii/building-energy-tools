"""E1B: both psychrometric axes and all three existing representations."""
import unittest
import json
import plotly.io as pio
from test_psychrometric_representation_0_7_4_3 import sample_frame
from epw_climate_analyzer.charts import psychrometric_chart
from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
from epw_climate_analyzer.i18n.humidity import psych_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def data(fig):
    return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in json.loads(pio.to_json(fig))["data"]]

class PsychrometricLocaleTests(unittest.TestCase):
    def test_axes_and_representations(self):
        df=sample_frame()
        for axes in ("T-d","i-d"):
            for mode in ("Points","Distribution grid","Climate contour"):
                kwargs=dict(chart_type=axes,data_mode=mode,pressure_pa=94000.,show_comfort_zone=False,
                            color_mode="Frequency" if mode=="Distribution grid" else "Month",
                            color_metric_label="Frequency [h]" if mode=="Distribution grid" else "Month")
                fig=psychrometric_chart(df,**kwargs)
                title=f"Psychrometric · {axes} · {mode}"
                en=humidity_figure_interpretation(df,fig,"psychrometric",title=title)
                before=data(fig)
                for locale in ("de","es","ru"):
                    import plotly.graph_objects as go
                    copy=go.Figure(fig)
                    note=humidity_figure_interpretation(df,copy,"psychrometric",title=title,locale=locale)
                    apply_explorer_display(psych_display(copy,locale,axes,mode))
                    self.assertEqual(data(copy),before)
                    self.assertEqual(copy.layout.xaxis.range,fig.layout.xaxis.range)
                    self.assertEqual(copy.layout.yaxis.range,fig.layout.yaxis.range)
                    self.assertNotEqual(note,en)
                    self.assertNotEqual(copy.layout.title.text,fig.layout.title.text)
                    self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Humidity"},note)))
if __name__=="__main__":
    unittest.main()
