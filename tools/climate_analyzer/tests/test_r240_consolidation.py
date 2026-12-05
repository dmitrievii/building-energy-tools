"""R2.40: consolidated native source admission and extensive heatmaps."""
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer.aggregations import heatmap_statistic_options
from epw_climate_analyzer.climate_model import aggregation_semantics_for,canonical_variable
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.observation_coverage import attach,ATTR

@pytest.mark.parametrize("quantity",["total_precipitation_depth_mm","calendar_day_precipitation_mm"])
def test_total_precipitation_quantity_without_epw_alias(quantity):
    assert aggregation_semantics_for(quantity)=="sum"
    assert canonical_variable(quantity) is None
    assert "Total" in heatmap_statistic_options(quantity)
    assert aggregation_semantics_for("maximum_daily_precipitation_mm")=="mean"

@pytest.mark.parametrize("quantity,unit",[("total_precipitation_depth_mm","mm"),("calendar_day_precipitation_mm","mm"),("global_horizontal_radiation_wh_m2","Wh/m²"),("sunshine_duration_s","s")])
@pytest.mark.parametrize("stat",["sum","mean","max","provider_reference_value"])
def test_only_published_extensive_values_may_be_totalled(quantity,unit,stat):
    idx=pd.to_datetime(["2020-01-01","2020-01-02","2020-02-01","2022-01-01"],utc=True)
    field=Field("fixture",quantity,unit,stat,"daily","Published labels",pd.Series([0.,2.,np.nan,4.],index=idx))
    frame=project(field);p=admission(field,frame)
    assert ("Total" in p.heatmap_statistics(quantity,"Month","Year"))==(stat=="sum")
    if stat!="sum":
        with pytest.raises(ValueError):p.heatmap_matrix_for(frame,quantity,"Month","Year","Total")
        return
    before=normalized_export(frame,field)
    m=p.heatmap_matrix_for(frame,quantity,"Month","Year","Total")
    assert m.loc[2020,1]==2 and m.loc[2022,1]==4
    assert m.loc[2021].isna().all() and np.isnan(m.loc[2020,2])
    assert normalized_export(frame,field)==before

def test_partial_request_and_interannual_projection_keep_original_values():
    idx=pd.to_datetime(["2020-02-29","2020-03-01","2021-03-01"],utc=True)
    f=pd.DataFrame({"rain":[0.,np.nan,4.],"temp":[2.,3.,5.],"missing":[np.nan]*3},index=idx)
    receipt=attach(f,[("rr","rain"),("tl","temp"),("missing","missing")],"daily",
        pd.Timestamp("2020-01-01",tz="UTC"),pd.Timestamp("2022-01-01",tz="UTC"))
    assert receipt["loaded"]==2 and f.attrs[ATTR]["fields"][0]["numeric"]==2
    field=Field("rr","total_precipitation_depth_mm","mm","sum","daily","Published labels",f.rain)
    frame=project(field);p=admission(field,frame)
    m=p.heatmap_matrix_for(frame,field.quantity,"Month","Year","Total")
    assert m.loc[2020,2]==0 and np.isnan(m.loc[2020,3]) and m.loc[2021,3]==4
    assert f.missing.isna().all() and len(f)==len(frame)==3
