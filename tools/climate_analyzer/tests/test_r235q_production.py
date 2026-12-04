"""R2.35-Q deterministic release gates and representative live 5-resolution census."""
from datetime import date
import hashlib,json,os
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import measured_release_profile as profile
from epw_climate_analyzer import measured_comparison as compare, measured_science as science
from epw_climate_analyzer import memory_lifecycle as memory
from epw_climate_analyzer.charts import profile_line_chart

def test_atomic_release_profile_and_publication_guard():
    env={}
    assert not profile.configure(env) and env=={}
    env={profile.PROFILE:"1"}
    assert profile.configure(env) and all(env[k]=="1" for k in profile.FLAGS)
    invalid={profile.PROFILE:"1",profile.FLAGS[1]:"0"}
    with pytest.raises(ValueError):profile.configure(invalid)
    assert profile.FLAGS[0] not in invalid
    from epw_climate_analyzer.release_info import PUBLICATION_STATUS
    assert PUBLICATION_STATUS!="PUBLICATION_CLEARED"

def test_final_default_launch_and_explicit_legacy_switches():
    env={}
    assert profile.configure(env,default=True)
    assert env[profile.PROFILE]=="1" and all(env[k]=="1" for k in profile.FLAGS)
    assert profile.configure(env,default=True)  # Streamlit rerun
    rollback={profile.PROFILE:"0"}
    assert not profile.configure(rollback,default=True)
    assert not any(k in rollback for k in profile.FLAGS)
    isolated={profile.FLAGS[0]:"1"}
    assert not profile.configure(isolated,default=True)
    assert isolated=={profile.FLAGS[0]:"1"}
    conflict={profile.PROFILE:"1",profile.FLAGS[1]:"0"}
    with pytest.raises(ValueError):profile.configure(conflict,default=True)
    assert profile.FLAGS[0] not in conflict

def test_bounded_comparison_drafts_and_protected_basket():
    active=object();basket=object()
    state={"active_canonical_climate":active,compare.KEY:basket,"r235_at_0_resolution":"hourly",
           "r235c_B_r235_at_0_resolution":"hourly"}
    for i in range(compare.MAX_DRAFTS_PER_SLOT+2):
        compare.visit_draft(state,"A","geosphere",str(i))
        state["r235c_A_r235_at_"+str(i)+"_resolution"]="annual"
    assert len(state[compare.DRAFTS]["A"])==compare.MAX_DRAFTS_PER_SLOT
    assert "r235c_A_r235_at_0_resolution" not in state
    assert state["r235c_B_r235_at_0_resolution"]=="hourly"
    assert state["r235_at_0_resolution"]=="hourly"
    assert state[compare.KEY] is basket and state["active_canonical_climate"] is active
    assert compare.KEY in memory.PROTECTED_KEYS
    assert compare.KEY not in memory.EXPORT_KEYS+memory.DERIVED_KEYS+memory.TRANSIENT_KEYS

def test_multilingual_comparison_and_science_labels():
    from epw_climate_analyzer.measured_comparison_ui import TEXT,PROVENANCE,VIEW_LABEL
    from epw_climate_analyzer.measured_science_ui import TEXT as SCIENCE_TEXT
    assert set(TEXT)==set(PROVENANCE)==set(VIEW_LABEL)==set(SCIENCE_TEXT)=={"en","de","es","ru"}
    assert {len(v) for v in TEXT.values()}=={26}
    assert {len(v) for v in SCIENCE_TEXT.values()}=={16}
    assert len(set(PROVENANCE.values()))==4

def test_guarded_calendar_diagrams_never_admit_design(monkeypatch):
    for k in profile.FLAGS:monkeypatch.setenv(k,"1")
    idx=pd.date_range("2024-01-01",periods=2,freq="YS",tz="UTC")
    f=science.Field("x","dry_bulb_temperature_c","°C","provider_mean","annual","calendar",pd.Series([10.,11.],index=idx))
    assert "Compare Climates" in science.pages({"x":f})
    assert not set(("Natural Ventilation","Shading analysis","HVAC and Passive Design","Outdoor Thermal Comfort"))&set(science.pages({"x":f}))
    with pytest.raises(ValueError):science.exact_hourly(f)
    with pytest.raises(ValueError):science.heatmap_matrix(f)

COUNTRY=os.environ.get("IGE_R235Q_LIVE_COUNTRY","")
RESOLUTIONS=("10min","hourly","daily","monthly","annual")
DATES={r:(date(2024,6,1),date(2024,6,1)) for r in RESOLUTIONS}
DATES["daily"]=(date(2024,6,1),date(2024,6,3))
DATES["monthly"]=(date(2024,6,1),date(2024,6,30))
DATES["annual"]=(date(2024,1,1),date(2024,12,31))
CODES={
 "AUT":("tl","tl","tl_mittel","tl_mittel","tl_mittel"),
 "DEU":("air_temperature:TT_10","air_temperature:TT_TU","TMK","MO_TT","JA_TT"),
 "CHE":("tre200s0","tre200h0","tre200d0","tre200m0","tre200y0")
}

def _fetch(country,res,code,first,last,provider):
    if country=="AUT":
        from epw_climate_analyzer.measured_integration import AT_KEYS,load_at
        key=next(k for k in AT_KEYS if k.resolution.value==res)
        provider.metadata(key)
        return load_at(provider,key,"105",(code,),first,last)
    if country=="DEU":
        from epw_climate_analyzer.dwd_universal_ui import load_dataset
        from epw_climate_analyzer.dwd_provider import COLLECTIONS
        key=next(k for k in COLLECTIONS if k.resolution.value==res)
        return load_dataset(provider,key,"00044",(code,),first,last)
    from epw_climate_analyzer.meteoswiss_ui import load_dataset
    return load_dataset(provider,"BER",next(k for k,v in science.RES.items() if v==res),first,last,(code,))

@pytest.mark.skipif(COUNTRY not in CODES,reason="Explicit live source qualification only")
def test_live_five_resolution_physical_diagram_census():
    if COUNTRY=="AUT":
        from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter
        provider=GeoSphereCalendarAdapter()
    elif COUNTRY=="DEU":
        from epw_climate_analyzer.dwd_provider import DWDProviderAdapter
        provider=DWDProviderAdapter()
    else:
        from epw_climate_analyzer.meteoswiss_ui import build_bundle
        provider=build_bundle("smn")
    output=Path("artifacts/r235q");output.mkdir(parents=True,exist_ok=True)
    results=[]
    for res,code in zip(RESOLUTIONS,CODES[COUNTRY]):
        first,last=DATES[res]
        ds=_fetch(COUNTRY,res,code,first,last,provider)
        assert ds.temporal.calendar_mode=="historical"
        assert str(ds.location.station_id)=={"AUT":"105","DEU":"00044","CHE":"BER"}[COUNTRY]
        assert ds.provenance.source_reference
        before=hashlib.sha256(ds.data.to_csv(index=True).encode()).hexdigest()
        record=compare.entry(ds)
        assert len(record.fields)==1,record.refused
        f=record.fields[0]
        assert f.code==code and f.quantity=="dry_bulb_temperature_c" and f.unit=="°C" and f.resolution==res
        assert f.values.notna().any()
        assert f.values.index.equals(ds.data.index)
        expected={"10min":144,"hourly":24,"daily":3,"monthly":1,"annual":1}[res]
        assert 0<len(f.values)<=expected
        assert f.values.index.is_unique and f.values.index.is_monotonic_increasing
        raw=ds.data[code if code in ds.data else f.quantity]
        valid=f.values.notna()
        np.testing.assert_allclose(f.values.loc[valid],pd.to_numeric(raw.loc[valid]),rtol=0,atol=1e-10)
        fig=profile_line_chart(f.values.rename(f.quantity).to_frame(),f.quantity,"Native",code,f.unit)
        assert len(fig.data)==1 and len(fig.data[0].y)==len(f.values)
        np.testing.assert_allclose(np.asarray(fig.data[0].y,dtype=float),f.values.to_numpy(),equal_nan=True,rtol=0,atol=1e-10)
        assert hashlib.sha256(ds.data.to_csv(index=True).encode()).hexdigest()==before
        if res in ("daily","monthly","annual"):
            with pytest.raises(ValueError):science.exact_hourly(f)
            with pytest.raises(ValueError):science.heatmap_matrix(f)
        try:
            hourly=science.exact_hourly(f);hourly_count=int(hourly.notna().sum())
        except ValueError:hourly_count=None
        try:
            matrix,mode=science.heatmap_matrix(f);heatmap_cells=int(matrix.notna().sum().sum())
        except ValueError:heatmap_cells=None;mode=None
        results.append(dict(country=COUNTRY,station=record.station,resolution=res,code=code,
             statistic=f.statistic,reference=f.reference,records=len(f.values),valid=int(valid.sum()),
             expected_reference_labels=expected,source_sha256=before,source=ds.provenance.source_reference,
             min=float(f.values.min()),max=float(f.values.max()),hourly_count=hourly_count,
             heatmap_cells=heatmap_cells,heatmap_basis=mode,status="PASS"))
        (output/("live-"+COUNTRY+".json")).write_text(json.dumps(results,indent=2,ensure_ascii=False))
        print("R235Q LIVE",json.dumps(results[-1],ensure_ascii=False),flush=True)
