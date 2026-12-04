from datetime import date, timedelta
import pytest
from epw_climate_analyzer.calendar_conservation import derive, expected_labels, compare_native


def daily(year, month):
    start = date(year, month, 1)
    stop = date(year+(month==12), 1 if month==12 else month+1, 1)
    return start, stop, expected_labels(start, stop, "daily", "monthly")


@pytest.mark.parametrize("year,month,n", [(2023,2,28),(2024,2,29),(2024,4,30),(2024,1,31)])
def test_calendar_month_lengths(year,month,n):
    a,b,labels=daily(year,month)
    assert len(labels)==n
    r=derive([(x,2.) for x in labels],start=a,stop=b,source="daily",target="monthly",method="sum")
    assert r.value==2*n and r.expected==r.valid==n


@pytest.mark.parametrize("year,n",[(1900,365),(2000,366),(2024,366)])
def test_calendar_year_lengths(year,n):
    a,b=date(year,1,1),date(year+1,1,1)
    labels=expected_labels(a,b,"daily","annual")
    assert len(labels)==n
    r=derive([(x,1.) for x in labels],start=a,stop=b,source="daily",target="annual",method="sum")
    assert r.value==n


def test_daily_monthly_annual_sum_conservation():
    a,b=date(2024,1,1),date(2025,1,1)
    vals={d:(d.day%5)*0.25 for d in expected_labels(a,b,"daily","annual")}
    direct=derive(vals.items(),start=a,stop=b,source="daily",target="annual",method="sum")
    monthly=[]
    for m in range(1,13):
        x,y,labels=daily(2024,m)
        r=derive([(d,vals[d]) for d in labels],start=x,stop=y,source="daily",target="monthly",method="sum")
        monthly.append((x,r.value))
    cascade=derive(monthly,start=a,stop=b,source="monthly",target="annual",method="sum")
    assert direct.value==cascade.value


@pytest.mark.parametrize("kind",["absent","null","nan","infinite"])
def test_missing_not_zero(kind):
    a,b,labels=daily(2024,2)
    records=[(x,0.) for x in labels]
    if kind=="absent": records.pop(5)
    else: records[5]=(labels[5],{"null":None,"nan":float("nan"),"infinite":float("inf")}[kind])
    r=derive(records,start=a,stop=b,source="daily",target="monthly",method="sum")
    assert r.value is None and r.valid==28 and r.missing==(labels[5],)
    assert compare_native(r,0.,absolute_tolerance=0.)["status"]=="INCOMPLETE"


@pytest.mark.parametrize("kind",["duplicate","outside","category","nonbinary","unknown_operator","partial"])
def test_refusal(kind):
    a,b,labels=daily(2024,2)
    records=[(x,1.) for x in labels]
    method="sum"
    if kind=="duplicate": records.append(records[0])
    if kind=="outside": records.append((b,1.))
    if kind=="category": records[0]=(a,"code")
    if kind=="nonbinary": records[0]=(a,2.); method="count_true"
    if kind=="unknown_operator": method="circular_mean"
    if kind=="partial": a+=timedelta(days=1)
    with pytest.raises(ValueError):
        derive(records,start=a,stop=b,source="daily",target="monthly",method=method)


def test_min_max_and_event_count():
    a,b,labels=daily(2024,2)
    records=[(d,float(d.day%2)) for d in labels]
    for method,want in [("min",0.),("max",1.),("count_true",15.)]:
        assert derive(records,start=a,stop=b,source="daily",target="monthly",method=method).value==want


def test_weighting_is_explicit():
    a,b=date(2024,1,1),date(2025,1,1)
    labels=expected_labels(a,b,"monthly","annual")
    records=[(d,29. if d.month==2 else 0.) for d in labels]
    kwargs=dict(start=a,stop=b,source="monthly",target="annual",method="weighted_mean")
    with pytest.raises(ValueError): derive(records,**kwargs)
    equal=derive(records,weights={d:1. for d in labels},**kwargs)
    day=derive(records,weights={d:len(daily(d.year,d.month)[2]) for d in labels},**kwargs)
    assert equal.value==29./12
    assert day.value==29.*29/366
    assert equal.value!=day.value


def test_numerical_equality_not_scientific_evidence():
    a,b,labels=daily(2024,2)
    r=derive([(d,1.) for d in labels],start=a,stop=b,source="daily",target="monthly",method="sum")
    assert compare_native(r,29.,absolute_tolerance=0.)=={"status":"DIAGNOSTIC_ONLY","residual":0.}
    assert compare_native(r,29.,absolute_tolerance=0.,equivalence_evidence="synthetic fixture") ["status"]=="PASS"
    assert compare_native(r,28.,absolute_tolerance=0.1,equivalence_evidence="synthetic fixture")["status"]=="FAIL"
    with pytest.raises(ValueError): compare_native(r,29.,absolute_tolerance=-1.)


def test_daily_precipitation_dry_code_diagnostic_preserves_source():
    import pandas as pd
    import pytest
    from scripts.r234cq_census import records
    from epw_climate_analyzer.temporal_contract import Resolution
    data=pd.DataFrame({"rr":[-1.,0.,4.2,None]},
                      index=pd.date_range("2024-01-01",periods=4,tz="UTC"))
    original=data.copy(deep=True)
    decoded=records(data,Resolution.DAILY,"rr",dry_day_code_verified=True)
    assert [v for _,v in decoded]==[0.,0.,4.2,None]
    pd.testing.assert_frame_equal(data,original,check_exact=True)
    with pytest.raises(ValueError,match="Unreviewed negative precipitation"):
        records(data,Resolution.DAILY,"rr")
    with pytest.raises(ValueError,match="Unreviewed negative precipitation"):
        records(data,Resolution.MONTHLY,"rr",dry_day_code_verified=True)
    bad=data.copy()
    bad.iloc[0,0]=-2.
    with pytest.raises(ValueError,match="Unreviewed negative precipitation"):
        records(bad,Resolution.DAILY,"rr",dry_day_code_verified=True)
