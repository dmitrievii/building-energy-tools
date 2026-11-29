"""R2.23 E2A display-only localization contract."""
import unittest
from epw_climate_analyzer.i18n.wind import LABELS, label
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES, tr

class WindNavigationTests(unittest.TestCase):
    def test_explicit_catalog_labels(self):
        for locale in SUPPORTED_LOCALES:
            for canonical, key in LABELS.items():
                self.assertEqual(label(canonical, locale), tr(key, locale=locale))
                self.assertTrue(label(canonical, locale))

    def test_navigation_canonical_values(self):
        options = ["Wind rose", "Wind persistence and calm periods", "Climate-responsive ventilation orientation", "Climate screening stages", "Directional analysis"]
        for locale in SUPPORTED_LOCALES:
            displayed = [label(value, locale) for value in options]
            self.assertEqual(len(set(displayed)), len(options))
            if locale != "en":
                self.assertTrue(all(a != b for a,b in zip(options, displayed)))
        self.assertEqual(label("user dataset XYZ", "ru"), "user dataset XYZ")


class WindRoseTests(unittest.TestCase):
    def test_numeric_coordinates_and_reflow(self):
        import pandas as pd
        from epw_climate_analyzer.directional_climate import directional_class_table, directional_class_figure, monthly_wind_rose_panel, reflow_monthly_wind_roses
        from epw_climate_analyzer.i18n.wind import rose_display, rose_period
        df=pd.DataFrame({"wind_speed_m_s":[2.,4.,5.,1.], "wind_direction_deg":[0.,90.,90.,180.]},index=pd.date_range("2020-01-01",periods=4,freq="h"))
        table=directional_class_table(df,radial="Percentage")
        for locale in SUPPORTED_LOCALES:
            fig=directional_class_figure(table,"Wind rose")
            before=[(list(t.theta),list(t.r),t.marker.color) for t in fig.data]
            fig,note=rose_display(fig,locale=locale,dataset="Mean wind",radial="Percentage",colour="Wind speed",period=rose_period("Annual",None,locale),classes=True,table=table)
            self.assertEqual(before,[(list(t.theta),list(t.r),t.marker.color) for t in fig.data])
            self.assertTrue(note)
            self.assertEqual(fig.layout.meta["ige_i18n_interpretation_locale"],locale)
            panel,tables=monthly_wind_rose_panel(df,radial="Percentage")
            before=[(list(t.theta),list(t.r)) for t in panel.data]
            panel,note=rose_display(panel,locale=locale,dataset="Mean wind",radial="Percentage",colour="Wind speed",period=rose_period("All 12 months",None,locale),classes=True,tables=tables)
            reflow_monthly_wind_roses(panel,columns=4)
            self.assertEqual(before,[(list(t.theta),list(t.r)) for t in panel.data])
            self.assertEqual(len(panel.layout.annotations),12)
            if locale!="en":
                self.assertIn(tr("wind.rose.no_data",locale=locale),panel.layout.annotations[1].text)


class WindExplorerTests(unittest.TestCase):
    def test_circular_direction(self):
        import pandas as pd
        from epw_climate_analyzer.i18n.wind import wind_explorer_finding
        from epw_climate_analyzer.i18n.scientific import admitted_locale, number
        df=pd.DataFrame({"wind_speed_m_s":[2.,2.],"wind_direction_deg":[359.,1.]},index=pd.date_range("2020-01-01",periods=2,freq="h"))
        for locale in ("de","es","ru"):
            self.assertEqual(admitted_locale(df,"wind_direction_deg","Time series / Profile",locale),locale)
            note=wind_explorer_finding(df,None,"profile","wind_direction_deg",locale)
            self.assertIn(tr("wind.explorer.circular_mean",locale=locale,angle=number(0,locale)),note)
            self.assertIn(tr("wind.explorer.direction",locale=locale,quantity=tr("quantity.wind_direction",locale=locale),count="2"),note)


class WindOrientationTests(unittest.TestCase):
    def test_orientation_coordinates_and_table_integrity(self):
        import pandas as pd
        from epw_climate_analyzer.wind_findings import wind_opportunity, wind_opportunity_figure
        from epw_climate_analyzer.i18n.wind import orientation_display, orientation_table
        df=pd.DataFrame({"wind_speed_m_s":[2.,2.,.5,2.],
            "wind_direction_deg":[90.,90.,180.,270.],
            "dry_bulb_temperature_c":[20.,30.,20.,20.],
            "humidity_ratio_g_kg":[5.,5.,5.,12.],
            "liquid_precipitation_depth_mm":[0.,0.,0.,1.]},
            index=pd.date_range("2020-01-01",periods=4,freq="h"))
        summary,sectors=wind_opportunity(df,min_speed_m_s=.5,rain_max_mm_h=0.,temperature_range_c=(16.,26.),max_humidity_ratio_g_kg=9.)
        self.assertEqual(summary.selected_directional_hours.sum(),1.)
        self.assertEqual(summary.low_wind_hours.sum(),1.)
        self.assertEqual(summary.leading_from.iloc[0],"E")
        self.assertEqual(summary.candidate_opposite.iloc[0],"W")
        original=summary.copy(deep=True)
        for locale in ("en","de","es","ru"):
            fig=wind_opportunity_figure(summary,sectors)
            before=(list(fig.data[0].x),list(fig.data[0].y),[list(r) for r in fig.data[0].z])
            fig,note=orientation_display(fig,summary,sectors,locale,limit=.5,rain_limit=0.,temp_range=(16.,26.),humidity_limit=9.)
            self.assertEqual(before,(list(fig.data[0].x),list(fig.data[0].y),[list(r) for r in fig.data[0].z]))
            self.assertIn(tr("wind.orientation.method",locale=locale),note)
            orientation_table(summary,locale)
            orientation_table(sectors,locale)
            pd.testing.assert_frame_equal(summary,original)


class NaturalVentilationLocalizationTests(unittest.TestCase):
    def test_screen_values_and_night_count(self):
        import pandas as pd
        import plotly.graph_objects as go
        from epw_climate_analyzer.i18n.nv import eligibility_note, stages_display, night_display
        from epw_climate_analyzer.passive_design_findings import ventilation_screen_stages
        df=pd.DataFrame({"dry_bulb_temperature_c":[20.,30.,20.,20.],"humidity_ratio_g_kg":[5.,5.,12.,5.]},index=pd.date_range("2020-01-01 22:00",periods=4,freq="h"))
        stages=ventilation_screen_stages(df)
        mask=pd.Series([True,False,False,True],index=df.index)
        for locale in SUPPORTED_LOCALES:
            note=eligibility_note(df,mask,locale,lo=16.,hi=26.,w=9.)
            self.assertTrue(note)
            fig=go.Figure(go.Bar(x=stages.screen,y=stages.hours))
            x,y=list(fig.data[0].x),list(fig.data[0].y)
            fig,note=stages_display(fig,stages,locale,lo=16.,hi=26.,w=9.)
            self.assertEqual((x,y),(list(fig.data[0].x),list(fig.data[0].y)))
            fig,note=night_display(go.Figure(),df,mask,locale,hot=26.,cool=20.)
            from epw_climate_analyzer.i18n.scientific import hours,threshold
            self.assertIn(tr("nv.core.night_note",locale=locale,hours=hours(2,locale),nights=hours(1,locale),hot=threshold(26,locale),cool=threshold(20,locale)),note)


class NVExtendedTests(unittest.TestCase):
    def test_sensitivity_numeric_invariance(self):
        import numpy as np
        import pandas as pd
        from epw_climate_analyzer.threshold_sensitivity import figure
        df=pd.DataFrame({"dry_bulb_temperature_c":[16.,20.,26.,30.],"humidity_ratio_g_kg":[5.,9.,10.,5.]},index=pd.date_range("2020-01-01",periods=4,freq="h"))
        en,_=figure(df,"nv_temperature_moisture",[20.,26.],[5.,9.],locale="en")
        for locale in ("de","es","ru"):
            fig,note=figure(df,"nv_temperature_moisture",[20.,26.],[5.,9.],locale=locale)
            np.testing.assert_array_equal(fig.data[0].z,en.data[0].z)
            np.testing.assert_array_equal(fig.data[0].customdata,en.data[0].customdata)
            self.assertEqual(fig.layout.meta["ige_i18n_interpretation_locale"],locale)
            self.assertTrue(note)


class NVReferenceTests(unittest.TestCase):
    def test_reference_denominator(self):
        import pandas as pd
        import numpy as np
        from epw_climate_analyzer.residual_findings import eligibility_figure
        from epw_climate_analyzer.i18n.scientific import hours,number
        idx=pd.date_range("2020-01-01",periods=4,freq="h")
        df=pd.DataFrame({"dry_bulb_temperature_c":[20.,20.,30.,20.],"humidity_ratio_g_kg":[5.,np.nan,9.,12.]},index=idx)
        ledger=pd.DataFrame({"Natural ventilation":[1.,np.nan,0.,0.]},index=idx)
        en,_=eligibility_figure(df,"nv","Monthly",ledger=ledger)
        for locale in ("de","es","ru"):
            fig,note=eligibility_figure(df,"nv","Monthly",ledger=ledger,locale=locale)
            np.testing.assert_array_equal(fig.data[0].y,en.data[0].y)
            self.assertIn(tr("nv.ext.reference_note",locale=locale,screen=tr("nv.ext.natural_ventilation",locale=locale),eligible=hours(1,locale),valid=hours(3,locale),share=number(100/3,locale)),note)


class WindRouteTests(unittest.TestCase):
    def test_canonical_wind_navigation_locale(self):
        from epw_climate_analyzer.i18n.explorer import explorer_locale
        from epw_climate_analyzer.i18n.locale import LOCALE_STATE_KEY
        for locale in SUPPORTED_LOCALES:
            self.assertEqual(explorer_locale({"climate_analyzer_navigation":"Wind and Ventilation",LOCALE_STATE_KEY:locale}),locale)


class WindSensitivityPresentationTests(unittest.TestCase):
    def test_sensitivity_contour_admission_and_coordinates_invariant(self):
        import json
        import numpy as np
        import pandas as pd
        from plotly.io import to_json
        from epw_climate_analyzer.threshold_sensitivity import figure,SPECS
        from epw_climate_analyzer.heatmap_presentation import apply_heatmap_presentation,TILES,CONTOURS,HYBRID
        from epw_climate_analyzer.i18n.explorer import apply_explorer_display
        idx=pd.date_range("2024-07-01",periods=240,freq="h")
        phase=np.arange(len(idx))
        df=pd.DataFrame({"dry_bulb_temperature_c":23.+9*np.sin(phase*2*np.pi/24),
            "humidity_ratio_g_kg":5.+phase%15,
            "wind_speed_m_s":.5+(phase%17)/2},index=idx)
        df.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.)
        for kind in ("nv_temperature_moisture","nv_temperature_range","nv_wind_range","night","night_delta"):
            spec=SPECS[kind]
            for basis in (("hours","nights") if kind.startswith("night") else ("hours",)):
                for percent,relative in ((False,False),(True,False),(False,True)):
                    for mode in (TILES,CONTOURS,HYBRID):
                        reference=None
                        for locale in SUPPORTED_LOCALES:
                            fig,_=figure(df,kind,np.linspace(*spec.x_range,11),np.linspace(*spec.y_range,11),
                                         basis=basis,percentage=percent,relative=relative,locale=locale)
                            apply_heatmap_presentation(fig,mode=mode)
                            apply_explorer_display(fig)
                            raw=json.loads(to_json(fig))
                            # Keep every presentation trace, including contours. No tolerance.
                            actual=[{k:t[k] for k in ("type","x","y","z","customdata","contours") if k in t}
                                    for t in raw["data"]]
                            if locale=="en":reference=actual
                            else:self.assertEqual(actual,reference,(kind,basis,percent,relative,mode,locale))

if __name__ == "__main__":
    unittest.main()
