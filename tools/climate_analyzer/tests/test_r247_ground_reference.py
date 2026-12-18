"""Regression for the actual installed ground-renderer keyword contract."""
from types import SimpleNamespace
from unittest.mock import Mock
import pandas as pd
import pytest
from epw_climate_analyzer import source_parity_ui as ui, source_parity_ground as ground

@pytest.mark.parametrize("reference",[None,SimpleNamespace(modes=("Ground temperature",))])
def test_installed_epw_ground_wrapper_accepts_canonical_reference(reference):
    names=("render_humidity","render_solar","render_historical_solar","render_sky_daylight",
           "render_historical_overview","render_canonical_data_quality","render_geosphere_source")
    original=Mock()
    legacy=SimpleNamespace(**{name:Mock() for name in names},render_ground_temperature_page=original,
                           VARIABLES={},load_epw_from_bytes=Mock(),
                           get_active_climate_file=lambda:None)
    ui.install_source_parity_ui(legacy)
    df=pd.DataFrame({"dry_bulb_temperature_c":[10.]})
    native=df.copy()
    legacy.render_ground_temperature_page(df,source_label="EPW calculated",native_df=native,reference=reference)
    args,kwargs=original.call_args
    assert args[0] is df and kwargs["native_df"] is native
    assert kwargs["source_label"]=="EPW calculated"
    assert kwargs.get("reference") is reference

@pytest.mark.parametrize("deep",[False,True])
def test_depth_wrapper_preserves_reference_identity(monkeypatch,deep):
    original=Mock()
    page=Mock()
    legacy=SimpleNamespace(VARIABLES={},render_temperature=original,render_ground_temperature_page=page)
    monkeypatch.setattr(ground,"st",SimpleNamespace(header=lambda *_:None))
    ground.install_ground_depth_contract(legacy)
    reference=SimpleNamespace(modes=("Ground temperature",))
    df=pd.DataFrame({"ground_temperature_2_00m_c" if deep else "dry_bulb_temperature_c":[10.]})
    legacy.render_temperature(df,ground_source_label="Native",ground_native_df=df,reference=reference)
    target=page if deep else original
    assert target.call_count==1 and target.call_args.args[0] is df
    assert target.call_args.kwargs["reference"] is reference
    assert target.call_args.kwargs["native_df" if deep else "ground_native_df"] is df
    assert (original if deep else page).call_count==0

def test_epw_header_wrapper_keeps_metadata_branch(monkeypatch):
    from epw_climate_analyzer.epw_header import parse_epw_header
    header=["LOCATION,Graz,Styria,AUT,Source,12345,47.1,15.4,1.0,350",
            "GROUND TEMPERATURES,1,0.5,1.8,1900,900,1,2,3,4,5,6,7,8,9,10,11,12"]
    assert len(parse_epw_header(header).ground_temperatures)==1
    original=Mock()
    legacy=SimpleNamespace(get_active_climate_file=lambda:SimpleNamespace(name="test.epw",payload=b"test"),
        load_epw_from_bytes=lambda *a,**k:(SimpleNamespace(header_lines=header),None,None),render_plot=Mock())
    fake=SimpleNamespace(session_state={},markdown=Mock(),caption=Mock(),dataframe=Mock())
    monkeypatch.setattr(ui,"st",fake)
    df=pd.DataFrame({"ground_temperature_0_50m_c":[7.]})
    ui._render_ground_with_epw_header(legacy,original,df,source_label="EPW calculated",reference=None)
    original.assert_called_once()
    assert legacy.render_plot.call_count==1
    assert len(fake.dataframe.call_args.args[0])==12
