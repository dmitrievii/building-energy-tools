import unittest
from pathlib import Path
import ast
import pandas as pd
from epw_climate_analyzer.measured_catalogue import (
    MEASURED_PROVIDERS,MeasuredProvider,build_measured_catalogue,
    filter_measured_catalogue,resolve_measured_station,publish_geosphere_admission,
    GEOSPHERE_ADMISSION_KEY,
)
from epw_climate_analyzer.unified_climate_search import catalog_suggestions,navigation_state
from epw_climate_analyzer.geosphere_monthly_request_surface import _filtered_station_ids
from types import SimpleNamespace

class MeasuredCatalogueTests(unittest.TestCase):
    def setUp(self):
        self.at=pd.DataFrame([dict(station_id="105",name="Wien",state="Wien",latitude=48.2,longitude=16.3),
                              dict(station_id="112",name="Graz",state="Styria",latitude=47.1,longitude=15.4)])
        self.labels={"station":"Station"}

    def test_only_qualified_real_provider_is_registered(self):
        self.assertEqual(set(MEASURED_PROVIDERS),{"geosphere"})
        with self.assertRaises(ValueError):
            build_measured_catalogue({"dwd":self.at})
        catalogue=build_measured_catalogue({"geosphere":self.at})
        self.assertEqual(catalogue.station_id.tolist(),["105","112"])
        self.assertEqual(catalogue.station_group_id.tolist(),["geosphere:105","geosphere:112"])
        self.assertEqual(set(catalogue.country),{"AUT"})
        self.assertEqual(set(catalogue.dataset),{"GeoSphere Austria"})
        self.assertNotIn("provider",self.at.columns)

    def test_provider_collision_is_resolved_without_guessing(self):
        # Synthetic metadata for contract testing only; not production admission.
        registry={**MEASURED_PROVIDERS,"test-de":MeasuredProvider("test-de","Test DE","DEU","test-de")}
        de=self.at.iloc[:1].assign(name="Test Berlin",latitude=52.5,longitude=13.4)
        combined=build_measured_catalogue({"geosphere":self.at,"test-de":de},providers=registry)
        hits=catalog_suggestions(combined,"105","measured",self.labels)
        exact=[h for h in hits if h["exact"]]
        self.assertEqual({h["group_id"] for h in exact},{"geosphere:105","test-de:105"})
        self.assertEqual(len({h["id"] for h in exact}),2)
        self.assertEqual(resolve_measured_station(combined,"test-de:105",providers=registry),("test-de","105"))
        self.assertRaises(ValueError,resolve_measured_station,combined,"test-de:105")
        at=filter_measured_catalogue(combined,None,["AUT"],[])
        self.assertEqual(len(at),2)
        self.assertRaises(ValueError,resolve_measured_station,at,"test-de:105",providers=registry)
        self.assertEqual(len(filter_measured_catalogue(combined,None,[],["Test DE"])),1)

    def test_country_dataset_intersection_clear_and_selection_retention(self):
        registry={**MEASURED_PROVIDERS,
                  "test-de":MeasuredProvider("test-de","Test DE","DEU","test-de")}
        combined=build_measured_catalogue({"geosphere":self.at,
            "test-de":self.at.iloc[:1].assign(name="Test Berlin",latitude=52.5,longitude=13.4)},
            providers=registry)
        state={"selected":"geosphere:112"}
        def apply(countries=(),datasets=()):
            admitted=filter_measured_catalogue(combined,None,countries,datasets)
            result=navigation_state(state,admitted,None,namespace="geosphere",
                filter_identity=(tuple(countries),tuple(datasets)),id_column="station_group_id",
                epoch_key="epoch",selection_key="selected")
            return admitted,result[2]
        admitted,selected=apply()
        self.assertEqual(len(admitted),3)
        self.assertEqual(selected,"geosphere:112")
        admitted,selected=apply(["AUT"],["GeoSphere Austria"])
        self.assertEqual(set(admitted.station_group_id),{"geosphere:105","geosphere:112"})
        self.assertEqual(selected,"geosphere:112")
        admitted,selected=apply()
        self.assertEqual(len(admitted),3)
        self.assertEqual(selected,"geosphere:112")
        admitted,selected=apply(["AUT"],["Test DE"])
        self.assertTrue(admitted.empty)
        self.assertIsNone(selected)
        self.assertNotIn("selected",state)
        self.assertRaises(ValueError,resolve_measured_station,admitted,"geosphere:112")
        admitted,selected=apply(["DEU"],["Test DE"])
        self.assertEqual(selected,"test-de:105")
        self.assertEqual(resolve_measured_station(admitted,selected,providers=registry),("test-de","105"))

    def test_city_navigation_does_not_filter_and_exact_id_is_native(self):
        catalogue=build_measured_catalogue({"geosphere":self.at})
        choice={"kind":"place","id":1,"latitude":47.1,"longitude":15.4}
        filtered=filter_measured_catalogue(catalogue,choice)
        self.assertEqual(len(filtered),2)
        state={}
        _,_,selected,_=navigation_state(state,filtered,choice,namespace="geosphere",
            filter_identity="all",id_column="station_group_id",epoch_key="epoch",selection_key="selected")
        self.assertEqual(resolve_measured_station(filtered,selected),("geosphere","112"))
        hit=catalog_suggestions(catalogue,"105","measured",self.labels)[0]
        self.assertEqual(hit["provider_id"],"105")
        self.assertEqual(hit["group_id"],"geosphere:105")
        self.assertIsNone(hit["file_id"])

    def test_monthly_fallback_respects_admitted_catalogue_including_empty(self):
        st=SimpleNamespace(session_state={})
        stations=[SimpleNamespace(station_id="105"),SimpleNamespace(station_id="112")]
        publish_geosphere_admission(st.session_state,("112",))
        self.assertEqual(_filtered_station_ids(self.at,stations,st),("112",))
        publish_geosphere_admission(st.session_state,())
        self.assertEqual(_filtered_station_ids(self.at,stations,st),())

    def test_shared_interface_and_internal_provider_routing(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        nodes={n.name:n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
        for name in ("render_geosphere_source","render_climate_catalogue_browser"):
            self.assertIn("render_station_catalogue_filters(",ast.get_source_segment(source,nodes[name]))
            self.assertIn("station_catalog_persistent_map_layers(",ast.get_source_segment(source,nodes[name]))
        body=ast.get_source_segment(source,nodes["render_geosphere_source"])
        self.assertIn("resolve_measured_station(filtered,selected_group_id,providers=providers)",body)
        self.assertNotIn('country_code="AT"',body)
        self.assertIn('st.session_state["geosphere_selected_station_id"]=selected_id',body)

    def test_localized_measured_route_and_provenance_name_are_distinct(self):
        from epw_climate_analyzer.i18n.ui import source_label
        from epw_climate_analyzer.i18n import tr
        expected={"en":"Measured Climate","de":"Gemessenes Klima","es":"Clima medido","ru":"Измеренный климат"}
        for locale,label in expected.items():
            self.assertEqual(source_label("GeoSphere Austria",locale),label)
            self.assertTrue(tr("source.measured_heading",locale=locale))
            self.assertIn("GeoSphere Austria",tr("source.measured_scope",locale=locale))
