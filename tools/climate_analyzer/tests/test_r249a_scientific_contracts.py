import pandas as pd
import pytest

from epw_climate_analyzer.degree_metrics import degree_metric_table
from epw_climate_analyzer.residual_findings import temperature_threshold_figure
from epw_climate_analyzer.p3_comfort import condensation_margin


def test_degree_independent_reference():
    df = pd.DataFrame({"dry_bulb_temperature_c": [10., 12., 19., 20., 30., float("nan")]},
                      index=pd.date_range("2020-01-01", periods=6, freq="30min"))
    result = degree_metric_table(df, metric="Degree-hours", aggregation="Daily",
                                 interval_minutes=30)
    assert result.iloc[:, 0].sum() == pytest.approx(5.)
    # KGT20/18.3 deliberately retains the negative contribution at 19 C.
    assert result.iloc[:, 1].sum() == pytest.approx(4.5)


@pytest.mark.parametrize("interval", [float("nan"), float("inf"), 0., -1.])
def test_invalid_degree_interval(interval):
    df = pd.DataFrame({"dry_bulb_temperature_c": [10.]},
                      index=pd.date_range("2020-01-01", periods=1, freq="h"))
    with pytest.raises(ValueError):
        degree_metric_table(df, metric="Degree-hours", interval_minutes=interval)


def test_night_threshold_eligible_population():
    df = pd.DataFrame({"dry_bulb_temperature_c": [21.] * 24},
                      index=pd.date_range("2020-01-01", periods=24, freq="h"))
    df.iloc[0, 0] = 20.
    df.iloc[1, 0] = float("nan")
    fig, note = temperature_threshold_figure(df, "Daily", mode="Tropical nights")
    assert sum(fig.data[0].y) == pytest.approx(9.)
    assert "10.0 valid eligible hours" in note


def test_wind_class_partition():
    from epw_climate_analyzer.extended_visualization import occurrence_table
    df = pd.DataFrame({"wind_speed_m_s": [0., 1., 2., 3., -1., float("nan")]},
                      index=pd.date_range("2020-01-01", periods=6, freq="h"))
    table = occurrence_table(df, "wind_speed_m_s", [1., 2.], basis="Hours")
    assert table.sum(axis=0).tolist() == pytest.approx([1., 1., 1., 1.])
    shares = occurrence_table(df, "wind_speed_m_s", [1., 2.], basis="Percentage")
    assert shares.sum(axis=0).tolist() == pytest.approx([25.] * 4)


def test_saturation_margin():
    df = pd.DataFrame({"dew_point_temperature_c": [9., 10., 11., float("nan")]})
    result = condensation_margin(df, 10.)
    assert result.iloc[:3].tolist() == pytest.approx([1., 0., -1.])
    assert pd.isna(result.iloc[3])


def test_moisture_mass_reference():
    from epw_climate_analyzer.p3_comfort import moisture_loads
    df = pd.DataFrame({"humidity_ratio_g_kg": [5., 10., 15.],
                       "specific_volume_m3_kg": [0.8] * 3},
                      index=pd.date_range("2020-01-01", periods=3, freq="h"))
    df.attrs["canonical_native_interval_minutes"] = 60.
    result = moisture_loads(df, airflow=80., target=10.)
    assert result["Humidification"].tolist() == pytest.approx([0.5, 0., 0.])
    assert result["Dehumidification"].tolist() == pytest.approx([0., 0., 0.5])


def test_utci_reference_and_domain():
    from epw_climate_analyzer.p3_comfort import utci_values
    result = utci_values([25., 25., 25.], [25., 25., 25.],
                         [1., 0.1, 18.], [50., 50., 50.])
    assert result[0] == pytest.approx(24.6, abs=0.15)
    assert pd.isna(result[1]) and pd.isna(result[2])


def test_joint_probability_mass_reference():
    from epw_climate_analyzer.p4_extremes import joint_density
    df = pd.DataFrame({"dry_bulb_temperature_c": [0., 0., 10., 10., 10.],
                       "relative_humidity_pct": [20., 20., 80., 20., float("nan")]},
                      index=pd.date_range("2020-01-01", periods=5, freq="30min"))
    df.attrs["canonical_native_interval_minutes"] = 30.
    _, _, mass, hours = joint_density(df, "dry_bulb_temperature_c",
                                      "relative_humidity_pct", bins=2)
    assert mass.tolist() == [[50., 25.], [0., 25.]]
    assert hours.tolist() == [[1., .5], [0., .5]]
    assert mass.sum() == pytest.approx(100.)
    assert hours.sum() == pytest.approx(2.)


@pytest.mark.parametrize("minimum", [float("nan"), float("inf"), 0., -1.])
def test_r249c_invalid_event_duration(minimum):
    from epw_climate_analyzer.p4_extremes import events
    s = pd.Series([21.], index=pd.date_range("2020-01-01", periods=1, freq="h"))
    with pytest.raises(ValueError):
        events(s, threshold=20., minimum=minimum, daily=True)


def test_r249c_event_gaps_and_integrated_excess():
    from epw_climate_analyzer.p4_extremes import events
    s = pd.Series([20., 22., 24., 23., float("nan"), 25.],
                  index=pd.to_datetime(["2020-01-01 00:00", "2020-01-01 00:30",
                                        "2020-01-01 01:00", "2020-01-01 02:00",
                                        "2020-01-01 02:30", "2020-01-01 03:00"]))
    result = events(s, threshold=20., step=pd.Timedelta(minutes=30), inclusive=False)
    assert result["samples"].tolist() == [2]
    assert result["duration"].tolist() == pytest.approx([1.])
    assert result["excess"].tolist() == pytest.approx([3.])
    with pytest.raises(ValueError):
        events(s, threshold=20., step=pd.NaT)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0., -1.])
def test_r249c_invalid_precipitation_threshold_and_window(value):
    from epw_climate_analyzer.p4_extremes import wet_dry_events, rolling_windows
    df = pd.DataFrame({"liquid_precipitation_depth_mm": [1., 2.]},
                      index=pd.date_range("2020-01-01", periods=2, freq="h"))
    df.attrs["canonical_native_interval_minutes"] = 60.
    with pytest.raises(ValueError):
        wet_dry_events(df, threshold=value)
    with pytest.raises(ValueError):
        rolling_windows(df, "liquid_precipitation_depth_mm", value)


def test_r249d_unknown_extensive_period_is_not_zero():
    import numpy as np
    import pandas as pd
    from epw_climate_analyzer.aggregations import aggregate_sum
    df = pd.DataFrame({"liquid_precipitation_depth_mm": [np.nan, np.inf, 2., 3.]},
                      index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-02-01", "2024-02-02"]))
    out = aggregate_sum(df, "liquid_precipitation_depth_mm", "Monthly")
    assert len(out) == 1
    assert out["sum"].iloc[0] == 5.


def test_r249d_threshold_unknown_and_false_are_distinct():
    import pandas as pd
    from epw_climate_analyzer.aggregations import threshold_count_by_period
    idx = pd.date_range("2024-01-01", periods=4, freq="30min")
    df = pd.DataFrame(index=idx)
    df.attrs["canonical_native_interval_minutes"] = 30
    condition = pd.Series([pd.NA, pd.NA, False, True], index=idx, dtype="boolean")
    out = threshold_count_by_period(df, condition, "Hourly")
    assert len(out) == 1
    assert out["hours"].iloc[0] == .5


def test_r249d_period_total_aligns_coordinates():
    import pandas as pd
    from epw_climate_analyzer.aggregations import period_total_series
    idx = pd.date_range("2024-01-01", periods=2, freq="D")
    df = pd.DataFrame(index=idx)
    values = pd.Series([7., 2.], index=idx[::-1])
    out = period_total_series(values, df, "Daily")
    assert out.tolist() == [2., 7.]


def test_r249d2_probability_denominator():
    from epw_climate_analyzer.aggregations import observation_probability
    outcome = pd.Series([True]*16 + [False]*64 + [pd.NA]*20, dtype="boolean")
    result = observation_probability(outcome)
    assert result["probability"] == pytest.approx(.2)
    assert result["coverage"] == pytest.approx(.8)
    assert result["missing"] == 20


def test_r249d2_weighted_conditional_probability():
    from epw_climate_analyzer.aggregations import observation_probability
    outcome = pd.Series([True, False, pd.NA, True, False], dtype="boolean")
    eligible = pd.Series([True, True, True, False, pd.NA], dtype="boolean")
    result = observation_probability(outcome, eligible=eligible,
                                     weights=pd.Series([2., 1., 3., 4., 5.]))
    assert result["probability"] == pytest.approx(2/3)
    assert result["coverage"] == pytest.approx(.5)
    assert result["eligibility_unknown"] == 5
    assert pd.isna(observation_probability(outcome, eligible=eligible & False)["probability"])


def test_r249d2_hf2_disjoint_mass_and_empty_population():
    import numpy as np
    from epw_climate_analyzer.aggregations import probability_mass
    mass = probability_mass([[2, 6], [0, 0]], axis=1)
    assert mass[0].tolist() == pytest.approx([.25, .75])
    assert np.isnan(mass[1]).all()
    with pytest.raises(ValueError):
        probability_mass([1, -1])


def test_r249d2_hf2_duration_population():
    from epw_climate_analyzer.aggregations import duration_curve
    df = pd.DataFrame({"dry_bulb_temperature_c": [2., float("inf"), 1., float("nan")]},
                      index=pd.date_range("2024-01-01", periods=4, freq="h"))
    out = duration_curve(df, "dry_bulb_temperature_c")
    assert out["exceedance_fraction"].tolist() == pytest.approx([.5, 1.])
    assert out.attrs["observation_population"] == dict(selected=4,valid=2,missing=2,coverage=.5)


def test_r249d_hf4_chronological_runtime_contract():
    import numpy as np
    from epw_climate_analyzer.source_parity_longterm_hotfix import (
        chronological_aggregate_sum, chronological_period_total,
    )
    idx = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-02-01", "2024-02-02"])
    df = pd.DataFrame({"liquid_precipitation_depth_mm": [np.nan, np.inf, 2., 3.]}, index=idx)
    result = chronological_aggregate_sum(df, "liquid_precipitation_depth_mm", "Monthly")
    assert result["sum"].tolist() == [5.]
    dates = pd.date_range("2024-01-01", periods=2, freq="D")
    result = chronological_period_total(pd.Series([7., 2.], index=dates[::-1]),
                                        pd.DataFrame(index=dates), "Daily")
    assert result.tolist() == [2., 7.]


@pytest.mark.parametrize("minutes", [10, 15, 30, 60, 1440])
def test_r249d3_conservative_resolution_reference(minutes):
    from epw_climate_analyzer.aggregations import (
        aggregate_sum, aggregate_summary, threshold_count_by_period,
        threshold_observations, observation_probability, native_interval_hours,
    )
    idx = pd.date_range("2024-02-28", "2024-03-02", freq=f"{minutes}min", inclusive="left")
    dt = minutes / 60.
    warm = idx.day == 29
    df = pd.DataFrame({"dry_bulb_temperature_c": [24. if x else 12. for x in warm],
                       "liquid_precipitation_depth_mm": [2.*dt if x else 0. for x in warm],
                       "global_horizontal_radiation_wh_m2": [100.*dt for _ in idx]}, index=idx)
    df.attrs["canonical_native_interval_minutes"] = minutes
    assert native_interval_hours(df) == pytest.approx(dt)
    assert aggregate_sum(df, "liquid_precipitation_depth_mm", "Monthly")["sum"].sum() == pytest.approx(48.)
    assert aggregate_sum(df, "global_horizontal_radiation_wh_m2", "Monthly")["sum"].sum() == pytest.approx(7200.)
    daily = aggregate_summary(df, "dry_bulb_temperature_c", "Daily")
    assert daily["mean"].tolist() == pytest.approx([12., 24., 12.])
    condition = threshold_observations(df["dry_bulb_temperature_c"], 20.)
    assert threshold_count_by_period(df, condition, "Monthly")["hours"].sum() == pytest.approx(24.)
    stats = observation_probability(condition, weights=pd.Series(dt,index=idx))
    assert stats["probability"] == pytest.approx(1/3)
    assert stats["valid"] == pytest.approx(72.)


def test_r249d3_nonlinear_threshold_not_recoverable_from_mean():
    from epw_climate_analyzer.aggregations import threshold_observations, observation_probability
    idx = pd.date_range("2024-01-01", periods=2, freq="30min")
    fine = pd.Series([10.,30.],index=idx)
    coarse = fine.resample("h").mean()
    assert fine.mean() == coarse.iloc[0]
    assert observation_probability(threshold_observations(fine,25.))["probability"] == .5
    assert observation_probability(threshold_observations(coarse,25.))["probability"] == 0.


@pytest.mark.parametrize("minutes", [10,15,30,60])
def test_r249d3_degree_hour_conservation(minutes):
    idx = pd.date_range("2024-02-29", periods=1440//minutes, freq=f"{minutes}min")
    df = pd.DataFrame({"dry_bulb_temperature_c": 10.},index=idx)
    result = degree_metric_table(df,metric="Degree-hours",aggregation="Daily",interval_minutes=minutes,
                                 heating_indoor_c=20.,heating_limit_c=12.,
                                 cooling_indoor_c=20.,cooling_limit_c=18.3)
    assert result["Heating degree-hours (HGT)"].sum() == pytest.approx((20.-10.)*24.)
    assert result["Cooling degree-hours (KGT)"].sum() == pytest.approx(0.)


@pytest.mark.parametrize("minutes", [10,15,30,60])
def test_r249d3_missing_exposure_not_zero(minutes):
    from epw_climate_analyzer.aggregations import threshold_observations, observation_probability
    idx = pd.date_range("2024-01-01",periods=120//minutes,freq=f"{minutes}min")
    values = pd.Series([25. if x.hour==0 else float("nan") for x in idx],index=idx)
    stats = observation_probability(threshold_observations(values,20.),
                                    weights=pd.Series(minutes/60.,index=idx))
    assert stats["valid"] == pytest.approx(1.)
    assert stats["missing"] == pytest.approx(1.)
    assert stats["coverage"] == pytest.approx(.5)
    assert stats["probability"] == pytest.approx(1.)


def test_r249d3_circular_direction_reference():
    import numpy as np
    from epw_climate_analyzer.aggregations import _circular_mean_degrees
    angle = _circular_mean_degrees(pd.Series([350.,10.,np.inf,-1.,361.]))
    assert min(abs(angle),abs(angle-360.)) < 1e-10
    assert np.isnan(_circular_mean_degrees(pd.Series([0.,180.])))
    assert np.isnan(_circular_mean_degrees(pd.Series([np.inf,np.nan])))


@pytest.mark.parametrize("day,hours", [("2024-03-31",23),("2024-10-27",25)])
def test_r249d3_civil_day_conservation(day,hours):
    from epw_climate_analyzer.source_parity_longterm_hotfix import chronological_period_total
    start = pd.Timestamp(day,tz="Europe/Vienna")
    end = start + pd.DateOffset(days=1)
    idx = pd.date_range(start,end,freq="h",inclusive="left")
    df = pd.DataFrame({"value":1.},index=idx)
    assert chronological_period_total(df["value"],df,"Daily").tolist() == [float(hours)]


def test_r249d3_gaps_do_not_extend_native_exposure():
    from epw_climate_analyzer.aggregations import threshold_count_by_period
    idx = pd.to_datetime(["2024-01-01 00:00","2024-01-01 00:10","2024-01-01 05:00"])
    df = pd.DataFrame(index=idx)
    df.attrs["canonical_native_interval_minutes"] = 10
    result = threshold_count_by_period(df,pd.Series(True,index=idx),"Daily")
    assert result["hours"].sum() == pytest.approx(.5)


def test_r249d3_native_monthly_extensive_conservation():
    from epw_climate_analyzer.aggregations import period_total_series
    from epw_climate_analyzer.source_parity_longterm_hotfix import chronological_period_total
    idx = pd.date_range("2024-01-01",periods=3,freq="MS")
    df = pd.DataFrame({"value":[31.,29.,31.]},index=idx)
    assert period_total_series(df["value"],df,"Annual").sum() == pytest.approx(91.)
    assert chronological_period_total(df["value"],df,"Annual").sum() == pytest.approx(91.)


@pytest.mark.parametrize("minutes",[10,15,30,60])
@pytest.mark.parametrize("above",[True,False])
def test_r249d4_event_severity_conservation(minutes,above):
    from epw_climate_analyzer.p4_extremes import events
    idx = pd.date_range("2024-01-01",periods=180//minutes,freq=f"{minutes}min")
    values = pd.Series([20.+(1 if above else -1)*(2. if t.hour==0 else 4.) for t in idx],index=idx)
    result = events(values,threshold=20.,above=above,minimum=3.,step=pd.Timedelta(minutes=minutes))
    assert len(result)==1
    assert result.duration.iloc[0]==pytest.approx(3.)
    assert result.excess.iloc[0]==pytest.approx(10.)
    assert result.peak.iloc[0]==pytest.approx(24. if above else 16.)


def test_r249d4_rank_distinct_event_metrics():
    from epw_climate_analyzer.p4_extremes import events,rank_events
    idx=pd.date_range("2024-01-01",periods=7,freq="h")
    result=events(pd.Series([24.,24.,24.,20.,30.,20.,30.],index=idx),
                  threshold=20.,inclusive=False,step=pd.Timedelta(hours=1))
    assert rank_events(result,criterion="excess").start.tolist()==[idx[0],idx[4],idx[6]]
    assert rank_events(result,criterion="peak").start.tolist()==[idx[4],idx[6],idx[0]]
    assert rank_events(result,criterion="duration").start.iloc[0]==idx[0]


def test_r249d4_daily_civil_continuity():
    from epw_climate_analyzer.p4_extremes import events
    idx=pd.date_range("2024-03-30",periods=3,freq="D",tz="Europe/Vienna")
    result=events(pd.Series(25.,index=idx),threshold=20.,daily=True,minimum=3.)
    assert result.duration.tolist()==[3.]
    assert result.excess.tolist()==[15.]


def test_r249d4_precipitation_spell_partition():
    from epw_climate_analyzer.p4_extremes import wet_dry_events
    idx=pd.date_range("2024-01-01",periods=120,freq="h")
    df=pd.DataFrame({"liquid_precipitation_depth_mm":[([2.,1.,0.,float("nan"),0.][i//24])/24 for i in range(120)]},index=idx)
    daily,wet,dry=wet_dry_events(df,threshold=1.)
    assert wet.duration.tolist()==[2.]
    assert wet.excess.tolist()==pytest.approx([1.])
    assert dry.duration.tolist()==[1.,1.]
    assert daily["sum"].isna().sum()==1


def test_r249d4_freeze_thaw_gap_and_neutral_state():
    from epw_climate_analyzer.p4_extremes import freeze_thaw_cycles
    idx=pd.date_range("2024-01-01",periods=9,freq="h")
    df=pd.DataFrame({"dry_bulb_temperature_c":[2.,-2.,0.,2.,-3.,float("nan"),2.,-1.,2.]},index=idx)
    result=freeze_thaw_cycles(df)
    assert result["Freeze-to-thaw duration [h]"].tolist()==[2.,1.]
    assert result["Minimum air temperature [°C]"].tolist()==[-2.,-1.]
    assert result["Antecedent wet at freeze"].isna().all()


@pytest.mark.parametrize("column,values,threshold,expected",[
    ("relative_humidity_pct",[90.,95.,110.,95.],90.,[2.,1.]),
    ("wind_speed_m_s",[5.,6.,-1.,7.],5.,[2.,1.]),
])
def test_r249d4_multivariable_invalid_breaks(column,values,threshold,expected):
    from epw_climate_analyzer.p4_extremes import events,valid_values,RH,V
    column=RH if column=="relative_humidity_pct" else V
    idx=pd.date_range("2024-01-01",periods=4,freq="h")
    df=pd.DataFrame({column:values},index=idx)
    result=events(valid_values(df,column),threshold=threshold,step=pd.Timedelta(hours=1))
    assert result.duration.tolist()==expected
    assert result.attrs["observation_population"]=={"selected":4,"valid":3,"missing":1}


def test_r249d4_surface_saturation_boundary():
    from epw_climate_analyzer.p4_extremes import surface_saturation_events
    idx=pd.date_range("2024-01-01",periods=5,freq="h")
    df=pd.DataFrame({"dew_point_temperature_c":[14.,15.,17.,float("nan"),16.]},index=idx)
    inclusive=surface_saturation_events(df,15.)
    strict=surface_saturation_events(df,15.,inclusive=False)
    assert inclusive.duration.tolist()==[2.,1.]
    assert strict.duration.tolist()==[1.,1.]
    assert inclusive.excess.tolist()==strict.excess.tolist()==[2.,1.]
    assert inclusive.attrs["physical_interpretation"]=="surface_saturation_opportunity"


def test_r249d5_event_export_provenance():
    import io
    from epw_climate_analyzer.p4_extremes import surface_saturation_events,rank_events
    from epw_climate_analyzer.p4_ui import event_csv_bytes
    idx=pd.date_range("2024-01-01",periods=3,freq="h")
    df=pd.DataFrame({"dew_point_temperature_c":[15.,17.,float("nan")]},index=idx)
    table=rank_events(surface_saturation_events(df,15.))
    exported=pd.read_csv(io.BytesIO(event_csv_bytes(table)))
    assert exported["duration"].tolist()==[2.]
    assert exported["excess"].tolist()==[2.]
    assert exported["event_threshold"].tolist()==[15.]
    assert exported["event_severity_unit"].tolist()==["K h"]
    assert exported["event_ranking_criterion"].tolist()==["excess"]
    assert exported["population_missing"].tolist()==[1]


@pytest.mark.parametrize("locale",["en","de","es","ru"])
def test_r249d5_surface_interpretation_preserves_operands(locale):
    from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
    from epw_climate_analyzer.p4_extremes import surface_saturation_events
    idx=pd.date_range("2024-01-01",periods=4,freq="h")
    df=pd.DataFrame({"dew_point_temperature_c":[14.,15.,17.,float("nan")]},index=idx)
    before=df.copy(deep=True)
    note=humidity_figure_interpretation(df,None,"condensation",surface_c=15.,locale=locale)
    assert "15" in note and "2" in note
    assert surface_saturation_events(df,15.).duration.sum()==pytest.approx(2.)
    pd.testing.assert_frame_equal(df,before)


# Definitive QA: reference cases exercise the production operators, not screenshots.
def test_r249_final_interannual_equal_year_and_pooled_are_distinct():
    from epw_climate_analyzer.aggregations import interannual_probability
    idx=pd.to_datetime(["2020-01-01","2021-01-01","2021-01-02","2021-01-03","2022-01-01"])
    v=pd.Series([True,False,False,False,pd.NA],index=idx,dtype="boolean")
    result=interannual_probability(v)
    assert result["pooled"]["probability"]==pytest.approx(.25)
    assert result["equal_year_probability"]==pytest.approx(.5)
    assert result["observed_years"]==2


def test_r249_final_night_reference_requires_exact_complete_day():
    from epw_climate_analyzer.decisions import night_flushing_reference
    index=pd.date_range("2024-01-01",periods=48,freq="h")
    df=pd.DataFrame({"dry_bulb_temperature_c":25.},index=index)
    df.attrs["canonical_native_interval_minutes"]=60
    # Keep 24 observations on the first day but replace a slot by an off-grid
    # measurement. A mere record count previously certified this day.
    index=index.to_list()
    index[10]+=pd.Timedelta(minutes=1)
    df.index=pd.DatetimeIndex(index)
    _,reference=night_flushing_reference(df)
    assert pd.isna(reference.loc["2024-01-01 22:00"])
    assert pd.isna(reference.loc["2024-01-02 05:00"])
    assert reference.loc["2024-01-02 22:00"]==25.


@pytest.mark.parametrize("quantity,unit",[
    ("relative_humidity_pct","percentage points h"),
    ("humidity_ratio_g_kg","g/kg dry air h"),
    ("wind_speed_m_s","m/s h"),
])
def test_r249_final_empty_event_provenance(quantity,unit):
    import json,io
    from epw_climate_analyzer.p4_extremes import events
    from epw_climate_analyzer.p4_ui import event_csv_bytes,event_metadata_bytes
    values=pd.Series([5.,6.],index=pd.date_range("2024-01-01",periods=2,freq="h"),name=quantity)
    result=events(values,threshold=90.,step=pd.Timedelta(hours=1))
    assert result.empty
    assert pd.read_csv(io.BytesIO(event_csv_bytes(result))).empty
    meta=json.loads(event_metadata_bytes(result))
    assert meta["quantity"]==quantity
    assert meta["severity_unit"]==unit
    assert meta["threshold"]==90.
    assert meta["observation_population"]=={"selected":2,"valid":2,"missing":0}


@pytest.mark.parametrize("locale",["en","de","es","ru"])
@pytest.mark.parametrize("percentage,relative",[(False,False),(True,False),(False,True)])
def test_r249_final_surface_interpretation_units(locale,percentage,relative):
    from epw_climate_analyzer.threshold_sensitivity import figure,SPECS
    spec=SPECS["surface"]
    idx=pd.date_range("2024-01-01",periods=3,freq="h")
    df=pd.DataFrame({spec.fields[0]:[800.,1000.,1200.]},index=idx)
    df.attrs["canonical_native_interval_minutes"]=60.
    fig,note=figure(df,"surface",[10.,12.,14.],[75.,80.,85.],reference=(12.,80.),percentage=percentage,relative=relative,locale=locale)
    assert "12" in note and "80" in note
    assert "°C" in note and "%" in note
    if locale=="en":
        assert "nights" not in note.lower()
        assert "mould growth" in note
    if percentage:
        assert fig.data[0].colorbar.title.text.endswith("[%]")


@pytest.mark.parametrize("aggregation",["Daily","Weekly","Monthly","Annual"])
def test_r249_final_historical_operator_value_parity(aggregation):
    from epw_climate_analyzer.aggregations import aggregate_sum,aggregate_summary
    from epw_climate_analyzer.source_parity_longterm_hotfix import chronological_aggregate_sum,chronological_aggregate_summary
    idx=pd.date_range("2024-03-30","2024-04-02",freq="h",tz="Europe/Vienna",inclusive="left")
    df=pd.DataFrame({"dry_bulb_temperature_c":range(len(idx))},index=idx,dtype=float)
    df.iloc[4,0]=float("nan")
    for a,b in [(aggregate_sum,chronological_aggregate_sum),(aggregate_summary,chronological_aggregate_summary)]:
        expected=a(df,"dry_bulb_temperature_c",aggregation)
        actual=b(df,"dry_bulb_temperature_c",aggregation)
        pd.testing.assert_frame_equal(expected.reset_index(drop=True),actual.reset_index(drop=True),check_dtype=False,check_freq=False)
