"""E8-Q: shared shading science, physical conservation and actual Unicode exports."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
from dataclasses import replace
import numpy as np
import pandas as pd
from qualify_r223_report import normalized
from epw_climate_analyzer.solar import add_solar_position_for_site
from epw_climate_analyzer.solar_shading import shading_ledger,_shading_components,DEVICES,TOTAL_DEVICE
from epw_climate_analyzer.shading_calendar import shading_frame,calendar_result,profiles_result,shading_statistics,OCCURRENCE
from epw_climate_analyzer.shading_temporal import AREA,ENERGY,REDUCTION,temporal_shading_tables,rose_result
from epw_climate_analyzer.shading_findings import monthly_shading_result,orientation_shading_result,shading_mask_interpretation
from epw_climate_analyzer.shading_sketch import window_shading_sketch
from epw_climate_analyzer.architectural_shading import window_geometry_3d,comparison_figure,comparison_energy
from epw_climate_analyzer.sun_path_views import sunpath_figure
from epw_climate_analyzer.threshold_sensitivity import SPECS,figure,shading_geometry_figure
from epw_climate_analyzer.residual_findings import eligibility_figure
from epw_climate_analyzer.p66_catalogue import Diagram,SHADE,GEOMETRY
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n import shading_geometry as geo,shading_temporal as temporal,screening,sunpath
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def physical(fig):
    raw=json.loads(fig.to_json())
    return {"traces":[{k:t[k] for k in ("x","y","z","r","theta","i","j","k","customdata","marker","line","colorscale","zmin","zmax","fill","fillcolor","connectgaps","legendgroup","width") if k in t} for t in raw["data"]],"shapes":raw["layout"].get("shapes",[])}

def fixture():
    # Four complete observed days in each of four seasons, including missing temperature and radiation.
    idx=pd.DatetimeIndex(np.concatenate([pd.date_range(f"2024-{m:02d}-15",periods=96,freq="h").to_numpy() for m in (1,4,7,10)]))
    h=idx.hour.to_numpy()
    temp=np.array([5. if m==1 else 32. if m==7 else 20. for m in idx.month])+4*np.sin(np.pi*(h-6)/12)
    df=add_solar_position_for_site(pd.DataFrame({"dry_bulb_temperature_c":temp,"relative_humidity_pct":50.,"wind_speed_m_s":2.,"hour_of_day":h,"month_index":idx.month},index=idx),latitude=48.2,longitude=16.4,elevation_m=200)
    cosine=np.maximum(0,np.cos(np.deg2rad(df.solar_apparent_zenith_deg.to_numpy())))
    df["direct_normal_radiation_wh_m2"]=650.*(cosine>0)
    df["diffuse_horizontal_radiation_wh_m2"]=100.*(cosine>0)
    df["global_horizontal_radiation_wh_m2"]=650*cosine+df["diffuse_horizontal_radiation_wh_m2"]
    df.iloc[12,df.columns.get_loc("dry_bulb_temperature_c")]=np.nan
    df.iloc[36,df.columns.get_loc("direct_normal_radiation_wh_m2")]=np.nan
    df.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.)
    return df

def labels(out):
    groups=[(geo,["Irradiation reduction","Façade orientation comparison","Geometry sensitivity","Seasonal and hourly shading","Geometric shading mask","Climatic threshold sensitivity","Interactive 3D","Plan and elevation"]),
            (temporal,[AREA,OCCURRENCE,ENERGY,REDUCTION,"Heat map","Monthly hourly profiles","Monthly rose","Day","Week","Month","All devices",*DEVICES]),
            (screening,["Hours [h]","Share of valid hours [%]","Change from reference [h]"])]
    result={}
    for loc in SUPPORTED_LOCALES:
        result[loc]={v:m.shown(v,loc) for m,vs in groups for v in vs}
        result[loc].update({v:sunpath.label(v,loc) for v in ("2D sun-path diagram","Technical sun-path diagram","Solar benefit / risk","None")})
        result[loc].update({k:geo.quantity_label(k,loc) for k in ("remaining","intercepted","total_percent","direct_percent")})
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")

def conservation(df):
    checks=[]
    for az in (0.,45.,90.,135.,180.,225.,270.,315.):
        for depths in ((0.,0.,0.),(.6,0.,0.),(.7,.3,.9),(2.,2.,2.)):
            g=dict(GEOMETRY,facade=az,overhang=depths[0],left_fin=depths[1],right_fin=depths[2])
            a,c,_=_shading_components(df.solar_azimuth_deg,90-df.solar_apparent_zenith_deg,**g)
            assert np.nanmin(a)>=0 and np.nanmax(a)<=1
            np.testing.assert_allclose(c.sum(axis=-1),a,atol=2e-15,rtol=0,equal_nan=True)
            L=shading_ledger(df,**g)
            valid=L[["Unshaded total","Shaded total (direct-only)","Intercepted direct"]].notna().all(axis=1)
            assert valid.any()
            np.testing.assert_allclose(L.loc[valid,"Shaded total (direct-only)"]+L.loc[valid,"Intercepted direct"],L.loc[valid,"Unshaded total"],atol=1e-10,rtol=1e-13)
            np.testing.assert_allclose(L.loc[valid,[d+" intercepted direct" for d in DEVICES]].sum(axis=1),L.loc[valid,"Intercepted direct"],atol=1e-10,rtol=1e-13)
            assert (L.loc[valid,"Intercepted direct"]>=0).all()
            assert (L.loc[valid,"Intercepted direct"]<=L.loc[valid,"Unshaded direct"]+1e-10).all()
            if max(depths)==0:assert (L.loc[valid,"Intercepted direct"]==0).all()
            checks.append({"azimuth":az,"depths":depths,"valid":int(valid.sum()),"max_area_residual":float(np.nanmax(np.abs(c.sum(axis=-1)-a)))})
    return checks

def main(out):
    out.mkdir(parents=True,exist_ok=True);df=fixture();checks=conservation(df)
    (out/"conservation.json").write_text(json.dumps(checks,indent=2))
    cases=[]
    def add(key,kind,builder,args=()):
        cases.append((Diagram(key,SHADE,key,kind,args=args),builder))
    add("geometry","shading_mask",lambda loc:(window_shading_sketch(locale=loc,**GEOMETRY),shading_mask_interpretation(GEOMETRY,locale=loc)),("Geometry",))
    add("irradiation","shading_irradiation",lambda loc:monthly_shading_result(df,geometry=GEOMETRY,locale=loc)[:2])
    add("orientation","shading_orientation",lambda loc:orientation_shading_result(df,geometry=GEOMETRY,locale=loc)[:2])
    add("geometry-sensitivity","shading_geometry_sensitivity",lambda loc:shading_geometry_figure(df,np.linspace(0,2,11),np.linspace(0,2,11),geometry=GEOMETRY,quantity="remaining",locale=loc))
    for style,inv in (("2D",False),("2D",True),("Technical",False)):
        add("mask-"+style+"-"+str(inv),"shading_sunpath",lambda loc,style=style,inv=inv:sunpath_figure(df,style,inverted=inv,shading_geometry=GEOMETRY,locale=loc),(style,inv))
    for metric in (AREA,OCCURRENCE,ENERGY,REDUCTION):
        frame=shading_frame(df,geometry=GEOMETRY,metric=metric)
        for period in ("day","week","month"):
            stat=shading_statistics(frame,metric,period,"Hour of day")[0]
            add(metric+"-"+period,"shading_calendar",lambda loc,frame=frame,metric=metric,period=period,stat=stat:calendar_result(frame,metric,period,"Hour of day",stat,locale=loc)[:2],(metric,period,"Hour of day",stat,TOTAL_DEVICE))
        if metric in (AREA,OCCURRENCE):
            add(metric+"-profiles","shading_profiles",lambda loc,frame=frame,metric=metric:profiles_result(frame,metric,sorted(set(df.index.month)),locale=loc)[:2],(metric,))
        if metric!=OCCURRENCE:
            monthly,_=temporal_shading_tables(df,geometry=GEOMETRY,metric=metric)
            add(metric+"-rose","shading_temporal",lambda loc,monthly=monthly,metric=metric:rose_result(monthly,metric,year=2024,locale=loc)[:2],(metric,"Monthly rose",2024,TOTAL_DEVICE))
    spec=SPECS["solar"]
    add("climatic-sensitivity","threshold_sensitivity",lambda loc:figure(df,"solar",np.linspace(*spec.x_range,21),np.linspace(*spec.y_range,21),locale=loc),("solar",))
    add("screen-total","eligibility_total",lambda loc:eligibility_figure(df,"shade","Monthly",locale=loc),("shade","Monthly"))
    add("screen-map","eligibility_map",lambda loc:eligibility_figure(df,"shade","month",view="map",locale=loc),("shade","month"))
    refs={};english={};results=[];standards=exports=extra=0
    for loc in SUPPORTED_LOCALES:
        context={"ige_locale":loc,"source":"E8 controlled seasonal shading fixture"}
        selected=[];expected={};items=[];website={};cache={}
        for d,builder in cases:
            fig,note=make_figure(d,df,context,cache=cache);apply_explorer_display(fig)
            direct,other=builder(loc);apply_explorer_display(direct)
            assert physical(direct)==physical(fig) and other==note,(loc,d.id,"website–Atlas")
            website[d.id]=(fig,note)
            if loc=="en":refs[d.id]=physical(fig);english[d.id]=note
            else:
                assert refs[d.id]==physical(fig),(loc,d.id,"cross-locale arrays")
                assert note!=english[d.id],(loc,d.id,"localized interpretation")
            assert validate_snapshot_content(snapshot(fig,{**context,"page":SHADE,"capture locale":loc},note))
            selected.append(replace(d,title=fig.layout.title.text));expected[d.id]=(fig.layout.title.text,note)
            results.append({"locale":loc,"id":d.id,"status":"PASS"})
            print("PASS E8 "+loc+":"+d.id,flush=True)
        for entry_id,route in (("shading_energy","irradiation"),("shading_orientation","orientation"),("shading_sunpath","mask-2D-False"),("shade","screen-total")):
            entry=next(e for e in CATALOG if e[0]==entry_id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            f,n=website[route]
            assert physical(fig)==physical(f) and note==n,(loc,entry_id,"Standard Report")
            items.append(snapshot(fig,{**context,"page":SHADE,"capture locale":loc},note));standards+=1
        g=dict(GEOMETRY,left_fin=.2,right_fin=.8)
        alternatives=[("No shading",dict(g,overhang=0.,left_fin=0.,right_fin=0.)),("Current geometry",g),("Selected candidate",dict(g,left_fin=.4,right_fin=.4))]
        energy=comparison_energy(df,alternatives,albedo=None)
        assert energy is not None and energy[0][0]==0.
        np.testing.assert_allclose([sum(v) for v in energy],sum(energy[0]),atol=1e-10)
        previews=[("preview3d",window_geometry_3d(locale=loc,**g),shading_mask_interpretation(g,locale=loc)),
                  ("comparison",comparison_figure(alternatives,205.,45.,energy=energy,locale=loc),geo.comparison_note(pd.Timestamp("2024-07-15 12:00"),"Selected period",loc))]
        for key,f,note in previews:
            if loc=="en":refs[key]=physical(f)
            else:assert refs[key]==physical(f),(loc,key)
            items.append(snapshot(f,{**context,"page":SHADE,"capture locale":loc},note));extra+=1
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E8 standard and geometry","A4","Portrait").decode("utf-8")
        (out/(loc+"-standard.html")).write_text(html,encoding="utf-8")
        target=out/(loc+"-standard.pdf");target.write_bytes(pdf_report(items,"Climate Analyzer — E8 standard and geometry","A4","Portrait"))
        subprocess.run(["pdftotext","-raw",str(target),str(out/(loc+"-standard.txt"))],check=True)
        body=normalized((out/(loc+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        for mode,ext in ((PDF_MODES[2],"zip"),("Single PDF","pdf")):
            data,manifest,meta=generate_atlas(selected,df,context,mode=mode,title="Climate Analyzer — E8 shading Atlas",per_page=1)
            assert all(m["status"]=="generated" for m in manifest),manifest
            assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
            target=out/(loc+"-atlas."+ext);target.write_bytes(data)
            if ext=="zip":
                with zipfile.ZipFile(io.BytesIO(data)) as z:body="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
                for key,(title,note) in expected.items():
                    assert escape(title) in body and escape(note) in body,(loc,key,"HTML")
            else:
                subprocess.run(["pdftotext","-raw",str(target),str(out/(loc+"-atlas.txt"))],check=True)
                fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
                (out/(loc+"-atlas-fonts.txt")).write_text(fonts,encoding="utf-8")
                if loc!="en":assert "DejaVuSans" in fonts
                body=normalized((out/(loc+"-atlas.txt")).read_text(encoding="utf-8"))
                for key,(title,note) in expected.items():
                    assert normalized(title) in body and normalized(note) in body,(loc,key,"PDF")
        exports+=len(selected)+len(items)
        (out/"summary.json").write_text(json.dumps({"cases":results,"shared_parity":len(results),"standard_parity":standards,"extra_geometry":extra,"conservation_cases":len(checks),"actual_pdf_html_cases":exports},ensure_ascii=False,indent=2))
    print(f"PASS {len(results)} E8 shared configurations, {standards} Standard Report cases, {extra} geometry captures, {len(checks)} conservation cases, {exports} actual PDF/HTML cases",flush=True)
if __name__=="__main__":
    q=argparse.ArgumentParser();q.add_argument("--out",type=Path);q.add_argument("--labels",type=Path);a=q.parse_args()
    if a.labels:labels(a.labels)
    else:main(a.out)
