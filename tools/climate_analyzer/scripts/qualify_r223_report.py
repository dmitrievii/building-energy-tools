"""D2B2-Q: actual HTML + static PDF export of mixed-locale captured figures."""
import argparse
from copy import deepcopy
from html import escape
import json
from pathlib import Path
import re
import subprocess
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
import plotly.express as px

from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,tr
from epw_climate_analyzer.i18n.temperature_specific import ground_figure,mark_specific,event_display,day_indicator_display
from epw_climate_analyzer.residual_findings import temperature_threshold_figure
from epw_climate_analyzer.ground_temperature import fit_annual_harmonic,monthly_ground_profile,profile_figure as soil_profile,measured_vs_calculated_table
from epw_climate_analyzer.extended_visualization import ground_depth_heatmap
from epw_climate_analyzer.cumulative_resources import degree_profile
from epw_climate_analyzer.charts import profile_ribbon_chart
from epw_climate_analyzer.temperature_findings import temperature_figure_interpretation
from epw_climate_analyzer.p4_extremes import temperature_events,day_indicators
from epw_climate_analyzer.p4_ui import event_timeline_figure,event_interpretation
from epw_climate_analyzer.event_severity import bubble_figure,bubble_note
from epw_climate_analyzer.chart_theme import series_color,event_color
from epw_climate_analyzer.i18n.explorer import mark_explorer,apply_explorer_display
from epw_climate_analyzer.i18n.scientific import mark_narrative
from epw_climate_analyzer.i18n.temperature import localize_degree_figure
from epw_climate_analyzer.profile_interpretation import profile_interpretation,generic_figure_interpretation
from epw_climate_analyzer.degree_metrics import degree_metric_table,degree_metric_interpretation,degree_legend_below
from epw_climate_analyzer.chart_theme import HEATING_COLOR,COOLING_COLOR
from epw_climate_analyzer.temporal_filtering import display_period_labels,time_basis
from epw_climate_analyzer.calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation


def normalized(value):
    # PDF layout necessarily inserts line breaks; compare the complete
    # narrative's character sequence after whitespace normalization only.
    return re.sub(r"\s+"," ",value).strip()


def coordinates(fig):
    raw=json.loads(pio.to_json(fig))
    return [{k:t[k] for k in ("type","x","y","z","customdata","marker","legendgroup") if k in t}
            for t in raw["data"]]


EXTRA_ROUTES=("threshold","ground","ground_heatmap","ground_measured","ground_compare",
              "ranking","cumulative","event_timeline","event_intensity","event_distribution","day_indicators","monthly_native")

def extra_fixture(route,locale,df,soil,measured,event_df):
    col="dry_bulb_temperature_c"
    if route=="threshold":
        fig,note=temperature_threshold_figure(df,"Monthly",locale=locale)
    elif route=="ground":
        fig=ground_figure(soil_profile(soil,measured),locale,"ground.title_profiles")
        note=tr("ground.note_profiles",locale=locale)
    elif route=="ground_heatmap":
        fig=ground_figure(ground_depth_heatmap(soil),locale,"ground.title_heatmap")
        note=tr("ground.note_heatmap",locale=locale)
    elif route=="ground_measured":
        plot=measured.copy()
        plot["month"]=plot.month_index.map(dict(enumerate(soil.columns,1)))
        plot["depth"]=plot.depth_m.map(lambda v:f"{v:.2f} m")
        fig=px.line(plot,x="month",y="temperature_c",color="depth",markers=True,title="Measured shallow ground temperature")
        fig.update_layout(template="plotly_white",xaxis_title="Month",yaxis_title="Ground temperature [°C]",legend_title="Sensor depth")
        ground_figure(fig,locale,"ground.mode.measured")
        note=tr("ground.note_measured",locale=locale)
    elif route=="ground_compare":
        comparison=measured_vs_calculated_table(soil,measured)
        fig=px.scatter(comparison,x="observed_c",y="calculated_c",color="depth_m",hover_data=["month"],title="Calculated vs measured ground temperature")
        lo=float(min(comparison.observed_c.min(),comparison.calculated_c.min()))
        hi=float(max(comparison.observed_c.max(),comparison.calculated_c.max()))
        fig.add_shape(type="line",x0=lo,y0=lo,x1=hi,y1=hi,line={"dash":"dash"})
        fig.update_layout(template="plotly_white",xaxis_title="Observed [°C]",yaxis_title="Calculated [°C]")
        ground_figure(fig,locale,"ground.title_compare")
        note=tr("ground.note_compare",locale=locale)
    elif route=="ranking":
        fig=profile_ribbon_chart(df,col,"Daily","Daily temperature extremes","°C")
        note=temperature_figure_interpretation(df,fig,"profile",locale=locale)
        mark_specific(fig,locale=locale,title_key="temperature.extreme.title")
    elif route=="cumulative":
        fig,note=degree_profile(df,heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=20.,cooling_limit_c=18.3,locale=locale)
    elif route=="day_indicators":
        table=day_indicators(event_df).resample("MS").sum(min_count=1)
        fig=go.Figure()
        for c in table:fig.add_bar(x=table.index,y=table[c],name=c,marker_color=series_color(str(c),"Frost days and tropical nights"))
        fig.update_layout(template="plotly_white",title="Frost days and tropical nights",barmode="group",yaxis_title="Complete days",xaxis_title="Period")
        day_indicator_display(fig,locale)
        note=tr("finding.temperature.day_indicators",locale=locale) if locale!="en" else temperature_figure_interpretation(event_df,None,"day_indicators")
    elif route=="monthly_native":
        monthly=pd.DataFrame({col:[-1.7,12.4,22.3]},index=pd.date_range("2024-01-01",periods=3,freq="MS"))
        monthly.attrs["canonical_native_resolution"]="monthly"
        fig=go.Figure(go.Scatter(x=["Jan","Feb","Mar"],y=monthly[col],name="Observed values"))
        fig.update_layout(title="Dry-bulb temperature · Native observations",xaxis_title="Month",yaxis_title="°C")
        note=profile_interpretation(monthly,fig,"profile",domain="Temperature",column=col,locale=locale)
        mark_explorer(fig,locale=locale,quantity="Dry-bulb temperature",chart_type="Time series / Profile",period="Native",representation="Observed values")
        mark_narrative(fig,locale)
    else:
        d,table=temperature_events(event_df,threshold=30.,above=True,minimum=3,stat="max")
        assert len(table)==1 and float(table.duration.iloc[0])==4.
        quantity="Daily maximum temperature [°C]"
        extra=""
        if route=="event_timeline":
            style="Event timeline"
            fig=event_timeline_figure(table,d["max"],unit="days",threshold=30.,above=True,quantity=quantity)
        elif route=="event_intensity":
            style="Duration and intensity"
            fig=bubble_figure(table,unit="days",threshold=30.,above=True,quantity=quantity)
            extra=bubble_note(table,unit="days",above=True,quantity=quantity)
        else:
            style="Duration distribution"
            duration=table.duration.value_counts().sort_index()
            fig=go.Figure(go.Bar(x=duration.index,y=duration,name="Number of events",marker_color=event_color(quantity,True)))
            fig.update_layout(title="Event duration distribution",xaxis_title="Duration [days]",yaxis_title="Number of events")
        fig.update_layout(template="plotly_white")
        if locale!="en":fig,note=event_display(fig,table,style,quantity,30.,True,locale)
        else:note=event_interpretation(table,unit="days",extra_note=extra)
    # Match the canonical presentation order before localized labels are applied.
    from epw_climate_analyzer.calendar_heatmap_axes import apply_calendar_heatmap_axes
    apply_calendar_heatmap_axes(fig)
    apply_monthly_axes(fig)
    apply_explorer_display(fig)
    return fig,note


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    col="dry_bulb_temperature_c"
    df=pd.DataFrame({col:[10.,19.,25.,30.]*48,
                     "dew_point_temperature_c":[3.,7.,12.,16.]*48},
                    index=pd.date_range("2024-01-01",periods=192,freq="h"))
    df.attrs["canonical_native_interval_minutes"]=60.
    idx=pd.date_range("2025-01-01",periods=8760,freq="h")
    harmonic=fit_annual_harmonic(pd.Series(12+10*np.sin(2*np.pi*np.arange(len(idx))/len(idx)),index=idx))
    soil=monthly_ground_profile(harmonic,np.array([0.,.1,.2,.5,1.,2.,5.,10.]),2.,2000.,1000.)
    measured=pd.DataFrame([{"month_index":m,"depth_m":z,"temperature_c":float(soil.loc[z,soil.columns[m-1]])+0.5} for m in range(1,13) for z in (.1,.2,.5)])
    event_df=pd.DataFrame({col:[32.]*96+[15.]*48+[-2.]*24},index=pd.date_range("2024-01-01",periods=168,freq="h"))
    items=[]
    rows=[]
    references={}
    for locale in SUPPORTED_LOCALES:
        for route in ("profile","heatmap","degree")+EXTRA_ROUTES:
            if route in EXTRA_ROUTES:
                fig,note=extra_fixture(route,locale,df,soil,measured,event_df)
            elif route=="profile":
                fig=go.Figure(go.Scatter(x=["Jan","Feb","Mar"],y=[-1.7,12.4,22.3],name="Mean"))
                fig.update_layout(title="Temperature: Dry-bulb temperature · Monthly · Mean",xaxis_title="Month",yaxis_title="°C")
                fig.update_xaxes(tickmode="array",tickvals=["Jan","Feb","Mar"],ticktext=["Jan","Feb","Mar"])
                note=profile_interpretation(df,fig,"profile",domain="Temperature",column=col,locale=locale)
                mark_explorer(fig,locale=locale,quantity="Dry-bulb temperature",chart_type="Time series / Profile",period="Monthly",representation="Mean")
                mark_narrative(fig,locale)
                apply_explorer_display(fig)
            elif route=="heatmap":
                fig=go.Figure(go.Heatmap(x=[1,2],y=[0,1],z=[[3.2,5.6],[12.4,16.9]],colorbar={"title":"°C"}))
                fig.update_layout(title="Dew-point temperature month × hour of day heat map · Mean",xaxis_title="Month",yaxis_title="Hour of day")
                note=generic_figure_interpretation(df,fig,"Heat map",domain="Temperature",column="dew_point_temperature_c",args=("month","Hour of day","Mean"),locale=locale)
                mark_explorer(fig,locale=locale,quantity="Dew-point temperature",chart_type="Heat map",period="Month",comparison="Hour of day",statistic="Mean")
                mark_narrative(fig,locale)
                apply_explorer_display(fig)
            else:
                params=dict(heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=20.,cooling_limit_c=18.3)
                metric="Degree-hours"
                table=degree_metric_table(df,metric=metric,aggregation="Daily",require_complete_days=True,**params)
                data=table.reset_index()
                data=data.rename(columns={data.columns[0]:"Period"}).melt(id_vars="Period",var_name="Series",value_name="Value")
                # Match the production renderer before localization and capture.
                data["Period"]=data["Period"].map(dict(zip(table.index,display_period_labels(table.index,"Daily",time_basis(df)))))
                fig=px.bar(data,x="Period",y="Value",color="Series",barmode="group",
                    title="Daily heating and cooling degree-hours (HGT 20/12; KGT 20/18.3)")
                fig.update_layout(template="plotly_white",xaxis_title="Period",yaxis_title=table.attrs["unit"],legend_title_text="Indicator")
                degree_legend_below(fig)
                set_period_axis_scope(fig,df,aggregation="Daily")
                apply_monthly_axes(fig)
                fig.update_yaxes(rangemode="tozero")
                assert [t.marker.color for t in fig.data]==[HEATING_COLOR,COOLING_COLOR], "Fixture must use production palette"
                note=degree_metric_interpretation(table,metric=metric,locale=locale,**params)
                localize_degree_figure(fig,locale=locale,aggregation="Daily",metric=metric,h=20.,hl=12.,c=20.,cl=18.3)
            if route in EXTRA_ROUTES:
                actual=coordinates(fig)
                if locale=="en":references[route]=actual
                else:assert references[route]==actual,f"{locale}:{route} scientific/colour drift across languages"
            context={"source":"D3-Q deterministic fixture","page":"Temperature","capture locale":locale}
            item=snapshot(fig,context,note)
            assert validate_snapshot_content(item)
            saved=pio.from_json(item["figure"])
            printed=report_figure(saved,width_pt=500,height_pt=320)
            assert validate_figure_interpretation(printed,note,require_binding=True)
            original,rendered=coordinates(saved),coordinates(printed)
            assert len(original)==len(rendered),f"{locale}:{route} trace count changed"
            for i,(before,after) in enumerate(zip(original,rendered)):
                for key in sorted(set(before)|set(after)):
                    assert before.get(key)==after.get(key),f"{locale}:{route} trace {i} changed {key}: {str(before.get(key))[:160]} != {str(after.get(key))[:160]}"
            assert [t.name for t in saved.data]==[t.name for t in printed.data],f"{locale}:{route} print trace label mismatch"
            for axis in ("xaxis","yaxis"):
                assert getattr(saved.layout,axis).title.text==getattr(printed.layout,axis).title.text,f"{locale}:{route}:{axis} title changed: {getattr(saved.layout,axis).title.text!r} != {getattr(printed.layout,axis).title.text!r}"
            assert printed.layout.title.text is None, "Print heading owns chart title"
            rows.append({"locale":locale,"route":route,"title":item["title"],"interpretation":note,
                         "snapshot_hash":item["figure_interpretation_sha256"],"print_data_and_labels":"PASS"})
            items.append(item)
            print(f"PASS print geometry, palette and labels {locale}:{route}",flush=True)
    frozen=deepcopy(items)
    html=printable_html(items,"Climate Analyzer — multilingual capture","A4","Portrait").decode("utf-8")
    for item in items:
        assert "<p>"+escape(item["interpretation"])+"</p>" in html
        assert escape(item["title"]) in html
    (out/"mixed-report.html").write_text(html,encoding="utf-8")
    pdf=pdf_report(items,"Climate Analyzer — multilingual capture","A4","Portrait")
    target=out/"mixed-report.pdf"
    target.write_bytes(pdf)
    subprocess.run(["pdftotext","-raw",str(target),str(out/"mixed-report.txt")],check=True)
    body=normalized((out/"mixed-report.txt").read_text(encoding="utf-8"))
    fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
    (out/"pdf-fonts.txt").write_text(fonts,encoding="utf-8")
    assert "DejaVuSans" in fonts, "Unicode report font not embedded"
    for row in rows:
        assert normalized(row["interpretation"]) in body,f"PDF text mismatch {row['locale']}:{row['route']}"
        assert normalized(row["title"]) in body,f"PDF title mismatch {row['locale']}:{row['route']}"
        row["html"]="PASS"
        row["pdf_text"]="PASS"
    assert frozen==items,"Export mutated captured snapshots"
    # Fail-closed mutation guard for both delivery formats.
    bad=[{**items[0],"interpretation":items[0]["interpretation"]+" altered"}]
    for export in (printable_html,pdf_report):
        try:export(bad,"Tampered","A4","Portrait")
        except ValueError:pass
        else:raise AssertionError("Tampered snapshot admitted")
    summary={"cases":rows,"snapshot_immutable":True,"tamper_rejected":True,
             "renderer":"actual static report export","pdf_bytes":len(pdf),"html_bytes":len(html.encode("utf-8"))}
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"PASS {len(rows)}/{len(rows)} HTML and PDF text/figure cases; mixed capture languages, immutable snapshots, tamper rejection")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    main(parser.parse_args().output)
