"""E3A scientific arrays remain unchanged across localized monthly and façade views."""
import unittest
import json
import numpy as np
import pandas as pd
import plotly.io as pio
from epw_climate_analyzer.monthly_radiation import monthly_radiation_chart
from epw_climate_analyzer.facade_orientation import orientation_components_chart,ORIENTATIONS,TOTAL
from epw_climate_analyzer.solar_findings import solar_figure_interpretation,facade_figure_interpretation
from epw_climate_analyzer.i18n.solar import monthly_display,facade_display,label
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def physical(fig):
    return [{k:v for k,v in t.items() if k in ("x","y","z","r","theta","customdata","width","base","marker","line")} for t in json.loads(pio.to_json(fig))["data"]]

class SolarLocaleTests(unittest.TestCase):
    def test_monthly_source_and_poa(self):
        from plotly.graph_objects import Figure
        source=pd.DataFrame({"GHI":np.arange(12.)+10,"DHI":np.arange(12.)+2,"DNI":np.arange(12.)+8},index=pd.date_range("2025-01-01",periods=12,freq="MS"))
        poa=pd.DataFrame({("South","Total POA"):np.arange(12.)+20,("South","Direct"):np.arange(12.)+3},index=source.index)
        poa.columns=pd.MultiIndex.from_tuples(poa.columns)
        for table in (source,poa):
            for style,rose in (("Bar chart","Sectors"),("Line chart","Sectors"),("Monthly rose","Sectors"),("Monthly rose","Lines")):
                fig=monthly_radiation_chart(table,style=style,tilt_deg=90. if table is poa else None,rose_style=rose)
                en=solar_figure_interpretation(source,fig,"monthly_radiation")
                for locale in ("de","es","ru"):
                    translated=Figure(fig)
                    note=solar_figure_interpretation(source,translated,"monthly_radiation",locale=locale)
                    apply_explorer_display(monthly_display(translated,locale))
                    self.assertEqual(physical(fig),physical(translated))
                    self.assertNotEqual(note,en)
                    self.assertNotEqual(fig.layout.title.text,translated.layout.title.text)
                    self.assertTrue(validate_snapshot_content(snapshot(translated,{"page":"Solar Radiation"},note)))
    def test_facade_total_and_components(self):
        from plotly.graph_objects import Figure
        data=pd.DataFrame({"orientation":[r[0] for r in ORIENTATIONS],"direction":[r[1] for r in ORIENTATIONS],"azimuth_deg":[r[2] for r in ORIENTATIONS],"direct_kwh_m2":np.arange(8.)+10,"sky_diffuse_kwh_m2":np.arange(8.)+5,"ground_reflected_kwh_m2":np.arange(8.)+1})
        data[TOTAL]=data[["direct_kwh_m2","sky_diffuse_kwh_m2","ground_reflected_kwh_m2"]].sum(axis=1)
        flat={TOTAL:100.}
        for style in ("Bar chart","Solar rose"):
            for selected in ((),("direct_kwh_m2","sky_diffuse_kwh_m2")):
                fig=orientation_components_chart(data,flat,tilt_deg=90.,style=style,selected=selected)
                en=facade_figure_interpretation(fig)
                for locale in ("de","es","ru"):
                    translated=Figure(fig)
                    note=facade_figure_interpretation(translated,locale=locale)
                    apply_explorer_display(facade_display(translated,locale))
                    self.assertEqual(physical(fig),physical(translated))
                    self.assertNotEqual(note,en)
                    self.assertTrue(validate_snapshot_content(snapshot(translated,{"page":"Solar Radiation"},note)))
                    self.assertEqual(note,solar_figure_interpretation(data,fig,"facade",locale=locale))
    def test_source_planes_remain_distinct(self):
        for locale in ("en","de","es","ru"):
            self.assertEqual(len({label(v,locale) for v in ("GHI","DHI","DNI")}),3)
    def test_tilt_heatmap_and_curves(self):
        from plotly.graph_objects import Figure
        from epw_climate_analyzer.charts import matrix_heatmap
        from epw_climate_analyzer.surface_radiation_views import orientation_curves
        from epw_climate_analyzer.i18n.solar import tilt_display
        matrix=pd.DataFrame([[30.,30.,30.],[80.,120.,90.]],index=[0.,45.],columns=[0.,180.,270.])
        for fig in (matrix_heatmap(matrix,"Selected-period irradiation by orientation and tilt","Surface azimuth [deg]","Surface tilt [deg]","kWh/m²"),orientation_curves(matrix)):
            for locale in ("de","es","ru"):
                copy=Figure(fig)
                note=solar_figure_interpretation(matrix,copy,"tilt",locale=locale)
                self.assertIn("120",note);self.assertIn("45",note);self.assertIn("180",note)
                apply_explorer_display(tilt_display(copy,locale))
                self.assertEqual(physical(fig),physical(copy))
                self.assertNotEqual(fig.layout.title.text,copy.layout.title.text)
                self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Solar Radiation"},note)))

    def test_temperature_conditioned_facade_and_screen(self):
        from plotly.graph_objects import Figure
        from epw_climate_analyzer.solar_findings import facade_temperature_figure,facade_temperature_interpretation,solar_temperature_interpretation
        from epw_climate_analyzer.i18n.solar import facade_temperature_display,facade_temperature_display_table,screen_display
        from epw_climate_analyzer.charts import threshold_bar_chart,scatter_chart
        table=pd.DataFrame({"orientation":["North","South"],"direction":["N","S"],"azimuth_deg":[0.,180.],"cold_kwh_m2":[1.,3.],"intermediate_kwh_m2":[2.,4.],"hot_kwh_m2":[3.,7.],"unknown_temperature_kwh_m2":[1.,0.],"total_kwh_m2":[7.,14.],"hot_share_pct":[300/7,50.],"valid_irradiation_intervals":[6,6],"coincident_temperature_intervals":[5,6]})
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,25.,30.,np.nan],"global_horizontal_radiation_wh_m2":[0.,400.,500.,600.],"month_index":[1,1,1,1]},index=pd.date_range("2025-01-01",periods=4,freq="h"))
        df.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.)
        bar=threshold_bar_chart(pd.DataFrame({"hours":[2.]},index=["Jan"]),"Outdoor warm-weather × horizontal irradiance screening hours")
        scatter=scatter_chart(df,"dry_bulb_temperature_c","global_horizontal_radiation_wh_m2","month_index","Outdoor temperature vs global horizontal radiation","Dry-bulb temperature [°C]","GHI [Wh/m²]")
        facade=facade_temperature_figure(table)
        for locale in ("de","es","ru"):
            note=facade_temperature_interpretation(table,locale=locale)
            copy=apply_explorer_display(facade_temperature_display(Figure(facade),locale,18.,26.))
            self.assertEqual(physical(facade),physical(copy))
            self.assertIn("14",note)
            self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Solar Radiation"},note)))
            view=facade_temperature_display_table(table,locale,18.,26.)
            np.testing.assert_array_equal(view.iloc[:,2:].to_numpy(),table.iloc[:,2:].to_numpy())
            note=solar_temperature_interpretation(df,locale=locale)
            self.assertNotEqual(note,solar_temperature_interpretation(df))
            for fig,is_scatter in ((bar,False),(scatter,True)):
                copy=apply_explorer_display(screen_display(Figure(fig),locale,scatter=is_scatter))
                self.assertEqual(physical(fig),physical(copy))
                self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Solar Radiation"},note)))
if __name__=="__main__":unittest.main()
