"""E6-Q: controlled physical UTCI/MRT source; exact shared-route and real export evidence."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from qualify_r223_report import normalized
from qualify_r223_wind_nv import physical as base_physical
from epw_climate_analyzer import p3_comfort as p
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.p66_catalogue import Diagram,OTC
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.utci import display,sensitivity_display
from epw_climate_analyzer.utci_findings import paired_monthly_figure,paired_delta_figure,paired_threshold_figure,mrt_monthly_figure,utci_sensitivity_inputs
from epw_climate_analyzer.utci_presentation import stress_heatmap,duration_figure,add_stress_bands
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content
def physical(fig):
    # Include the categorical palette and numeric stress-band geometry as well
    # as canonical trace arrays. Presentation-only legend text is excluded.
    rows=base_physical(fig)
    raw=json.loads(fig.to_json())
    for row,t in zip(rows,raw["data"]):
        for k in ("colorscale","zmin","zmax","zauto","zsmooth"):
            if k in t:row[k]=t[k]
    return {"traces":rows,"shapes":raw["layout"].get("shapes",[])}
def fixture(source):
    raw=parse_epw(source).data
    df=raw.loc[(raw.index.month.isin([1,6,7,12]))&(raw.index.day<=7)].copy()
    h=df.index.hour.to_numpy(float);m=df.index.month.to_numpy();light=np.maximum(0,np.sin(np.pi*(h-6)/12))
    df[p.T]=np.where(np.isin(m,[6,7]),29.,9.)+6*np.sin(np.pi*(h-6)/12)
    df[p.RH]=50.;df[p.V]=2.
    df[p.GHI]=600*light;df[p.DHI]=100*light;df[p.DNI]=650*light
    df[p.LW]=350.;df[p.ZEN]=np.where(light>0,45.,105.)
    df.iloc[0,df.columns.get_loc(p.V)]=0.
    df.iloc[1,df.columns.get_loc(p.RH)]=np.nan
    df.attrs["canonical_native_interval_minutes"]=60
    return df
def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    df=fixture(source);cases=[]
    uniform,umrt=p.utci_frame(df);paired,mrt=p.utci_frame(df,model="Open-sky screening")
    assert uniform.iloc[:2].isna().all().all() and paired.iloc[:2].isna().all().all()
    common=paired.dropna();assert len(common)>0
    assert (mrt["Open sun"]>=mrt["Direct-beam shade"]).all()
    for c in [*uniform,*paired]:
        values=uniform if c in uniform else paired
        for view in ("heatmap","stress","duration"):
            def builder(locale,c=c,view=view,values=values):
                v=values[c]
                if view=="heatmap":
                    g=p.annual_hour_grid(df,v);f=stress_heatmap(g.columns,g.index,g,title="UTCI · "+c,x_label="Date",y_label="Hour of day")
                elif view=="duration":f=duration_figure(v.to_frame(),1.,"UTCI duration curve")
                else:
                    tab=p.utci_class_hours(df,v)
                    assert np.isclose(tab.sum().sum(),v.notna().sum())
                    f=go.Figure()
                    for name,color in zip(p.CLASSES,p.COLORS):f.add_bar(x=tab.index,y=tab[name],name=name,marker_color=color)
                    f.update_layout(title="Monthly thermal-stress duration",barmode="stack",yaxis_title="Hours")
                return display(f,df,values,view,locale,exposure=c)
            cases.append((Diagram(c+":"+view,OTC,"UTCI · "+c+" · "+view,"utci",p.T,"°C",(c,view)),builder))
    for k in ("utci_pair","utci_pair_delta","utci_pair_stress","utci_pair_mrt"):
        def builder(locale,k=k):
            if k=="utci_pair":f=add_stress_bands(paired_monthly_figure(df,common),common.resample("MS").mean())
            elif k=="utci_pair_delta":f=paired_delta_figure(df,common)
            elif k=="utci_pair_stress":f=paired_threshold_figure(df,common)
            else:f=mrt_monthly_figure(mrt.where(paired.notna().all(axis=1)))
            return display(f,df,paired,k,locale)
        title={"utci_pair":"UTCI · paired sun versus shade","utci_pair_delta":"UTCI · monthly direct-beam shading benefit","utci_pair_stress":"UTCI · paired heat-stress exposure","utci_pair_mrt":"Mean radiant temperature · sun and shade"}[k]
        cases.append((Diagram(k,OTC,title,k),builder))
    for axis in ("Temperature–wind","Temperature–radiant offset","Wind–radiant offset"):
        def builder(locale,axis=axis):
            x,y,args,xl,yl=utci_sensitivity_inputs(axis)
            return sensitivity_display(stress_heatmap(x,y,p.utci_values(*args),title="Controlled UTCI sensitivity",x_label=xl,y_label=yl),axis,locale)
        cases.append((Diagram(axis,OTC,"Controlled UTCI sensitivity · "+axis,"utci_sensitivity",args=(axis,)),builder))
    assert len(cases)==16
    reference={};english={};results=[];standards=0;exports=0;shared=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"source":"Graz timestamps; controlled radiation and weather states"}
        expected={};selected=[];items=[];cache={};website={}
        for d,builder in cases:
            fig,note=make_figure(d,df,context,cache=cache);apply_explorer_display(fig)
            other,on=builder(locale);apply_explorer_display(other)
            assert physical(other)==physical(fig) and on==note,(locale,d.id,"website–Atlas")
            assert json.loads(fig.to_json())["layout"].get("shapes",[])==json.loads(other.to_json())["layout"].get("shapes",[]),(locale,d.id,"stress bands")
            shared+=1;website[d.id]=(other,on)
            if locale=="en":reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"locale arrays")
                assert note!=english[d.id] and fig.layout.meta["ige_i18n_interpretation_locale"]==locale
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":OTC,"capture locale":locale},note))
            results.append({"locale":locale,"id":d.id,"result":"PASS"})
            selected.append(replace(d,title=fig.layout.title.text))
            expected[d.id]=(fig.layout.title.text,note)
            print("PASS E6 "+locale+":"+d.id,flush=True)
        for id,route in (("utci","Uniform radiant offset:stress"),("utci_shading","utci_pair_delta")):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            other,on=website[route]
            assert physical(fig)==physical(other) and note==on,(locale,id,"Standard Report")
            items.append(snapshot(fig,{"source":context["source"],"page":OTC,"capture locale":locale},note));standards+=1
        # Capture website-only paired duration and all-exposure duration as actual reports.
        for view,values in (("utci_pair_duration",common),("duration",paired)):
            f,note=display(duration_figure(values,1.,"Paired exposure duration curves"),df,paired,view,locale)
            apply_explorer_display(f)
            items.append(snapshot(f,{"source":context["source"],"page":OTC,"capture locale":locale},note))
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E6 standard","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf_report(items,"Climate Analyzer — E6 standard","A4","Portrait"))
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        body=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E6 UTCI Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E6 UTCI Atlas",per_page=1)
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
        exports+=len(expected)+len(items)
        (out/"summary.json").write_text(json.dumps({"cases":results,"standard_parity":standards,"shared_parity":shared,"actual_pdf_html_cases":exports},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(results)} UTCI configurations, {standards} standard parity, {shared} shared builder parity, {exports} actual PDF/HTML cases",flush=True)
if __name__=="__main__":
    q=argparse.ArgumentParser();q.add_argument("--out",type=Path,required=True);q.add_argument("--source",type=Path,required=True);a=q.parse_args();main(a.out,a.source)
