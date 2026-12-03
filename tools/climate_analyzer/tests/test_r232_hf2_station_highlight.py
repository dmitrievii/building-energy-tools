"""R2.32 HF2 selected marker identity, admission and callback contracts."""
import ast
import unittest
from pathlib import Path
import pandas as pd
from epw_climate_analyzer.station_highlight import selected_station_highlight,commit_station_map_click

APP=Path(__file__).resolve().parents[1]/"app.py"


class StationHighlightTests(unittest.TestCase):
    def setUp(self):
        self.groups=pd.DataFrame([
            dict(station_group_id="a",latitude=47.,longitude=15.),
            dict(station_group_id="b",latitude=48.,longitude=16.),
            dict(station_group_id="c",latitude=float("nan"),longitude=17.),
        ],index=[10,20,30])

    def test_exact_single_overlay_independent_of_dataframe_index(self):
        before=self.groups.copy(deep=True)
        self.assertEqual(selected_station_highlight(self.groups,"b"),{"coordinates":[48.,16.],"index":1})
        self.assertEqual(selected_station_highlight(self.groups,"a"),{"coordinates":[47.,15.],"index":0})
        pd.testing.assert_frame_equal(before,self.groups)

    def test_missing_filtered_ambiguous_invalid_and_empty_are_not_highlighted(self):
        for groups,identity in ((self.groups,None),(self.groups,"unknown"),(self.groups,"c"),
                                (self.groups.iloc[:1],"b"),(self.groups.iloc[:0],"a"),
                                (pd.concat([self.groups,self.groups.iloc[:1]]),"a")):
            self.assertIsNone(selected_station_highlight(groups,identity))

    def test_pre_render_callback_rejects_stale_epoch_and_invalid_click(self):
        source=APP.read_text(encoding="utf-8")
        node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=="station_group_from_tooltip")
        scope={"pd":pd}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<resolver>","exec"),scope)
        resolver=scope["station_group_from_tooltip"]
        state={"epoch":3,"selection":"a","comparison_selection":"a","map":{"last_object_clicked_tooltip":"station_idx=1 | B"}}
        def click(epoch=3):
            return commit_station_map_click(state,self.groups,resolver,widget_key="map",
                                            epoch_key="epoch",expected_epoch=epoch,selection_key="selection")
        self.assertFalse(click(2))
        self.assertEqual(state["selection"],"a")
        self.assertTrue(click())
        self.assertEqual(state["selection"],"b")
        self.assertEqual(state["comparison_selection"],"a")
        self.assertFalse(click())
        for tooltip in ("station_idx=99 | bogus","station_idx=bad | bogus",None,{"bad":True}):
            state["map"]={"last_object_clicked_tooltip":tooltip}
            self.assertFalse(click())
            self.assertEqual(state["selection"],"b")
        state["epoch"]=4
        state["map"]={"last_object_clicked_tooltip":"station_idx=0 | A"}
        self.assertFalse(click(3))

    def test_real_browser_qualifies_identity_and_small_dynamic_update(self):
        browser=(APP.parent/"scripts"/"r229_browser.mjs").read_text(encoding="utf-8")
        for witness in ("Selected station must be yellow","sameCluster","sameBaseMarker",
                        "dynamicScriptBytes<4096","Reset changed highlighted station",
                        "Draft query changed selected highlight","R232 HF2 HIGHLIGHT"):
            self.assertIn(witness,browser)
