"""R2.31 production admission: navigation is not catalogue filtering."""
import unittest
from unittest.mock import patch
from pathlib import Path
import ast
import pandas as pd
from epw_climate_analyzer.unified_climate_search import (
    apply_unified_event,commit_unified,catalog_filter,catalog_suggestions,
    navigation_state,physical_id,reset_navigation,
)
from epw_climate_analyzer.i18n.translator import tr


def catalog():
    return pd.DataFrame([
      dict(station_id="AUT_Graz_TMYx.2009-2023",name="Graz",country="AUT",region="ST",dataset="SRC-TMYx",latitude=47.0673,longitude=15.442),
      dict(station_id="AUT_Graz_TMYx.2011-2025",name="Graz",country="AUT",region="ST",dataset="SRC-TMYx",latitude=47.0673,longitude=15.442),
      dict(station_id="AUT_Wien_IWEC",name="Wien",country="AUT",region="WI",dataset="IWEC",latitude=48.2085,longitude=16.3721),
      dict(station_id="DEU_Berlin_IWEC",name="Berlin",country="DEU",region="BE",dataset="IWEC",latitude=52.52,longitude=13.405),
    ])


def groups(df):
    result=df.copy()
    result["station_group_id"]=[physical_id(r,"onebuilding") for _,r in result.iterrows()]
    return result.drop_duplicates("station_group_id").reset_index(drop=True)


class R231(unittest.TestCase):
    def test_geography_keeps_every_record(self):
        df=catalog()
        place=dict(id=2778067,kind="place",latitude=47.0673,longitude=15.442)
        self.assertIs(catalog_filter(df,place),df)
        self.assertEqual(len(groups(df)),3)
        state={}
        def view(choice,identity="catalog"):
            return navigation_state(state,groups(df),choice,namespace="onebuilding",filter_identity=identity,
                                    id_column="station_group_id",epoch_key="epoch",selection_key="station")
        center,zoom,selected,file=view(place)
        self.assertEqual(center,[47.0673,15.442]);self.assertEqual(zoom,10)
        self.assertEqual(selected,physical_id(df.iloc[0],"onebuilding"));self.assertIsNone(file)
        epoch=state["epoch"]
        state["station"]=physical_id(df.iloc[-1],"onebuilding")
        self.assertEqual(view(place)[2],state["station"])
        self.assertEqual(state["epoch"],epoch)
        self.assertEqual(len(groups(df)),3)
        view(place,"new-filter")
        self.assertEqual(state["epoch"],epoch+1)

    def test_explicit_filters_and_exact_file_selection(self):
        df=catalog()
        self.assertEqual(len(catalog_filter(df,dict(kind="filter",filter="IWEC"))),2)
        self.assertEqual(len(catalog_filter(df,dict(kind="filter",filter="Austria",country_codes=("AUT",)))),3)
        self.assertTrue(catalog_filter(df,dict(kind="filter",filter="nonexistent")).empty)
        labels={"station":"Station"}
        options=catalog_suggestions(df,df.iloc[1].station_id,"onebuilding",labels)
        self.assertEqual(options[0]["file_id"],df.iloc[1].station_id)
        self.assertTrue(options[0]["exact"])
        state={}
        result=navigation_state(state,groups(df),options[0],namespace="onebuilding",filter_identity="catalog",
                                id_column="station_group_id",epoch_key="epoch",selection_key="station")
        self.assertEqual(result[3],df.iloc[1].station_id)
        self.assertEqual(result[2],physical_id(df.iloc[1],"onebuilding"))
        self.assertEqual(len(catalog_suggestions(df,"Graz","onebuilding",labels)),1)

    def test_exact_provider_id_precedes_prefixes(self):
        df=pd.DataFrame([dict(station_id=x,name=name,state="WI",latitude=48.2,longitude=16.3)
                         for x,name in zip(("1050","1051","1052","1053","105"),
                                           ("A","B","C","D","Wien Hohe Warte"))])
        options=catalog_suggestions(df,"105","geosphere",{"station":"Station"})
        self.assertEqual(options[0]["provider_id"],"105")
        self.assertEqual(options[0]["group_id"],"105")
        self.assertTrue(options[0]["exact"])
        self.assertIsNone(options[0]["file_id"])
        self.assertEqual(len([x for x in options if x["group_id"]=="105"]),1)
        result=navigation_state({},df,options[0],namespace="geosphere",filter_identity="all",
                                id_column="station_id",epoch_key="epoch",selection_key="station")
        self.assertEqual(result[2],"105")

    def test_reset_view_preserves_selection_and_filters(self):
        df=groups(catalog())
        state={}
        place=dict(id=1,kind="place",latitude=47.0673,longitude=15.442,revision="first")
        def view(choice):
            return navigation_state(state,df,choice,namespace="onebuilding",filter_identity="filtered",
                                    id_column="station_group_id",epoch_key="epoch",selection_key="station")
        self.assertEqual(view(place)[1],10)
        state["station"]=str(df.iloc[-1].station_group_id)
        epoch=state["epoch"]
        reset_navigation(state,namespace="onebuilding",epoch_key="epoch")
        result=view(place)
        self.assertEqual(result[1],6)
        self.assertEqual(result[2],str(df.iloc[-1].station_group_id))
        self.assertEqual(state["epoch"],epoch+1)
        self.assertEqual(view(place),result)
        self.assertEqual(view(dict(place,revision="new"))[1],10)

    def test_typed_query_never_filters_until_commit(self):
        place=dict(kind="place",id=1,latitude=47.,longitude=15.)
        start=dict(query="Graz",selected=1,choice=place)
        draft=apply_unified_event(start,dict(query="IWEC",selected=None),{})
        self.assertEqual(draft["choice"],place)
        self.assertIsNone(draft["selected"])
        self.assertEqual(apply_unified_event(draft,dict(query="IWEC",selected="bad"),{}),draft)
        choice=dict(id="filter",kind="filter",filter="IWEC")
        committed=apply_unified_event(draft,dict(query="IWEC",selected="filter",event_id="a"),{"filter":choice})
        self.assertEqual(committed["choice"]["filter"],"IWEC")
        self.assertEqual(committed["choice"]["revision"],"a")
        self.assertIsNone(apply_unified_event(committed,dict(query="",selected=None),{})["choice"])

    def test_stale_component_generation_and_namespace(self):
        key="_ige_unified_onebuilding"
        state={key:dict(query="Graz",selected=None,choice=None),key+"_generation":"new"}
        state["widget"]=dict(namespace="onebuilding",generation="old",event_id="a",query="Graz",selected=1)
        allowed={1:dict(id=1,kind="place",latitude=47.,longitude=15.)}
        commit_unified(state,"onebuilding","widget","old",allowed)
        self.assertIsNone(state[key]["choice"])
        state["widget"]["generation"]="new"
        commit_unified(state,"onebuilding","widget","new",allowed)
        self.assertEqual(state[key]["selected"],1)
        state["widget"]["selected"]=999
        commit_unified(state,"onebuilding","widget","new",allowed)
        self.assertEqual(state[key]["selected"],1)

    def test_map_routes_do_not_use_nearest_table_or_filter_by_geography(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        for name in ("render_climate_catalogue_browser","render_geosphere_source"):
            node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
            body=ast.get_source_segment(source,node)
            self.assertIn("render_station_catalogue_filters",body)
            self.assertIn("navigation_state",body)
            self.assertNotIn("nearest_candidates(",body)
            self.assertNotIn("show_nearest(",body)
            self.assertNotIn("Manual station selection",body)
            self.assertIn('returned_objects=["last_object_clicked_tooltip"]',body)
        self.assertIn("select_climate_file",source)
        filters=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_station_catalogue_filters")
        self.assertIn("render_unified_search",ast.get_source_segment(source,filters))

    def test_country_aliases_in_offline_index(self):
        # The static ISO bridge and original country alias table are a
        # presentation-only lookup; no weather metadata is rewritten.
        from epw_climate_analyzer.unified_climate_search import _country_aliases
        import tempfile, sqlite3
        from epw_climate_analyzer.geographic_search import SCHEMA_VERSION
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"index.sqlite3"
            db=sqlite3.connect(path)
            db.executescript(f"""
                PRAGMA user_version={SCHEMA_VERSION};
                CREATE TABLE metadata(key TEXT,value TEXT);
                INSERT INTO metadata VALUES('complete','1');
                CREATE TABLE region_ref(kind TEXT,code TEXT,geonameid INTEGER);
                CREATE TABLE region_alias(geonameid INTEGER,language TEXT,name TEXT);
                INSERT INTO region_ref VALUES('country','AT',1);
                INSERT INTO region_alias VALUES(1,'en','Austria'),(1,'de','Österreich'),(1,'ru','Австрия');
            """)
            db.close()
            try:
                aliases=_country_aliases(path)
                self.assertEqual(aliases["austria"],("AUT",))
                self.assertEqual(aliases["österreich"],("AUT",))
                self.assertEqual(aliases["австрия"],("AUT",))
            finally:
                _country_aliases.cache_clear()

    def test_catalogue_receipt_reports_admitted_not_manifest_count(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        self.assertIn('admission="_r231_catalog_admission"',source)
        self.assertIn('admission="_r232_comparison_catalog_admission"',source)
        self.assertIn('with st.container(key=keys["admission"]):',source)
        self.assertIn('m("catalog_visible",visible=number(len(filtered_catalog),locale),total=number(len(catalog),locale))',source)

    def test_map_viewport_is_initialized_only_by_epoch(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        for name in ("render_climate_catalogue_browser","render_geosphere_source"):
            node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
            calls=[n for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)]
            layer=next(n for n in calls if n.func.id=="station_catalog_persistent_map_layers")
            viewport={k.arg:ast.unparse(k.value) for k in layer.keywords}
            self.assertEqual(viewport["center"],"default_center")
            self.assertEqual(viewport["zoom"],"initial_zoom")
            component=next(n for n in calls if n.func.id=="st_folium")
            self.assertFalse({"center","zoom"} & {k.arg for k in component.keywords})
            self.assertIn("map_view_epoch",ast.unparse(component))
            self.assertIn('returned_objects=["last_object_clicked_tooltip"]',ast.get_source_segment(source,component))

    def test_hourly_context_explicit_resource_owner(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from epw_climate_analyzer.source_parity_longterm_followup import render_hourly_dataset_context
        for resource in ("klima-v2-10min","klima-v2-1m","klima-v2-1h"):
            calls=[]
            stub=SimpleNamespace(session_state={"geosphere_resource_id":resource},
                expander=lambda label,**kw:(calls.append(("expander",label,kw)) or nullcontext()),
                write=lambda body:calls.append(("write",body)),
                caption=lambda body:calls.append(("caption",body)))
            render_hourly_dataset_context(stub)
            if resource=="klima-v2-1h":
                self.assertEqual([x[0] for x in calls],["expander","write","caption"])
                self.assertFalse(calls[0][2]["expanded"])
                self.assertIn("1880",calls[1][1])
                self.assertIn("9bdm-yq93",calls[2][1])
            else:
                self.assertEqual(calls,[])

    def test_station_receipts_share_resolved_provider_object(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        self.assertIn('st.caption("ID: " + str(station.station_id))',source)
        self.assertIn('st.caption(station.name)',source)
        self.assertIn('with st.container(key="_r231_geosphere_station_metadata"):',source)
        self.assertLess(source.index("render_hourly_dataset_context(st)"),source.index('measured, namespace="geosphere", provider="measured"'))

    def test_legacy_browser_selectors_are_not_used_on_map_routes(self):
        root=Path(__file__).resolve().parents[3]
        deployment=root/"deployment"
        retired=("Manual station selection","Search-result stations","Use station from list")
        # These strings remain only in the negative assertion that the old UI
        # must not reappear; every live selection uses the canonical helper.
        for script in deployment.glob("*.mjs"):
            if script.name=="pr83_source_ui_live_smoke_v18.mjs":
                continue
            source=script.read_text(encoding="utf-8")
            for label in retired:
                self.assertNotIn(label,source,msg=script.name)
        for name in ("interannual_overlay_browser_smoke.mjs","pr83_visual_walkthrough_core.mjs",
                     "pr83_visual_walkthrough.mjs","pr83_monthly_selected_load_smoke.mjs"):
            source=(deployment/name).read_text(encoding="utf-8")
            self.assertIn("await openRequest(",source,msg=name)
            self.assertNotIn("'GeoSphere dataset'",source,msg=name)
        native=(deployment/"r248_native_geosphere_browser.mjs").read_text(encoding="utf-8")
        self.assertIn("await selectUnifiedGeoSphere(",native)
        aliases={"pr98_geosphere_request_fast_smoke.mjs":"pr98_geosphere_request_fast_smoke_v2.mjs",
                 "geosphere_precip_snow_live_smoke.mjs":"pr83_precip_snow_live_smoke.mjs"}
        for name,target in aliases.items():
            source=(deployment/name).read_text(encoding="utf-8")
            self.assertIn(target,source)
            self.assertNotIn("'GeoSphere dataset'",source)
        precip=(deployment/"pr83_precip_snow_live_smoke.mjs").read_text(encoding="utf-8")
        self.assertIn("await openRequest(",precip)
        self.assertIn("await activateRequest(",precip)

    def test_keyboard_render_keeps_equivalent_result_nodes(self):
        html=(Path(__file__).resolve().parents[1]/"epw_climate_analyzer"/"geographic_component"/"index.html").read_text(encoding="utf-8")
        self.assertIn("if(renderedKey===key)",html)
        self.assertIn("same.focus({preventScroll:true})",html)
        self.assertIn("function closeResults()",html)
        self.assertIn("pendingArrow=true;renderResults()",html)

    def test_monthly_browser_editors_share_readiness_contract(self):
        deployment=Path(__file__).resolve().parents[3]/"deployment"
        helper=(deployment/"r231_monthly_editor_browser.mjs").read_text(encoding="utf-8")
        for required in ('[data-testid="stForm"]', 'data-grid-canvas', 'aria-rowcount',
                         'dataRows.length>0', 'candidates.length===1', 'el===old'):
            self.assertIn(required,helper)
        for name in ("pr83_visual_walkthrough_core.mjs","pr83_monthly_selected_load_smoke.mjs",
                     "pr83_visual_walkthrough.mjs"):
            source=(deployment/name).read_text(encoding="utf-8")
            self.assertIn("await openRequest(",source,msg=name)
            self.assertIn("await selection(",source,msg=name)
            self.assertNotIn("tables.last()",source,msg=name)
        self.assertIn("pr98_geosphere_request_fast_smoke_v2.mjs",(deployment/"pr98_geosphere_request_fast_smoke.mjs").read_text(encoding="utf-8"))
        native=(deployment/"r248_native_geosphere_browser.mjs").read_text(encoding="utf-8")
        for required in ("_table_receipt", "x.selected.includes(code)", "_row_", "input[type=checkbox]", "x.selected.length===0", "_r235a_request_receipt"):
            self.assertIn(required,native)
        current=(deployment/"pr98_geosphere_request_fast_smoke_v2.mjs").read_text(encoding="utf-8")
        for required in ("await rejectEmpty(page,monthly)", "await clear(page,monthly)", "await selection(page,monthly,required)", "await selection(page,hourly,[])"):
            self.assertIn(required,current)
        fixture=(deployment/"r231_monthly_editor_browser_test.mjs").read_text(encoding="utf-8")
        self.assertIn("assert.rejects(waitForMonthlyEditor",fixture)
        self.assertIn("old.replaceWith(fresh)",fixture)

    def test_monthly_activation_requires_real_submit_and_provenance(self):
        deployment=Path(__file__).resolve().parents[3]/"deployment"
        helper=(deployment/"r231_monthly_transaction_browser.mjs").read_text(encoding="utf-8")
        for required in ("await submit.click(", "station_ids", "searchParams.get('parameters')",
                         "verifyMonthlyRequestReferences(references,expected)",
                         "Current climate: ", "Data source details", "Climate overview",
                         "Activated provider parameters mismatch", "No actual monthly measurement request"):
            self.assertIn(required,helper)
        source=(deployment/"pr83_visual_walkthrough_core.mjs").read_text(encoding="utf-8")
        self.assertIn("await activateMonthly(page,",source)
        current=(deployment/"pr98_geosphere_request_fast_smoke_v2.mjs").read_text(encoding="utf-8")
        self.assertIn("await activateMonthly(page,",current)
        self.assertIn("await clear(page,monthly);await rejectEmpty(page,monthly)",current)
        native=(deployment/"r248_native_geosphere_browser.mjs").read_text(encoding="utf-8")
        for required in ("_load button').click()", "x.phase==='success'", "activation.binding.collection",
                         "activation.binding.fields.map", "verifyMonthlyRequestReferences(activation.source_reference",
                         "activation.rows>0", "_r248_activation_receipt"):
            self.assertIn(required,native)

    def test_native_monthly_activation_and_fixed_fixture_interval(self):
        deployment=Path(__file__).resolve().parents[3]/"deployment"
        helper=(deployment/"r231_monthly_transaction_browser.mjs").read_text(encoding="utf-8")
        for required in ("nativeMonthlyActivationReady(frame)", "_r220_page_Temperature",
                         "Temperature and extremes", "Activated provider interval mismatch",
                         "Activated provider interval gap", "initialRoute:'Temperature'",
                         "clickGroupedNavigation(frame,'Summary — Overview')"):
            self.assertIn(required,helper)
        source=(deployment/"pr98_geosphere_request_fast_smoke_v2.mjs").read_text(encoding="utf-8")
        self.assertIn("FIXED_START = '2020-01-01'",source)
        self.assertIn("FIXED_END = '2025-12-31'",source)
        self.assertIn("await activateMonthly(page,monthly,id,required,FIXED_START,FIXED_END)",source)
        native=(deployment/"r248_native_geosphere_browser.mjs").read_text(encoding="utf-8")
        for required in ("await dateInput(page,prefix,'from',start)", "await dateInput(page,prefix,'through',end)",
                         "x.from===start&&x.through===end", "activation.binding.request_start_utc",
                         "activation.binding.request_end_exclusive_utc", "startDate:start,endDate:end"):
            self.assertIn(required,native)

    def test_native_filter_popup_transaction_is_shared(self):
        deployment=Path(__file__).resolve().parents[3]/"deployment"
        native=(deployment/"r248_native_controls.mjs").read_text(encoding="utf-8")
        for required in ("closeNativePopup(scope)", "aria-expanded", "press('Escape'", "option.click(", "selected().waitFor", "removeNativeMultiselect"):
            self.assertIn(required,native)
        browser=(Path(__file__).resolve().parents[1]/"scripts/r229_browser.mjs").read_text(encoding="utf-8")
        for required in ("await selectNativeMultiselect(p,key,l,value)", "await closeNativePopup(p)", "await removeNativeMultiselect", "singleton.available"):
            self.assertIn(required,browser)

    def test_locale_keys(self):
        for locale in ("en","de","es","ru"):
            for key in ("station","filter","filter_note"):
                self.assertTrue(tr("unified."+key,locale=locale))


if __name__=="__main__":
    unittest.main()
