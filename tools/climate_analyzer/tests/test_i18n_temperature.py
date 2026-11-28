"""Degree totals localization: no mutation of scientific coordinates or snapshot narrative."""
import unittest
import pandas as pd
import plotly.express as px
from epw_climate_analyzer.degree_metrics import degree_metric_table, degree_metric_interpretation
from epw_climate_analyzer.i18n.temperature import localize_degree_figure
from epw_climate_analyzer.chart_overrides import chart_identity
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content, validate_figure_interpretation
import plotly.io as pio


class TemperatureLocaleTests(unittest.TestCase):
    def test_degree_data_identity_and_capture(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,19.,25.,30.]*48},
                        index=pd.date_range("2024-01-01",periods=192,freq="h"))
        params=dict(heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=20.,cooling_limit_c=18.3)
        for metric in ("Degree-hours","Degree-days"):
            table=degree_metric_table(df,metric=metric,aggregation="Daily",require_complete_days=True,**params)
            before=table.copy(deep=True)
            data=table.reset_index()
            data=data.rename(columns={data.columns[0]:"Period"}).melt(id_vars="Period",var_name="Series",value_name="Value")
            fig=px.bar(data,x="Period",y="Value",color="Series",title="Canonical title")
            fig.update_layout(xaxis_title="Period",yaxis_title=table.attrs["unit"])
            identity=chart_identity(fig,{})
            original=[(list(t.x),list(t.y),t.legendgroup,t.marker.color) for t in fig.data]
            english=degree_metric_interpretation(table,metric=metric,**params)
            self.assertEqual(english,degree_metric_interpretation(table,metric=metric,locale="en",**params))
            for lang in ("de","es","ru"):
                f=pio.from_json(pio.to_json(fig))
                localize_degree_figure(f,locale=lang,aggregation="Daily",metric=metric,h=20.,hl=12.,c=20.,cl=18.3)
                note=degree_metric_interpretation(table,metric=metric,locale=lang,**params)
                self.assertNotEqual(note,english)
                self.assertIn("18,3",note)
                self.assertEqual(original,[(list(t.x),list(t.y),t.legendgroup,t.marker.color) for t in f.data])
                self.assertEqual(chart_identity(f,{}),identity)
                saved=snapshot(f,{"page":"Temperature","capture locale":lang},note)
                self.assertEqual(saved["interpretation"],note)
                self.assertTrue(validate_snapshot_content(saved))
                self.assertTrue(validate_figure_interpretation(pio.from_json(saved["figure"]),note,require_binding=True))
            pd.testing.assert_frame_equal(table,before)


if __name__=="__main__":
    unittest.main()
