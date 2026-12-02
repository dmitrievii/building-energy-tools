"""R2.30: pressure-dependent continuation of the manually defined zones 6 and 7."""
from __future__ import annotations

import unittest
from pathlib import Path
import numpy as np
import pandas as pd
import psychrolib

from epw_climate_analyzer import charts as ch
from epw_climate_analyzer.humidity_display import source_humidity_chart
from epw_climate_analyzer.psychrometrics import add_psychrometric_properties
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.i18n.humidity import psych_display, zone_report_table
from epw_climate_analyzer.i18n.explorer import apply_explorer_display

psychrolib.SetUnitSystem(psychrolib.SI)
PRESSURES = (75000., 85000., 94000., 101325., 110000.)


def boundary(t, rh, p):
    e=psychrolib.GetSatVapPres(float(t))*rh
    return 1000.*.621945*e/(p-e)


def sample(p=94000.):
    idx=pd.date_range("2026-01-01",periods=12,freq="10min")
    t=np.array([-41.,-40.,-40.,-35.,-30.,-25.,-20.,-15.,-10.,-9.,1.5,2.])
    rh=np.array([10.,10.,20.,21.,90.,10.,100.,20.,20.,50.,50.,50.])
    df=pd.DataFrame({"dry_bulb_temperature_c":t,"relative_humidity_pct":rh,
        "atmospheric_station_pressure_pa":p,"month_index":idx.month,
        "month_name":idx.strftime("%b"),"hour_of_day":idx.hour},index=idx)
    df.attrs["canonical_native_interval_minutes"]=10.
    return add_psychrometric_properties(df,fallback_pressure_pa=p)


def zone_trace(fig,zone):
    return next(t for t in fig.data if t.legendgroup==f"givoni_zone_{zone}" and t.showlegend)


class R230(unittest.TestCase):
    def test_exact_cold_curve_and_physical_envelope(self):
        for p in PRESSURES:
            for z,rh in ((6,.2),(7,1.)):
                with self.subTest(p=p,zone=z):
                    t,w=ch._build_givoni_zone_path(z,p)
                    self.assertEqual(float(t.min()),-40.)
                    self.assertEqual(float(t[0]),float(t[-1]))
                    self.assertEqual(float(w[0]),float(w[-1]))
                    self.assertTrue(np.all(w>=0))
                    sat=np.array([boundary(v,1.,p) for v in t])
                    self.assertTrue(np.all(w<=sat+1e-9))
                    cold=(t<=-10.)&(w>0)
                    # The left vertical closure has interior vertices in zone 7.
                    curve=cold&(t>-40.)
                    np.testing.assert_allclose(w[curve],
                        [boundary(v,rh,p) for v in t[curve]],rtol=1e-10,atol=1e-10)
                    self.assertAlmostEqual(float(w[t==-40.].max()),boundary(-40.,rh,p),places=10)
                    self.assertAlmostEqual(float(w[t==-10.].max()),boundary(-10.,rh,p),places=10)

    def test_zone6_preserves_original_warm_upper_geometry(self):
        for p in PRESSURES:
            t,w=ch._build_givoni_zone_path(6,p)
            warm=np.linspace(-10.,23.,450)
            original=ch.GIVONI_ZONE_DATA[6]["points"][2:]
            pts=np.array([ch._resolve_givoni_point(v,p) for v in original])
            expected=np.interp(warm,pts[:,0],pts[:,1])
            expected=np.minimum(expected,[.998*boundary(v,1.,p) for v in warm])
            np.testing.assert_array_equal(t[602:1052],warm)
            np.testing.assert_allclose(w[602:1052],expected,atol=1e-10,rtol=0)

    def test_closed_cold_classification_at_every_pressure(self):
        for p in PRESSURES:
            t=np.array([-40.,-39.7,-30.3,-20.4,-10.,-40.001,-25.,-25.,-25.,1.5,1.5001])
            rh=np.array([.2,.199,.201,1.,.2,.1,0.,1.001,1.,1.,.5])
            w=np.array([boundary(a,b,p) for a,b in zip(t,rh)])
            # Exact RH20 and saturation belong to their closed physical zones.
            np.testing.assert_array_equal(ch._givoni_zone_membership(6,t,w,p)[:9],
                [True,True,False,False,True,False,True,False,False])
            np.testing.assert_array_equal(ch._givoni_zone_membership(7,t,w,p),
                [True,True,True,True,True,False,True,False,True,True,False])

    def test_table_uses_chart_reference_pressure_not_fixed_standard(self):
        df=sample()
        original=df.copy(deep=True)
        for p in (85000.,94000.,110000.):
            table=ch.givoni_milne_zone_table(df,pressure_pa=p)
            t=df.dry_bulb_temperature_c.to_numpy()
            w=df.humidity_ratio_g_kg.to_numpy()
            for zone in (6,7):
                row=table.loc[table.zone.str.startswith(f"{zone}. ")].iloc[0]
                mask=ch._givoni_zone_membership(zone,t,w,p)
                self.assertAlmostEqual(row.hours,mask.sum()/6.)
                self.assertAlmostEqual(row.share_pct,mask.mean()*100.)
            self.assertEqual(len(table),14)
        pd.testing.assert_frame_equal(df,original)
        with self.assertRaises(ValueError):ch.givoni_milne_zone_table(df,pressure_pa=0.)

    def test_pressure_changes_boundary_not_observations(self):
        df=sample()
        cold=np.array([-30.])
        w=np.array([(boundary(-30.,.2,85000.)+boundary(-30.,.2,110000.))/2])
        self.assertTrue(ch._givoni_zone_membership(6,cold,w,85000.)[0])
        self.assertFalse(ch._givoni_zone_membership(6,cold,w,110000.)[0])
        before=df.copy(deep=True)
        for chart in ("T-d","i-d"):
            fig=ch.psychrometric_chart(df,chart_type=chart,pressure_pa=85000.,
                data_mode="Points",t_range=(-40.,50.),h_range=(-50.,130.))
            for z in (6,7):
                t,d=ch._build_givoni_zone_path(z,85000.)
                expected=np.array([ch._psychrometric_point_from_td(a,b,chart) for a,b in zip(t,d)])
                trace=zone_trace(fig,z)
                np.testing.assert_allclose(trace.x,expected[:,0],atol=1e-10)
                np.testing.assert_allclose(trace.y,expected[:,1],atol=1e-10)
        pd.testing.assert_frame_equal(df,before)

    def test_localized_report_paths_and_duration_parity(self):
        df=sample()
        table=ch.givoni_milne_zone_table(df,pressure_pa=94000.)
        for chart in ("T-d","i-d"):
            base=ch.psychrometric_chart(df,chart_type=chart,pressure_pa=94000.,
                data_mode="Points",t_range=(-40.,50.),h_range=(-50.,130.))
            import plotly.graph_objects as go
            for locale in ("en","de","es","ru"):
                f=apply_explorer_display(psych_display(go.Figure(base),locale,chart,"Points"))
                printed=report_figure(f,width_pt=500,height_pt=310)
                for z in (6,7):
                    expected=zone_trace(base,z)
                    for view in (f,printed):
                        trace=zone_trace(view,z)
                        np.testing.assert_array_equal(trace.x,expected.x)
                        np.testing.assert_array_equal(trace.y,expected.y)
                        self.assertEqual(trace.fillcolor,expected.fillcolor)
                localized=zone_report_table(table,locale)
                pd.testing.assert_frame_equal(table[["hours","share_pct"]],localized[["hours","share_pct"]])

    def test_source_specific_water_curve_is_shared(self):
        df=sample()
        from epw_climate_analyzer.engine.thermodynamics import EPSILON
        df.attrs["ige_display_water_curve"]="PROVIDER_MAGNUS_WATER"
        @source_humidity_chart
        def check(df):
            for z,rh in ((6,.2),(7,1.)):
                t,w=ch._build_givoni_zone_path(z,85000.)
                e=rh*610.94*np.exp(17.625*(-40.)/(243.04-40.))
                expected=1000.*EPSILON*e/(85000.-e)
                self.assertAlmostEqual(float(w[t==-40.].max()),expected,places=8)
                self.assertTrue(ch._givoni_zone_membership(z,np.array([-40.]),np.array([expected]),85000.)[0])
        check(df)

    def test_ui_propagates_reference_pressure(self):
        s=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        self.assertIn("givoni_milne_zone_table(df, pressure_pa=pressure_pa)",s)
        self.assertIn("render_bioclimatic_report(report_df, pressure_pa=pressure_pa)",s)
