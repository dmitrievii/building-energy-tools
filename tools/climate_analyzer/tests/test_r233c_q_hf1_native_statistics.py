"""HF1 official source schemas: exact native statistics, no generic admission."""
import pandas as pd
import pytest
from epw_climate_analyzer.meteoswiss import parse_stations, parse_observations
from epw_climate_analyzer.meteoswiss_networks import NETWORKS, network_station_id, item_assets, load_network_asset
from epw_climate_analyzer.meteoswiss_native_statistics import NATIVE_REGISTRY
from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary, normalize_parameter
from epw_climate_analyzer.meteoswiss_network_science import dictionary_audit, normalize_network_parameter
from epw_climate_analyzer.meteoswiss_scientific import calendar_aggregate, capability

def meta(code,s):
    return pd.DataFrame([(code,s.resolution,s.unit,s.description)],
        columns=["parameter","granularity","unit","description"])

def test_manifest_counts_and_exact_metadata():
    assert {k:len(v) for k,v in NATIVE_REGISTRY.items()}=={
        "smn":76,"nbcn":55,"nbcn-precip":6,"nime":13,"tot":1}
    for network,specs in NATIVE_REGISTRY.items():
        for code,s in specs.items():
            f=meta(code,s)
            audit=reconcile_dictionary(f) if network=="smn" else dictionary_audit(network,f)
            assert audit[code]["status"]=="native_matched",(network,code)
            f.loc[0,"description"]="Different statistic"
            audit=reconcile_dictionary(f) if network=="smn" else dictionary_audit(network,f)
            assert audit[code]["status"]=="metadata_mismatch"

@pytest.mark.parametrize("network,code,value,expected,unit",[
    ("smn","fu3010h0",36,10,"m/s"),
    ("smn","ppz700s0",3000,3000,"gpm"),
    ("smn","wcc006s0","01","01","Code"),
    ("nbcn","ph9120mv",-2,-200,"Pa"),
    ("nbcn","rh9120mv",140,140,"%"),
    ("nime","hns000l0",33,33,"cm"),
    ("tot","rre250c0",1000,1000,"mm")])
def test_native_normalization_and_admission_boundaries(network,code,value,expected,unit):
    s=NATIVE_REGISTRY[network][code]
    f=pd.DataFrame({code:[value]},index=pd.to_datetime(["2024-01-01"],utc=True))
    f.attrs.update(provider="meteoswiss",station_id="BER",network=network,resolution=s.resolution,
        series_kind=NETWORKS[network].series_kind)
    windows={code:[(pd.Timestamp("2020-01-01",tz="UTC"),None)]}
    if network=="smn":
        out=normalize_parameter(f,code,reconcile_dictionary(meta(code,s)),windows)
    else:
        out=normalize_network_parameter(f,code,dictionary_audit(network,meta(code,s)),windows)
    assert out.value.iloc[0]==expected and out.attrs["unit"]==unit
    assert out.attrs["native_only"] and pd.isna(out.start.iloc[0])
    assert not capability("temperature_statistics",{code:out})[0]
    with pytest.raises(ValueError,match="not qualified"):
        calendar_aggregate(out,"year")

def test_actual_utc_precipitation_dictionary():
    f=pd.DataFrame([("rka150d0","D","mm","Precipitation; daily total 0 UTC - 0 UTC")],
        columns=["parameter","granularity","unit","description"])
    assert reconcile_dictionary(f)["rka150d0"]["status"]=="matched"
    assert dictionary_audit("smn-precip",f)["rka150d0"]["status"]=="matched"

def test_extended_network_station_identity():
    n=NETWORKS["smn-precip"]
    assert network_station_id(n,"AGATT")=="AGATT"
    assert network_station_id(n,"VSANZ")=="VSANZ"
    assert network_station_id(n,"BER")=="BER"
    for wrong in ("ABCD","ABCDEF","AG/TT","AG TT"):
        with pytest.raises(ValueError): network_station_id(n,wrong)
    with pytest.raises(ValueError): network_station_id(NETWORKS["smn"],"AGATT")
    name="ogd-smn-precip_agatt_d_recent.csv"
    href=f"https://data.geo.admin.ch/{n.collection}/agatt/{name}"
    a=item_assets(n,{"id":"agatt","collection":n.collection,"assets":{name:{"href":href}}})[0][0]
    f=load_network_asset(n,a,lambda _:b"station_abbr;reference_timestamp;rka150d0\nAGATT;01.01.2024 00:00;5\n")
    assert f.attrs["station_id"]=="AGATT" and f.iloc[0,0]==5
    with pytest.raises(ValueError,match="identity"):
        load_network_asset(n,a,lambda _:b"station_abbr;reference_timestamp;rka150d0\nATT;01.01.2024 00:00;5\n")


def test_foehn_code_original_csv_token():
    f=parse_observations(b"station_abbr;reference_timestamp;wcc006s0\nBER;01.01.2024 00:00;01\n","BER","t")
    assert f.wcc006s0.iloc[0]=="01"
