"""R2.44F: presentation-only cleanup and fragment request state."""
from datetime import date
import pytest
from epw_climate_analyzer import measured_variable_table as t
from epw_climate_analyzer.measured_parameter_order import Availability,availability_label

@pytest.mark.parametrize("locale",t.LANGS)
def test_availability_retained_in_tooltip(locale):
    row=t.Row("tl","°C","dry_bulb_temperature_c","mean","Native description")
    a=Availability("unknown","resource")
    assert t.parameter_help(row,a,locale)=="Native description\n\n"+availability_label(a,locale)
    assert t.parameter_help(row,None,locale)=="Native description"

def test_fragment_draft_does_not_invoke_provider(monkeypatch):
    from types import SimpleNamespace
    from epw_climate_analyzer import measured_session
    st=SimpleNamespace(session_state={})
    invocations=[]
    def fragment(fn):
        invocations.append(fn)
        return fn
    st.fragment=fragment
    row=t.Row("tl","°C","dry_bulb_temperature_c","mean","Temperature","tl_flag")
    def render(st,rows,prefix,**kwargs):
        return tuple(st.session_state.get(prefix+"_variables",())),tuple(st.session_state.get(prefix+"_quality_flags",()))
    receipts=[]
    monkeypatch.setattr(t,"render",render)
    monkeypatch.setattr(measured_session,"request_receipt",lambda *a:receipts.append(a))
    first=last=date(2024,1,1)
    assert t.render_request_table(st,[row],"fixture",first,last)==((),())
    st.session_state["fixture_variables"]=["tl"]
    assert invocations[0]()==(("tl",),())
    assert receipts[-1][-1]==("tl",)
    assert t.render_request_table(st,[row],"fixture",first,last)==(("tl",),())

def test_normal_table_has_no_repeated_diagnostics():
    from streamlit.testing.v1 import AppTest
    script="""
import streamlit as st
from epw_climate_analyzer import measured_variable_table as t
from epw_climate_analyzer.measured_parameter_order import Availability
rows=[t.Row("tl","°C","dry_bulb_temperature_c","mean","Temperature","tl_flag"),
      t.Row("rh","%","relative_humidity_pct","mean","Humidity")]
a={r.code:Availability("unknown","resource") for r in rows}
t.render(st,rows,"fixture",availability=a)
"""
    app=AppTest.from_string(script).run()
    assert not app.exception
    # The only retained unknown-availability prose is the common help in
    # the closed popover, not one caption per row.
    captions=[x.value for x in app.caption]
    assert not any("Dataset support; station availability unknown" in x for x in captions)
    assert not any("Datensatz unterstützt; Station unbekannt" in x for x in captions)
    check=next(w for w in app.checkbox if w.key=="fixture_v_746c")
    check.check().run()
    assert not app.exception
    assert app.session_state["fixture_variables"]==["tl"]
    assert app.session_state["fixture_quality_flags"]==[]


@pytest.mark.parametrize("locale",t.LANGS)
def test_quality_code_is_help_not_second_row(locale):
    from streamlit.testing.v1 import AppTest
    script=f"""
import streamlit as st
from epw_climate_analyzer import measured_variable_table as t
from epw_climate_analyzer.i18n import set_locale
set_locale(st.session_state,{locale!r})
rows=[t.Row("tl","°C","dry_bulb_temperature_c","mean","Temperature","tl_flag","tl_flag"),
      t.Row("rh","%","relative_humidity_pct","mean","Humidity","shared_group","QN_4 / QN_6"),
      t.Row("wind","m/s","wind_speed_m_s","mean","Wind","wind_flag")]
t.render(st,rows,"fixture")
"""
    app=AppTest.from_string(script).run()
    assert not app.exception
    for code,group,label in (("tl","tl_flag","tl_flag"),("rh","shared_group","QN_4 / QN_6"),
                             ("wind","wind_flag","wind_flag")):
        token=code.encode().hex()
        load=next(x for x in app.checkbox if x.key=="fixture_v_"+token)
        load.check().run()
        qc=next(x for x in app.checkbox if x.key=="fixture_q_"+token)
        assert qc.proto.help==label
        assert not qc.value
        assert not any(x.value==label for x in app.caption)
        qc.check().run()
        assert not app.exception
        assert group in app.session_state["fixture_quality_flags"]
