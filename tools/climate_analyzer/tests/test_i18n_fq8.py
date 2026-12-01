"""F-Q8 actual provider progress and map presentation boundaries."""
import ast
import copy
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.provider import provider_progress,provider_message,source_map_text
from epw_climate_analyzer.climate_maps import donor_markers,epw_markers,grid_markers,render_source_map

ROOT=Path(__file__).resolve().parents[1]/"epw_climate_analyzer"
LOCALES=("en","de","es","ru")

class FQ8(unittest.TestCase):
    def test_known_progress_and_opaque_messages(self):
        cases=[
            ("Checking donor 0123: Graz: Universität (2/20)","progress_donor",dict(id="0123",name="Graz: Universität",current="2")),
            ("Graz: Universität: 3/4 complete core donor years admitted after 5 checks","progress_admitted",dict(name="Graz: Universität",admitted="3",checks="5")),
            ("Local reference: checking complete source year 2002","progress_reference_check",dict(year="2002")),
            ("Local reference: resuming verified original source year 2002","progress_reference_resume",dict(year="2002")),
            ("Station point reference: checking 2002 with the same four donors","progress_station_reference",dict(year="2002")),
            ("NASA source catalogue: ssp245 / tas","progress_nasa_catalogue",dict(scenario="ssp245",variable="tas")),
            ("NASA point source 4/120: ssp245_2040_tas.nc","progress_nasa_point",dict(current="4",total="120",filename="ssp245_2040_tas.nc")),
        ]
        for loc in LOCALES:
            state={};set_locale(state,loc)
            for raw,key,fields in cases:
                self.assertEqual(provider_progress(state,raw),provider_message(state,key,**fields))
                if loc=="en":self.assertEqual(provider_progress(state,raw),raw)
                else:self.assertNotEqual(provider_progress(state,raw),raw)
            for event in ("batch_start","batch_complete","retry","split"):
                raw=f"Graz: Universität: source {event} · batch ?/12"
                expected=provider_message(state,"progress_station_batch",name="Graz: Universität",
                    event=provider_message(state,"progress_"+event),current="?",total="12")
                self.assertEqual(provider_progress(state,raw),expected)
                if loc=="en":self.assertEqual(raw,expected)
            for raw in ("unknown provider exception: <raw>", "NASA point source 1/2: x.nc\nextra",
                        "Graz: source new_event · batch 1/2","ssp245","F1_NEX_PACKET_BUDGET"):
                self.assertEqual(provider_progress(state,raw),raw)

    def test_public_progress_callback_connections(self):
        for file in ("engine_ui.py","point_interpolation_ui.py","future_selected_ui.py"):
            tree=ast.parse((ROOT/file).read_text(encoding="utf-8"))
            callbacks=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=="progress"]
            self.assertTrue(any(any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name)
                and c.func.id=="provider_progress" for c in ast.walk(cb)) for cb in callbacks),file)

    def test_map_geometry_and_provider_content_preserved(self):
        donor=donor_markers([dict(latitude=47.,longitude=15.,selected=True,station_name="Graz <A>",
                       station_id="0123",distance_km=12.34,temperature_elevation_m=350.)])[0]
        grid=grid_markers({"source_geometry":{"background_cell":[47.,15.],
                      "elevation_m_provider_response_proxy":400}})[0]
        epw=epw_markers([("file.epw",b"LOCATION,Graz,,Austria,source,123,47,15,1,350\n")])[0]
        for item in (donor,grid,epw):
            before=copy.deepcopy(item)
            for loc in LOCALES:
                state={};set_locale(state,loc)
                label,detail=source_map_text(state,item)
                if loc=="en":self.assertEqual((label,detail),(item["label"],item["detail"]))
                else:self.assertNotEqual(detail,item["detail"])
                self.assertEqual(before,item)
            if item is donor:self.assertIn("Graz <A>",detail);self.assertIn("0123",detail)
            if item is epw:self.assertIn("file.epw",detail)
        self.assertEqual(source_map_text({},{"label":"opaque","detail":"raw"}),("opaque","raw"))

    def test_result_map_uses_selected_locale(self):
        from epw_climate_analyzer.i18n.locale import get_locale
        for loc in LOCALES:
            st=Mock(session_state={});set_locale(st.session_state,loc)
            with patch("epw_climate_analyzer.location_picker.render_location_map") as render:
                render_source_map(st,47.,15.,350.,key="fixture")
                self.assertEqual(get_locale(render.call_args.args[0]),loc)
                self.assertFalse(render.call_args.kwargs["editable"])
