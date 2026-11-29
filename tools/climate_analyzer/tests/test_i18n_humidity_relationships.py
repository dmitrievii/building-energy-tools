import unittest
import pandas as pd
import plotly.io as pio
import json
from epw_climate_analyzer.relationship_findings import joint_chart
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def arrays(fig):
    return [{k:v for k,v in t.items() if k not in ("name","hovertemplate")} for t in json.loads(pio.to_json(fig))["data"]]
class HumidityRelationshipTests(unittest.TestCase):
    def test_joint(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.]*16,
            "humidity_ratio_g_kg":[5.,8.,12.]*16},index=pd.date_range("2024-01-01",periods=48,freq="h"))
        df.attrs["canonical_native_interval_minutes"]=60.
        for style in ("density","scatter"):
            base,en=joint_chart(df,"dry_bulb_temperature_c","humidity_ratio_g_kg",style=style,bins=10)
            for locale in ("de","es","ru"):
                f,note=joint_chart(df,"dry_bulb_temperature_c","humidity_ratio_g_kg",style=style,bins=10,locale=locale)
                apply_explorer_display(f)
                self.assertEqual(arrays(f),arrays(base))
                self.assertNotEqual(note,en)
                self.assertTrue(validate_snapshot_content(snapshot(f,{"page":"Humidity"},note)))
if __name__=="__main__":unittest.main()
