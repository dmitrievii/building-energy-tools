import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.measured_canonical import project,admission
from epw_climate_analyzer.aggregations import duration_curve
from epw_climate_analyzer.charts import histogram_chart
from epw_climate_analyzer.extended_visualization import probability_figure

def field(res="hourly",q="dry_bulb_temperature_c",stat="provider_reference_value",ref="Provider UTC reference labels"):
    freq={"10min":"10min","hourly":"h","daily":"D","monthly":"MS","annual":"YS"}[res]
    idx=pd.date_range("2020-01-01",periods=4,freq=freq,tz="UTC")
    return Field("TT",q,"°C",stat,res,ref,pd.Series([1.,np.nan,3.,4.],index=idx))

def test_hourly_dwd_reference_has_canonical_explorer_without_physical_hours():
    f=field();x=project(f);p=admission(f,x)
    assert p.periods==("Native","Daily","Weekly","Monthly","Seasonal","Annual")
    assert set(p.charts)=={"Time series / Profile","Heat map","Duration curve","Histogram","Monthly boxplot","Monthly violin plot"}
    assert p.matrix is not None
    pd.testing.assert_series_equal(x[f.quantity],f.values.rename(f.quantity))
    assert "canonical_native_interval_minutes" not in x.attrs

@pytest.mark.parametrize("res",["daily","monthly","annual"])
def test_calendar_reference_no_hourly_reconstruction_or_unqualified_aggregation(res):
    f=field(res,stat="mean");x=project(f);p=admission(f,x)
    assert p.periods=={"daily":("Native","Monthly","Annual"),"monthly":("Native","Annual"),"annual":("Native",)}[res]
    assert ("Heat map" in p.charts)==(res!="annual")
    assert p.matrix is None
    assert p.heatmap_dimensions()==(() if res=="annual" else ("Year",))
    assert len(x)==len(f.values)

def test_total_precipitation_stays_total_and_never_promoted_to_liquid():
    f=field("annual","total_precipitation_depth_mm","sum")
    x=project(f);p=admission(f,x)
    assert "total_precipitation_depth_mm" in x
    assert "liquid_precipitation_depth_mm" not in x
    assert p.periods==("Native",)
    assert "Heat map" not in p.charts

def test_direction_excludes_scalar_mean_and_distribution():
    f=field(q="wind_direction_deg",stat="direction")
    p=admission(f,project(f))
    assert p.charts==("Time series / Profile",)
    assert p.periods==("Native",)

def test_approximate_hour_labels_not_admitted_to_heatmap():
    f=field(ref="approximate nearest-hour label")
    p=admission(f,project(f))
    assert p.matrix is None
    assert p.heatmap_dimensions()==("Year",) # label statistics only

def test_record_count_kernels_do_not_compute_duration(monkeypatch):
    from epw_climate_analyzer import aggregations,charts
    def forbidden(*args,**kw):raise AssertionError("Physical duration must not be inferred")
    monkeypatch.setattr(aggregations,"native_interval_hours",forbidden)
    monkeypatch.setattr(charts,"native_interval_hours",forbidden)
    f=field("annual");x=project(f)
    d=duration_curve(x,f.quantity,record_counts=True)
    assert "duration_hours" not in d
    assert d.exceedance_fraction.tolist()==[1/3,2/3,1.]
    fig=histogram_chart(x,f.quantity,"Records",f.unit,record_counts=True)
    assert sum(fig.data[0].y)==3
    assert fig.layout.yaxis.title.text=="Number of observations"
    p=probability_figure(x,f.quantity,f.unit,record_counts=True)
    assert p.data[0].x[-1]==100

def test_source_projection_never_mutates_or_inserts_source_records():
    f=field();original=f.values.copy(deep=True)
    x=project(f);x.iloc[0,0]=999
    pd.testing.assert_series_equal(f.values,original)

@pytest.mark.parametrize("res",["10min","hourly","daily","monthly","annual"])
def test_shared_calendar_filter_contract_preserves_reference_labels(res):
    from epw_climate_analyzer.aggregations import filter_by_months_and_hours
    from epw_climate_analyzer.measured_canonical import normalized_export
    from epw_climate_analyzer.temporal_filtering import filter_datetime_range,filter_year
    from io import BytesIO
    f=field(res);x=project(f)
    assert x.index.equals(f.values.index)
    assert x.month_index.tolist()==f.values.index.month.tolist()
    assert x.hour_of_day.tolist()==f.values.index.hour.tolist()
    assert x.year.tolist()==f.values.index.year.tolist()
    assert x.attrs["r237_reference_resolution"]==res
    assert "canonical_native_interval_minutes" not in x.attrs
    filtered=filter_by_months_and_hours(x,months=[1],hours=list(range(24)))
    expected=f.values[f.values.index.month==1]
    pd.testing.assert_series_equal(filtered[f.quantity],expected.rename(f.quantity))
    cut=filter_datetime_range(x,start=x.index[1],end=x.index[-1])
    pd.testing.assert_series_equal(cut[f.quantity],f.values.iloc[1:].rename(f.quantity))
    year=filter_year(x,int(x.index[0].year))
    assert year.index.equals(x.index[x.index.year==x.index[0].year])
    exported=pd.read_csv(BytesIO(normalized_export(filtered,f)))
    assert exported.columns.tolist()==["reference_label",f.quantity]
    assert len(exported)==len(expected)
    np.testing.assert_allclose(exported[f.quantity].to_numpy(),expected.to_numpy(),equal_nan=True)
    assert x.index.equals(f.values.index)

def test_hourly_calendar_filters_keep_nan_and_actual_gaps():
    from epw_climate_analyzer.aggregations import filter_by_months_and_hours
    from dataclasses import replace
    f=field()
    idx=pd.to_datetime(["2010-01-01T00:00Z","2010-01-01T01:00Z","2012-01-01T01:00Z","2012-07-01T00:00Z"],utc=True)
    f=replace(f,values=pd.Series([1.,np.nan,3.,4.],index=idx))
    x=filter_by_months_and_hours(project(f),months=[1],hours=[1])
    assert x.index.equals(idx[[1,2]])
    assert np.isnan(x[f.quantity].iloc[0])
    assert x[f.quantity].iloc[1]==3
    assert len(project(f))==4

@pytest.mark.parametrize("res,title,fmt",[("annual","Year","%Y"),("monthly","Month","%Y-%m"),("daily","Date","%Y-%m-%d")])
def test_native_calendar_axis_explicit_resolution_survives_reflow(res,title,fmt):
    from epw_climate_analyzer.charts import profile_line_chart
    from epw_climate_analyzer.calendar_heatmap_axes import apply_monthly_axes
    f=field(res,stat="mean")
    x=project(f)
    fig=profile_line_chart(x,f.quantity,"Native","Temperature · Native · Observed values",f.unit)
    for width in (360,800,1200):
        apply_monthly_axes(fig,width_px=width)
        axis=fig.layout.xaxis
        assert axis.type=="date" and axis.title.text==title and axis.tickformat==fmt
        assert list(axis.ticktext)==[v.strftime(fmt) for v in f.values.index]
        assert pd.DatetimeIndex(fig.data[0].x).equals(f.values.index)
        np.testing.assert_allclose(np.asarray(fig.data[0].y,dtype=float),f.values.to_numpy(),equal_nan=True)
        assert "%{x|"+fmt+"}" in fig.data[0].hovertemplate

def test_annual_reference_gap_remains_real_time_not_equal_categories():
    from dataclasses import replace
    from epw_climate_analyzer.charts import profile_line_chart
    f=field("annual",stat="mean")
    idx=pd.to_datetime(["1995-01-01","1998-01-01","2025-01-01"],utc=True)
    f=replace(f,values=pd.Series([1.,2.,3.],index=idx))
    fig=profile_line_chart(project(f),f.quantity,"Native","Temperature",f.unit)
    assert fig.layout.xaxis.type=="date"
    assert list(fig.layout.xaxis.ticktext)==["1995","1998","2025"]
    assert pd.DatetimeIndex(fig.data[0].x).equals(idx)

def test_reference_distribution_not_relabelled_as_calendar_period():
    from epw_climate_analyzer.calendar_heatmap_axes import apply_monthly_axes
    f=field("annual")
    fig=histogram_chart(project(f),f.quantity,"Records",f.unit,record_counts=True)
    apply_monthly_axes(fig)
    assert fig.layout.xaxis.title.text==f.unit
    assert fig.layout.yaxis.title.text=="Number of observations"
    assert fig.layout.xaxis.type!="date"

def test_native_aggregation_accessible_label_is_not_internal_enum():
    from epw_climate_analyzer.i18n.explorer import option_label
    from epw_climate_analyzer.i18n import tr
    from epw_climate_analyzer.i18n.widgets import frozen_formatter
    for locale in ("en","de","es","ru"):
        assert option_label("Native",locale)==tr("explorer.native",locale=locale)
        formatter=frozen_formatter(("Native","Monthly"),lambda v:option_label(v,locale))
        assert formatter("Native")==tr("explorer.native",locale=locale)
        assert formatter("Native")!=formatter("Monthly")
    assert option_label("Native","en")=="Native observations"

def test_hourly_export_unchanged_after_monthly_and_native_profile_rendering():
    from dataclasses import replace
    from io import BytesIO
    from epw_climate_analyzer.charts import profile_line_chart,time_series_profile_chart
    from epw_climate_analyzer.measured_canonical import normalized_export
    f=field()
    idx=pd.to_datetime(["2024-12-31T23:00Z","2025-01-01T00:00Z","2025-01-01T02:00Z","2025-02-01T00:00Z"],utc=True)
    f=replace(f,values=pd.Series([6.4,np.nan,-1.2,0.0],index=idx))
    x=project(f)
    original=normalized_export(x,f)
    time_series_profile_chart(x,f.quantity,"Monthly","Temperature",f.unit,"Min–mean–max")
    native=profile_line_chart(x,f.quantity,"Native","Temperature",f.unit)
    assert pd.DatetimeIndex(native.data[0].x).equals(idx)
    np.testing.assert_allclose(np.asarray(native.data[0].y,dtype=float),f.values.to_numpy(),equal_nan=True)
    assert normalized_export(x,f)==original
    table=pd.read_csv(BytesIO(original))
    assert table.columns.tolist()==["reference_label",f.quantity]
    assert pd.DatetimeIndex(pd.to_datetime(table.reference_label,utc=True)).equals(idx)
    np.testing.assert_allclose(table[f.quantity],f.values,equal_nan=True)

def test_final_default_profile_and_explicit_rollback():
    from epw_climate_analyzer import measured_release_profile as profile
    env={}
    assert profile.configure(env,default=True)
    assert env["IGE_R237_CANONICAL"]=="1"
    assert env["IGE_R236_STARTUP"]=="1"
    rollback={"IGE_R235_RELEASE_PROFILE":"1","IGE_R237_CANONICAL":"0"}
    assert profile.configure(rollback)
    assert rollback["IGE_R237_CANONICAL"]=="0"
    disabled={"IGE_R235_RELEASE_PROFILE":"0"}
    assert not profile.configure(disabled,default=True)
    assert "IGE_R237_CANONICAL" not in disabled

def test_measured_heatmap_geometry_exact_source_cell_and_gap_parity():
    from dataclasses import replace
    from epw_climate_analyzer.measured_science import heatmap_matrix
    from epw_climate_analyzer.charts import temporal_heatmap_chart
    from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation
    f=field()
    idx=pd.to_datetime(["2024-12-30T00:00Z","2024-12-30T01:00Z","2025-01-01T00:00Z","2025-01-01T01:00Z"],utc=True)
    f=replace(f,values=pd.Series([1.,np.nan,3.,4.],index=idx))
    x=project(f)
    raw,_=heatmap_matrix(f)
    p=admission(f,x)
    assert p.matrix.shape==(24,3)
    assert list(p.matrix.index)==list(range(24))
    assert list(p.matrix.columns)==["2024-12-30","2024-12-31","2025-01-01"]
    np.testing.assert_allclose(p.matrix[raw.index].to_numpy(),raw.T.to_numpy(),equal_nan=True)
    assert p.matrix["2024-12-31"].isna().all()
    assert len(x)==4
    fig=temporal_heatmap_chart(x,f.quantity,"day","Hour of day","Mean","Test heat map",f.unit,matrix_override=p.matrix)
    for mode in ("Tiles","Contours"):
        apply_chart_presentation(fig,ChartPresentationSettings(heatmap_mode=mode))
        assert fig.layout.xaxis.type=="date"
        assert fig.layout.yaxis.type=="linear"
        assert list(fig.layout.yaxis.range)==[23.5,-.5]
        assert list(fig.data[0].x)==list(p.matrix.columns)
        assert list(fig.data[0].y)==list(range(24))
        np.testing.assert_allclose(np.asarray(fig.data[0].z,dtype=float),p.matrix.to_numpy(),equal_nan=True)

@pytest.mark.parametrize("years",[1,15])
def test_reference_heatmap_full_resolution_cell_conservation(years):
    from dataclasses import replace
    from epw_climate_analyzer.measured_science import heatmap_matrix
    from epw_climate_analyzer.charts import temporal_heatmap_chart
    from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation
    from time import perf_counter
    f=field()
    idx=pd.date_range("2010-01-01",pd.Timestamp("2010-01-01")+pd.DateOffset(years=years),inclusive="left",freq="h",tz="UTC")
    t=np.arange(len(idx))
    v=10.+12.*np.sin(2*np.pi*t/(365.25*24))+4.*np.sin(2*np.pi*t/24)
    v[::137]=np.nan
    f=replace(f,values=pd.Series(v,index=idx))
    start=perf_counter()
    x=project(f);p=admission(f,x);raw,_=heatmap_matrix(f)
    assert p.matrix.shape==(24,len(idx)//24)
    np.testing.assert_allclose(p.matrix.to_numpy(),raw.T.to_numpy(),equal_nan=True)
    fig=temporal_heatmap_chart(x,f.quantity,"day","Hour of day","Mean","Temperature",f.unit,matrix_override=p.matrix)
    apply_chart_presentation(fig,ChartPresentationSettings(heatmap_mode="Tiles"))
    assert fig.layout.xaxis.type=="date" and fig.layout.yaxis.type=="linear"
    np.testing.assert_allclose(np.asarray(fig.data[0].z,dtype=float),p.matrix.to_numpy(),equal_nan=True)
    assert np.isfinite(np.asarray(fig.data[0].z,dtype=float)).sum()==np.isfinite(v).sum()
    assert perf_counter()-start<15., "Server-side reference heatmap build exceeded 15 s"


@pytest.mark.parametrize("year",[2020,2021])
@pytest.mark.parametrize("statistic",["mean","provider_mean","min","max","sum"])
def test_hf8_monthly_annual_calendar_aggregation(year,statistic):
    from dataclasses import replace
    from epw_climate_analyzer.measured_canonical import calendar_reference_aggregate
    idx=pd.date_range(f"{year}-01-01",periods=12,freq="MS",tz="UTC")
    values=pd.Series(np.arange(12,dtype=float),index=idx)
    f=replace(field("monthly",stat=statistic),values=values)
    x=project(f)
    result=calendar_reference_aggregate(x,f.quantity,"Annual")
    expected=np.average(values,weights=idx.days_in_month) if statistic in ("mean","provider_mean") else getattr(values,statistic)()
    assert result.iloc[0]==pytest.approx(expected)
    assert np.isnan(calendar_reference_aggregate(x.iloc[:-1],f.quantity,"Annual").iloc[0])
    pd.testing.assert_series_equal(x[f.quantity],values.rename(f.quantity))


@pytest.mark.parametrize("statistic",["mean","min","max","sum"])
def test_hf81_native_only_monthly_admission(statistic):
    from dataclasses import replace
    f=replace(field("monthly",stat=statistic),native_only=True)
    assert admission(f,project(f)).periods==("Native","Annual")

def test_hf81_unknown_statistic_remains_native():
    from dataclasses import replace
    f=replace(field("monthly"),native_only=True)
    assert admission(f,project(f)).periods==("Native",)


def test_hf82_geosphere_monthly_temperature_provider_mean():
    from dataclasses import replace
    f=replace(field("monthly",stat="provider_mean"),code="tl_mittel")
    assert admission(f,project(f)).periods==("Native","Annual")
