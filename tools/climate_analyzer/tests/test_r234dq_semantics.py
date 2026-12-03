"""R2.34D-Q: annual native metadata and independent live conservation diagnostics."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pytest
from epw_climate_analyzer import dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter, COLLECTIONS
from epw_climate_analyzer.provider_contract import StationKey, ObservationRequest

def test_annual_field_units_and_quality_groups():
    expected = {
        "JA_N": ("1/8", "QN_4"), "JA_TT": ("°C", "QN_4"),
        "JA_TX": ("°C", "QN_4"), "JA_TN": ("°C", "QN_4"),
        "JA_FK": ("Bft", "QN_4"), "JA_MX_TX": ("°C", "QN_4"),
        "JA_MX_FX": ("m/s", "QN_4"), "JA_MX_TN": ("°C", "QN_4"),
        "JA_SD_S": ("h", "QN_4"), "JA_RR": ("mm", "QN_6"),
        "JA_MX_RS": ("mm", "QN_6"),
    }
    assert {k:(v.unit,v.quality_group) for k,v in kl.ANNUAL.items()} == expected
    assert kl.ANNUAL["JA_FK"].unit != kl.DAILY["FM"].unit
    assert kl.ANNUAL["JA_RR"].statistic == "sum"

def diagnostic(values, expected, statistic):
    values=np.asarray(values,dtype=float)
    if len(values)!=expected or not np.isfinite(values).all():
        return None
    return float({"sum":np.sum,"max":np.max,"min":np.min}[statistic](values))

def test_diagnostic_refuses_missing_or_partial_values():
    assert diagnostic([0,2,3],3,"sum")==5
    assert diagnostic([0,2],3,"sum") is None
    assert diagnostic([0,np.nan,3],3,"sum") is None

@pytest.mark.skipif(os.environ.get("IGE_R234DQ_LIVE")!="1",reason="Explicit live qualification")
def test_live_same_station_calendar_diagnostics():
    adapter=DWDProviderAdapter()
    a,b=(datetime(y,1,1,tzinfo=timezone.utc) for y in (2024,2025))
    datasets={}
    receipts={}
    for key in COLLECTIONS[2:]:
        station=StationKey(key,"00044")
        req=ObservationRequest(station=station,variable_ids=tuple(v.native_id for v in adapter.variables(station)),start_utc=a,end_utc=b)
        bound=adapter.fetch_bound(req)
        data=bound.dataset.data
        assert data.attrs["dwd_archive_receipts"]
        assert not any(v["aggregation_admitted"] for v in data.attrs["native_parameter_metadata"].values())
        datasets[key.resolution.value]=data
        receipts[key.resolution.value]=data.attrs["dwd_archive_receipts"]
    results=[]
    for daily,monthly,annual,stat in [
        ("RSK","MO_RR","JA_RR","sum"),("SDK","MO_SD_S","JA_SD_S","sum"),
        ("TXK","MX_TX","JA_MX_TX","max"),("TNK","MX_TN","JA_MX_TN","min"),
        ("FX","MX_FX","JA_MX_FX","max"),("RSK","MX_RS","JA_MX_RS","max")]:
        values={}
        for resolution,field,n in [("daily",daily,366),("monthly",monthly,12),("annual",annual,1)]:
            data=datasets[resolution]
            values[resolution]=diagnostic(data[field],n,stat) if data["_declared_complete_label_period"].all() else None
        results.append({"fields":[daily,monthly,annual],"operator":stat,"values":values,
            "daily_minus_annual":None if values["daily"] is None or values["annual"] is None else values["daily"]-values["annual"],
            "monthly_minus_annual":None if values["monthly"] is None or values["annual"] is None else values["monthly"]-values["annual"],
            "scientific_equivalence_admitted":False})
    out=Path("artifacts/r234dq")
    out.mkdir(parents=True,exist_ok=True)
    (out/"calendar-diagnostics.json").write_text(json.dumps({"station":"00044","year":2024,"comparisons":results,"archive_receipts":receipts},indent=2,allow_nan=False))
    print(json.dumps(results,indent=2,allow_nan=False))
