"""D3-Q native monthly interpretation coverage."""
import unittest
import pandas as pd
import plotly.graph_objects as go
from epw_climate_analyzer.profile_interpretation import profile_interpretation,generic_figure_interpretation
from epw_climate_analyzer.i18n.scientific import admitted_locale,TEMPERATURE_COLUMNS,MOISTURE_TEMPERATURES

class MonthlyTemperatureTests(unittest.TestCase):
    def test_native_monthly_profile(self):
        for column in sorted(TEMPERATURE_COLUMNS|MOISTURE_TEMPERATURES):
            df=pd.DataFrame({column:[-1.7,12.4,22.3]},index=pd.date_range("2024-01-01",periods=3,freq="MS"))
            df.attrs["canonical_native_resolution"]="monthly"
            fig=go.Figure(go.Scatter(x=df.index,y=df[column]))
            en=profile_interpretation(df,fig,"profile",domain="Temperature",column=column)
            for locale in ("de","es","ru"):
                self.assertEqual(admitted_locale(df,column,"Time series / Profile",locale),locale)
                self.assertEqual(admitted_locale(df,column,"Heat map",locale),locale)
                monthly=generic_figure_interpretation(df,fig,"Heat map",domain="Temperature",column=column,locale=locale)
                self.assertIn("-1,7",monthly)
                self.assertIn("22,3",monthly)
                text=profile_interpretation(df,fig,"profile",domain="Temperature",column=column,locale=locale)
                self.assertIn("-1,7",text)
                self.assertIn("22,3",text)
                self.assertNotEqual(text,en)
                empty=df.copy();empty[column]=float("nan")
                self.assertTrue(profile_interpretation(empty,fig,"profile",domain="Temperature",column=column,locale=locale))
if __name__=="__main__":
    unittest.main()
