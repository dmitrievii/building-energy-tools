"""R2.47A HF2: independent previous set-based decision authority."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.meteoswiss_scientific import RULES,capability,capability_input,_coincidence_count
from epw_climate_analyzer import meteoswiss_scientific as sci

def original_count(frames):
    common=None
    for f in frames:
        good=f.loc[np.isfinite(f.value)]
        keys=set(zip(good.index,good.start,good.end))
        common=keys if common is None else common&keys
    return len(common or ())

def frame(q,idx,values,shift=0,stat="mean",res="h"):
    result=pd.DataFrame({"start":idx-pd.Timedelta(hours=1)+pd.Timedelta(minutes=shift),
                         "end":idx+pd.Timedelta(minutes=shift),"value":values,
                         "hours":1.,"source_value":values,"validation":"valid"},index=idx)
    result.attrs.update(quantity=q,resolution=res,statistic=stat,station_id="BER",
                        provider="meteoswiss",network="smn",series_kind="original",calendar="utc_reference")
    return result

@pytest.mark.parametrize("case",["aligned","missing","shifted","shuffled","duplicates","nat","zone","naive_bounds","disjoint"])
def test_exact_coincidence_count_and_compact_parity(case):
    rng=np.random.default_rng(42)
    idx=pd.date_range("2020-01-01",periods=513,freq="h",tz="UTC")
    a=frame("wind_speed_m_s",idx,rng.normal(size=len(idx)))
    b=frame("wind_direction_deg",idx,rng.normal(size=len(idx)),stat="direction")
    a.iloc[::13,a.columns.get_loc("value")]=np.nan
    b.iloc[::17,b.columns.get_loc("value")]=np.inf
    if case=="missing":b=b.iloc[::2].copy()
    if case=="shifted":b.loc[b.index[::3],"start"]+=pd.Timedelta(minutes=10)
    if case=="shuffled":b=b.sample(frac=1,random_state=21)
    if case=="duplicates":b=pd.concat([b,b.iloc[:100]])
    if case=="nat":
        a.loc[a.index[::5],["start","end"]]=pd.NaT
        b.loc[b.index[::7],["start","end"]]=pd.NaT
    if case=="zone":
        b.index=b.index.tz_convert("Europe/Zurich")
        b["start"]=b.start.dt.tz_convert("Europe/Zurich")
        b["end"]=b.end.dt.tz_convert("Europe/Zurich")
    if case=="naive_bounds":b["start"]=b.start.dt.tz_localize(None)
    if case=="disjoint":b.index=b.index+pd.Timedelta(days=365)
    expected=original_count([a,b])
    compact=[capability_input(f) for f in (a,b)]
    assert all(list(f.columns)==["start","end","value"] for f in compact)
    assert _coincidence_count([a,b])==expected
    assert _coincidence_count(compact)==expected
    for n in (1,max(1,expected),expected+1):
        assert capability("wind_rose",{"a":a,"b":b},min_samples=n)[0]==(expected>=n)

def test_all_capability_decisions_match_old_set_authority(monkeypatch):
    idx=pd.date_range("2019-01-01",periods=400,freq="h",tz="UTC")
    quantities=sorted({q for qs,_ in RULES.values() for q in qs})
    fields={}
    for i,q in enumerate(quantities):
        values=np.ones(len(idx));values[i::11]=np.nan
        fields[q]=frame(q,idx,values,stat="sum" if q.endswith("_wh_m2") else "mean")
    variants=[fields,{k:v for k,v in fields.items() if k!=quantities[0]},
              {**fields,"duplicate":fields[quantities[0]]}]
    wrong=fields[quantities[0]].copy();wrong.attrs["station_id"]="OTHER"
    variants.append({**fields,quantities[0]:wrong})
    real=sci._coincidence_count
    for selected in variants:
        compact={k:capability_input(f) for k,f in selected.items()}
        for n in (1,100,399,401):
            monkeypatch.setattr(sci,"_coincidence_count",original_count)
            expected={k:capability(k,selected,min_samples=n) for k in RULES}
            monkeypatch.setattr(sci,"_coincidence_count",real)
            assert {k:capability(k,selected,min_samples=n) for k in RULES}==expected
            assert {k:capability(k,compact,min_samples=n) for k in RULES}==expected

def test_full_47_year_vectorized_path():
    idx=pd.date_range("1981-01-01","2026-12-09",freq="h",inclusive="left",tz="UTC")
    assert len(idx)==402672
    a=frame("wind_speed_m_s",idx,np.ones(len(idx)))
    b=frame("wind_direction_deg",idx,np.ones(len(idx)),stat="direction")
    a.iloc[::7,a.columns.get_loc("value")]=np.nan
    b.iloc[::11,b.columns.get_loc("value")]=np.nan
    expected=int((np.isfinite(a.value)&np.isfinite(b.value)).sum())
    assert _coincidence_count([capability_input(a),capability_input(b)])==expected
    assert capability("wind_rose",{"a":a,"b":b},min_samples=expected)[0]
    assert not capability("wind_rose",{"a":a,"b":b},min_samples=expected+1)[0]
