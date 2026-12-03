"""R2.32 indexed search parity and draft/commit separation."""
import unittest
from unittest.mock import patch
import pandas as pd
from epw_climate_analyzer.unified_catalogue_index import catalogue_identity,cached_catalogue_index
from epw_climate_analyzer.unified_climate_search import apply_unified_event,catalog_suggestions

class R232(unittest.TestCase):
    def test_index_preserves_reference_candidate_order(self):
        df=pd.DataFrame({"station_id":["1050","1051","105","1052","Graz-1","Graz-2","Other"],
                         "name":["Other","105 Station","Wien Hohe Warte","Other","Graz","Graz","Grazhdanka"]})
        index=cached_catalogue_index(catalogue_identity(df,"geosphere"),df)
        ids=df.station_id.str.casefold()
        names=df.name.str.casefold()
        for term in ("1","10","105","graz","gr","raz","wien","other","no-match","105 station"):
            exact=ids.eq(term)
            prefix=ids.str.startswith(term) if len(term)>=2 else exact
            matched=names.str.contains(term,regex=False) if len(term)>=2 else pd.Series(False,index=df.index)
            expected_ids=df.index[exact].tolist()+df.index[prefix & ~exact & ~matched].tolist()[:3]
            expected_names=df.index[matched].tolist()[:200]
            self.assertEqual(index.positions(term),(expected_ids,expected_names),term)

    def test_exact_provider_id_and_duplicate_physical_station(self):
        df=pd.DataFrame([dict(station_id=x,name=n,state="WI",latitude=48.2,longitude=16.3)
                         for x,n in (("1050","A"),("1051","B"),("105","Wien"),("1052","1052"))])
        index=cached_catalogue_index(catalogue_identity(df,"geosphere"),df)
        result=catalog_suggestions(df,"105","geosphere",{"station":"Station"},index=index)
        self.assertEqual(result[0]["provider_id"],"105")
        self.assertTrue(result[0]["exact"])

    def test_identity_changes_when_metadata_changes(self):
        df=pd.DataFrame({"station_id":["1"],"name":["Graz"],"latitude":[47.0],"longitude":[15.0]})
        changed=df.copy()
        changed.loc[0,"name"]="Wien"
        self.assertNotEqual(catalogue_identity(df,"geosphere"),catalogue_identity(changed,"geosphere"))

    def test_empty_draft_does_not_clear_committed_navigation(self):
        place={"kind":"place","id":1}
        state=dict(query="Graz",selected=1,choice=place)
        draft=apply_unified_event(state,dict(query="",selected=None,action="draft"),{})
        self.assertIs(draft["choice"],place)
        cleared=apply_unified_event(draft,dict(query="",selected=None,action="clear"),{})
        self.assertIsNone(cleared["choice"])

    def test_draft_does_not_apply_filter_or_forged_selection(self):
        previous={"kind":"filter","filter":"Austria"}
        state=dict(query="Austria",selected="a",choice=previous)
        draft=apply_unified_event(state,dict(query="Graz",selected=None,action="draft"),{})
        self.assertEqual(draft["choice"],previous)
        self.assertEqual(apply_unified_event(draft,dict(query="Graz",selected="forged",action="select"),{}),draft)
        valid=apply_unified_event(draft,dict(query="Graz",selected=1,action="select",event_id="b"),{1:{"kind":"place","id":1}})
        self.assertEqual(valid["choice"]["id"],1)

    def test_real_render_boundary(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        source=(root/"epw_climate_analyzer"/"unified_climate_search.py").read_text()
        self.assertIn("@st.fragment",source)
        self.assertIn('if state.pop(key+"_r232_commit_pending",False):',source)
        self.assertIn("while len(cache)>32:",source)
        browser=(root/"scripts"/"r229_browser.mjs").read_text()
        self.assertIn("Draft query reconstructed the map",browser)
        self.assertIn("Draft query retransmitted map render messages",browser)

    def test_find_and_comparison_share_browser_independent_state(self):
        import ast
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        source=(root/"app.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        def body(name):return ast.get_source_segment(source,nodes[name])
        for route,namespace,action in (("render_climate_file_source","onebuilding","set_active_climate_file"),
                                       ("render_r223_epw_comparison_basket","comparison","add_to_comparison_basket")):
            text=body(route)
            self.assertIn("render_climate_catalogue_browser(",text)
            self.assertIn('namespace="'+namespace+'"',text)
            self.assertIn(action+"(",text)
            self.assertNotIn("nearest_candidates(",text)
            self.assertNotIn("render_geographic_search(",text)
            self.assertNotIn("station_catalog_persistent_map_layers(",text)
        shared=body("render_climate_catalogue_browser")
        self.assertIn('namespace=namespace, provider="onebuilding"',shared)
        self.assertIn("render_station_catalogue_filters(",shared)
        self.assertIn("render_station_catalogue_filters(",body("render_geosphere_source"))
        self.assertIn("station_catalog_persistent_map_layers(",shared)
        self.assertIn("on_download(result, source_text, selected)",shared)
        self.assertNotIn("head(10000)",shared)
        scope={}
        exec(compile(ast.Module(body=[nodes["climate_catalogue_browser_keys"]],type_ignores=[]),"<browser-keys>","exec"),scope)
        keys=scope["climate_catalogue_browser_keys"]
        find,compare=keys("onebuilding"),keys("comparison")
        self.assertEqual(find.keys(),compare.keys())
        self.assertFalse(set(find.values()) & set(compare.values()))
        self.assertEqual(find["file"],"station_climate_choice_file")
        self.assertEqual(compare["file"],"_r229_comparison_file")
        self.assertRaises(ValueError,keys,"unknown")
        search=(root/"epw_climate_analyzer"/"unified_climate_search.py").read_text(encoding="utf-8")
        self.assertIn("catalogue_identity(catalog,provider)",search)
        self.assertIn("build_choices(catalog,query,provider",search)

    def test_comparison_map_state_is_independent(self):
        from epw_climate_analyzer.unified_climate_search import navigation_state,reset_navigation
        df=pd.DataFrame([dict(station_group_id="graz",latitude=47.,longitude=15.),
                         dict(station_group_id="wien",latitude=48.,longitude=16.)])
        state={}
        def navigate(ns,choice):
            return navigation_state(state,df,choice,namespace=ns,filter_identity="shared-catalog",
                                    id_column="station_group_id",epoch_key=ns+"_epoch",selection_key=ns+"_group")
        find=dict(kind="place",id=1,latitude=47.,longitude=15.)
        compare=dict(kind="place",id=2,latitude=48.,longitude=16.)
        self.assertEqual(navigate("onebuilding",find)[2],"graz")
        self.assertEqual(navigate("comparison",compare)[2],"wien")
        reset_navigation(state,namespace="comparison",epoch_key="comparison_epoch")
        self.assertEqual(navigate("onebuilding",find)[:3],([47.,15.],10,"graz"))
        self.assertEqual(state["comparison_group"],"wien")

    def test_performance_admission_requires_measured_latency_and_commit_cost(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        browser=(root/"scripts"/"r229_browser.mjs").read_text(encoding="utf-8")
        for contract in ("Missing measured timing attributes","R232 SEARCH PERFORMANCE",
                         "warmLookupMaxMs<=50","inputHandlerMaxMs<=16",
                         "assert.ok(summary.targetMet","assert.ok(evidence.targetMet",
                         "R232 SEARCH COMMIT"):
            self.assertIn(contract,browser)
        lifecycle=(root/"scripts"/"mem_perf_r12_hf1_browser.mjs").read_text(encoding="utf-8")
        self.assertIn("await Promise.all([upload(p,'r143-first.epw',a),upload(q,'r143-second.epw',second)])",lifecycle)
        self.assertIn("await receipt.waitFor({state:'visible',timeout:90000})",lifecycle)
        self.assertIn("await target.click({timeout:15000})",lifecycle)
        self.assertIn("R232 EPW upload failure",lifecycle)
