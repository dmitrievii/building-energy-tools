"""All native Swiss registry entries, measured-depth and descriptive policy."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import measured_science as science, measured_comparison as compare
from epw_climate_analyzer import analytical_coverage as a
from epw_climate_analyzer.meteoswiss_native_statistics import NATIVE_REGISTRY
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export,categorical_figure
from epw_climate_analyzer.ground_temperature import measured_ground_depths,measured_monthly_ground
from scripts.r242f_analytical_census import swiss_fixture,labels,dwd_rows

CASES=[(network,code,spec) for network,fs in NATIVE_REGISTRY.items() for code,spec in fs.items()]

@pytest.mark.parametrize("network,code,spec",CASES)
def test_all_registered_swiss_native_source_chart_contracts(network,code,spec):
    raw=swiss_fixture(network,code,spec)
    fields,rejected=science.fields(SimpleNamespace(climate_id="meteoswiss:fixture",data=raw))
    assert not rejected and set(fields)=={code}
    f=fields[code]
    assert f.native_only and f.bounds is None and f.quantity==spec.quantity
    assert f.unit==(spec.output_unit or spec.unit) and f.calendar==spec.calendar
    assert f.native_title==spec.description and a.field_group(f) in science.PAGES
    assert f.values.notna().sum()==2 and pd.isna(f.values.iloc[2])
    if spec.statistic=="deviation_from_norm":
        assert f.values.iloc[0]==-2*spec.scale
    assert a.field_group(f) in science.pages(fields)
    x=project(f);policy=admission(f,x)
    expected = ("Native",)
    if f.statistic in ("mean","provider_mean","min","max","sum") and "direction" not in f.quantity:
        if f.resolution=="monthly": expected=("Native","Annual")
        elif f.resolution=="daily": expected=("Native","Monthly","Annual")
    assert policy.periods==expected and policy.matrix is None
    if spec.statistic=="categorical":
        assert f.values.iloc[0]=="01"
        assert policy.charts==("Category time series","Category frequency")
        fig=categorical_figure(x,f,"Category frequency",("Code","Count"))
        assert sum(fig.data[0].y)==2
    else:
        assert "Histogram" in policy.charts and "Duration curve" in policy.charts
        assert ("Heat map" in policy.charts)==(f.resolution!="annual")
        if f.resolution!="annual":assert policy.heatmap_dimensions()==("Year",)
    with pytest.raises(ValueError):science.exact_hourly(f)
    with pytest.raises(ValueError):science.heatmap_matrix(f)
    assert len(normalized_export(x,f))>0
    report=science.report(fields,{})
    assert report.loc[0,"admission"]=="source-native descriptive diagram"
    assert report.loc[0,"native_only"]

def test_no_source_native_guess_from_unreconciled_metadata():
    code="wcc006s0";spec=NATIVE_REGISTRY["smn"][code]
    raw=swiss_fixture("smn",code,spec)
    raw.attrs["source_parameter_audit"][code]["status"]="metadata_mismatch"
    fields,rejected=science.fields(SimpleNamespace(climate_id="meteoswiss:fixture",data=raw))
    assert not fields and code in rejected

def depth_field(code,q,stat="mean",values=(2.,np.nan,-3.),res="daily"):
    return science.Field(code,q,"°C",stat,res,"Native fixture",pd.Series(values,index=labels(res)))

def test_multi_depth_native_identity_missingness_and_numeric_order():
    f={
        "d100":depth_field("d100","ground_temperature_1_00m_c"),
        "d02":depth_field("d02","ground_temperature_0_02m_c"),
        "d20":depth_field("d20","ground_temperature_0_20m_c",values=(4.,5.,6.)),
        "d20b":depth_field("d20b","ground_temperature_0_20m_c",values=(7.,8.,9.)),
        "max02":depth_field("max02","ground_temperature_0_02m_c","max"),
        "air":depth_field("air","air_temperature_0_05m_c"),
        "h":depth_field("h","ground_temperature_0_50m_c",res="hourly"),
    }
    groups=a.depth_groups(f)
    assert len(groups)==1
    sensors=next(iter(groups.values()))
    assert [s.depth_m for s in sensors]==[.02,.2,.2,1.]
    idx=labels("daily");frame=a.depth_frame(sensors,idx[1:])
    assert len(frame)==2 and list(frame)==["d02","d20","d20b","d100"]
    assert pd.isna(frame.iloc[0,0]) and frame.iloc[1,0]==-3.
    points=a.depth_points(sensors,frame,idx[1])
    assert points.code.tolist()==["d20","d20b"]
    series,profile=a.depth_figures(sensors,frame,idx[1])
    assert len(series.data)==4 and len(profile.data)==2
    assert all(t.mode=="markers" for t in series.data)
    assert all(t.mode=="markers" for t in profile.data)
    assert profile.layout.yaxis.autorange=="reversed"
    assert f["d02"].values.index.equals(idx)

def test_common_ground_kernel_all_explicit_depths():
    frame=pd.DataFrame({"ground_temperature_2_00m_c":[4.],
        "ground_temperature_0_02m_c":[1.],"ground_temperature_0_15m_c":[3.],
        "air_temperature_0_05m_c":[20.]},index=labels("daily")[:1])
    assert [d for _,d in measured_ground_depths(frame)]==[.02,.15,2.]
    got=measured_monthly_ground(frame)
    assert got.depth_m.tolist()==[.02,.15,2.]

def test_native_comparison_does_not_infer_exact_or_cross_network_identity():
    code="ths00nm0";spec=NATIVE_REGISTRY["nbcn"][code]
    raw=swiss_fixture("nbcn",code,spec)
    fields,_=science.fields(SimpleNamespace(climate_id="meteoswiss:fixture",data=raw))
    f=fields[code]
    def e(station,provider,field):return compare.Entry(station,station,provider,"native","fixture",(field,),())
    entries={"A":e("A","meteoswiss:nbcn",f),"B":e("B","meteoswiss:nbcn",f)}
    key=compare.choices(entries)[0]
    result=compare.align(entries,{"A":code,"B":code},key)
    assert not result["exact"] and len(result["joint"])==2
    with pytest.raises(ValueError):compare.differences(result,"A")

def test_dwd_registered_source_matrix_has_no_refused_field():
    rows=dwd_rows()
    assert sum(r["source_resolution"]=="daily" for r in rows)==44
    assert sum(r["source_resolution"]=="monthly" for r in rows)==36
    assert sum(r["source_resolution"]=="annual" for r in rows)==36
    assert all(r["status"]!="not_admitted" and r["charts"] for r in rows)
