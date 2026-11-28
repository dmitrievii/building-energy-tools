"""Degree totals localization: no mutation of scientific coordinates or snapshot narrative."""
import unittest
import json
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
            # Independently calculated from the repeated 10,19,25,30 °C fixture.
            # HGT 20/12; KGT 20/18.3 deliberately retains the negative 19 °C contribution.
            expected = (480.0, 672.0) if metric == "Degree-hours" else (0.0, 8.0)
            self.assertEqual(tuple(float(v) for v in table.sum()), expected)
            data=table.reset_index()
            data=data.rename(columns={data.columns[0]:"Period"}).melt(id_vars="Period",var_name="Series",value_name="Value")
            fig=px.bar(data,x="Period",y="Value",color="Series",title="Canonical title")
            fig.update_layout(xaxis_title="Period",yaxis_title=table.attrs["unit"])
            identity=chart_identity(fig,{})
            # Compare through one and the same Plotly serialization boundary.
            # Dates and typed array encodings must not be confused with changed data.
            canonical_json=pio.to_json(fig,validate=True,remove_uids=True)
            original=json.loads(canonical_json)["data"]
            def non_display(traces):
                return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in traces]
            untouched=pio.from_json(canonical_json)
            localize_degree_figure(untouched,locale="en",aggregation="Daily",metric=metric,h=20.,hl=12.,c=20.,cl=18.3)
            self.assertEqual(json.loads(pio.to_json(untouched,validate=True,remove_uids=True)),json.loads(canonical_json))
            english=degree_metric_interpretation(table,metric=metric,**params)
            self.assertEqual(english,degree_metric_interpretation(table,metric=metric,locale="en",**params))
            for lang in ("de","es","ru"):
                f=pio.from_json(canonical_json)
                baseline=pio.from_json(canonical_json)
                before_traces=json.loads(pio.to_json(baseline,validate=True,remove_uids=True))["data"]
                localize_degree_figure(f,locale=lang,aggregation="Daily",metric=metric,h=20.,hl=12.,c=20.,cl=18.3)
                note=degree_metric_interpretation(table,metric=metric,locale=lang,**params)
                self.assertNotEqual(note,english)
                self.assertIn("18,3",note)
                after_traces=json.loads(pio.to_json(f,validate=True,remove_uids=True))["data"]
                self.assertEqual(non_display(before_traces),non_display(after_traces))
                self.assertEqual(len(original),len(after_traces))
                self.assertEqual([list(t.y) for t in baseline.data],[list(t.y) for t in f.data])
                self.assertEqual(chart_identity(f,{}),identity)
                saved=snapshot(f,{"page":"Temperature","capture locale":lang},note)
                self.assertEqual(saved["interpretation"],note)
                self.assertTrue(validate_snapshot_content(saved))
                self.assertTrue(validate_figure_interpretation(pio.from_json(saved["figure"]),note,require_binding=True))
                with self.assertRaises(ValueError):
                    validate_snapshot_content({**saved,"interpretation":note+" altered"})
            pd.testing.assert_frame_equal(table,before)


    def test_localized_degree_print_reflow_preserves_captured_titles(self):
        from epw_climate_analyzer.degree_metrics import degree_legend_below
        from epw_climate_analyzer.calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
        from epw_climate_analyzer.temporal_filtering import display_period_labels,time_basis
        from epw_climate_analyzer.p6_report_structure import report_figure
        from epw_climate_analyzer.chart_overrides import apply_chart_overrides
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,19.,25.,30.]*48},
                        index=pd.date_range("2024-01-01",periods=192,freq="h"))
        params=dict(heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=20.,cooling_limit_c=18.3)
        table=degree_metric_table(df,metric="Degree-hours",aggregation="Daily",require_complete_days=True,**params)
        data=table.reset_index()
        data=data.rename(columns={data.columns[0]:"Period"})
        data["Period"]=display_period_labels(table.index,"Daily",time_basis(df))
        data=data.melt(id_vars="Period",var_name="Series",value_name="Value")
        for lang in ("de","es","ru"):
            for custom in (False,True):
                f=px.bar(data,x="Period",y="Value",color="Series",barmode="group",title="Daily heating and cooling degree-hours")
                f.update_layout(xaxis_title="Period",yaxis_title=table.attrs["unit"])
                degree_legend_below(f)
                set_period_axis_scope(f,df,aggregation="Daily")
                apply_monthly_axes(f)
                localize_degree_figure(f,locale=lang,aggregation="Daily",metric="Degree-hours",h=20.,hl=12.,c=20.,cl=18.3)
                if custom:
                    apply_chart_overrides(f,{"axes":{"xaxis":{"title":"Custom · Ось"}},"legend_title":"Custom legend"})
                note=degree_metric_interpretation(table,metric="Degree-hours",locale=lang,**params)
                item=snapshot(f,{"page":"Temperature","capture locale":lang},note)
                saved=pio.from_json(item["figure"])
                before=pio.to_json(saved)
                for width in (500,700):
                    printed=report_figure(saved,width_pt=width,height_pt=320)
                    self.assertEqual(printed.layout.xaxis.title.text,saved.layout.xaxis.title.text)
                    self.assertEqual(printed.layout.yaxis.title.text,saved.layout.yaxis.title.text)
                    self.assertEqual(printed.layout.legend.title.text,saved.layout.legend.title.text)
                    self.assertEqual([t.name for t in printed.data],[t.name for t in saved.data])
                    self.assertEqual([list(t.y) for t in printed.data],[list(t.y) for t in saved.data])
                    self.assertTrue(validate_figure_interpretation(printed,note,require_binding=True))
                    self.assertIsNone(printed.layout.title.text)
                self.assertEqual(pio.to_json(saved),before)
                self.assertTrue(validate_snapshot_content(item))


if __name__=="__main__":
    unittest.main()
