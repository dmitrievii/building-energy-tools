import unittest
from types import SimpleNamespace
import pandas as pd
from epw_climate_analyzer.geographic_targets import (
    rank_stations, climates_for_ranked_groups, refresh_target_view, DISTANCE,
)
from epw_climate_analyzer.location_picker import (
    initialize_point, apply_geographic_point, LATITUDE,LONGITUDE,HEIGHT,HEIGHT_REFERENCE,SELECTED,EPOCH,
)
from epw_climate_analyzer.i18n.translator import tr


class GeographicTargetsTest(unittest.TestCase):
    def test_distance_order_and_dateline(self):
        df=pd.DataFrame({"id":["B","A","C","invalid","B"],"latitude":[0,0,0,91,0],"longitude":[-179.9,179.8,170,0,-179.8]})
        original=df.copy(deep=True)
        result=rank_stations(df,0,179.9,id_column="id")
        self.assertEqual(list(result.id),["A","B","C"])
        self.assertAlmostEqual(result.iloc[0][DISTANCE],11.1195,places=3)
        self.assertAlmostEqual(result.iloc[1][DISTANCE],22.239,places=3)
        pd.testing.assert_frame_equal(df,original)
        self.assertEqual(len(rank_stations(df,0,179.9,id_column="id",limit=1)),1)

    def test_poles_and_antipodes(self):
        df=pd.DataFrame({"id":["pole","opposite","bad"],"latitude":[90,-90,float("nan")],"longitude":[150,0,0]})
        result=rank_stations(df,90,0,id_column="id")
        self.assertAlmostEqual(result.iloc[0][DISTANCE],0,places=7)
        self.assertAlmostEqual(result.iloc[1][DISTANCE],20015.1144,places=3)
        with self.assertRaises(ValueError):
            rank_stations(df,91,0,id_column="id")

    def test_ties_and_duplicates(self):
        df=pd.DataFrame({"id":["Z","A","A"],"latitude":[0,0,0],"longitude":[1,-1,2]})
        self.assertEqual(list(rank_stations(df,0,0,id_column="id").id),["A","Z"])

    def test_all_climates_retained_and_ordered(self):
        catalog=pd.DataFrame({"station_id":["x1","y1","x2","z1"],"name":["X","Y","X","X"],
          "country":["AT","AT","AT","DE"],"latitude":[1,2,1,1],"longitude":[1,2,1,1]})
        grouped=pd.DataFrame({"station_group_id":["at-y","at-x"],
            "_country_key":["at","at"],"_name_key":["y","x"],"_lat_key":[2.,1.],"_lon_key":[2.,1.],DISTANCE:[1.,3.]})
        selected=climates_for_ranked_groups(catalog,grouped)
        self.assertEqual(list(selected.station_id),["y1","x1","x2"])
        self.assertEqual(list(selected[DISTANCE]),[1.,3.,3.])
        self.assertNotIn(DISTANCE,catalog)

    def test_target_transition_and_explicit_point(self):
        state={}
        initialize_point(state)
        state[HEIGHT]=100
        state[HEIGHT_REFERENCE]="manual"
        state["ige_point_elevation_lookup"]={"point":(47.5,14.2)}
        place=SimpleNamespace(geonameid=1,latitude=55.75,longitude=37.62)
        refresh_target_view(state,"onebuilding",place,epoch_key="map_epoch",selection_key="station")
        self.assertEqual((state[LATITUDE],state[LONGITUDE]),(47.5,14.2))
        state["station"]="keep"
        refresh_target_view(state,"onebuilding",place,epoch_key="map_epoch",selection_key="station")
        self.assertEqual(state["station"],"keep")
        self.assertEqual(state["map_epoch"],1)
        self.assertTrue(apply_geographic_point(state,place))
        self.assertEqual(state[SELECTED],(55.75,37.62))
        self.assertIsNone(state[HEIGHT])
        self.assertEqual(state[HEIGHT_REFERENCE],"")
        self.assertNotIn("ige_point_elevation_lookup",state)
        self.assertEqual(state[EPOCH],1)
        state[HEIGHT]=200
        self.assertFalse(apply_geographic_point(state,place))
        self.assertEqual(state[HEIGHT],200)
        refresh_target_view(state,"onebuilding",None,epoch_key="map_epoch",selection_key="station")
        self.assertNotIn("station",state)

    def test_localization(self):
        for locale in ("en","de","es","ru"):
            for key in ("nearest_note","nearest_empty","distance","station_identity","apply_coordinates","apply_note","column_name","column_country","column_region","column_state","column_latitude","column_longitude","column_climate_count"):
                self.assertTrue(tr("geographic."+key,locale=locale))


if __name__=="__main__":
    unittest.main()
