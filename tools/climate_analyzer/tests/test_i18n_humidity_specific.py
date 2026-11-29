import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
from epw_climate_analyzer.i18n.humidity import humidity_occurrence,persistence_summary
from epw_climate_analyzer.extended_visualization import occurrence_table,occurrence_figure,W_OCCURRENCE_EDGES,RH_OCCURRENCE_EDGES
from epw_climate_analyzer.p3_comfort import moisture_loads
from epw_climate_analyzer.i18n.scientific import admitted_locale
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
class HumiditySpecificTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.]*16,
            "dew_point_temperature_c":[5.,12.,16.]*16,"humidity_ratio_g_kg":[5.,8.,12.]*16,
            "relative_humidity_pct":[90.,50.,35.]*16,"specific_volume_m3_kg":[1.]*48},
            index=pd.date_range("2024-01-01",periods=48,freq="h"))
        self.df.attrs["canonical_native_interval_minutes"]=60.
    def test_specific_findings(self):
        cases=[("condensation",dict(surface_c=12.)),("moisture",dict(airflow_m3_h=1000.,target_g_kg=9.)),
               ("threshold",dict(column="relative_humidity_pct",args=(80.,">"))),
               ("persistence",dict(column="humidity_ratio_g_kg",args=(10.,True,""))),
               ("scatter",dict(args=("dry_bulb_temperature_c","humidity_ratio_g_kg")))]
        q=moisture_loads(self.df,airflow=1000.,target=9.)
        self.assertAlmostEqual(q.Humidification.sum(),80.)
        self.assertAlmostEqual(q.Dehumidification.sum(),48.)
        for kind,kwargs in cases:
            en=humidity_figure_interpretation(self.df,None,kind,**kwargs)
            for locale in ("de","es","ru"):
                text=humidity_figure_interpretation(self.df,None,kind,locale=locale,**kwargs)
                self.assertNotEqual(text,en)
                self.assertTrue(text)
                if kind=="condensation":self.assertIn("32",text)
                if kind=="moisture":self.assertIn("80",text);self.assertIn("48",text)
                if kind in ("threshold","persistence"):self.assertIn("16",text)
    def test_occurrence(self):
        for col,edges,unit in (("relative_humidity_pct",RH_OCCURRENCE_EDGES,"%"),("humidity_ratio_g_kg",W_OCCURRENCE_EDGES,"g/kg dry air")):
            for basis in ("Hours","Days","Percentage"):
                table=occurrence_table(self.df,col,edges,basis=basis,daily_stat="Mean")
                fig=occurrence_figure(table,unit,basis)
                for locale in ("de","es","ru"):
                    self.assertEqual(admitted_locale(self.df,col,"Monthly occurrence classes",locale),locale)
                    text=generic_figure_interpretation(self.df,fig,"occurrence",domain="Humidity",column=col,args=(basis,"Mean"),locale=locale)
                    self.assertEqual(text,humidity_occurrence(self.df,fig,col,(basis,"Mean"),locale))
                    self.assertTrue(text)
    def test_fractional_event_duration(self):
        table=pd.DataFrame({"duration":[1.5,2.5]})
        for locale in ("de","es","ru"):
            self.assertIn("2,5",persistence_summary(table,locale))
            self.assertIn(" ч" if locale=="ru" else " h",persistence_summary(table,locale))
if __name__=="__main__":unittest.main()
