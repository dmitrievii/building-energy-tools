"""D2B2-Q: actual HTML + static PDF export of mixed-locale captured figures."""
import argparse
from copy import deepcopy
from html import escape
import json
from pathlib import Path
import re
import subprocess
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import plotly.express as px

from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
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


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    col="dry_bulb_temperature_c"
    df=pd.DataFrame({col:[10.,19.,25.,30.]*48,
                     "dew_point_temperature_c":[3.,7.,12.,16.]*48},
                    index=pd.date_range("2024-01-01",periods=192,freq="h"))
    df.attrs["canonical_native_interval_minutes"]=60.
    items=[]
    rows=[]
    for locale in SUPPORTED_LOCALES:
        for route in ("profile","heatmap","degree"):
            if route=="profile":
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
            context={"source":"D2B2-Q deterministic fixture","page":"Temperature","capture locale":locale}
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
