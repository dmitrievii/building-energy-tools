"""D3A: strict cross-locale scientific and captured-report parity."""
import unittest
import json
import pandas as pd
import numpy as np
import plotly.io as pio
from epw_climate_analyzer.residual_findings import temperature_threshold_figure
from epw_climate_analyzer.ground_temperature import fit_annual_harmonic,monthly_ground_profile,profile_figure
from epw_climate_analyzer.extended_visualization import ground_depth_heatmap
from epw_climate_analyzer.i18n.temperature_specific import THRESHOLD_MODES,ground_figure
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation

def data(fig):
    raw=json.loads(pio.to_json(fig))
    return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in raw["data"]]

class SpecificTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({"dry_bulb_temperature_c":[-2.,10.,22.,30.]*48},
            index=pd.date_range("2024-01-01",periods=192,freq="h"))
    def test_thresholds(self):
        for mode,expected in zip(THRESHOLD_MODES,([96.],[48.],[96.,48.],[48.],[48.])):
            base,en=temperature_threshold_figure(self.df,"Monthly",mode=mode)
            # Night mask is evaluated independently, including only valid intervals.
            if mode.startswith("Nighttime"):
                v=self.df.dry_bulb_temperature_c
                expected=[float((v.gt(20)&((v.index.hour>=20)|(v.index.hour<=6))).sum())]
            self.assertEqual([float(sum(t.y)) for t in base.data],expected)
            for locale in ("de","es","ru"):
                f,note=temperature_threshold_figure(self.df,"Monthly",mode=mode,locale=locale)
                apply_explorer_display(f)
                self.assertEqual(data(f),data(base))
                self.assertNotEqual(note,en)
                self.assertNotEqual(f.layout.title.text,base.layout.title.text)
                item=snapshot(f,{"page":"Temperature","capture locale":locale},note)
                self.assertTrue(validate_snapshot_content(item))
                printed=report_figure(pio.from_json(item["figure"]),width_pt=500,height_pt=320)
                self.assertTrue(validate_figure_interpretation(printed,note,require_binding=True))
                self.assertEqual([t.name for t in printed.data],[t.name for t in f.data])
    def test_ground_profile_and_heatmap(self):
        idx=pd.date_range("2025-01-01",periods=8760,freq="h")
        series=pd.Series(12+10*np.sin(2*np.pi*np.arange(len(idx))/len(idx)),index=idx)
        harmonic=fit_annual_harmonic(series)
        table=monthly_ground_profile(harmonic,np.array([0.,1.,2.,5.,10.]),2.,2000.,1000.)
        before=table.copy(deep=True)
        for builder,key in ((profile_figure,"ground.title_profiles"),(ground_depth_heatmap,"ground.title_heatmap")):
            base=builder(table)
            for locale in ("de","es","ru"):
                fig=builder(table)
                ground_figure(fig,locale,key)
                apply_explorer_display(fig)
                self.assertEqual(data(fig),data(base))
                self.assertNotEqual(fig.layout.title.text,base.layout.title.text)
                pd.testing.assert_frame_equal(table,before)
if __name__=="__main__":
    unittest.main()
