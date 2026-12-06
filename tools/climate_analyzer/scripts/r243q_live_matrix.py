"""R2.43Q representative live observations at all five provider cadences.

The verified metadata seed is reused; values come from the production live
loaders. A successful catalogue lookup alone is not a pass. Each cell needs
two observed quantities, original-label conservation and four locales, using
the same science, filter and figure/export functions as the application.
"""
from datetime import date
from pathlib import Path
from io import BytesIO
import json
import re
import sys
import traceback
import numpy as np
import pandas as pd
from epw_climate_analyzer import measured_startup as store
from epw_climate_analyzer import measured_integration as at
from epw_climate_analyzer import dwd_universal_ui as de
from epw_climate_analyzer import meteoswiss_ui as ch
from epw_climate_analyzer import measured_science as science
from epw_climate_analyzer import universal_overlay as overlay
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.measured_variable_table import field_row,localized_names
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.canonical_analysis_menu import reference_groups,DOMAINS,mode_label,heading
from epw_climate_analyzer.i18n import tr
from epw_climate_analyzer.i18n.locale import set_locale,SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.public_surface import overlay_display,shown
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation
from epw_climate_analyzer.exporting import dataframe_to_csv_bytes
from epw_climate_analyzer.temporal_filtering import filter_datetime_range

RES=("10min","hourly","daily","monthly","annual")
DATES={
    "10min":(date(2024,6,1),date(2024,6,3)),
    "hourly":(date(2024,6,1),date(2024,6,3)),
    "daily":(date(2024,6,1),date(2024,6,30)),
    "monthly":(date(2024,1,1),date(2024,12,31)),
    "annual":(date(2020,1,1),date(2024,12,31)),
}
CODES={
    "geosphere":dict(zip(RES,[("tl","rf"),("tl","rf"),("tl_mittel","rf_mittel"),
        ("tl_mittel","rf_mittel"),("tl_mittel","rf_mittel")])),
    "dwd":dict(zip(RES,[("air_temperature:TT_10","air_temperature:RF_10"),
        ("air_temperature:TT_TU","air_temperature:RF_TU"),("TMK","UPM"),
        ("MO_TT","MO_RR"),("JA_TT","JA_RR")])),
    "meteoswiss":dict(zip(RES,[("tre200s0","ure200s0"),("tre200h0","ure200h0"),
        ("tre200d0","ure200d0"),("tre200m0","ure200m0"),("tre200y0","ure200y0")])),
}
STATIONS={"geosphere":("105","112","139"),"dwd":("00044","00403","01048"),
          "meteoswiss":("BER","ZUE","GVE")}

def write(path,payload):
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2,default=str),encoding="utf-8")

def source_loader(provider):
    seed=store.read_index(store.seed_path())
    key="meteoswiss:smn" if provider=="meteoswiss" else provider
    _,_,aa,dd,bundles,_=store.restore_selected(seed,key)
    def load(res,sid,codes):
        first,last=DATES[res]
        if provider=="geosphere":
            collection=next(k for k in at.AT_KEYS if k.resolution.value==res)
            return at.load_at(aa,collection,sid,codes,first,last)
        if provider=="dwd":
            collection=next(k for k in de.COLLECTIONS if k.resolution.value==res)
            return de.load_dataset(dd,collection,sid,codes,first,last)
        return ch.load_dataset(bundles[key],sid,"thdmy"[RES.index(res)],first,last,codes)
    return seed["id"],load

def assert_values(actual,expected):
    np.testing.assert_allclose(np.asarray(actual,dtype=float),np.asarray(expected,dtype=float),
        rtol=0,atol=1e-10,equal_nan=True)

def plain(text):
    return re.sub(r"</?b>","",str(text),flags=re.I).strip()

def qualify(ds,provider,res,codes,out):
    original=ds.data.copy(deep=True)
    fields,rejected=science.fields(ds)
    by_code={f.code:(k,f) for k,f in fields.items()}
    assert all(c in by_code for c in codes), (codes,rejected,list(by_code))
    selected={by_code[c][0]:by_code[c][1] for c in codes}
    assert len(selected)==2
    assert overlay.reference_resolution(ds,selected)==res
    expected_raw={}
    for code,(key,f) in ((c,by_code[c]) for c in codes):
        assert f.resolution==res and f.values.count()>=2
        rawcol=code if code in original else f.quantity
        assert rawcol in original,(code,rawcol)
        expected=original[rawcol]
        assert f.values.index.equals(expected.index)
        # These representative quantities use the same physical units in
        # the bound dataset and Field. No inferred conversion is needed.
        assert_values(f.values,expected)
        projected=project(f)
        assert projected.index.equals(f.values.index)
        assert "canonical_native_interval_minutes" not in projected.attrs
        policy=admission(f,projected)
        assert "Time series / Profile" in policy.charts
        if res in ("daily","monthly","annual"):
            assert policy.periods==("Native",)
            assert "Hour of day" not in policy.heatmap_dimensions()
        if res=="annual":assert "Heat map" not in policy.charts
        group=science.group_for(f)
        assert group in DOMAINS and f in reference_groups(group,{key:f})[DOMAINS[group].explorer].values()
        receipt=pd.read_csv(BytesIO(normalized_export(projected,f)))
        assert receipt.columns.tolist()==["reference_label",f.quantity]
        assert pd.DatetimeIndex(pd.to_datetime(receipt.reference_label,utc=True)).equals(f.values.index)
        assert_values(receipt[f.quantity],expected)
        expected_raw[code]={"column":rawcol,"unit":f.unit,"quantity":f.quantity,
            "statistic":f.statistic,"records":len(f.values),"valid":int(f.values.count()),
            "charts":list(policy.charts),"periods":list(policy.periods)}
    empty=pd.DataFrame(index=pd.DatetimeIndex([],tz=ds.data.index.tz))
    anchor=overlay.filter_anchor(empty,selected,{},res)
    assert anchor.attrs["r237_reference_resolution"]==res
    # Exercise the actual global range operator. The two endpoints are
    # admitted observation labels, not the originally requested empty edges.
    labels=filter_datetime_range(anchor,start=anchor.index.min(),end=anchor.index.max()).index
    empty,filtered=overlay.restrict(empty,selected,labels)
    assert set(filtered)==set(selected)
    locales={}
    for locale in SUPPORTED_LOCALES:
        state={};set_locale(state,locale)
        refs=overlay.reference_specs(ds,filtered,locale)
        specs=[]
        for key,f in filtered.items():
            label,identity,unit,field=refs["native:"+str(key)]
            names=localized_names(field_row(ds,field))
            assert names and len(names)==4
            assert names[SUPPORTED_LOCALES.index(locale)] in label
            assert unit==f.unit and field.code==f.code and f.code in label
            assert heading(science.group_for(f),locale)
            assert mode_label(science.group_for(f),DOMAINS[science.group_for(f)].explorer,locale)
            specs.append(OverlaySeries(label,identity,unit,"Native"))
        modes={}
        for display in ("Overlaid axes","Multi-panel meteogram"):
            fig,tables=overlay.build(empty,specs,filtered,display)
            overlay_display(fig,state)
            apply_chart_presentation(fig,ChartPresentationSettings())
            apply_explorer_display(fig)
            title_key="public.overlay_title" if display=="Overlaid axes" else "public.meteogram_title"
            assert plain(fig.layout.title.text)==tr(title_key,locale=locale),(locale,fig.layout.title.text)
            assert fig.layout.meta["ige_overlay_contract"]=="R243C-reference-overlay-v1"
            assert len(fig.data)==len(filtered)==2
            exported=overlay.export_table(tables)
            payload=dataframe_to_csv_bytes(exported)
            decoded=pd.read_csv(BytesIO(payload))
            assert len(decoded)==sum(len(f.values) for f in filtered.values())
            assert set(decoded.time_kind)=={"reference_label"}
            assert set(decoded.resolution)=={res}
            for trace,f in zip(fig.data,filtered.values()):
                assert trace.meta["source_code"]==f.code and trace.meta["unit"]==f.unit
                assert not trace.connectgaps
                points=[(x,y) for x,y in zip(trace.x,trace.y) if x is not None]
                assert pd.DatetimeIndex([x for x,y in points]).equals(f.values.index)
                assert_values([y for x,y in points],f.values)
                rows=decoded.loc[decoded.source_code==f.code]
                assert pd.DatetimeIndex(pd.to_datetime(rows.timestamp,utc=True)).equals(f.values.index)
                assert_values(rows.value,f.values)
                assert set(rows.unit)=={f.unit} and set(rows.aggregation)=={f.statistic}
                assert set(rows.variable)=={f.quantity}
                assert f.code in trace.name
            modes[display]={"title":plain(fig.layout.title.text),"rows":len(decoded),
                "trace_count":len(fig.data),"source_ids":[t.meta["source_code"] for t in fig.data]}
            stem=locale+"-"+("overlay" if display=="Overlaid axes" else "meteogram")
            (out/(stem+".csv")).write_bytes(payload)
        locales[locale]=modes
    pd.testing.assert_frame_equal(ds.data,original,check_exact=True)
    return {"station":ds.location.station_id,"source_reference":ds.provenance.source_reference,
        "requested":list(map(str,DATES[res])),"fields":expected_raw,"locales":locales,
        "status":"PASS","observed_range":[str(labels.min()),str(labels.max())]}

def run(provider):
    out=Path("artifacts/r243q-live")/provider;out.mkdir(parents=True,exist_ok=True)
    report={"provider":provider,"cells":{},"status":"RUNNING"}
    try:
        seed,load=source_loader(provider);report["seed_generation"]=seed
        for res in RES:
            codes=CODES[provider][res];attempts=[]
            cell=out/res;cell.mkdir(exist_ok=True)
            result=None
            for sid in STATIONS[provider]:
                try:
                    ds=load(res,sid,codes)
                    # Retry only acquisition/coverage, never a failed scientific
                    # or presentation assertion with another favorable station.
                    fs,_=science.fields(ds)
                    if any(not any(f.code==c and f.values.count()>=2 for f in fs.values()) for c in codes):
                        raise ValueError("Representative variables unavailable")
                except Exception as exc:
                    attempts.append({"station":sid,"acquisition_error":str(exc)});continue
                try:
                    result=qualify(ds,provider,res,codes,cell)
                except Exception as exc:
                    result={"status":"FAIL","station":sid,"qualification_error":str(exc),"traceback":traceback.format_exc()}
                break
            if result is None:result={"status":"FAIL","reason":"No observed representative pair in bounded candidate set"}
            result["attempts"]=attempts;report["cells"][res]=result
            write(out/"report.json",report)
            print("R243Q LIVE",provider,res,result["status"],json.dumps(result,ensure_ascii=False,default=str)[:3000],flush=True)
        report["status"]="PASS" if set(report["cells"])==set(RES) and all(c["status"]=="PASS" for c in report["cells"].values()) else "FAIL"
    except Exception as exc:
        report.update(status="FAIL",error=str(exc),traceback=traceback.format_exc())
    write(out/"report.json",report)
    return report["status"]=="PASS"

if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in CODES:raise SystemExit("Specify one provider: geosphere, dwd, meteoswiss")
    raise SystemExit(0 if run(sys.argv[1]) else 1)
