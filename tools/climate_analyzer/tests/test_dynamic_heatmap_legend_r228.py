"""R2.28 regression contracts: outward limits and untouched scientific scale."""
import numpy as np
import plotly.graph_objects as go
import unittest
import math
from epw_climate_analyzer.dynamic_heatmap_legend import (
    apply, restore, crop_palette, rounded_bounds, rounding_step, LAYER)


def figure():
    fig=go.Figure(go.Heatmap(z=[[22.3,31.7],[24,np.nan]],x=[1,2],y=[0,1],
        coloraxis="coloraxis",meta={"heatmap_quantity":"dry_bulb_temperature_c","heatmap_semantics":"continuous"}))
    fig.update_layout(coloraxis=dict(cmin=-15,cmax=32,colorscale=[[0,"#0000ff"],[1,"#ff0000"]],colorbar=dict(title="°C")))
    return fig


class DynamicHeatmapLegendTests(unittest.TestCase):
    def test_outward(self):
        for lo,hi,step,expected in [
        (22.3,31.7,5,(20,35)), (13.2,21.8,5,(10,25)),
        (-13.2,-2.1,5,(-15,0)), (0,0,5,(0,5)), (20,25,5,(20,25)), (.29,.31,.01,(.29,.31)),
        ]:
            with self.subTest(lo=lo,hi=hi,step=step):
                assert rounded_bounds(lo,hi,step)==expected


    def test_unit_policy(self):
        assert rounding_step("", "°C",22,32)==5
        assert rounding_step("", "g/kg",13,22)==5
        assert rounding_step("", "%",50,100)==5
        assert rounding_step("", "m/s",0,6)==1
        assert rounding_step("", "kg/m³",1.14,1.19)==.01




    def test_shared_mapping_unchanged_idempotent(self):
        fig=figure()
        before=fig.layout.coloraxis.to_plotly_json()
        apply(fig)
        assert len(fig.data)==2 and fig.data[-1].meta[LAYER]
        assert fig.data[-1].marker.cmin==20 and fig.data[-1].marker.cmax==35
        assert fig.layout.coloraxis.showscale is False
        after=fig.layout.coloraxis.to_plotly_json()
        after.pop("showscale")
        assert before==after
        np.testing.assert_equal(np.asarray(fig.data[0].z),[[22.3,31.7],[24,np.nan]])
        apply(fig)
        assert len(fig.data)==2
        restore(fig)
        assert len(fig.data)==1 and fig.layout.coloraxis.to_plotly_json()==before


    def test_categorical_unchanged(self):
        fig=figure()
        fig.data[0].meta={"heatmap_semantics":"categorical"}
        apply(fig)
        assert len(fig.data)==1


    def test_palette_preserves_breakpoints_and_saturates(self):
        scale=crop_palette([[0,"blue"],[.5,"green"],[1,"red"]],0,30,10,35)
        assert math.isclose(scale[1][0],.2)
        assert scale[1][1]=="green"
        assert scale[-1]==[1.,"red"]
        assert scale[-2][1]=="red"


    def test_repeated_stops(self):
        scale=crop_palette([[0,"blue"],[.5,"blue"],[.5,"red"],[1,"red"]],0,20,5,15)
        assert scale[1:3]==[[.5,"blue"],[.5,"red"]]

    def test_constant_missing_and_local(self):
        fig=go.Figure(go.Heatmap(z=[[0,0],[0,np.nan]], x=[1,2],y=[0,1],zmin=0,zmax=100,
            colorscale="Viridis",colorbar=dict(title="%"),meta={"heatmap_semantics":"continuous"}))
        apply(fig)
        assert fig.data[-1].marker.cmin==0 and fig.data[-1].marker.cmax==5
        assert fig.data[0].zmin==0 and fig.data[0].zmax==100
        restore(fig)
        assert len(fig.data)==1
        fig.data[0].z=[[np.nan,np.nan],[np.nan,np.nan]]
        apply(fig)
        assert len(fig.data)==1


    def test_circular_shared_axis(self):
        from epw_climate_analyzer.heatmap_presentation import apply_heatmap_presentation
        fig=figure()
        fig.update_xaxes(title_text="Week")
        fig.update_yaxes(title_text="Hour")
        apply_heatmap_presentation(fig,geometry="Circular",dynamic_legend=True)
        assert fig.data[-1].type=="scatterpolar" and fig.data[-1].meta[LAYER]
        assert fig.data[-1].marker.cmin==20 and fig.data[-1].marker.cmax==35
        apply_heatmap_presentation(fig,geometry="Cartesian",dynamic_legend=True)
        assert len(fig.data)==2 and fig.data[-1].type=="scatter"
        assert fig.layout.coloraxis.cmin==-15 and fig.layout.coloraxis.cmax==32

    def test_interpolated_physical_colour_parity(self):
        for reverse in (False,True):
            with self.subTest(reverse=reverse):
                from epw_climate_analyzer.dynamic_heatmap_legend import _rgba
                old=[[0,"#0000ff"],[.4,"#228844"],[1,"#ff0000"]]
                cropped=crop_palette(old,-15,32,20,35,reverse)
                def sample(stops,p):
                    p=min(1.,max(0.,p))
                    for (a,ca),(b,cb) in zip(stops,stops[1:]):
                        if a<=p<=b and b>a:
                            r=(p-a)/(b-a)
                            return np.array(_rgba(ca))*(1-r)+np.array(_rgba(cb))*r
                    return np.array(_rgba(stops[-1][1]))
                for val in np.linspace(20,35,151):
                    u=(val+15)/47
                    np.testing.assert_allclose(sample(cropped,(val-20)/15),
                        sample(old,1-u if reverse else u),rtol=0,atol=1e-8)


    def test_scientific_csv_unchanged(self):
        from epw_climate_analyzer.exporting import figure_to_dataframe
        import pandas as pd
        fig=figure()
        before=figure_to_dataframe(fig)
        apply(fig)
        pd.testing.assert_frame_equal(before,figure_to_dataframe(fig))


    def test_serialized_report_legend(self):
        for locale in ("en","de","es","ru"):
            with self.subTest(locale=locale):
                import plotly.io as pio
                from epw_climate_analyzer.p6_report_structure import report_figure
                fig=figure()
                fig.layout.meta={"ige_i18n_capture_locale":locale}
                apply(fig)
                printed=report_figure(pio.from_json(pio.to_json(fig)),width_pt=500,height_pt=230)
                legend=next(t for t in printed.data if isinstance(t.meta,dict) and t.meta.get(LAYER))
                assert (legend.marker.cmin,legend.marker.cmax)==(20,35)
                assert math.isclose(legend.marker.colorbar.tickfont.size,11*96/72)
                assert legend.marker.colorbar.title.text=="°C"
                assert (printed.layout.coloraxis.cmin,printed.layout.coloraxis.cmax)==(-15,32)
                assert printed.layout.coloraxis.showscale is False


    def test_atlas_context_default_and_explicit_modes(self):
        from epw_climate_analyzer.heatmap_presentation import settings_from_context,apply_heatmap_presentation
        for context in ({},{"heatmap presentation":{"mode":"Tiles"}},{"heatmap presentation":{"mode":"Contours"}}):
            with self.subTest(context=context):
                fig=figure()
                options=settings_from_context(context)
                self.assertTrue(options["dynamic_legend"])
                apply_heatmap_presentation(fig,**options)
                legends=[t for t in fig.data if isinstance(t.meta,dict) and t.meta.get(LAYER)]
                self.assertEqual(len(legends),1)
                self.assertEqual((legends[0].marker.cmin,legends[0].marker.cmax),(20,35))
                self.assertEqual((fig.layout.coloraxis.cmin,fig.layout.coloraxis.cmax),(-15,32))
