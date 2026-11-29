"""E3E: actual EPW, conservation, exact display invariance, Atlas and PDF/HTML evidence."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
from itertools import product
import numpy as np
import pandas as pd
import plotly.io as pio
from qualify_r223_report import normalized
from qualify_r223_wind_nv import physical
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.solar import add_solar_position,orientation_tilt_matrix
from epw_climate_analyzer.sky_distribution import cumulative_sky,sky_figure
from epw_climate_analyzer.solar_analysis_views import sky_analysis,facade_temperature_analysis,tilt_analysis,cooling_analysis,scatter_analysis
from epw_climate_analyzer.residual_findings import extensive_total_figure,eligibility_figure,PERIODS
from epw_climate_analyzer.cumulative_resources import extensive_profile
from epw_climate_analyzer.p6_dashboard import design_ledgers
from epw_climate_analyzer.p66_catalogue import Diagram,SOL,SHADE,N,G,D
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def contract(fig):
    raw=json.loads(pio.to_json(fig))
    rows=physical(fig)
    for row,t in zip(rows,raw["data"]):
        for k in ("i","j","k","intensity","cmin","cmax","visible","mode","showlegend","connectgaps","coloraxis"):
            if k in t:row[k]=t[k]
    # Scene titles and tick labels are presentation; camera/drag behavior is invariant.
    scene=raw["layout"].get("scene",{})
    return rows,{k:scene[k] for k in ("camera","dragmode","aspectmode") if k in scene}

def conservation(table,df,q,model):
    z=pd.to_numeric(df.solar_apparent_zenith_deg,errors="coerce").to_numpy(float)
    a=pd.to_numeric(df.solar_azimuth_deg,errors="coerce").to_numpy(float)
    n=pd.to_numeric(df[N],errors="coerce").to_numpy(float)
    d=pd.to_numeric(df[D],errors="coerce").to_numpy(float)
    valid=np.isfinite(z)&np.isfinite(a)&(z>=0)&(z<90)&(a>=0)&(a<=360)
    if q in ("Direct","Total") or model!="Isotropic":valid&=np.isfinite(n)&(n>=0)
    if q in ("Diffuse","Total"):valid&=np.isfinite(d)&(d>=0)
    direct=(n[valid]*np.cos(np.deg2rad(z[valid]))).sum()/1000 if q in ("Direct","Total") else 0.
    diffuse=d[valid].sum()/1000 if q in ("Diffuse","Total") else 0.
    np.testing.assert_allclose(table.direct_kwh_m2.sum(),direct,rtol=1e-12,atol=1e-10)
    np.testing.assert_allclose(table.diffuse_kwh_m2.sum(),diffuse,rtol=1e-12,atol=1e-10)
    np.testing.assert_allclose(table.total_kwh_m2,table.direct_kwh_m2+table.diffuse_kwh_m2,rtol=0,atol=0)
    assert table.attrs["valid_intervals"]==int(valid.sum())
    assert (table[["direct_kwh_m2","diffuse_kwh_m2","total_kwh_m2"]]>=0).all().all()

def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    epw=parse_epw(source);raw=add_solar_position(epw.data,epw.location)
    # Two distinct observed months, with partial coverage preserved.
    df=raw.loc[(raw.index.month.isin([6,7]))&(raw.index.day<=7)].copy()
    ledger=design_ledgers(df)[0];matrix=orientation_tilt_matrix(df)
    cases=[];sky={}
    for mf,q in product((1,2),("Direct","Diffuse","Total")):
        for model in (("Isotropic",) if q=="Direct" else ("Isotropic","Perez 1993 (research)")):
            table=cumulative_sky(df,mf=mf,quantity=q,model=model)
            conservation(table,df,q,model)
            sky[(mf,q,model)]=table
            for style in ("2D hemisphere","3D dome"):
                key=f"sky:{mf}:{q}:{style}:{model}"
                d=Diagram(key,SOL,key,"sky_patches",args=(q,mf,style,model))
                cases.append((d,lambda l,t=table,q=q,style=style,m=model:sky_analysis(t,q,style,m,locale=l)))
    for c in (G,D,N):
        for period in PERIODS:
            key=f"total:{c}:{period}";d=Diagram(key,SOL,key,"total",c,"kWh/m²",(period,))
            cases.append((d,lambda l,c=c,p=period:extensive_total_figure(df,c,p,locale=l)))
        key=f"cumulative:{c}";d=Diagram(key,SOL,key,"cumulative_resource",c,"kWh/m²")
        cases.append((d,lambda l,c=c:extensive_profile(df,c,locale=l)))
    for period,view in [(p,"total") for p in PERIODS]+[(p,"map") for p in ("day","week","month")]:
        key=f"shade:{view}:{period}"
        d=Diagram(key,SHADE,key,"eligibility_"+view,G,"h" if view=="total" else "0/1",("shade",period))
        cases.append((d,lambda l,p=period,v=view:eligibility_figure(df,"shade",p,view=v,ledger=ledger,locale=l)))
    key="facade-temperature";d=Diagram(key,SOL,key,"facade_temperature",args=(18.,26.))
    cases.append((d,lambda l:facade_temperature_analysis(df,locale=l)[:2]))
    for style in ("Heat map","Orientation sensitivity curves"):
        key=f"tilt:{style}";d=Diagram(key,SOL,key,"tilt",args=(style,))
        cases.append((d,lambda l,s=style:tilt_analysis(df,matrix,s,l)))
    for period in ("Monthly","Weekly","Daily","Seasonal"):
        key=f"cooling:{period}";d=Diagram(key,SOL,key,"solar_cooling",args=(period,))
        cases.append((d,lambda l,p=period:cooling_analysis(df,p,locale=l)))
    cases.append((Diagram("scatter",SOL,"scatter","solar_scatter"),lambda l:scatter_analysis(df,l)))
    assert len(cases)==54,len(cases)
    exports={f"sky:1:Total:2D hemisphere:Isotropic",f"sky:2:Total:3D dome:Perez 1993 (research)",
             f"total:{G}:Monthly",f"cumulative:{N}","shade:total:Monthly","shade:map:month",
             "facade-temperature","tilt:Heat map","cooling:Monthly","scatter"}
    english={};reference={};results=[];standard_count=0;export_count=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"guide pressure Pa":94000.,"source":"Graz EPW — two partial summer months"}
        cache={};expected={};selected=[];items=[];std_parity={}
        for d,builder in cases:
            fig,note=builder(locale);apply_explorer_display(fig)
            atlas,atlas_note=make_figure(d,df,context,cache=cache);apply_explorer_display(atlas)
            assert note==atlas_note,(locale,d.id,"Website/Atlas narrative")
            assert contract(fig)==contract(atlas),(locale,d.id,"Website/Atlas arrays")
            if locale=="en":
                reference[d.id]=contract(fig);english[d.id]=note
            else:
                assert reference[d.id]==contract(fig),(locale,d.id,"Locale arrays")
                assert note!=english[d.id],(locale,d.id,"English fallback")
                assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":d.chapter,"capture locale":locale},note))
            if d.kind=="sky_patches":
                q,mf,style,model=d.args
                assert contract(fig)==contract(sky_figure(sky[mf,q,model],q,style)),(locale,d.id,"original sky geometry")
            if d.id in exports:
                from dataclasses import replace
                selected.append(replace(d,title=fig.layout.title.text))
                expected[d.id]=(fig.layout.title.text,note)
            if d.id in ("facade-temperature","shade:total:Monthly"):std_parity[d.id]=(fig,note)
            results.append({"locale":locale,"id":d.id,"scientific_arrays":"PASS","atlas":"PASS"})
            print("PASS E3E "+locale+":"+d.id,flush=True)
        for id,reference_id in (("solar_exposure","facade-temperature"),("shade","shade:total:Monthly")):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            old,old_note=std_parity[reference_id]
            assert note==old_note and contract(fig)==contract(old),(locale,id,"standard parity")
            items.append(snapshot(fig,{"source":context["source"],"page":entry[1],"capture locale":locale},note))
            standard_count+=1
        # The standard GHI and facade report are the existing shared
        # monthly and orientation charts, not new period-accumulation semantics.
        for id in ("ghi","facade"):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            if locale!="en":assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale
            items.append(snapshot(fig,{"source":context["source"],"page":entry[1],"capture locale":locale},note))
        # Custom scenario, missing temperature classification and source-albedo scenario.
        sample=df.copy();sample.loc[sample.index[::7],"dry_bulb_temperature_c"]=np.nan
        custom,_,table=facade_temperature_analysis(sample,cold=15.,hot=28.,albedo=.35,locale=locale)
        np.testing.assert_allclose(table[["cold_kwh_m2","intermediate_kwh_m2","hot_kwh_m2","unknown_temperature_kwh_m2"]].sum(axis=1),table.total_kwh_m2,rtol=1e-12,atol=1e-10)
        assert table.unknown_temperature_kwh_m2.gt(0).any()
        assert contract(custom)==contract(facade_temperature_analysis(sample,cold=15.,hot=28.,albedo=.35,locale="en")[0])
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E3E standard","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        pdf=pdf_report(items,"Climate Analyzer — E3E standard","A4","Portrait")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        body=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E3E Solar Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E3E Solar Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        target=out/(locale+"-atlas.pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-atlas.txt"))],check=True)
        fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
        (out/(locale+"-atlas-fonts.txt")).write_text(fonts,encoding="utf-8")
        if locale!="en":assert "DejaVuSans" in fonts
        body=normalized((out/(locale+"-atlas.txt")).read_text(encoding="utf-8"))
        for key,(title,note) in expected.items():
            assert normalized(title) in body,(locale,key,"PDF title")
            assert normalized(note) in body,(locale,key,"PDF interpretation")
        export_count+=len(expected)+len(items)
        (out/"summary.json").write_text(json.dumps({"cases":results,"standard_parity":standard_count,"actual_pdf_html_cases":export_count,"sky_conservation":len(sky)},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(results)} residual Solar cases, {standard_count} standard parity, {export_count} actual PDF/HTML cases, {len(sky)} sky conservation cases",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--source",type=Path,required=True);a=p.parse_args();main(a.out,a.source)
