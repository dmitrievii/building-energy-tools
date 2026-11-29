"""E5-Q: controlled precipitation source, four-locale scientific and real export evidence."""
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
from qualify_r223_wind_nv import physical
from epw_climate_analyzer import p4_extremes as p
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.p66_catalogue import Diagram,RAIN,LABELS,UNITS
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG,standard_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.precipitation_explorer import PRECIP_COLUMNS
from epw_climate_analyzer.i18n.precipitation_events import idf_display
from epw_climate_analyzer.aggregations import heatmap_default_statistic
from epw_climate_analyzer.residual_findings import extensive_total_figure,snow_hours_figure,PERIODS
from epw_climate_analyzer.cumulative_resources import extensive_profile
from epw_climate_analyzer.extended_visualization import climate_summary_table,climate_summary_figure,climate_summary_interpretation
from epw_climate_analyzer.i18n.precipitation_final import climate_display
from epw_climate_analyzer.directional_climate import directional_table,directional_figure,directional_interpretation
from epw_climate_analyzer.i18n.precipitation_indices import directional_display
from epw_climate_analyzer.precipitation_findings import rain_day_classes,rain_day_classes_figure,rainfall_summary
from epw_climate_analyzer.i18n.precipitation import severity_display
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content

P=p.P;S=p.SNOW;D="precipitation_duration_min"
def fixture(source):
    epw=parse_epw(source);raw=epw.data
    df=raw.loc[raw.index.month.isin([1,7])].copy()
    day=df.index.day.to_numpy();h=df.index.hour.to_numpy();m=df.index.month.to_numpy()
    wet=day%6<3
    df[P]=np.where(wet & (h<6),2.,0.)
    df[D]=np.where(wet & (h<6),30.,0.)
    df[S]=np.where((m==1)&wet,8.,0.)
    df[p.T]=np.where(m==1,np.where(h<8,-3.,3.),15.+8*np.sin(np.pi*(h-6)/12))
    df["wind_speed_m_s"]=3.;df["wind_direction_deg"]=(day%16)*22.5
    # preserve unknown snow days, independent of paired rain/temperature coverage
    df.loc[(m==1)&(day==5),S]=np.nan
    df.attrs["canonical_native_interval_minutes"]=60
    return df,float(epw.location.latitude)

def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    df,lat=fixture(source);cases=[]
    def add(id,k,c="",u="",a=()):
        cases.append(Diagram(id,RAIN,id,k,c,u,a))
    for c in sorted(PRECIP_COLUMNS):
        for k,a in [("native",()),("profile",("Monthly",)),("percentile",("Monthly",)),("time_series",("Monthly","Total" if c in (P,D) else "Mean")),
            *[("heatmap",(per,"Hour of day",heatmap_default_statistic(c))) for per in ("day","week","month")],
            *[("duration",(basis,order,axis)) for basis in (("wet","all") if c==P else ("all",)) for order in (False,True) for axis in ("hours","probability")],
            *[(k,(basis,)) for k in ("histogram","box","violin") for basis in (("wet","all") if c==P else ("all",))],
            *[("diurnal",(style,centre,band)) for style in ("Overlay","Small multiples") for centre in ("mean","median") for band in ("P05–P95","Min–max","None")],
            *[("occurrence",(basis,stat)) for basis in ("Hours","Percentage","Days") for stat in (("Total","Mean","Minimum","Maximum") if basis=="Days" and c in (P,D) else ("Mean","Minimum","Maximum") if basis=="Days" else ("Mean",))],
            *[("ridgeline",(group,basis)) for group in ("Monthly","Seasonal") for basis in (("wet","all") if c==P else ("all",))]]:
            add(f"explorer:{c}:{k}:{a}",k,c,UNITS[c],a)
    for c,u in ((P,"mm"),(D,"h")):
        for period in PERIODS:add(f"total:{c}:{period}","total",c,u,(period,))
        add("cumulative:"+c,"cumulative_resource",c,u)
    for wet in (True,False):
        for style in ("timeline","intensity","duration"):add(f"spell:{wet}:{style}","wetdry",P,"mm",(wet,style))
    for window in (1,3,6,12,24,48,72,168):add(f"rolling:{window}","rolling",P,"mm",(window,))
    add("blocks","cumulative",P,"mm")
    add("directional","wind_rain",P,"mm·m/s")
    add("freeze-days","freeze_days",p.T,"days")
    add("freeze-cycles","freeze_cycles",p.T,"Sequences")
    add("snow-calendar","snow_calendar",S,"",(int(df.index.year[0]),))
    for style in ("Walter–Lieth diagram","Climograph","Temperature–precipitation loop"):add(style,"climate_summary",a=(style,))
    expected_ids={"total:"+P+":Monthly","cumulative:"+P,"spell:True:timeline","spell:False:intensity","rolling:24","blocks","directional","freeze-days","freeze-cycles","snow-calendar","Walter–Lieth diagram","Climograph","Temperature–precipitation loop"}
    # A separate complete measured-source surrogate is needed for IDF; no
    # historical claim is made for this deterministic fixture.
    idx=pd.date_range("2010-01-01","2020-01-01",freq="h",inclusive="left")
    historical=pd.DataFrame({P:np.where(idx.hour<3,1.,0.)},index=idx)
    historical.attrs["canonical_native_interval_minutes"]=60
    idf=p.empirical_idf(historical,historical_native=True)
    assert idf.year.nunique()==10
    for invalid in (False,):
        try:p.empirical_idf(historical,historical_native=invalid)
        except ValueError:pass
        else:raise AssertionError("IDF source gate")
    reference={};english={};results=[];standards=0;exports=0;shared=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"latitude":lat,"duration quantile percentages":(),"source":"Graz timestamps; controlled precipitation/snow/temperature/wind"}
        expected={};selected=[];items=[];cache={}
        for d in cases:
            fig,note=make_figure(d,df,context,cache=cache);apply_explorer_display(fig)
            if locale=="en":reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"locale physical arrays")
                assert note!=english[d.id],(locale,d.id,"English fallback")
                assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale,(locale,d.id)
            assert validate_snapshot_content(snapshot(fig,{"source":context["source"],"page":RAIN,"capture locale":locale},note))
            results.append({"locale":locale,"id":d.id,"result":"PASS"})
            if d.id in expected_ids:
                selected.append(replace(d,title=fig.layout.title.text))
                expected[d.id]=(fig.layout.title.text,note)
            if d.kind in ("total","cumulative_resource","climate_summary","wind_rain"):
                if d.kind=="total":other,on=extensive_total_figure(df,d.column,d.args[0],locale=locale)
                elif d.kind=="cumulative_resource":other,on=extensive_profile(df,d.column,locale=locale)
                elif d.kind=="climate_summary":
                    tab=climate_summary_table(df);other=climate_summary_figure(tab,d.args[0]);on=climate_summary_interpretation(tab,d.args[0])
                    if locale!="en":other,on=climate_display(other,tab,d.args[0],locale)
                else:
                    rad="Wind-driven rain exposure";tab=directional_table(df,radial=rad,colour=rad)
                    other=directional_figure(tab,rad,rad,d.title);on=directional_interpretation(tab,rad,rad)
                    if locale!="en":other,on=directional_display(other,tab,locale)
                apply_explorer_display(other)
                assert physical(other)==physical(fig) and on==note,(locale,d.id,"shared website builder parity")
                shared+=1
            print("PASS E5 "+locale+":"+d.id,flush=True)
        for id in ("rain","rain_severity","rain_wind","snow_cover","climograph","snow"):
            entry=next(e for e in CATALOG if e[0]==id)
            fig,note=standard_figure(entry,df,context);apply_explorer_display(fig)
            if id=="rain":other,on=extensive_total_figure(df,P,"Monthly",locale=locale)
            elif id=="rain_severity":
                other=rain_day_classes_figure(rain_day_classes(df));on=rainfall_summary(df)
                if locale!="en":other,on=severity_display(other,df,locale)
            elif id=="rain_wind":
                rad="Wind-driven rain exposure";tab=directional_table(df,radial=rad,colour=rad)
                other=directional_figure(tab,rad,rad,entry[2]);on=directional_interpretation(tab,rad,rad)
                if locale!="en":other,on=directional_display(other,tab,locale)
            elif id=="snow_cover":other,on=snow_hours_figure(df,"Monthly",locale=locale)
            elif id=="climograph":
                tab=climate_summary_table(df);other=climate_summary_figure(tab,"Walter–Lieth diagram");on=climate_summary_interpretation(tab,"Walter–Lieth diagram")
                if locale!="en":other,on=climate_display(other,tab,"Walter–Lieth diagram",locale)
            else:
                d=Diagram("snow-standard",RAIN,entry[2],"profile",S,"cm",("Monthly",))
                other,on=make_figure(d,df,context)
            apply_explorer_display(other)
            assert note==on and physical(fig)==physical(other),(locale,id,"standard parity")
            items.append(snapshot(fig,{"source":context["source"],"page":RAIN,"capture locale":locale},note));standards+=1
        # IDF display/export uses the already calculated annual-maxima table.
        f=go.Figure()
        for dur,g in idf.groupby("duration_h"):
            g=g.sort_values("return_period_y");f.add_scatter(x=g.return_period_y,y=g.intensity_mm_h,name=f"{dur:g} h",customdata=g.year)
        base=physical(f);f.update_layout(title="Empirical rainfall intensity–duration–frequency",xaxis_type="log",xaxis_title="Empirical return period [years]",yaxis_title="Intensity [mm/h]")
        f,note=idf_display(f,idf,locale);apply_explorer_display(f)
        assert base==physical(f)
        items.append(snapshot(f,{"source":"Controlled 10-year measured-source surrogate","page":RAIN,"capture locale":locale},note))
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E5 standard","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf_report(items,"Climate Analyzer — E5 standard","A4","Portrait"))
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        body=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in body
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E5 Precipitation Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E5 Precipitation Atlas",per_page=1)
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
    print(f"PASS {len(results)} precipitation configurations, {standards} standard parity, {shared} shared builder parity, {exports} actual PDF/HTML cases",flush=True)
if __name__=="__main__":
    q=argparse.ArgumentParser();q.add_argument("--out",type=Path,required=True);q.add_argument("--source",type=Path,required=True);a=q.parse_args();main(a.out,a.source)
