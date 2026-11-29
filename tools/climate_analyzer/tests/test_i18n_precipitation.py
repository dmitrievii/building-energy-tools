"""E5A: shared presentation must not alter numerical trace coordinates."""
import unittest
import numpy as np
import pandas as pd
from epw_climate_analyzer.residual_findings import extensive_total_figure,snow_hours_figure
from epw_climate_analyzer.i18n.precipitation import rainfall_note,duration_note,snow_note
from epw_climate_analyzer.i18n.translator import get_translator

class PrecipitationI18n(unittest.TestCase):
    def setUp(self):
        index=pd.date_range("2024-01-01",periods=72,freq="h")
        self.df=pd.DataFrame({"liquid_precipitation_depth_mm":np.tile([0.,1.,np.nan],24),
            "precipitation_duration_min":np.tile([0.,30.,np.nan],24),
            "snow_depth_cm":np.tile([0.,5.,np.nan],24)},index=index)
    def test_exact_trace_parity(self):
        for builder in (lambda locale:extensive_total_figure(self.df,"liquid_precipitation_depth_mm","Daily",locale=locale),
                        lambda locale:extensive_total_figure(self.df,"precipitation_duration_min","Daily",locale=locale),
                        lambda locale:snow_hours_figure(self.df,"Daily",locale=locale)):
            en,note=builder("en")
            for locale in ("de","es","ru"):
                fig,translated=builder(locale)
                self.assertEqual(list(en.data[0].x),list(fig.data[0].x))
                np.testing.assert_array_equal(en.data[0].y,fig.data[0].y)
                self.assertNotEqual(note,translated)
                self.assertEqual(fig.layout.meta["ige_i18n_interpretation_locale"],locale)
    def test_catalog_and_missing_data(self):
        for locale in ("en","de","es","ru"):
            get_translator(locale)
            for fn in (rainfall_note,duration_note,snow_note):
                self.assertTrue(fn(self.df,locale))
                self.assertTrue(fn(self.df.iloc[:0],locale))

    def test_snow_missing_admission_is_locale_independent(self):
        missing=self.df.copy()
        missing["snow_depth_cm"]=np.nan
        for locale in ("en","de","es","ru"):
            with self.assertRaises(ValueError):
                snow_hours_figure(missing,"Daily",locale=locale)
