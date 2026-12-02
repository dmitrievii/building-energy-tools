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


    def test_native_navigation_cleanup_vs_canonical_explorer_selection(self):
        source="""
import streamlit as st
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.explorer import option_label
from epw_climate_analyzer.i18n.widgets import localized_selectbox
state=st.session_state
locale=st.radio('Language',['en','de','es','ru'],key='loc')
set_locale(state,locale)
page=st.radio('Page',['Temperature','Report'],key='page')
if page=='Temperature':
    choices=['Time series / Profile','Heat map']
    native=st.selectbox('Native',choices,key='native_chart')
    chart=localized_selectbox(st,state,option_label('Chart type',locale),choices,key='explorer_temperature_chart_type',format_func=lambda v:option_label(v,locale))
    period=localized_selectbox(st,state,option_label('Heat-map aggregation',locale),['Day','Week','Month'],key='explorer_temperature_heatmap_period',format_func=lambda v:option_label(v,locale))
    state['result']=(native,chart,period)
"""
        at=AppTest.from_string(source).run(timeout=30)
        def run(element,value):
            element.set_value(value).run(timeout=30)
            self.assertFalse(list(at.exception))
        run(at.selectbox(key="native_chart"),"Heat map")
        run(at.selectbox(key="explorer_temperature_chart_type__i18n_en"),"Heat map")
        run(at.selectbox(key="explorer_temperature_heatmap_period__i18n_en"),"Week")
        self.assertEqual(at.session_state["result"],("Heat map","Heat map","Week"))
        for loc in ("en","de","es","ru","en"):
            run(at.radio(key="page"),"Report")
            self.assertEqual(len(at.selectbox),0)
            self.assertNotIn("native_chart",at.session_state)
            self.assertEqual(at.session_state["explorer_temperature_chart_type"],"Heat map")
            self.assertEqual(at.session_state["explorer_temperature_heatmap_period"],"Week")
            run(at.radio(key="loc"),loc)
            run(at.radio(key="page"),"Temperature")
            self.assertEqual(at.session_state["result"],("Time series / Profile","Heat map","Week"),loc)
            self.assertEqual(at.selectbox(key="explorer_temperature_chart_type__i18n_"+loc).value,"Heat map")
            self.assertEqual(at.selectbox(key="explorer_temperature_heatmap_period__i18n_"+loc).value,"Week")

    def test_explorer_invalid_choice_reconciles_to_available_default(self):
        source="""
import streamlit as st
from epw_climate_analyzer.i18n.widgets import localized_selectbox
state=st.session_state
short=st.checkbox('Restricted options',key='short')
choices=['Hour of day'] if short else ['Hour of day','Year']
state['result']=localized_selectbox(st,state,'Compare across',choices,key='explorer_compare_across')
"""
        at=AppTest.from_string(source).run(timeout=30)
        at.selectbox(key="explorer_compare_across__i18n_en").select("Year").run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state["result"],"Year")
        at.checkbox(key="short").check().run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state["result"],"Hour of day")
        self.assertEqual(at.session_state["explorer_compare_across"],"Hour of day")


    def test_nonfirst_default_and_scalar_ownership_across_locale_and_hidden_page(self):
        source="""
import streamlit as st
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.widgets import localized_selectbox,localized_scalar
from epw_climate_analyzer.chart_presentation import ensure_default_state,settings_from_state,reset_appearance
s=st.session_state
loc=st.radio('Language',['en','de','es','ru'],key='loc')
set_locale(s,loc)
hide=st.checkbox('Hide views',key='hide')
ensure_default_state(s)
st.button('Reset appearance',on_click=reset_appearance,args=(s,))
if not hide:
    metric=localized_selectbox(st,s,'Metric',['Hours','Temperature','GHI'],index=1,key='metric',format_func=lambda v:loc+' '+v)
    localized_scalar(st,s,'slider','Font',8,26,key='chart_presentation_font_size',default=18)
    localized_scalar(st,s,'checkbox','Legend',key='chart_presentation_show_legend',default=True)
    localized_scalar(st,s,'slider','Line',.5,3.,step=.25,key='chart_presentation_line_scale',default=1.)
settings=settings_from_state(s)
s['result']=(s.get('metric'),settings.font_size,settings.show_legend,settings.line_scale)
"""
        at=AppTest.from_string(source).run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('Temperature',18,True,1.))
        for loc in ('de','es','ru','en'):
            at.radio(key='loc').set_value(loc).run(timeout=30)
            self.assertFalse(list(at.exception))
            self.assertEqual(at.session_state['result'],('Temperature',18,True,1.))
            self.assertEqual(at.selectbox(key='metric__i18n_'+loc).value,'Temperature')
        at.selectbox(key='metric__i18n_en').select('GHI').run(timeout=30)
        at.slider(key='chart_presentation_font_size__i18n_en').set_value(22).run(timeout=30)
        at.checkbox(key='chart_presentation_show_legend__i18n_en').uncheck().run(timeout=30)
        at.slider(key='chart_presentation_line_scale__i18n_en').set_value(1.5).run(timeout=30)
        for loc in ('ru','de','en'):
            at.checkbox(key='hide').check().run(timeout=30)
            at.radio(key='loc').set_value(loc).run(timeout=30)
            at.checkbox(key='hide').uncheck().run(timeout=30)
            self.assertFalse(list(at.exception))
            self.assertEqual(at.session_state['result'],('GHI',22,False,1.5),loc)
        at.button[0].click().run(timeout=30)
        self.assertFalse(list(at.exception))
        self.assertEqual(at.session_state['result'],('GHI',18,True,1.))
