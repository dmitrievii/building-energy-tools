import unittest
import pandas as pd
import plotly.io as pio
import json
from epw_climate_analyzer.threshold_sensitivity import figure,SPECS
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def arrays(fig):
    rows=[{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in json.loads(pio.to_json(fig))["data"]]
    for row in rows:
        if isinstance(row.get("colorbar"),dict):
            row["colorbar"].pop("title",None)
    return rows
class SurfaceLocaleTests(unittest.TestCase):
    def test_surface(self):
        df=pd.DataFrame({SPECS["surface"].fields[0]:[800.,1200.,1600.]*16},index=pd.date_range("2024-01-01",periods=48,freq="h"))
        df.attrs["canonical_native_interval_minutes"]=60.
        for percentage,relative in ((False,False),(True,False),(False,True)):
            kwargs=dict(percentage=percentage,relative=relative)
            base,en=figure(df,"surface",[5.,12.,20.],[60.,80.,100.],**kwargs)
            for locale in ("de","es","ru"):
                f,note=figure(df,"surface",[5.,12.,20.],[60.,80.,100.],locale=locale,**kwargs)
                apply_explorer_display(f)
                self.assertEqual(arrays(f),arrays(base))
                self.assertNotEqual(f.data[0].colorbar.title.text,base.data[0].colorbar.title.text)
                self.assertNotEqual(note,en)
                self.assertTrue(validate_snapshot_content(snapshot(f,{"page":"Humidity"},note)))
if __name__=="__main__":unittest.main()
