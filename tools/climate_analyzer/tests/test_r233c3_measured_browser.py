"""R2.33C3 candidate shared catalogue and source activation contracts."""
import pandas as pd
import pytest
from epw_climate_analyzer import meteoswiss_ui as ui
from epw_climate_analyzer.measured_catalogue import build_measured_catalogue, resolve_measured_station
from epw_climate_analyzer.meteoswiss_networks import NETWORKS, item_assets
from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary

def fixture(network="smn",station="BER"):
    n=NETWORKS[network]
    row=dict(station_id=station,name="Fixture",latitude=46.99,longitude=7.46,elevation_m=500,region="BE",
        native_resolutions=("y",))
    code="tre200y0" if network=="smn" else "ths200y0"
    desc="Air temperature; annual mean" if network=="smn" else "homogeneous annual mean"
    dictionary=pd.DataFrame([(code,"y","°C",desc)],columns=["parameter","granularity","unit","description"])
    audit=reconcile_dictionary(dictionary) if network=="smn" else ui.dictionary_audit(network,dictionary)
    inventory=pd.DataFrame([(station,code,"01.01.1900","31.12.2024")],
        columns=["station_abbr","parameter_shortname","data_since","data_till"])
    filename=f"{n.slug}_{station.lower()}_y.csv"
    href=f"https://data.geo.admin.ch/{n.collection}/{station.lower()}/{filename}"
    assets,_=item_assets(n,{"id":station.lower(),"collection":n.collection,"assets":{filename:{"href":href}}})
    return dict(network=network,catalogue=pd.DataFrame([row]),audit=audit,inventory=inventory,
                assets={station:assets},metadata_sha256={"parameters":"fixture"}),code

def test_independent_catalogue_and_exact_network_routing():
    assert len(ui.provider_specs())==6
    def load(key):
        if key in ("smn","nbcn"):return fixture(key)[0]
        raise ValueError("Unavailable fixture")
    cats,bundles,errors=ui.browser_catalogues(loader=load)
    assert len(cats)==2 and len(errors)==4
    catalog=build_measured_catalogue(cats,providers=ui.provider_specs())
    assert len(catalog)==2 and len(set(catalog.station_group_id))==2
    for key in ("smn","nbcn"):
        route,native=resolve_measured_station(catalog,"meteoswiss:"+key+":BER",providers=ui.provider_specs())
        assert (route,native)==("meteoswiss:"+key,"BER")
    with pytest.raises(ValueError):
        resolve_measured_station(catalog,"BER",providers=ui.provider_specs())

def test_native_dataset_selected_source_values_and_provenance():
    b,code=fixture()
    calls=[]
    def fetch(url):
        calls.append(url)
        return f"station_abbr;reference_timestamp;{code};other\\nBER;01.01.2023 00:00;8;12\\nBER;01.01.2024 00:00;9;14\\n".replace("\\n","\n").encode()
    ds=ui.load_dataset(b,"BER","y","2023-01-01","2024-12-31",[code],fetch=fetch)
    assert len(calls)==1 and list(ds.data)==[code]
    assert ds.data[code].tolist()==[8,9]
    assert ds.data.attrs["r233c3_native_only"] and not ds.data.attrs["measurement_bounds_known"]
    assert ds.data.attrs["diagnostics"][0]["normalized_nonmissing"]==2
    assert ds.temporal.interval_semantics=="unknown"
    assert ds.location.station_id=="BER" and ds.provenance.provider_station_id=="BER"
    assert ds.data.attrs["archive_manifest"][0]["sha256"]
    assert ds.data.attrs["capabilities"]["hourly_temperature_profile"]["eligible_inputs"] is False
    assert ds.data.attrs["capabilities"]["temperature_statistics"]["eligible_inputs"] is True
    with pytest.raises(ValueError,match="Invalid committed"):
        ui.load_dataset(b,"BER","h","2023-01-01","2024-12-31",[code],fetch=fetch)
    with pytest.raises(ValueError,match="Invalid committed"):
        ui.load_dataset(b,"BER","y","2023-01-01","2024-12-31",["unknown"],fetch=fetch)
    with pytest.raises(ValueError,match="not uniquely"):
        ui.load_dataset(b,"LUG","y","2023-01-01","2024-12-31",[code],fetch=fetch)
