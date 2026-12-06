"""R2.42A exact source registration, native tokens and shared chart admission."""
from datetime import date
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer.geosphere_extra_fields import EXTRA,is_count,is_native_token
from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter
from epw_climate_analyzer.measured_integration import AT_KEYS,load_at
from epw_climate_analyzer import measured_science as science
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.observation_coverage import ATTR
from epw_climate_analyzer.ground_temperature import measured_ground_depths,measured_monthly_ground,native_monthly_ground_frame
from test_r234b_geosphere_binding import metadata
from test_r234c_native_calendar import meta,response

@pytest.mark.parametrize("resource",tuple(EXTRA))
def test_exact_residual_fixed_codes_and_chart_binding(resource,monkeypatch):
    key=next(k for k in AT_KEYS if k.collection==resource)
    extras=EXTRA[resource]
    md=metadata(resource)
    md["parameters"].extend(dict(name=c,long_name=c,description=e.description,unit=e.unit) for c,e in extras.items())
    md["parameters"].append(dict(name="zeitx_flag",unit="code"))
    adapter=GeoSphereCalendarAdapter(metadata_loader=lambda **kwargs:md)
    adapter.metadata(key)
    idx=pd.date_range("2024-01-01",periods=3,freq="10min" if "10min" in resource else "h",tz="UTC")
    vals={c:[1000.,1001.,None] if c=="pred" else [1.,2.,None] for c in extras if c!="zeitx"}
    vals["zeitx"]=["0030","00:45",None];vals["zeitx_flag"]=[10,20,None]
    payload=response("00044",[x.isoformat() for x in idx],vals)
    frame=geo.parse_station_data_response(payload,"00044",tuple(vals),strict_identity=True)
    assert frame.zeitx.iloc[:2].tolist()==["0030","00:45"]
    monkeypatch.setattr(geo,"fetch_station_provider_frame",lambda **kwargs:(frame,("fixture://source",)))
    ds=load_at(adapter,key,"00044",tuple(extras),date(2024,1,1),date(2024,1,1),quality_flags=("zeitx_flag",))
    assert ds.data.attrs["r242a_extended_fixed"]
    assert ds.data.geosphere_gust_time_native.tolist()==["0030","00:45"]
    assert ds.data.sea_level_pressure_provider_reduced_pa.tolist()==[100000.,100100.]
    assert "atmospheric_station_pressure_pa" not in ds.data
    assert "wind_speed_m_s" not in ds.data
    assert ds.data.attrs[ATTR]["loaded"]==len(extras)
    clock=next(x for x in ds.data.attrs[ATTR]["fields"] if x["code"]=="zeitx")
    assert clock["status"]=="native_only" and clock["numeric"]==0 and clock["native_text"]==2
    fields,refused=science.fields(ds)
    assert set(fields)==set(extras)-{"zeitx"} and set(refused)=={"zeitx"}
    for c,f in fields.items():
        p=admission(f,project(f))
        assert {"Time series / Profile","Histogram","Duration curve","Heat map"}<=set(p.charts)
        assert "Year" in p.heatmap_dimensions()
        if f.statistic!="sum":
            assert "Total" not in p.heatmap_statistics(f.quantity,"Month","Year")
        assert science.group_for(f) in science.PAGES
        assert len(normalized_export(project(f),f))>0
        with pytest.raises(ValueError):science.exact_hourly(f)
    if "1h" in resource:
        assert fields["tsmin"].quantity=="air_temperature_0_05m_provider_reference_c"
        assert fields["tsmin"].statistic=="provider_reference_value"
    else:
        assert fields["ff"].statistic=="vector_mean"
        assert fields["tsmin"].statistic=="min"
    md["parameters"][-2]["description"]="Changed"
    with pytest.raises(ValueError,match="Unreconciled"):
        geo.supported_parameter_mapping(md,resource_id=resource)

@pytest.mark.parametrize("unit,code,description,expected",[
    ("d","tage_frost","Zahl der Frosttage",False),("","tage_ddn","Windrichtung, Anzahl der Termine",False),
    ("d","tag_tmin_0_erster","Tag des ersten Frosts",True),("","tag_tb10_max","Tag des Maximums",True),
    ("code","dd32_i","Windrichtung",True),("hhmm","zeitx","Zeitpunkt",True)])
def test_date_count_code_distinction(unit,code,description,expected):
    assert is_native_token(code,unit,description)==expected

def test_daily_native_clock_and_scalar_preserved(monkeypatch):
    md=meta()
    md["parameters"].extend([
        {"name":"zeitx","unit":"hhmm","description":"Zeitpunkt der maximalen Windgeschwindigkeit"},
        {"name":"sicht_i","unit":"m","description":"Sichtweite zum Beobachtungstermin I","long_name":"Sichtweite I"}])
    adapter=GeoSphereCalendarAdapter(calendar_metadata_loader=lambda **kwargs:md)
    key=next(k for k in AT_KEYS if k.resolution.value=="daily");adapter.metadata(key)
    monkeypatch.setattr(geo,"_bounded_get_json",lambda *a,**k:response("105",["2024-01-01T00:00Z","2024-01-02T00:00Z"],{"zeitx":["0030","0125"],"sicht_i":[1000,2000]}))
    ds=load_at(adapter,key,"105",("zeitx","sicht_i"),date(2024,1,1),date(2024,1,2))
    assert ds.data.zeitx.tolist()==["0030","0125"]
    fields,refused=science.fields(ds)
    assert "zeitx" in refused
    f=fields["sicht_i"];assert f.quantity=="geosphere_native_daily_sicht_i"
    assert f.unit=="m" and f.values.tolist()==[1000.,2000.]
    assert "Histogram" in admission(f,project(f)).charts

def test_ground_depths_native_and_dynamic():
    idx=pd.date_range("2024-01-01",periods=2,freq="MS",tz="UTC")
    raw=pd.DataFrame({"tb110_mittel":[4.,5.],"tb2_mittel":[2.,3.],"bet0":[8.,9.],"tb5_min":[-1.,-2.]},index=idx)
    raw.attrs.update(canonical_native_resolution="monthly",geosphere_parameter_metadata={
        "tb110_mittel":dict(unit="°C",description="Erdbodentemperatur in 110 cm Tiefe, Monats-Mittelwert aller Stundenwerte"),
        "tb2_mittel":dict(unit="°C",description="Erdbodentemperatur in 2 cm Tiefe, Monats-Mittelwert aller Stundenwerte")},
        r235_provider_binding={"fields":[{"native_id":c,"output_column":c} for c in raw]})
    f=native_monthly_ground_frame(SimpleNamespace(data=raw,climate_id="geosphere:fixture"))
    assert measured_ground_depths(f.columns)==(("ground_temperature_0_02m_c",.02),("ground_temperature_1_10m_c",1.1))
    g=measured_monthly_ground(f)
    assert sorted(g.depth_m.unique())==[.02,1.1]
    assert g.temperature_c.tolist()==[2.,3.,4.,5.]
    assert "bet0" not in f
