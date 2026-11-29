import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS,quantity,source_context,finding
from epw_climate_analyzer.i18n.scientific import admitted_locale
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
from epw_climate_analyzer.i18n.explorer import label,class_label
from epw_climate_analyzer.solar_findings import GHI,DHI,DNI,FRACTION,POA

class SolarExplorerLocaleTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({GHI:[0.,200.,400.,600.],DHI:[0.,100.,200.,300.],DNI:[0.,100.,200.,300.],FRACTION:[float("nan"),50.,50.,50.],POA:[0.,100.,200.,300.]},index=pd.date_range("2025-01-01",periods=4,freq="h"))
        self.df.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.,r223_solar_plane_angles=(35.,120.))
    def test_quantity_semantics(self):
        for locale in ("en","de","es","ru"):
            self.assertEqual(len({quantity(c,locale) for c in SOLAR_COLUMNS}),8)
            self.assertEqual(admitted_locale(self.df,GHI,"Histogram",locale),locale)
            fraction=source_context(self.df,FRACTION,locale)
            self.assertIn("50",fraction)
            self.assertNotIn("kWh/m²",fraction)
            self.assertIn("35",source_context(self.df,POA,locale))
            self.assertIn("120",source_context(self.df,POA,locale))
    def test_native_monthly_context(self):
        df=self.df.copy()
        df.attrs["canonical_native_resolution"]="monthly"
        for locale in ("en","de","es","ru"):
            from epw_climate_analyzer.i18n.solar_explorer import msg
            note=source_context(df,GHI,locale)
            self.assertIn(msg("monthly",locale),note)
    def test_actual_figure_adapters(self):
        from epw_climate_analyzer.charts import time_series_profile_chart,temporal_heatmap_chart
        from epw_climate_analyzer.profile_interpretation import profile_interpretation
        from epw_climate_analyzer.i18n.solar_explorer import mark_atlas
        from epw_climate_analyzer.extended_visualization import occurrence_table,occurrence_figure
        from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content
        from epw_climate_analyzer.p6_report import snapshot
        for locale in ("de","es","ru"):
            fig=time_series_profile_chart(self.df,GHI,"Native","Global horizontal irradiation · Native · Observed values","Wh/m²","Observed values")
            note=profile_interpretation(self.df,fig,"native",domain="Solar and Radiation",column=GHI,locale=locale)
            self.assertIn("600",note)
            mark_atlas(fig,GHI,"native",locale)
            self.assertTrue(validate_snapshot_content(snapshot(fig,{"page":"Solar and Radiation"},note)))
            table=occurrence_table(self.df,GHI,[100.,300.,500.],basis="Hours",daily_stat="Mean")
            fig=occurrence_figure(table,"Wh/m²","Hours")
            note=generic_figure_interpretation(self.df,fig,"occurrence",domain="Solar and Radiation",column=GHI,args=("Hours","Mean"),locale=locale)
            mark_atlas(fig,GHI,"occurrence",locale)
            self.assertTrue(validate_snapshot_content(snapshot(fig,{"page":"Solar and Radiation"},note)))
    def test_shared_localized_interpretation(self):
        fig=go.Figure(go.Histogram(x=self.df[GHI]))
        before=fig.to_json()
        for locale in ("de","es","ru"):
            direct=finding(self.df,fig,"histogram",GHI,locale)
            shared=generic_figure_interpretation(self.df,fig,"histogram",domain="Solar radiation",column=GHI,locale=locale)
            self.assertEqual(direct,shared)
            self.assertNotEqual(label("Global horizontal radiation",locale),"Global horizontal radiation")
            self.assertNotEqual(class_label("No recorded radiation (= 0) Wh/m²",locale),"No recorded radiation (= 0) Wh/m²")
        self.assertEqual(before,fig.to_json())
    def test_residual_display_fields_and_idempotence(self):
        from epw_climate_analyzer.i18n.solar_explorer import mark_atlas,msg,validation_message
        from epw_climate_analyzer.i18n.explorer import apply_explorer_display
        from epw_climate_analyzer.extended_visualization import probability_figure
        from epw_climate_analyzer.p4_design_charts import add_design_quantiles
        import json
        for locale in ("de","es","ru"):
            fig=probability_figure(self.df,GHI,"Wh/m²")
            add_design_quantiles(fig,self.df,GHI,"Wh/m²",percentage=True,percentages=(0.,50.,100.))
            raw=json.loads(fig.to_json())
            mark_atlas(fig,GHI,"duration",locale,("all",False,"probability"))
            apply_explorer_display(fig)
            actual=json.loads(fig.to_json())
            for left,right in zip(raw["data"],actual["data"]):
                for key in ("x","y","customdata","marker","line"):
                    self.assertEqual(left.get(key),right.get(key))
            self.assertEqual(fig.layout.xaxis.title.text,msg("exceedance",locale))
            self.assertIn(msg("curve_position",locale),fig.data[-1].hovertemplate)
            before=fig.to_json()
            apply_explorer_display(fig)
            self.assertEqual(before,fig.to_json())
            self.assertEqual(validation_message(ValueError("Class boundaries must be finite, strictly increasing numbers."),locale),msg("boundaries_order",locale))
            self.assertEqual(validation_message(ValueError("bad input"),locale,entry=True),msg("boundaries_input",locale))
    def test_quantile_control_locale_and_values(self):
        from epw_climate_analyzer.p4_design_charts import duration_quantile_controls,DURATION_QUANTILE_STATE
        from epw_climate_analyzer.i18n.solar_explorer import msg
        class UI:
            def __init__(self,raw):self.raw=raw;self.session_state={};self.labels=[]
            def text_input(self,label,**kwargs):self.labels.append(label);return self.raw
            def button(self,label,**kwargs):self.labels.append(label);return False
            def error(self,label):self.labels.append(label)
        for locale in ("en","de","es","ru"):
            ui=UI("0, 0.5, 100")
            self.assertEqual(duration_quantile_controls(ui,locale=locale),(0.,.5,100.))
            self.assertEqual(ui.session_state[DURATION_QUANTILE_STATE],[0.,.5,100.])
            self.assertIn(msg("quantile_positions",locale),ui.labels)
            self.assertIn(msg("quantile_reset",locale),ui.labels)
            invalid=UI("101")
            self.assertIsNone(duration_quantile_controls(invalid,locale=locale))
            if locale!="en":self.assertIn(msg("quantile_invalid",locale),invalid.labels)
if __name__=="__main__":unittest.main()
