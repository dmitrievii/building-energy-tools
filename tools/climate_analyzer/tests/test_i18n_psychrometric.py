"""E1B: both psychrometric axes and all three existing representations."""
import unittest
import json
import plotly.io as pio
from test_psychrometric_representation_0_7_4_3 import sample_frame
from epw_climate_analyzer.charts import psychrometric_chart
from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
from epw_climate_analyzer.i18n.humidity import psych_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def data(fig):
    return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in json.loads(pio.to_json(fig))["data"]]

class PsychrometricLocaleTests(unittest.TestCase):
    def test_axes_and_representations(self):
        df=sample_frame()
        for axes in ("T-d","i-d"):
            for mode in ("Points","Distribution grid","Climate contour"):
                kwargs=dict(chart_type=axes,data_mode=mode,pressure_pa=94000.,show_comfort_zone=False,
                            color_mode="Frequency" if mode=="Distribution grid" else "Month",
                            color_metric_label="Frequency [h]" if mode=="Distribution grid" else "Month")
                fig=psychrometric_chart(df,**kwargs)
                title=f"Psychrometric · {axes} · {mode}"
                en=humidity_figure_interpretation(df,fig,"psychrometric",title=title)
                before=data(fig)
                for locale in ("de","es","ru"):
                    import plotly.graph_objects as go
                    copy=go.Figure(fig)
                    note=humidity_figure_interpretation(df,copy,"psychrometric",title=title,locale=locale)
                    apply_explorer_display(psych_display(copy,locale,axes,mode))
                    self.assertEqual(data(copy),before)
                    self.assertEqual(copy.layout.xaxis.range,fig.layout.xaxis.range)
                    self.assertEqual(copy.layout.yaxis.range,fig.layout.yaxis.range)
                    self.assertNotEqual(note,en)
                    self.assertNotEqual(copy.layout.title.text,fig.layout.title.text)
                    self.assertTrue(validate_snapshot_content(snapshot(copy,{"page":"Humidity"},note)))

class DeterministicPsychrometricDensityTests(unittest.TestCase):
    def test_gaussian_smoothing_preserves_previous_model(self):
        import numpy as np
        import math
        from epw_climate_analyzer.psychrometric_distribution import _smooth_2d,_sample_std
        rng=np.random.default_rng(42)
        for shape in ((24,25),(140,120),(25,24)):
            source=rng.integers(0,20,size=shape).astype(float)
            for sx,sy in ((1.,1.),(2.345,3.456),(7.,5.)):
                def old_kernel(sigma):
                    radius=max(2,int(np.ceil(3.*sigma)))
                    x=np.arange(-radius,radius+1,dtype=float)
                    k=np.exp(-.5*(x/sigma)**2)
                    return k/float(k.sum())
                kx,ky=old_kernel(sx),old_kernel(sy)
                px,py=len(kx)//2,len(ky)//2
                padded=np.pad(source,((px,px),(0,0)))
                x=np.stack([np.convolve(padded[:,j],kx,mode="valid") for j in range(shape[1])],axis=1)
                padded=np.pad(x,((0,0),(py,py)))
                expected=np.stack([np.convolve(padded[i,:],ky,mode="valid") for i in range(shape[0])])
                expected*=float(source.sum())/float(expected.sum())
                actual=_smooth_2d(source,sx,sy)
                # Independent numerical-model equivalence only; the actual
                # cross-host trace acceptance remains exact, with no tolerance.
                np.testing.assert_allclose(actual,expected,rtol=3e-14,atol=1e-14)
                np.testing.assert_array_equal(actual,_smooth_2d(source,sx,sy))
                self.assertAlmostEqual(math.fsum(actual.ravel()),math.fsum(source.ravel()),places=9)
                self.assertTrue(np.all(actual>=0))
        data=rng.normal(size=8760)
        self.assertAlmostEqual(_sample_std(data,1.),float(np.std(data,ddof=1)),places=14)

    def test_density_field_physical_coverage_and_reproducibility(self):
        import numpy as np
        from epw_climate_analyzer.psychrometric_distribution import psychrometric_density_field
        from test_psychrometric_redesign_0_7_4 import _psych_frame
        for axes in ("T-d","i-d"):
            df=_psych_frame()
            for share in (.5,.9):
                first=psychrometric_density_field(df,chart_type=axes,target_share=share,pressure_pa=94000.)
                second=psychrometric_density_field(df,chart_type=axes,target_share=share,pressure_pa=94000.)
                np.testing.assert_array_equal(first.mass_hours,second.mass_hours)
                np.testing.assert_array_equal(first.mask,second.mask)
                self.assertEqual(first.threshold_hours,second.threshold_hours)
                self.assertEqual(first.achieved_share,second.achieved_share)
                self.assertGreaterEqual(first.achieved_share,share)
                self.assertAlmostEqual(float(first.mass_hours.sum()),first.total_hours,places=9)

if __name__=="__main__":
    unittest.main()
