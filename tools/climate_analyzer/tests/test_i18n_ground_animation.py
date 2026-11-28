"""D3-Q2: animated ground presentation preserves frame identifiers and arrays."""
import unittest
from io import BytesIO
import numpy as np
import pandas as pd
from PIL import Image
import plotly.io as pio
import json
from epw_climate_analyzer.ground_temperature import animated_profile_figure,animated_profile_gif_bytes,MONTH_LABELS
from epw_climate_analyzer.i18n.temperature_specific import animated_ground_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.report_fonts import _font_paths
from epw_climate_analyzer.i18n import tr

class GroundAnimationTests(unittest.TestCase):
    def setUp(self):
        depth=np.array([0.,.1,.2,.5,1.,2.,5.,10.])
        self.profile=pd.DataFrame({m:12+10*np.exp(-depth/3.2)*np.cos(i*np.pi/6-depth/3.2) for i,m in enumerate(MONTH_LABELS)},index=depth)
        self.measured=pd.DataFrame([{"month_index":i,"depth_m":.2,"temperature_c":float(self.profile.loc[.2,m])+.5} for i,m in enumerate(MONTH_LABELS,1)])
    def test_animation_frame_identity(self):
        base=animated_profile_figure(self.profile,self.measured)
        raw=json.loads(pio.to_json(base))
        for locale in ("de","es","ru"):
            fig=animated_ground_display(animated_profile_figure(self.profile,self.measured),locale)
            apply_explorer_display(fig)
            actual=json.loads(pio.to_json(fig))
            self.assertEqual(raw["frames"],actual["frames"])
            self.assertEqual([s.args for s in base.layout.sliders[0].steps],[s.args for s in fig.layout.sliders[0].steps])
            self.assertEqual([b.args for b in base.layout.updatemenus[0].buttons],[b.args for b in fig.layout.updatemenus[0].buttons])
            self.assertEqual(fig.layout.updatemenus[0].buttons[0].label,tr("ground.play",locale=locale))
            self.assertEqual(fig.layout.xaxis.range,base.layout.xaxis.range)
            self.assertEqual(fig.layout.yaxis.autorange,base.layout.yaxis.autorange)
    def test_gif_contract(self):
        try:_font_paths()
        except RuntimeError as exc:self.skipTest(str(exc))
        base=animated_profile_gif_bytes(self.profile,self.measured,locale="en",duration_ms=300)
        with Image.open(BytesIO(base)) as en:
            for locale in ("de","es","ru"):
                data=animated_profile_gif_bytes(self.profile,self.measured,locale=locale,duration_ms=300)
                with Image.open(BytesIO(data)) as im:
                    self.assertEqual(im.n_frames,12)
                    self.assertEqual(im.size,en.size)
                    self.assertEqual(im.info["loop"],0)
                    self.assertEqual(im.info["duration"],300)
                    self.assertNotEqual(data,base)
if __name__=="__main__":
    unittest.main()
