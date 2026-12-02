"""R2.29: nearest physical station admission and synchronized selection."""
import unittest
from types import SimpleNamespace
import numpy as np
import pandas as pd
from epw_climate_analyzer.geographic_targets import (
    rank_stations, EARTH_RADIUS_KM, NEAREST_LIMIT, NEAREST_RADIUS_KM, DISTANCE,
    climates_for_ranked_groups, refresh_target_view,
)
from epw_climate_analyzer.geographic_provider_ui import (
    nearest_candidates, prepare_selection, select_nearest, selected_marker_payload, show_nearest,
)
from epw_climate_analyzer.i18n.translator import tr

class FakeStreamlit:
    def __init__(self,state=None):
        self.session_state={} if state is None else state
        self.buttons=[];self.captions=[];self.warnings=[]
    def caption(self,text):self.captions.append(text)
    def warning(self,text):self.warnings.append(text)
    def columns(self,widths):return [self for _ in widths]
    def button(self,label,**kwargs):self.buttons.append((label,kwargs))
    def write(self,text):pass

def groups(kms):
    return pd.DataFrame(dict(station_group_id=[str(i) for i in range(len(kms))],
        name=["Station "+str(i) for i in range(len(kms))],country="AT",
        latitude=0.,longitude=np.degrees(np.array(kms)/EARTH_RADIUS_KM),climate_count=2))

class R229(unittest.TestCase):
    def test_radius_limit_and_unrounded_boundary(self):
        self.assertEqual((NEAREST_LIMIT,NEAREST_RADIUS_KM),(7,30.))
        df=groups([30.0001,30.,29.9,25.,20.,10.,5.,4.,3.,2.,1.])
        original=df.copy(deep=True)
        st=FakeStreamlit();place=SimpleNamespace(latitude=0.,longitude=0.)
        ranked=nearest_candidates(st,df,place,id_column="station_group_id")
        self.assertEqual(len(ranked),7)
        np.testing.assert_allclose(ranked[DISTANCE],[1,2,3,4,5,10,20],atol=1e-8)
        border=rank_stations(df.iloc[:3],0,0,id_column="station_group_id",radius_km=30)
        self.assertEqual(list(border.station_group_id),["2","1"])
        pd.testing.assert_frame_equal(df,original)
        empty=nearest_candidates(st,groups([31.]),place,id_column="station_group_id")
        self.assertTrue(empty.empty);self.assertEqual(len(st.warnings),1)
        self.assertIs(nearest_candidates(st,df,None,id_column="station_group_id"),df)

    def test_dateline_and_duplicate_physical_station(self):
        df=pd.DataFrame({"id":["B","B","A","far"],"latitude":[0,0,0,0],
                         "longitude":[-179.95,-179.9,179.91,179.5]})
        selected=rank_stations(df,0,179.9,id_column="id",radius_km=30)
        self.assertEqual(list(selected.id),["A","B"])

    def test_direct_row_selection_and_stale_view(self):
        df=groups([0.,5.,10.]);df[DISTANCE]=[0.,5.,10.]
        for ns,key,epoch in (("onebuilding","selected_station_group_id","station_map_view_epoch"),
             ("geosphere","geosphere_selected_station_id","geosphere_map_view_epoch"),
             ("comparison","_r229_comparison_group",None)):
            with self.subTest(namespace=ns):
                st=FakeStreamlit()
                self.assertEqual(show_nearest(st,df,id_column="station_group_id",namespace=ns,
                     selection_key=key,epoch_key=epoch),"0")
                self.assertEqual(len(st.buttons),3)
                label,button=st.buttons[1]
                self.assertEqual(button["type"],"secondary")
                previous=st.session_state.get(epoch,0)
                button["on_click"](**button["kwargs"])
                self.assertEqual(st.session_state[key],"1")
                if epoch:self.assertEqual(st.session_state[epoch],previous+1)
                # Equivalent map click: next render reflects the same owner.
                st.session_state[key]="2"
                st.buttons.clear()
                show_nearest(st,df,id_column="station_group_id",namespace=ns,selection_key=key,epoch_key=epoch)
                self.assertEqual([b[1]["type"] for b in st.buttons],["secondary","secondary","primary"])
                prepare_selection(st.session_state,df.iloc[:1],id_column="station_group_id",
                                   namespace=ns,selection_key=key,epoch_key=epoch)
                self.assertFalse(button["on_click"](**button["kwargs"]))
                self.assertEqual(st.session_state[key],"0")

    def test_target_change_rejects_old_callback(self):
        state={};df=groups([1,2])
        place=SimpleNamespace(geonameid=1,latitude=0.,longitude=0.)
        refresh_target_view(state,"onebuilding",place,epoch_key="epoch",selection_key="id")
        _,token=prepare_selection(state,df,id_column="station_group_id",namespace="onebuilding",selection_key="id",epoch_key="epoch")
        refresh_target_view(state,"onebuilding",None,epoch_key="epoch",selection_key="id")
        self.assertFalse(select_nearest(state,namespace="onebuilding",selection_key="id",station_id="1",token=token,epoch_key="epoch"))
        self.assertNotIn("id",state)

    def test_map_payload_highlights_one_station_without_mutating_cache(self):
        df=groups([0.,5.,10.])
        payload=[[0.,float(v),i,"station "+str(i)] for i,v in enumerate(df.longitude)]
        rendered=selected_marker_payload(payload,df,"1")
        self.assertEqual([r[4] for r in rendered],[False,True,False])
        self.assertTrue(all(len(r)==4 for r in payload))
        self.assertEqual([r[:4] for r in rendered],payload)

    def test_selected_physical_station_retains_all_file_variants(self):
        df=pd.DataFrame({"station_id":["x1","y1","x2"],"name":["X","Y","X"],"country":["AT"]*3,
                         "latitude":[1.,2.,1.],"longitude":[1.,2.,1.]})
        ranked=pd.DataFrame({"station_group_id":["x"],"name":["X"],"country":["AT"],
                             "latitude":[1.],"longitude":[1.],DISTANCE:[3.]})
        self.assertEqual(list(climates_for_ranked_groups(df,ranked).station_id),["x1","x2"])

    def test_locale_copy(self):
        for l in ("en","de","es","ru"):
            note=tr("geographic.nearest_note",locale=l)
            self.assertIn("30",note);self.assertNotIn("20",note)
            self.assertIn("30",tr("geographic.nearest_empty",locale=l))


    def test_local_marker_rendering_does_not_change_world_map(self):
        from pathlib import Path
        import ast
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        node=next(n for n in ast.parse(source).body
                  if isinstance(n,ast.FunctionDef) and n.name=="station_catalog_persistent_map_layers")
        body=ast.get_source_segment(source,node)
        self.assertIn("all(len(row) == 5 for row in data)",body)
        self.assertIn('fmap.options["preferCanvas"] = False',body)
        self.assertIn("prefer_canvas=True",body)
        self.assertIn("disableClusteringAtZoom=0 if local_candidates else int(detail_zoom_threshold)",body)
        self.assertIn("ige-nearest-selected",body)
        self.assertIn("station_idx=",body)
