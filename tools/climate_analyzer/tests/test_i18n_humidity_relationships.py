import unittest
import pandas as pd
import plotly.io as pio
import json
from epw_climate_analyzer.relationship_findings import joint_chart
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p6_report import snapshot
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def arrays(fig):
    # Only the actual translated text is removed. Keep colour scale, range,
    # colorbar geometry, trace coordinates, probability mass and counts exact.
    traces=json.loads(pio.to_json(fig))["data"]
    for trace in traces:
        for key in ("name","hovertemplate"):trace.pop(key,None)
        title=trace.get("colorbar",{}).get("title",{})
        if isinstance(title,dict):title.pop("text",None)
    return traces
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
                if style=="density":
                    from epw_climate_analyzer.i18n import tr
                    self.assertEqual(f.data[0].colorbar.title.text,tr("extended.paired_hours_pct",locale=locale))
                    self.assertIn(tr("extended.probability_mass",locale=locale),f.data[0].hovertemplate)
                self.assertNotEqual(note,en)
                self.assertTrue(validate_snapshot_content(snapshot(f,{"page":"Humidity"},note)))
if __name__=="__main__":unittest.main()
