import io
from zipfile import ZipFile
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from epw_climate_analyzer import meteogram_virtual as v,native_export_stream as stream,universal_overlay as u
from epw_climate_analyzer.chronological_lod import View
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.exporting import dataframe_to_csv_bytes
from epw_climate_analyzer.measured_memory import AdmissionError

def fixture(n=10000,width=6):
    idx=pd.date_range("2020-01-01",periods=n,freq="h",tz="UTC")
    specs=[];fields={}
    for i in range(width):
        y=np.round(np.sin(np.arange(n)*.037+i)*15,5);y[i::157]=np.nan
        f=Field(str(i),"dry_bulb_temperature_c","°C","mean","hourly","native",pd.Series(y,index=idx))
        fields[str(i)]=f;specs.append(OverlaySeries("T"+str(i),"native:"+str(i),"°C","Native"))
    return specs,fields

def test_independent_page_build_and_full_window(monkeypatch):
    specs,fields=fixture()
    monkeypatch.setenv("IGE_R247D_METEOGRAM","1")
    assert v.supports(specs,fields,"Multi-panel meteogram")
    view=v.common_view(specs,fields)
    original=v.panel;calls=[]
    def witness(spec,field,view,ordinal,**kw):
        calls.append(ordinal);return original(spec,field,view,ordinal,**kw)
    monkeypatch.setattr(v,"panel",witness)
    panels=list(v.iter_panels(specs,fields,view,v.Page(3,2,6)))
    assert calls==[5,6]
    assert [i for i,f in panels]==[4,5]
    assert all(f.layout.meta["r247d_panel"]["mode"]=="extrema" for _,f in panels)
    assert all(tuple(f.layout.xaxis.range)==(view.start,view.end) for _,f in panels)
    detail=View(view.start,view.start+pd.Timedelta(days=1),400)
    for i,f in v.iter_panels(specs,fields,detail,v.Page(1,1,6)):
        assert f.layout.meta["r247d_panel"]["mode"]=="exact"
        expected=fields[str(i)].values.loc[lambda x:(x.index>=detail.start)&(x.index<detail.end)]
        assert [pd.Timestamp(t) for t in f.data[0].x if t is not None]==list(expected.index)
    monkeypatch.delenv("IGE_R247D_METEOGRAM",raising=False)
    assert v.supports(specs,fields,"Multi-panel meteogram")
    monkeypatch.setenv("IGE_R247D_METEOGRAM","0")
    assert not v.supports(specs,fields,"Multi-panel meteogram")
    with pytest.raises(ValueError):v.Page(1,3,6)

def test_circular_and_categorical_never_reduced():
    specs,fields=fixture()
    f=fields["0"]
    direction=replace(f,quantity="wind_direction_deg",unit="°",statistic="direction")
    s=replace(specs[0],unit="°")
    full=v.common_view([s],{"0":direction})
    fig=v.panel(s,direction,full,1)
    assert fig.layout.meta["r247d_panel"]["status"]=="DETAIL_REQUIRED" and len(fig.data)==0
    detail=View(full.start,full.start+pd.Timedelta(hours=48),400)
    fig=v.panel(s,direction,detail,1)
    assert fig.data[0].mode=="markers" and fig.layout.meta["r247d_panel"]["mode"]=="exact"
    cat=replace(f,quantity="weather_code",unit="code",statistic="category",
                values=pd.Series(["clear","snow",None,"rain"]*2500,index=f.values.index,dtype="string"))
    s=replace(specs[0],unit="code")
    fig=v.panel(s,cat,detail,1)
    assert fig.layout.yaxis.type=="category" and fig.data[0].mode=="markers"
    assert fig.layout.meta["r247d_panel"]["retained_rows"]==48

@pytest.mark.parametrize("chunk",[1,7,128,32768])
def test_csv_and_zip_exact_canonical_bytes(chunk,monkeypatch):
    specs,fields=fixture(257,3)
    # Quotes, commas, missing category values and Unicode must survive.
    f=fields["2"]
    fields["2"]=replace(f,quantity="weather_code",unit="code",statistic="category",
        values=pd.Series((["rain, snow",'quoted "code"',None,"晴"]*65)[:257],index=f.values.index,dtype="string"))
    specs[2]=replace(specs[2],unit="code",label='Weather, "observed"')
    expected=dataframe_to_csv_bytes(u.exact_native_export(specs,fields))
    actual=b"".join(stream.iter_csv(specs,fields,chunk_rows=chunk))
    assert actual==expected
    assert stream.prepare(specs,fields,compressed=False)==expected
    with ZipFile(io.BytesIO(stream.prepare(specs,fields,compressed=True))) as z:
        assert z.namelist()==["filtered_native.csv"]
        assert z.read("filtered_native.csv")==expected and z.testzip() is None

def test_size_limit_refuses_without_partial_delivery(monkeypatch):
    specs,fields=fixture(257,2)
    monkeypatch.setattr(stream,"MAX_CSV_BYTES",100)
    with pytest.raises(AdmissionError):stream.prepare(specs,fields,compressed=False)
    monkeypatch.setattr(stream,"MAX_ZIP_BYTES",100)
    with pytest.raises(AdmissionError):stream.prepare(specs,fields,compressed=True)

def test_mixed_zone_retains_legacy_route():
    specs,fields=fixture(257,2)
    f=fields["1"]
    fields["1"]=replace(f,values=f.values.tz_convert("Europe/Zurich"))
    assert not v.native_specs(specs,fields)
    with pytest.raises(ValueError):stream.prepare(specs,fields,compressed=True)
