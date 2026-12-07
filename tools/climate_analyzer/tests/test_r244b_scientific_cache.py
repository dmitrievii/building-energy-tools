"""R2.44B exact scientific reuse, lazy admission and long coordinate parity."""
from dataclasses import replace
from datetime import timedelta
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import measured_memory as m
from epw_climate_analyzer import scientific_cache as cache
from epw_climate_analyzer import historical as h
from epw_climate_analyzer import measured_canonical as canonical
from epw_climate_analyzer import measured_science as science
from epw_climate_analyzer import universal_overlay as u
from epw_climate_analyzer import climate_model as model
from epw_climate_analyzer.byte_cache import clear_session_caches
from epw_climate_analyzer.timeseries import OverlaySeries

class Source:
    pass

@pytest.fixture(autouse=True)
def memory_context(monkeypatch):
    monkeypatch.setattr(m.memory,"container_memory",lambda:(128*m.MIB,1536*m.MIB))
    monkeypatch.setattr(cache,"_session_context",lambda:(None,None,False))

def test_exact_cache_key_session_source_and_mutation_isolation():
    first,second=Source(),Source()
    state={"active_canonical_climate":first}
    calls=[]
    def build():
        calls.append(True)
        return pd.DataFrame({"value":[1.,2.]})
    def request(source,owner,key):
        with m.operation("fixture",m.MIB,state=owner):
            return cache.frame(source,"fixture",key,build)
    a=request(first,state,(1,))
    a.iloc[0,0]=99.
    assert request(first,state,(1,)).iloc[0,0]==1.
    assert len(calls)==1
    request(first,state,(2,))
    assert len(calls)==2
    other={"active_canonical_climate":first}
    request(first,other,(1,))
    assert len(calls)==3
    # Inactive objects cannot access or populate the active scientific cache.
    request(second,state,(1,))
    assert len(calls)==4
    state["active_canonical_climate"]=second
    request(second,state,(1,))
    assert len(calls)==5
    clear_session_caches(state)
    request(second,state,(1,))
    assert len(calls)==6
    assert cache.inventory(state)["builds"]==1

def fixture_dataset(n=48):
    idx=pd.date_range("2020-02-28",periods=n,freq="h",tz="UTC")
    frame=pd.DataFrame({"dry_bulb_temperature_c":np.arange(n,dtype=float)%30,
                        "relative_humidity_pct":np.full(n,65.)},index=idx)
    return model.CanonicalClimateDataset("geosphere:fixture","Fixture",frame,
        model.ClimateLocation(48.,16.,200.,"Fixture","AT","AUT","fixture"),
        model.ClimateTemporalMetadata(60,"historical","UTC","unknown"),
        model.ClimateProvenance("GeoSphere","Fixture","fixture","Fixture"))

def test_historical_preparation_exact_pressure_key_and_isolation():
    ds=fixture_dataset()
    state={"active_canonical_climate":ds}
    raw=ds.data.copy(deep=True)
    expected=h.prepare_historical_analysis_frame(ds,pressure_override_pa=101325.)
    with m.analysis(ds,state):
        one=h.prepare_historical_analysis_frame(ds,pressure_override_pa=101325.)
        pd.testing.assert_frame_equal(one,expected)
        one.iloc[0,0]=-999.
        two=h.prepare_historical_analysis_frame(ds,pressure_override_pa=101325.)
        pd.testing.assert_frame_equal(two,expected)
        three=h.prepare_historical_analysis_frame(ds,pressure_override_pa=95000.)
        assert (three.atmospheric_station_pressure_pa==95000.).all()
        assert cache.inventory(state)["hits"]==1
        assert cache.inventory(state)["builds"]==2
    pd.testing.assert_frame_equal(ds.data,raw)

def test_measured_field_cache_exact_and_isolated(monkeypatch):
    ds=fixture_dataset()
    calls=[]
    def build(dataset):
        calls.append(True)
        f=science.Field("tl","dry_bulb_temperature_c","°C","mean","hourly","reference",
                        dataset.data.dry_bulb_temperature_c.copy())
        return {"tl":f},{"rejected":"reason"}
    monkeypatch.setattr(science,"_fields",build)
    state={"active_canonical_climate":ds}
    with m.analysis(ds,state):
        fields,refused=science.fields(ds)
        fields["tl"].values.iloc[0]=-999.
        refused.clear()
        again,refused=science.fields(ds)
        assert len(calls)==1 and refused=={"rejected":"reason"}
        pd.testing.assert_series_equal(again["tl"].values,ds.data.dry_bulb_temperature_c)

def test_lazy_heatmap_does_not_run_on_profile_and_exact_filtered_cache(monkeypatch):
    ds=fixture_dataset()
    f=science.Field("tl","dry_bulb_temperature_c","°C","mean","hourly","reference",
                    ds.data.dry_bulb_temperature_c)
    frame=canonical.project(f)
    eager=canonical.admission(f,frame)
    original=science.heatmap_matrix
    calls=[]
    def observed(field):
        calls.append(len(field.values))
        return original(field)
    monkeypatch.setattr(science,"heatmap_matrix",observed)
    state={"active_canonical_climate":ds}
    with m.analysis(ds,state):
        first=canonical.admission(f,frame,lazy=True,dataset=ds)
        assert first.charts==eager.charts and first.periods==eager.periods
        first.interpretation(frame[f.quantity],"en")
        assert not calls
        assert first.heatmap_dimensions()==eager.heatmap_dimensions()
        pd.testing.assert_frame_equal(first.resolved_heatmap[0],eager.matrix)
        first.resolved_heatmap[0].iloc[0,0]=-999.
        second=canonical.admission(f,frame,lazy=True,dataset=ds)
        pd.testing.assert_frame_equal(second.resolved_heatmap[0],eager.matrix)
        assert len(calls)==1
        partial=frame.iloc[::2].copy()
        third=canonical.admission(f,partial,lazy=True,dataset=ds)
        assert third.resolved_heatmap[0] is not None
        assert len(calls)==2
        # Identical endpoints and length with a different interior mask.
        positions=np.r_[0,np.arange(1,45,2),47]
        other=frame.iloc[positions]
        canonical.admission(f,other,lazy=True,dataset=ds).heatmap_dimensions()
        assert len(calls)==3

@pytest.mark.parametrize("resolution,minutes",[("hourly",60),("10min",10)])
def test_vector_native_coordinates_preserve_every_label_and_gap(resolution,minutes):
    idx=pd.date_range("2020-10-24",periods=5200,freq=f"{minutes}min",tz="Europe/Vienna").delete([22,23,1999])
    values=np.sin(np.arange(len(idx),dtype=float))
    values[31]=np.nan
    f=science.Field("T","dry_bulb_temperature_c","°C","mean",resolution,"reference",pd.Series(values,index=idx))
    s=OverlaySeries("T","native:t","°C","Native")
    table=u._native_table(f,s,idx[0],idx[-1]+pd.Timedelta(seconds=1))
    trace=u._native_trace(f,s,table)
    xs=[];ys=[];last=None
    for stamp,val in zip(idx,values):
        if last is not None and stamp>last+pd.Timedelta(minutes=minutes):
            xs.append(None);ys.append(np.nan)
        xs.append(stamp);ys.append(val)
        last=stamp
    assert list(trace.x)==xs
    np.testing.assert_array_equal(np.asarray(trace.y,dtype=float),ys)
    assert not trace.connectgaps

def test_resolution_vectorization_keeps_original_rounding_and_duplicates():
    idx=pd.to_datetime(["2020-01-01 00:00:00","2020-01-01 00:00:30","2020-01-01 00:02:00",
                        "2020-01-01 00:04:30","2020-01-01 00:04:30","2020-01-01 01:05:00"])
    sorted_idx=idx.sort_values().unique()
    expected=[int(round(float(d/pd.Timedelta(minutes=1)))) for d in sorted_idx[1:]-sorted_idx[:-1]]
    assert model._positive_interval_minutes(idx)==[v for v in expected if v>0]

def test_overlay_filter_coordinates_are_minimal_and_exact():
    ds=fixture_dataset()
    f=science.Field("tl","dry_bulb_temperature_c","°C","mean","hourly","reference",ds.data.dry_bulb_temperature_c)
    anchor=u.filter_anchor(ds.data.iloc[:,0:0],{"tl":f},{},"hourly")
    assert set(anchor.columns)=={"_overlay_filter_coordinate","month_index","hour_of_day"}
    assert anchor.index.equals(ds.data.index)
    from epw_climate_analyzer.aggregations import filter_by_months_and_hours
    selected=filter_by_months_and_hours(anchor,months=[2],hours=[0,12])
    assert selected.index.equals(ds.data.index[(ds.data.index.month==2)&ds.data.index.hour.isin([0,12])])
