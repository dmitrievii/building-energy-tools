"""F3B real request-boundary localization, no provider transport."""
import unittest
from datetime import date
from types import SimpleNamespace
from copy import deepcopy
import pandas as pd
from epw_climate_analyzer.geosphere_request_form import GeoSphereRequestForm,install_geosphere_request_form,COMMITTED_REQUEST_KEY,STAGED_REQUEST_KEY
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.provider import provider_text,provider_message

class TestProviderTransaction(unittest.TestCase):
    def test_submit_boundary(self):
        for resource in ("klima-v2-10min","klima-v2-1h","klima-v2-1m"):
            for loc in ("en","de","es","ru"):
                with self.subTest(resource=resource,locale=loc):
                    calls=[]; clicked=[False]
                    state={"geosphere_resource_id":resource,"geosphere_selected_station_id":"105","geosphere_start_date":date(2020,1,1),"geosphere_end_date":date(2020,12,31)}
                    set_locale(state,loc)
                    frame=pd.DataFrame({"Provider":["tl","rf"],"Selected":[True,False],"Quality flag":[True,True],"Canonical field":["dry_bulb_temperature_c","relative_humidity_pct"]})
                    st=SimpleNamespace(session_state=state,data_editor=lambda d,*a,**k:d,form_submit_button=lambda label,*a,**k:calls.append(label) or clicked[0])
                    def render(*_):
                        st.data_editor(frame,key="geosphere_variable_editor::test")
                        return st.form_submit_button("Load measured GeoSphere interval",type="primary")
                    parity=SimpleNamespace(st=st,_render_geosphere_resource_selector=render)
                    install_geosphere_request_form(parity)
                    self.assertFalse(parity._render_geosphere_resource_selector(None,None))
                    self.assertNotIn(COMMITTED_REQUEST_KEY,state)
                    before=deepcopy(state[STAGED_REQUEST_KEY])
                    clicked[0]=True
                    self.assertTrue(parity._render_geosphere_resource_selector(None,None))
                    self.assertEqual(state[COMMITTED_REQUEST_KEY],before)
                    self.assertEqual(calls,[provider_text(state,"Load measured GeoSphere interval")]*2)
                    self.assertEqual(before["provider_parameters"],["tl"])
                    self.assertEqual(before["quality_flags"],["tl_flag"])
                    clicked[0]=False
                    for lang in ("ru","de","es","en"):
                        set_locale(state,lang)
                        self.assertFalse(parity._render_geosphere_resource_selector(None,None))
                        self.assertEqual(state[STAGED_REQUEST_KEY],before)
                        self.assertEqual(state[COMMITTED_REQUEST_KEY],before)
    def test_dynamic_fields_preserved(self):
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc)
            self.assertIn("3/7",provider_message(state,"progress",completed=3,total=7))
            self.assertIn("RAW_ID: 105",provider_message(state,"load_failed",error="RAW_ID: 105"))
