from datetime import date
import numpy as np
from scripts.r247a_census import dates,labels,synthetic,RES,WIDTHS,YEARS,digest
from epw_climate_analyzer.measured_memory import requested_rows

def test_full_47_year_calendar_counts():
    first,last=dates(47)
    assert (first,last)==(date(1980,1,1),date(2026,12,8))
    assert requested_rows(first,last,"hourly")==411456
    for res in RES:
        assert len(labels(first,last,res))==requested_rows(first,last,res)

def test_synthetic_width_and_native_labels():
    for res in RES:
        ds,fields=synthetic(date(2024,1,1),date(2024,2,2),res,5)
        assert len(fields)==len(ds.data.columns)==5
        assert all(f.resolution==res for f in fields.values())
        assert all(f.values.index.equals(ds.data.index) for f in fields.values())
        if len(ds.data)>1:assert np.isnan(next(iter(fields.values())).values.iloc[0])
        else:assert np.isfinite(next(iter(fields.values())).values.iloc[0])
        assert digest(ds.data)==digest(ds.data.copy())
    assert len(RES)*len(WIDTHS)*len(YEARS)==125
