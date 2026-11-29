"""E1C5: rendered humidity reports, using production scientific builders."""
import argparse
from copy import deepcopy
from html import escape
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from qualify_r223_report import normalized
from epw_climate_analyzer.aggregations import native_interval_hours,threshold_count_by_period
from epw_climate_analyzer.calendar_heatmap_axes import apply_calendar_heatmap_axes,apply_monthly_axes
from epw_climate_analyzer.charts import psychrometric_chart,threshold_bar_chart,scatter_chart
from epw_climate_analyzer.chart_theme import semantic_color_from_text
from epw_climate_analyzer.extended_visualization import occurrence_table,occurrence_figure,W_OCCURRENCE_EDGES,RH_OCCURRENCE_EDGES
from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.humidity import psych_display,humidity_option,moisture_display,persistence_display
from epw_climate_analyzer.i18n.explorer import mark_explorer,apply_explorer_display,label,calendar_label
from epw_climate_analyzer.i18n.scientific import mark_narrative
from epw_climate_analyzer.i18n.temperature_specific import mark_specific
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
from epw_climate_analyzer.psychrometrics import add_psychrometric_properties
from epw_climate_analyzer.p3_comfort import condensation_margin,moisture_loads,monthly_totals
from epw_climate_analyzer.p3_ui import duration_ledger_figure
from epw_climate_analyzer.p4_extremes import events
from epw_climate_analyzer.p4_ui import event_timeline_figure,event_interpretation
from epw_climate_analyzer.event_severity import bubble_figure,bubble_note
from epw_climate_analyzer.relationship_findings import joint_chart
from epw_climate_analyzer.threshold_sensitivity import figure as sensitivity_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation

PSYCH_ROUTES=tuple(f"psych:{axes}:{mode}" for axes in ("T-d","i-d") for mode in ("Points","Distribution grid","Climate contour"))
ROUTES=PSYCH_ROUTES+("rh_occurrence","ratio_occurrence","threshold","cond_monthly","cond_duration","load_monthly","load_duration",
                    "persistence_timeline","persistence_intensity","joint","surface_hours","surface_percent","surface_relative")

def fixture():
    index=pd.date_range("2024-01-01",periods=240,freq="h")
    phase=np.linspace(0,8*np.pi,len(index))
    frame=pd.DataFrame({"dry_bulb_temperature_c":16+12*np.sin(phase),
        "relative_humidity_pct":np.clip(68+26*np.cos(phase*.73),10,99),
        "atmospheric_station_pressure_pa":94000.,
        "month_index":index.month,"month_name":index.strftime("%b"),"hour_of_day":index.hour},index=index)
    frame.attrs.update(native_interval_minutes=60.,canonical_native_interval_minutes=60.)
    return add_psychrometric_properties(frame,fallback_pressure_pa=94000.)

def bars(df,ledger,title,unit):
    table=monthly_totals(df,ledger)
    f=go.Figure()
    for col in table:f.add_bar(x=table.index,y=table[col],name=col,marker_color=semantic_color_from_text(col))
    f.update_layout(template="plotly_white",title=title,barmode="stack",yaxis_title=unit)
    return f

def case(df,route,locale):
    if route.startswith("psych:"):
        _,axes,mode=route.split(":")
        fig=psychrometric_chart(df,chart_type=axes,data_mode=mode,pressure_pa=94000.,
            show_comfort_zone=True,color_mode="Frequency" if mode=="Distribution grid" else "Month",
            color_metric_label="Frequency [h]" if mode=="Distribution grid" else "Month")
        note=humidity_figure_interpretation(df,fig,"psychrometric",title=f"Psychrometric · {axes} · {mode}",locale=locale)
        psych_display(fig,locale,axes,mode)
    elif route.endswith("_occurrence"):
        rh=route.startswith("rh")
        col,edges,unit,name=("relative_humidity_pct",RH_OCCURRENCE_EDGES,"%","Relative humidity") if rh else ("humidity_ratio_g_kg",W_OCCURRENCE_EDGES,"g/kg dry air","Humidity ratio")
        fig=occurrence_figure(occurrence_table(df,col,edges,basis="Hours"),unit,"Hours")
        note=generic_figure_interpretation(df,fig,"occurrence",domain="Humidity",column=col,args=("Hours","Mean"),locale=locale)
        mark_explorer(fig,locale=locale,quantity=name,chart_type="Monthly occurrence classes")
        mark_narrative(fig,locale)
    elif route=="threshold":
        mode="Relative humidity above 80%"
        counts=threshold_count_by_period(df,df.relative_humidity_pct>80.,"Monthly",label="hours")
        fig=threshold_bar_chart(counts,"Moisture threshold hours: "+mode)
        note=humidity_figure_interpretation(df,fig,"threshold",column="relative_humidity_pct",args=(80.,">"),locale=locale)
        moisture_display(fig,locale,"humidity.threshold.title",mode=humidity_option(mode,locale))
    elif route.startswith("cond_"):
        surface=12.;margin=condensation_margin(df,surface)
        note=humidity_figure_interpretation(df,None,"condensation",surface_c=surface,locale=locale)
        if route=="cond_monthly":
            fig=bars(df,pd.DataFrame({"At or below dew point":margin.le(0).astype(float).where(margin.notna())*native_interval_hours(df)}),"Condensation potential","Hours")
            moisture_display(fig,locale,"humidity.analysis.condensation")
        else:
            fig=duration_ledger_figure(df,pd.DataFrame({"Surface minus dew point":margin}),"Surface-temperature margin","K")
            moisture_display(fig,locale,"humidity.cond.margin_title")
    elif route.startswith("load_"):
        ledger=moisture_loads(df,airflow=1000.,target=9.)
        note=humidity_figure_interpretation(df,None,"moisture",airflow_m3_h=1000.,target_g_kg=9.,locale=locale)
        if route=="load_monthly":
            fig=bars(df,ledger,"Outdoor-air moisture load","kg water")
            moisture_display(fig,locale,"humidity.load.title")
        else:
            fig=duration_ledger_figure(df,ledger/native_interval_hours(df),"Outdoor-air moisture-load duration","kg water/h")
            moisture_display(fig,locale,"humidity.load.duration_title")
    elif route.startswith("persistence_"):
        s=df.relative_humidity_pct;step=pd.Timedelta(hours=1);threshold=80.
        table=events(s,threshold=threshold,above=True,minimum=1.,step=step)
        assert not table.empty
        quantity="Relative humidity [%]"
        extra=humidity_figure_interpretation(df,None,"persistence",column="relative_humidity_pct",args=(threshold,True,""),locale=locale)
        if route=="persistence_timeline":
            style="Event timeline"
            fig=event_timeline_figure(table,s,unit="hours",threshold=threshold,above=True,quantity=quantity,step=step)
        else:
            style="Duration and intensity"
            fig=bubble_figure(table,unit="hours",threshold=threshold,above=True,quantity=quantity)
        fig.update_layout(template="plotly_white")
        if locale!="en":fig,note=persistence_display(fig,table,style,quantity,threshold,True,locale,extra)
        else:
            if style=="Duration and intensity":extra+=" "+bubble_note(table,unit="hours",above=True,quantity=quantity)
            note=event_interpretation(table,unit="hours",extra_note=extra)
    elif route=="joint":
        fig,note=joint_chart(df,"dry_bulb_temperature_c","humidity_ratio_g_kg",style="density",bins=10,locale=locale)
    else:
        fig,note=sensitivity_figure(df,"surface",[5.,12.,20.],[60.,80.,100.],
            percentage=route=="surface_percent",relative=route=="surface_relative",locale=locale)
    apply_calendar_heatmap_axes(fig);apply_monthly_axes(fig);apply_explorer_display(fig)
    return fig,note

def scientific_fields(fig):
    # Physical coordinates, actual custom data, optical palette, fill, marker
    # encoding and legend group are exact. Exclude only print layout typography
    # and display text. A colorbar title/font is not scientific data.
    raw=json.loads(pio.to_json(fig))
    out=[]
    for trace in raw["data"]:
        row={k:trace[k] for k in ("type","x","y","z","customdata","legendgroup","fill","fillcolor","colorscale","zmin","zmax","zmid") if k in trace}
        for prop,keys in (("marker",("color","colorscale","cmin","cmax","symbol","size","sizemode","sizeref","opacity")),
                          ("line",("color","dash","width"))):
            if prop in trace:row[prop]={k:trace[prop][k] for k in keys if k in trace[prop]}
        out.append(row)
    return out

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    df=fixture()
    rows=[];items=[];reference={}
    for locale in SUPPORTED_LOCALES:
        for route in ROUTES:
            fig,note=case(df,route,locale)
            fields=scientific_fields(fig)
            if locale=="en":reference[route]=fields
            else:assert fields==reference[route],f"{locale}:{route} scientific fields differ"
            item=snapshot(fig,{"source":"E1 deterministic fixture","page":"Humidity and Psychrometrics","capture locale":locale},note)
            assert validate_snapshot_content(item)
            saved=pio.from_json(item["figure"])
            printed=report_figure(saved,width_pt=500,height_pt=320)
            assert validate_figure_interpretation(printed,note,require_binding=True)
            assert scientific_fields(saved)==scientific_fields(printed),f"{locale}:{route} print scientific fields differ"
            assert [t.name for t in saved.data]==[t.name for t in printed.data],f"{locale}:{route} print trace labels differ"
            for axis in ("xaxis","yaxis"):
                assert getattr(saved.layout,axis).title.text==getattr(printed.layout,axis).title.text,f"{locale}:{route} {axis} title differs"
            assert printed.layout.title.text is None
            rows.append({"locale":locale,"route":route,"title":item["title"],"interpretation":note})
            items.append(item)
            print(f"PASS humidity scientific coordinates, palette and captured labels {locale}:{route}",flush=True)
    frozen=deepcopy(items)
    html=printable_html(items,"Climate Analyzer — humidity qualification","A4","Portrait").decode("utf-8")
    (out/"humidity-report.html").write_text(html,encoding="utf-8")
    pdf=pdf_report(items,"Climate Analyzer — humidity qualification","A4","Portrait")
    target=out/"humidity-report.pdf";target.write_bytes(pdf)
    subprocess.run(["pdftotext","-raw",str(target),str(out/"humidity-report.txt")],check=True)
    fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
    (out/"pdf-fonts.txt").write_text(fonts,encoding="utf-8")
    assert "DejaVuSans" in fonts
    body=normalized((out/"humidity-report.txt").read_text(encoding="utf-8"))
    for row in rows:
        assert "<p>"+escape(row["interpretation"])+"</p>" in html
        assert escape(row["title"]) in html
        assert normalized(row["interpretation"]) in body,f"PDF narrative mismatch {row['locale']}:{row['route']}"
        assert normalized(row["title"]) in body,f"PDF title mismatch {row['locale']}:{row['route']}"
        row.update(html="PASS",pdf_text="PASS")
    assert items==frozen
    (out/"summary.json").write_text(json.dumps({"cases":rows,"snapshot_immutable":True,"pdf_bytes":len(pdf),"html_bytes":len(html.encode("utf-8"))},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"PASS {len(rows)}/{len(rows)} humidity HTML and PDF cases")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    main(parser.parse_args().output)
