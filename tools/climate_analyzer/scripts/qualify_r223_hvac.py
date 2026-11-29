"""E7-Q: controlled multi-month source, shared scientific results and actual exports."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
from dataclasses import replace
import numpy as np
import pandas as pd
from qualify_r223_report import normalized
from qualify_r223_wind_nv import physical as base_physical
from epw_climate_analyzer import p3_comfort as p
from epw_climate_analyzer.p66_catalogue import Diagram,HVAC,TEMP,HUM,SHADE
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,tr
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n import hvac,passive,adaptive,design,screening
from epw_climate_analyzer.i18n.temperature import period_label,metric_label
from epw_climate_analyzer.hvac_findings import DESIGN_RANKINGS,conditioning_monthly_figure,economizer_stages,economizer_stages_figure,design_day_result,design_tail_result,design_window_result
from epw_climate_analyzer.residual_findings import passive_matrix_figure,passive_annual_result
from epw_climate_analyzer.p3_adaptive_chart import adaptive_source_table,adaptive_result,STRICT_MODE,RESEARCH_MODE
from epw_climate_analyzer.degree_metrics import degree_metric_table,degree_result
from epw_climate_analyzer.threshold_sensitivity import SPECS,figure
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

def physical(fig):
    raw=json.loads(fig.to_json())
    traces=[{k:t[k] for k in ("x","y","z","customdata","marker","line","colorscale","zmin","zmax","fill","fillcolor","connectgaps","opacity","legendrank") if k in t} for t in raw["data"]]
    return {"traces":traces,"shapes":raw["layout"].get("shapes",[])}

def fixture():
    idx=pd.date_range("2024-01-15",periods=24*56,freq="h")
    h=idx.hour.to_numpy();day=np.arange(len(idx))//24
    t=np.repeat([5.,16.,22.,34.,27.,18.,10.],8*24)+5*np.sin(np.pi*(h-6)/12)
    w=6+3*np.cos(day/7)+2*np.sin(h/24*2*np.pi)
    light=np.maximum(0,np.sin(np.pi*(h-6)/12))
    df=pd.DataFrame({p.T:t,p.W:w,p.SV:.85,"moist_air_enthalpy_kj_kg":1.006*t+w*(2.501+.00186*t),"relative_humidity_pct":50.,"wind_speed_m_s":2.,"global_horizontal_radiation_wh_m2":600*light,"water_vapour_partial_pressure_pa":1100.,"month_index":idx.month,"month_name":idx.strftime("%b"),"hour_of_day":h},index=idx)
    # Exact canonical vapour-pressure column, including controlled missing values.
    from epw_climate_analyzer.threshold_sensitivity import VP
    df[VP]=1100.
    df.iloc[72,df.columns.get_loc(p.W)]=np.nan
    df.iloc[73,df.columns.get_loc("moist_air_enthalpy_kj_kg")]=np.nan
    df.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.)
    return df

def labels(out):
    options={}
    groups=[(hvac,["Passive strategy summary","Economizer availability","Design-day candidates","Ventilation load proxy","Adaptive comfort","Threshold sensitivity","Climatic screening stages","Eligible hours by period","Monthly grouped energies","Monthly stacked contributions","Load duration curves"]),
            (passive,["Annual totals","Monthly strategy matrix"]),
            (adaptive,[STRICT_MODE,RESEARCH_MODE]),
            (design,["Daily ranking","Statistical design conditions and sequences","Statistical design conditions","Critical multiday sequences","Upper (cooling / moisture)","Lower (heating)",*DESIGN_RANKINGS]),
            (screening,[SPECS[k].title for k in ("neutral","economizer")]+["Hours [h]","Share of valid hours [%]","Change from reference [h]"])]
    for loc in SUPPORTED_LOCALES:
        options[loc]={v:module.shown(v,loc) for module,values in groups for v in values}
        options[loc].update({v:period_label(v,loc) for v in ("Daily","Weekly","Monthly","Seasonal","Annual")})
        options[loc].update({v:metric_label(v,loc) for v in ("Degree-hours","Degree-days")})
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(options,ensure_ascii=False),encoding="utf-8")

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    df=fixture();cases=[]
    params=dict(airflow=1000.,heat=20.,cool=26.,w_low=4.,w_high=9.)
    q=p.ventilation_loads(df,**params)
    cases.append((Diagram("hvac_energy",HVAC,"Ventilation conditioning loads","vent_load"),lambda loc:hvac.conditioning_display(conditioning_monthly_figure(df,q),df,q,loc,**params)))
    cases.append((Diagram("hvac_economizer",HVAC,"Economizer","economizer_stages"),lambda loc:hvac.economizer_display(economizer_stages_figure(economizer_stages(df)),df,loc)))
    cases.append((Diagram("passive",HVAC,"Monthly passive strategy hours","passive"),lambda loc:passive_matrix_figure(df,locale=loc)))
    cases.append((Diagram("passive_annual",HVAC,"Passive annual","passive_annual"),lambda loc:passive_annual_result(df,locale=loc)[:2]))
    for extra in (False,True):
        cases.append((Diagram("adaptive-"+str(extra),HVAC,"Adaptive","adaptive",args=("research_extrapolation",) if extra else ()),lambda loc,extra=extra:adaptive_result(adaptive_source_table(df),locale=loc,extrapolate=extra)))
    from epw_climate_analyzer import p4_extremes as ex
    for rank,c in DESIGN_RANKINGS.items():
        cases.append((Diagram("rank-"+rank,HVAC,rank,"design_day",c,"",(rank,)),lambda loc,rank=rank:design_day_result(df,rank,locale=loc)[:2]))
    for c in (ex.T,ex.W,ex.H):
        for upper in (True,False):
            cases.append((Diagram("tail-"+c+str(upper),HVAC,"Design tail","design_tail",c,"",(upper,)),lambda loc,c=c,upper=upper:design_tail_result(df,c,upper=upper,locale=loc)[:2]))
            cases.append((Diagram("window-"+c+str(upper),HVAC,"Critical windows","critical_windows",c,"",(upper,)),lambda loc,c=c,upper=upper:design_window_result(df,c,upper=upper,locale=loc)[:2]))
    for metric in ("Degree-hours","Degree-days"):
        for period in ("Daily","Weekly","Monthly","Seasonal","Annual"):
            table=degree_metric_table(df,metric=metric,aggregation=period,heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=26.,cooling_limit_c=26.,require_complete_days=True)
            cases.append((Diagram(metric+"-"+period,TEMP,metric+" · "+period,"degree",p.T,table.attrs["unit"],(metric,period)),lambda loc,table=table:degree_result(df,table,locale=loc)))
    for kind in ("neutral","economizer","solar","surface"):
        spec=SPECS[kind];chapter={"surface":HUM,"solar":SHADE}.get(kind,HVAC)
        cases.append((Diagram(kind,chapter,spec.title,"threshold_sensitivity",args=(kind,)),lambda loc,kind=kind,spec=spec:figure(df,kind,np.linspace(*spec.x_range,21),np.linspace(*spec.y_range,21),locale=loc)))
    reference={};english={};results=[];standards=0;exports=0;shared=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"source":"E7 controlled 56-day hourly screening fixture"}
        expected={};selected=[];items=[];cache={};website={}
        for d,builder in cases:
            fig,note=make_figure(d,df,context,cache=cache);apply_explorer_display(fig)
            other,on=builder(locale);apply_explorer_display(other)
            assert physical(other)==physical(fig) and on==note,(locale,d.id,"website–Atlas")
            shared+=1;website[d.id]=(other,on)
            if locale=="en":reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"locale arrays")
                assert note!=english[d.id],(locale,d.id,"locale interpretation")
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":d.chapter,"capture locale":locale},note))
            results.append({"locale":locale,"id":d.id,"result":"PASS"})
            selected.append(replace(d,title=fig.layout.title.text))
            expected[d.id]=(fig.layout.title.text,note)
            print("PASS E7 "+locale+":"+d.id,flush=True)
        for id,route in (("hvac_energy","hvac_energy"),("hvac_economizer","hvac_economizer"),("degree","Degree-days-Monthly"),("hvac_design_hot","tail-"+ex.T+"True"),("hvac_design_cold","tail-"+ex.T+"False"),("hvac_critical","window-"+ex.T+"True")):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            other,on=website[route]
            assert physical(fig)==physical(other) and note==on,(locale,id,"Standard Report")
            items.append(snapshot(fig,{"source":context["source"],"page":HVAC,"capture locale":locale},note));standards+=1
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E7 standard","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf_report(items,"Climate Analyzer — E7 standard","A4","Portrait"))
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        body=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E7 HVAC Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E7 HVAC Atlas",per_page=1)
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
    print(f"PASS {len(results)} E7 configurations, {standards} Standard Report cases, {shared} shared builders, {exports} actual PDF/HTML cases",flush=True)
if __name__=="__main__":
    q=argparse.ArgumentParser();q.add_argument("--out",type=Path);q.add_argument("--labels",type=Path);a=q.parse_args()
    if a.labels:labels(a.labels)
    else:main(a.out)
