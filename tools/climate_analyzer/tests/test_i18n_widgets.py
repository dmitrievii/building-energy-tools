"""Shared localized widget state contract, including real Streamlit reruns."""
import unittest
from streamlit.testing.v1 import AppTest
from epw_climate_analyzer.i18n.widgets import frozen_formatter
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.filters import filter_month

SOURCE = """
import streamlit as st
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.widgets import localized_selectbox,localized_multiselect
from epw_climate_analyzer.i18n.settings import setting_text
from epw_climate_analyzer.i18n.filters import filter_month
state=st.session_state
locale=st.radio('Language',['en','de','es','ru'],key='locale_fixture')
set_locale(state,locale)
def reset():
    state.pop('background',None)
    state.pop('months',None)
st.button('Reset',on_click=reset)
bg=localized_selectbox(st,state,setting_text(state,'Chart background'),['White','Transparent'],key='background',format_func=lambda v:setting_text(state,v))
months=localized_multiselect(st,state,'Months',[1,2,3],key='months',default=[1,2,3],format_func=lambda v:filter_month(state,v))
state['result']=(bg,months)
"""

class LocalizedWidgetState(unittest.TestCase):
    def test_roundtrip_selection_and_reset(self):
        at=AppTest.from_string(SOURCE).run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('White',[1,2,3]))
        at.selectbox[0].select('Transparent').run(timeout=30)
        at.multiselect[0].set_value([1,3]).run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('Transparent',[1,3]),'selection before switching locale')
        self.assertEqual(at.session_state['months'],[1,3])
        for loc in ('de','es','ru','en'):
            at.radio[0].set_value(loc).run(timeout=30)
            self.assertFalse(list(at.exception))
            self.assertEqual(at.session_state['result'],('Transparent',[1,3]),loc)
            self.assertEqual(at.session_state['months'],[1,3],loc)
            self.assertEqual(at.selectbox[0].key,'background__i18n_'+loc)
            self.assertEqual(at.multiselect[0].key,'months__i18n_'+loc)
        at.button[0].click().run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('White',[1,2,3]))
        at.radio[0].set_value('es').run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('White',[1,2,3]))

    def test_registered_formatter_does_not_follow_mutable_locale(self):
        state={};set_locale(state,'en')
        en=frozen_formatter([1,2,3],lambda v:filter_month(state,v))
        english=[en(v) for v in (1,2,3)]
        set_locale(state,'es')
        es=frozen_formatter([1,2,3],lambda v:filter_month(state,v))
        self.assertEqual([en(v) for v in (1,2,3)],english)
        self.assertNotEqual([es(v) for v in (1,2,3)],english)
