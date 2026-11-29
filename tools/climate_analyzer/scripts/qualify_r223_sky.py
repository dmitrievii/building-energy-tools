"""E4: controlled optional sky/light/sunshine fields on actual Graz timestamps.
Exact numerical display invariance and shared report/Atlas narratives."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.io as pio
from qualify_r223_report import normalized
from qualify_r223_wind_nv import physical
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.sky_findings import TOTAL,OPAQUE,SUN,GLOBAL,DIRECT,DIFFUSE,illuminance_availability_figure,sky_light_table
from epw_climate_analyzer.sky_analysis_views import daylight_analysis,relative_analysis,sunshine_analysis,conditions_analysis,threshold_analysis,joint_analysis,scatter_analysis
from epw_climate_analyzer.residual_findings import extensive_total_figure,PERIODS
from epw_climate_analyzer.cumulative_resources import extensive_profile
from epw_climate_analyzer.p66_catalogue import Diagram,SKY,LABELS,UNITS
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.sky import SKY_COLUMNS
from epw_climate_analyzer.aggregations import heatmap_default_statistic
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def fixture(source):
    epw=parse_epw(source);raw=epw.data
    # Keep actual calendar timestamps and radiation, and provide controlled
    # complete-day source duration and optional measured illuminance fields.
    df=raw.loc[(raw.index.month.isin([1,6,7,12]))&(raw.index.day<=7)].copy()
    i=np.arange(len(df));h=df.index.hour.to_numpy(float)
    cover=(i//24+df.index.month.to_numpy()+h.astype(int))%11
    light=np.maximum(0.,np.sin(np.pi*(h-6)/12.))
    df[TOTAL]=cover.astype(float);df[OPAQUE]=np.maximum(0.,cover-2).astype(float)
    df[GLOBAL]=np.round(60000*light*(1-cover/15))
    df[DIRECT]=np.round(45000*light*(1-cover/12))
    df[DIFFUSE]=np.round(15000*light)
    df[SUN]=np.where((h>=7)&(h<=16),np.round((1-cover/12)*3600),0.)
    # One explicit exact threshold and one missing observation.
    df.iloc[0,df.columns.get_loc(GLOBAL)]=10000.
    df.iloc[1,df.columns.get_loc(GLOBAL)]=np.nan
    return df, float(epw.location.latitude)

def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    df,lat=fixture(source);cases=[]
    def add(id,k,builder,c="",u="",a=()):
        cases.append((Diagram(id,SKY,id,k,c,u,a),builder))
    for view in ("Daily series","Monthly daylight and sunshine","Sunrise–sunset envelope"):
        add("daylight:"+view,"daylight",lambda l,v=view:daylight_analysis(df,lat,v,l),a=(view,))
    add("ratio","relative_sunshine",lambda l:relative_analysis(df,lat,l))
    add("sunshine-map","sunshine",lambda l:sunshine_analysis(df,l))
    for c in (TOTAL,OPAQUE):
        add("condition:"+c,"sky_conditions",lambda l,c=c:conditions_analysis(df,c,l),c,"h")
    for mode,c in (("Clear sky cover <= 2",TOTAL),("Overcast sky cover >= 8",TOTAL),("Illuminance > 10000 lux",GLOBAL)):
        for period in ("Monthly","Weekly","Daily","Seasonal"):
            add("threshold:"+mode+":"+period,"sky_threshold",lambda l,m=mode,p=period:threshold_analysis(df,m,p,l),c,"h",(mode,period))
    add("joint","sky_joint",lambda l:joint_analysis(df,3000.,l),a=(3000.,))
    add("scatter","sky_scatter",lambda l:scatter_analysis(df,l))
    for c in (GLOBAL,DIRECT,DIFFUSE):
        for period in PERIODS:
            for pct in (False,True):
                add(f"lux:{c}:{period}:{pct}","illumination",lambda l,c=c,p=period,pct=pct:illuminance_availability_figure(df,c,threshold_lux=10000.,aggregation=p,percentage=pct,locale=l),c,"%" if pct else "h",(period,10000.,pct))
    add("lux-300","illumination",lambda l:illuminance_availability_figure(df,GLOBAL,threshold_lux=300.,aggregation="Monthly",locale=l),GLOBAL,"h",("Monthly",))
    for period in PERIODS:
        add("sun-total:"+period,"total",lambda l,p=period:extensive_total_figure(df,SUN,p,locale=l),SUN,"h",(period,))
    add("sun-cumulative","cumulative_resource",lambda l:extensive_profile(df,SUN,locale=l),SUN,"h")
    assert len(cases)==58,len(cases)
    explorer=[]
    for c in sorted(SKY_COLUMNS):
        for k,a in [("native",()),("profile",("Monthly",)),("percentile",("Monthly",)),("time_series",("Monthly","Total" if c==SUN else "Mean")),("heatmap",("month","Hour of day",heatmap_default_statistic(c))),("duration",("all",False,"hours")),("histogram",("all",)),("box",("all",)),("violin",("all",)),("diurnal",("Overlay","mean","P05–P95")),("occurrence",("Hours","Mean")),("occurrence",("Percentage","Mean")),("occurrence",("Days","Mean")),("ridgeline",("Monthly","all")),("ridgeline",("Seasonal","all"))]:
            id=f"explorer:{c}:{k}:{a}"
            explorer.append(Diagram(id,SKY,LABELS[c]+" · "+k,k,c,UNITS[c],a))
    assert len(explorer)==90
    ids={"daylight:Sunrise–sunset envelope","daylight:Monthly daylight and sunshine","ratio","sunshine-map","condition:"+OPAQUE,"joint","scatter",f"lux:{GLOBAL}:Monthly:False",f"lux:{GLOBAL}:Monthly:True","sun-total:Monthly","sun-cumulative"}
    english={};reference={};results=[];standards=0;exports=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"latitude":lat,"duration quantile percentages":(),"source":"Graz timestamps; controlled optional sky/light/sunshine fields"}
        expected={};selected=[];items=[];std={};cache={}
        for d,builder in cases:
            fig,note=builder(locale);apply_explorer_display(fig)
            atlas,an=make_figure(d,df,context,cache=cache);apply_explorer_display(atlas)
            assert note==an,(locale,d.id,"Website/Atlas narrative")
            assert physical(fig)==physical(atlas),(locale,d.id,"Website/Atlas arrays")
            if locale=="en":reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"locale arrays")
                assert note!=english[d.id],(locale,d.id,"English fallback")
                assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":SKY,"capture locale":locale},note))
            std[d.id]=(fig,note)
            if d.id in ids:
                selected.append(replace(d,title=fig.layout.title.text))
                expected[d.id]=(fig.layout.title.text,note)
            results.append({"locale":locale,"id":d.id,"kind":"shared","result":"PASS"})
            print("PASS E4 "+locale+":"+d.id,flush=True)
        for d in explorer:
            fig,note=make_figure(d,df,context,cache=cache);apply_explorer_display(fig)
            if locale=="en":reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"Explorer locale arrays")
                assert note!=english[d.id],(locale,d.id,"Explorer English fallback")
                assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":SKY,"capture locale":locale},note))
            results.append({"locale":locale,"id":d.id,"kind":"explorer","result":"PASS"})
            if d.kind=="histogram" and d.column in (TOTAL,GLOBAL):
                selected.append(replace(d,title=fig.layout.title.text))
                expected[d.id]=(fig.layout.title.text,note)
            print("PASS E4 "+locale+":"+d.id,flush=True)
        for id,reference_id in (("daylight","daylight:Sunrise–sunset envelope"),("sky_cover","condition:"+TOTAL),("exterior_light",f"lux:{GLOBAL}:Monthly:False"),("sunshine_ratio","ratio")):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            old,old_note=std[reference_id]
            assert note==old_note and physical(fig)==physical(old),(locale,id,"standard parity")
            items.append(snapshot(fig,{"source":context["source"],"page":SKY,"capture locale":locale},note));standards+=1
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E4 standard","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        pdf=pdf_report(items,"Climate Analyzer — E4 standard","A4","Portrait")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        body=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E4 Sky Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E4 Sky Atlas",per_page=1)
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
        (out/"summary.json").write_text(json.dumps({"cases":results,"standard_parity":standards,"actual_pdf_html_cases":exports},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(results)} Sky configurations, {standards} standard parity, {exports} actual PDF/HTML cases",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--source",type=Path,required=True);a=p.parse_args();main(a.out,a.source)
