"""HF1: event isolation/replay and offline distribution failure/restore."""
import json, tempfile, unittest, gzip
from pathlib import Path
from unittest.mock import patch
from epw_climate_analyzer.geographic_ui import consume_event,commit_component_event
from epw_climate_analyzer.geographic_distribution import digest,installed_index,unpack
from epw_climate_analyzer.geographic_search import GazetteerUnavailable,search_places,SCHEMA_VERSION
from test_geographic_search_r224 import GeographicSearchTest as Fixture

class LifecycleTest(unittest.TestCase):
    def test_namespace_replay_and_selection(self):
        state={"query":"","selected":None}
        event={"namespace":"GeoSphere","event_id":"a-1","query":"Грац","selected":None}
        self.assertEqual(consume_event(state,event,set(),"OneBuilding",None),(state,None))
        state,ack=consume_event(state,event,set(),"GeoSphere",None)
        self.assertEqual(state,{"query":"Грац","selected":None})
        self.assertEqual(ack,"a-1")
        self.assertEqual(consume_event(state,event,{7},"GeoSphere",ack),(state,ack))
        choice={**event,"event_id":"a-2","selected":7}
        state,ack=consume_event(state,choice,{7},"GeoSphere",ack)
        self.assertEqual(state["selected"],7)
        self.assertEqual(consume_event(state,{**choice,"event_id":"a-3","selected":99},{7},"GeoSphere",ack)[0],state)
        self.assertEqual(consume_event(state,{**choice,"event_id":"a-4","selected":None},{7},"GeoSphere",ack)[0]["selected"],None)

    def test_canonical_state_and_stale_locale_instance(self):
        state={"_ige_geographic_generation_onebuilding":"de-instance",
               "de-widget":{"namespace":"onebuilding","generation":"de-instance",
                            "event_id":"1","query":"Москва","selected":None}}
        def commit(key,generation,allowed):
            commit_component_event(state,namespace="onebuilding",widget_key=key,
                                   generation=generation,allowed=allowed)
        commit("de-widget","de-instance",set())
        state["de-widget"]={**state["de-widget"],"event_id":"2","selected":524901}
        commit("de-widget","de-instance",{524901})
        expected={"query":"Москва","selected":524901}
        self.assertEqual(state["_ige_geographic_state_onebuilding"],expected)
        state["_ige_geographic_generation_onebuilding"]="es-instance"
        state["de-widget"]={**state["de-widget"],"event_id":"3","selected":None}
        commit("de-widget","de-instance",{524901})
        self.assertEqual(state["_ige_geographic_state_onebuilding"],expected)
        state["es-widget"]={"namespace":"onebuilding","generation":"es-instance",
                            "event_id":"4","query":"Москва","selected":None}
        commit("es-widget","es-instance",{524901})
        self.assertEqual(state["_ige_geographic_state_onebuilding"]["selected"],None)
        state["es-widget"]={**state["es-widget"],"event_id":"5","selected":524901}
        commit("es-widget","es-instance",{524901})
        self.assertEqual(state["_ige_geographic_state_onebuilding"],expected)

    def test_bundle_corruption_and_reuse(self):
        f=Fixture();f.setUp();self.addCleanup(f.doCleanups)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);bundle=root/"bundle";bundle.mkdir()
            part=bundle/"part-000.gz";part.write_bytes(gzip.compress(f.db.read_bytes()))
            manifest={"schema_version":SCHEMA_VERSION,"database_sha256":digest(f.db),
              "database_bytes":f.db.stat().st_size,"parts":[{"name":part.name,"bytes":part.stat().st_size,"sha256":digest(part)}]}
            (bundle/"manifest.json").write_text(json.dumps(manifest))
            with patch.dict("os.environ",{"IGE_GEOGRAPHIC_CACHE_DIR":str(root/"cache")}):
                path=installed_index(bundle)
                self.assertEqual(digest(path),digest(f.db))
                self.assertEqual(installed_index(bundle),path)
                self.assertTrue(search_places("Москва",path=path))
                part.write_bytes(b"corrupt")
                with self.assertRaises(GazetteerUnavailable):
                    unpack(bundle,root/"bad.sqlite3")
                self.assertFalse((root/"bad.sqlite3").exists())
                self.assertEqual(digest(path),digest(f.db))
