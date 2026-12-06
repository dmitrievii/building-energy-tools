"""Long requested ranges must not create artificial empty chart edges."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.observed_plot_range import observed_plot_frame,measured_plot_frame
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export

@pytest.mark.parametrize("res",["10min","hourly","daily","monthly","annual"])
def test_observed_envelope_per_field_and_interior_gap(res):
    idx=pd.to_datetime(["1800-01-01","1849-01-01","1850-01-01","1940-01-01","1945-01-01","2000-01-01","2026-01-01"],utc=True)
    f=Field("test","dry_bulb_temperature_c","°C","mean",res,"source labels",
            pd.Series([np.nan,np.nan,0.,np.nan,np.nan,-1.,np.nan],index=idx))
    raw=project(f)
    before=normalized_export(raw,f)
    raw["other"]=[5.,6.,7.,8.,9.,10.,11.]
    plot=observed_plot_frame(raw,f.quantity)
    assert plot.index.equals(idx[2:6])
    assert plot[f.quantity].isna().tolist()==[False,True,True,False]
    assert plot[f.quantity].iloc[0]==0 and plot[f.quantity].iloc[-1]==-1
    assert plot.attrs==raw.attrs
    assert normalized_export(raw,f)==before
    assert len(raw)==7
    if res!="annual":
        p=admission(f,raw)
        m=p.heatmap_matrix_for(raw,f.quantity,"Month","Year","Mean")
        assert list(m.index)==list(range(1850,2001))
        assert m.loc[1850,1]==0 and m.loc[2000,1]==-1
        assert m.loc[1940].isna().all()

def test_hourly_heatmap_removes_only_empty_outer_days():
    idx=pd.date_range("2020-01-01",periods=120,freq="h",tz="UTC")
    v=np.full(120,np.nan);v[24]=0;v[72]=-1
    f=Field("tl","dry_bulb_temperature_c","°C","mean","hourly","provider hourly labels",pd.Series(v,index=idx))
    raw=project(f);p=admission(f,raw)
    assert list(p.matrix.columns)==["2020-01-02","2020-01-03","2020-01-04"]
    assert p.matrix["2020-01-03"].isna().all()
    assert p.matrix.loc[0,"2020-01-02"]==0

def test_filter_changes_observed_extent_without_dropping_internal_rows():
    idx=pd.date_range("1850-01-01",periods=6,freq="YS",tz="UTC")
    frame=pd.DataFrame({"a":[1.,np.nan,2.,np.nan,3.,np.nan],"b":[1.,2.,3.,4.,5.,6.]},index=idx)
    frame.attrs["canonical_calendar_mode"]="historical"
    selected=frame.iloc[1:]
    assert measured_plot_frame(selected,"a").index.equals(idx[2:5])
    assert measured_plot_frame(selected,"b").index.equals(idx[1:])
    assert measured_plot_frame(frame.assign(a=np.nan),"a").empty
    frame.attrs["canonical_calendar_mode"]="typical_year"
    assert measured_plot_frame(frame,"a") is frame

def test_native_tokens_and_infinity():
    idx=pd.date_range("1850-01-01",periods=5,freq="D",tz="UTC")
    frame=pd.DataFrame({"token":[None,"0",None,"fog",None],"numeric":[np.inf,0,np.nan,-1,-np.inf]},index=idx)
    assert observed_plot_frame(frame,"token",categorical=True).index.equals(idx[1:4])
    assert observed_plot_frame(frame,"numeric").index.equals(idx[1:4])
