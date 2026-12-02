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
