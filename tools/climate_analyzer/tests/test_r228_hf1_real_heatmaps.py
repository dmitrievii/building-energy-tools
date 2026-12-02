"""R2.28 HF1: real chart builders, serialization and hot-worker regression."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from epw_climate_analyzer import chart_presentation as presentation
from epw_climate_analyzer.dynamic_heatmap_legend import (
    LAYER, _array, _rgba, apply, restore, rounding_step, rounded_bounds,
)
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.psychrometrics import add_psychrometric_properties
from epw_climate_analyzer.charts import temporal_heatmap_chart
from epw_climate_analyzer.i18n.explorer import mark_explorer, apply_explorer_display
from epw_climate_analyzer.p6_report_structure import report_figure

GRAZ = Path(__file__).resolve().parents[3] / "research/ige_cmip6/at_graz2021_point_original_output_20261102.epw"
SINGAPORE = os.environ.get("IGE_R228_SINGAPORE_EPW")
T = "dry_bulb_temperature_c"
W = "humidity_ratio_g_kg"


def carrier(fig):
    bars = [t for t in fig.data if isinstance(t.meta, dict) and t.meta.get(LAYER)]
    assert len(bars) == 1, (fig.layout.title.text, [t.type for t in fig.data])
    return bars[0].marker


def color_at(scale, fraction):
    fraction = min(1., max(0., fraction))
    for (a, ca), (b, cb) in zip(scale, scale[1:]):
        if a <= fraction < b:
            k = (fraction - a) / (b - a)
            return np.array(_rgba(ca)) * (1-k) + np.array(_rgba(cb)) * k
    return np.array(_rgba(scale[-1][1]))


def verify(fig, source, expected):
    m = carrier(fig)
    assert (m.cmin, m.cmax) == expected
    assert (m.colorbar.tickvals[0], m.colorbar.tickvals[-1]) == expected
    assert fig.layout.coloraxis.showscale is False
    old = source.layout.coloraxis
    new = fig.layout.coloraxis
    assert (old.cmin, old.cmax, old.colorscale) == (new.cmin, new.cmax, new.colorscale)
    np.testing.assert_equal(_array(fig.data[0].z), _array(source.data[0].z))
    for value in np.linspace(*expected, 101):
        np.testing.assert_allclose(
            color_at(old.colorscale, (value-old.cmin)/(old.cmax-old.cmin)),
            color_at(m.colorscale, (value-m.cmin)/(m.cmax-m.cmin)),
            atol=1e-8, rtol=0)


class R228HF1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graz = add_psychrometric_properties(parse_epw(GRAZ).data)
        cls.singapore = (add_psychrometric_properties(parse_epw(Path(SINGAPORE)).data)
                         if SINGAPORE else None)

    def build(self, df, column, label, unit, period="day"):
        return temporal_heatmap_chart(df, column, period, "Hour of day", "Mean",
                                     f"Temperature: {label} {period} × hour of day heat map · Observed value", unit)

    def check_route(self, df):
        for column, label, unit in ((T,"Dry-bulb temperature","°C"), (W,"Humidity ratio","g/kg")):
            for locale in ("en","de","es","ru"):
                for geometry, mode, period in (
                    ("Cartesian","Tiles","day"),
                    ("Cartesian","Contours","day"),
                    ("Cartesian","Tiles + contour lines","day"),
                    ("Circular","Tiles","month"),
                ):
                    with self.subTest(column=column,locale=locale,geometry=geometry,mode=mode):
                        source = self.build(df,column,label,unit,period)
                        vals = np.asarray(source.data[0].z,float)
                        expected = rounded_bounds(float(np.nanmin(vals)),float(np.nanmax(vals)),5)
                        fig = go.Figure(source)
                        mark_explorer(fig,locale=locale,quantity=label,chart_type="Heat map",
                                      period=period.capitalize(),comparison="Hour of day",statistic="Observed value")
                        presentation.apply_chart_presentation(fig,presentation.ChartPresentationSettings(
                            heatmap_geometry=geometry, heatmap_mode=mode))
                        apply_explorer_display(fig)
                        verify(fig,source,expected)
                        if geometry=="Circular":
                            self.assertTrue(any(t.type=="barpolar" for t in fig.data))
                        if mode=="Contours":
                            self.assertTrue(any(t.type=="contour" for t in fig.data))
                        if mode=="Tiles + contour lines":
                            self.assertTrue(any(t.type=="contour" for t in fig.data))
                        # The report uses the same canonical data and scale.
                        printed=report_figure(pio.from_json(pio.to_json(fig)),width_pt=500,height_pt=230)
                        verify(printed,source,expected)

    def test_real_graz_explorer(self):
        self.check_route(self.graz)

    @unittest.skipUnless(SINGAPORE,"Singapore EPW is supplied by the dedicated HF1 CI job")
    def test_real_singapore_explorer(self):
        self.check_route(self.singapore)
        self.assertGreater(float(self.singapore[T].min()),10.)

    def test_real_continuous_quantities_and_filter_reduction(self):
        for df in (self.graz, self.singapore):
            if df is None:continue
            for column,unit in (
                (T,"°C"),(W,"g/kg"),("dew_point_temperature_c","°C"),
                ("wet_bulb_temperature_c","°C"),("relative_humidity_pct","%"),
                ("moist_air_enthalpy_kj_kg","kJ/kg"),("moist_air_density_kg_m3","kg/m³"),
                ("specific_volume_m3_kg","m³/kg"),("atmospheric_station_pressure_pa","Pa"),
                ("wind_speed_m_s","m/s"),("global_horizontal_radiation_wh_m2","Wh/m²"),
                ("global_horizontal_illuminance_lux","lx"),("total_sky_cover_tenths","tenths"),
                ("opaque_sky_cover_tenths","tenths"),("snow_depth_cm","cm"),
                ("liquid_precipitation_depth_mm","mm"),
            ):
                if column not in df or not df[column].notna().any():continue
                for selected,period in ((df,"month"),(df.loc[df.index.month==7],"day")):
                    if selected.empty:continue
                    with self.subTest(column=column,period=period):
                        source=self.build(selected,column,column,unit,period)
                        values=np.asarray(source.data[0].z,float)
                        if not np.isfinite(values).any():continue
                        lo,hi=float(np.nanmin(values)),float(np.nanmax(values))
                        step=rounding_step(column,unit,lo,hi)
                        expected=rounded_bounds(lo,hi,step,percent="%" in unit)
                        fig=go.Figure(source)
                        apply(fig)
                        verify(fig,source,expected)

    def test_serialized_source_recovery_and_legacy_report(self):
        source=self.build(self.graz,T,"Dry-bulb temperature","°C")
        values=np.asarray(source.data[0].z,float)
        expected=rounded_bounds(float(np.nanmin(values)),float(np.nanmax(values)),5)
        for reconstruct in (lambda f:go.Figure(f.to_plotly_json()),
                            lambda f:pio.from_json(pio.to_json(f))):
            fig=reconstruct(source)
            apply(fig)
            verify(fig,source,expected)
            apply(fig)
            verify(fig,source,expected)
            restore(fig)
            verify(report_figure(fig,width_pt=500,height_pt=230),source,expected)

    def test_stale_global_wrapper_is_replaced_once(self):
        def original(*a,**kw):return None
        def stale(*a,**kw):raise AssertionError("old renderer retained")
        stale._ige_r5_presentation_wrapper=True
        fake=SimpleNamespace(session_state={},plotly_chart=stale,
                             _climate_analyzer_original_plotly_chart=original)
        with patch.object(presentation,"render_presentation_sidebar"):
            presentation.install_global_chart_presentation(fake)
            fresh=fake.plotly_chart
            self.assertIsNot(fresh,stale)
            self.assertEqual(fresh._ige_presentation_source_sha256,presentation._RUNTIME_SOURCE_SHA256)
            self.assertIs(fake._climate_analyzer_original_plotly_chart,original)
            presentation.install_global_chart_presentation(fake)
            self.assertIs(fake.plotly_chart,fresh)

    def test_runtime_guard_current_generation(self):
        from epw_climate_analyzer.runtime_module_guard import ensure_current_legend_runtime
        self.assertIs(ensure_current_legend_runtime(),presentation)
        self.assertIs(ensure_current_legend_runtime(),presentation)


class R228HF2(unittest.TestCase):
    def test_calendar_carrier_is_not_a_time_series(self):
        import pandas as pd
        from epw_climate_analyzer.calendar_heatmap_axes import apply_monthly_axes
        for start,end,period in (("2024-01-01","2024-12-31","day"),
                                 ("2025-02-27","2025-03-03","day"),
                                 ("2025-12-28","2026-01-05","day"),
                                 ("2020-12-21","2021-01-10","week")):
            with self.subTest(start=start,end=end,period=period):
                index=pd.date_range(start,pd.Timestamp(end)+pd.Timedelta(hours=23),freq="h")
                df=pd.DataFrame({T:15.+5.*np.sin(np.arange(len(index))/24.)},index=index)
                source=temporal_heatmap_chart(df,T,period,"Hour of day","Mean","Temperature","°C")
                fig=go.Figure(source)
                apply(fig)
                before=fig.layout.xaxis.to_plotly_json()
                apply_monthly_axes(fig)
                self.assertEqual(fig.layout.xaxis.to_plotly_json(),before)
                printed=report_figure(fig,width_pt=500,height_pt=230)
                for f in (fig,printed):
                    labels=[str(v).split("<br>") for v in f.layout.xaxis.ticktext]
                    self.assertTrue(all(len(v)==2 for v in labels))
                    src=[str(v).split("<br>") for v in source.layout.xaxis.ticktext]
                    self.assertEqual([x[0] for x in labels if x[0]!="&nbsp;"][-1],
                                     [x[0] for x in src if x[0]!="&nbsp;"][-1])
                    np.testing.assert_equal(_array(f.data[0].z),_array(source.data[0].z))

    def test_scientific_palette_audit_separates_dynamic_legend(self):
        from epw_climate_analyzer.palette_audit import inspect_palette
        source=go.Figure(go.Heatmap(z=[[22.,31.],[24.,25.]],x=[1,2],y=[0,1],
            zmin=-15,zmax=32,colorscale="Viridis",colorbar=dict(title="°C"),
            meta={"heatmap_semantics":"continuous","heatmap_quantity":T}))
        expected=inspect_palette(source)
        fig=go.Figure(source)
        apply(fig)
        self.assertEqual(inspect_palette(fig),expected)
        marker=carrier(fig)
        marker.opacity=.5
        self.assertTrue(inspect_palette(fig)["implicit_channels"])

    def test_preference_locale_registration_uses_canonical_default(self):
        from epw_climate_analyzer import heatmap_controls as hc
        state={}
        hc.save_preferences(state,"chart",{**hc.DEFAULT,"mode":hc.MODES[2],"labels":True})
        # Emulate a frontend returning its implicit first option despite the
        # seeded server state. Only the canonical preference may be rendered.
        radio=SimpleNamespace(radio=lambda label,options,**kwargs:options[0])
        with patch.object(hc,"localized_key",side_effect=lambda state,key:key+"__i18n_es"):
            selected=hc._preference_widget(radio,state,"chart","mode","radio","mode",options=hc.MODES)
            self.assertEqual(selected,hc.MODES[2])
            self.assertEqual(state["_r219_hm_chart_mode__i18n_es"],hc.MODES[2])
        observed={}
        def register(label,options,**kwargs):
            observed.update(kwargs)
            return options[0]
        radio.radio=register
        with patch.object(hc,"localized_key",side_effect=lambda state,key:key+"__i18n_ru"):
            selected=hc._preference_widget(radio,state,"chart","mode","radio","mode",options=hc.MODES)
        self.assertEqual(observed["index"],2)
        self.assertEqual(selected,hc.MODES[2])
        view=observed["key"]
        state[view]=hc.MODES[0]
        observed["on_change"](*observed["args"])
        self.assertEqual(hc.get_preferences(state,"chart")["mode"],hc.MODES[0])
