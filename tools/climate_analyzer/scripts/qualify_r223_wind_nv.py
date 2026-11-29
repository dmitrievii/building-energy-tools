"""E2-Q: production NV/rose adapters, scientific arrays and real document exports."""
import argparse,json,subprocess
from copy import deepcopy
from html import escape
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.io as pio
from qualify_r223_report import normalized
from qualify_r223_humidity_report import fixture as humidity_fixture,scientific_fields
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.wind import rose_display,rose_period,orientation_display
from epw_climate_analyzer.i18n.nv import stages_display,eligibility_display
from epw_climate_analyzer.p66_catalogue import Diagram,NV,WIND
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p6_report_structure import report_figure
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation
from epw_climate_analyzer.directional_climate import directional_table,directional_figure,directional_class_table,directional_class_figure,monthly_wind_rose_panel
from epw_climate_analyzer.wind_findings import wind_opportunity,wind_opportunity_figure
from epw_climate_analyzer.passive_design_findings import ventilation_screen_stages
from epw_climate_analyzer.decisions import natural_ventilation_condition
from epw_climate_analyzer.charts import psychrometric_chart
from epw_climate_analyzer.threshold_sensitivity import figure as sensitivity_figure,SPECS
import plotly.express as px

def fixture():
    df=humidity_fixture()
    n=len(df)
    i=np.arange(n)
    df["wind_speed_m_s"]=np.where(i%13==0,0.,.5+(i%17)/2)
    df["wind_direction_deg"]=(i*22.5)%360
    df["wind_gust_speed_m_s"]=df.wind_speed_m_s*1.6
    df["wind_gust_direction_deg"]=(df.wind_direction_deg+22.5)%360
    df["liquid_precipitation_depth_mm"]=np.where(i%11==0,.6,0.)
    return df

def physical(fig):
    rows=scientific_fields(fig)
    raw=json.loads(pio.to_json(fig))
    for row,t in zip(rows,raw["data"]):
        for k in ("theta","r","base","width"):
            if k in t:row[k]=t[k]
    return rows

def diagrams():
    for name in ("nv","night"):
        for period in ("Monthly","Weekly","Daily","Seasonal"):
            yield Diagram(name+":"+period,NV,name+" "+period,"eligibility_total",args=(name,period))
        for period in ("day","week","month"):
            yield Diagram(name+":"+period,NV,name+" "+period,"eligibility_map",args=(name,period))
    for style in ("Persistence","Daily duration","Temperature–wind suitability","Rejected reasons","Directional suitability","Wind during suitable hours"):
        yield Diagram(style,NV,style,"nv_special",args=(style,))
    yield Diagram("cumulative",NV,"Cumulative","cumulative_nv")
    for kind in ("nv_temperature_moisture","nv_temperature_range","nv_wind_range","night","night_delta"):
        yield Diagram(kind,NV,kind,"threshold_sensitivity",args=(kind,))
    for c,wd in (("wind_speed_m_s","wind_direction_deg"),("wind_gust_speed_m_s","wind_gust_direction_deg")):
        for kind in ("wind_classes","wind_mean"):
            yield Diagram(c+":"+kind,WIND,kind,kind,c,"m/s",(wd,None,"Percentage","Wind speed"))
        yield Diagram(c+":panel",WIND,"Panel","wind_panel",c,"m/s",(wd,"Percentage","Wind speed"))

def cases(df,locale):
    for d in diagrams():
        fig,note=make_figure(d,df,{"ige_locale":locale,"latitude":47.,"guide pressure Pa":94000.})
        yield d.id,fig,note
    summary,sectors=wind_opportunity(df,min_speed_m_s=.5,rain_max_mm_h=0.,temperature_range_c=(16.,26.),max_humidity_ratio_g_kg=9.)
    f,n=orientation_display(wind_opportunity_figure(summary,sectors),summary,sectors,locale,limit=.5,rain_limit=0.,temp_range=(16.,26.),humidity_limit=9.)
    yield "orientation",f,n
    stages=ventilation_screen_stages(df)
    f=px.bar(stages,x="screen",y="hours",title="Outdoor-air screening stages",labels={"screen":"Active screening criterion","hours":"Observed hours"})
    f,n=stages_display(f,stages,locale,lo=16.,hi=26.,w=9.)
    yield "stages",f,n
    mask=natural_ventilation_condition(df,16.,26.,9.)
    f=psychrometric_chart(df,chart_type="T-d",pressure_pa=94000.,show_rh_curves=True,show_comfort_zone=False)
    f.add_shape(type="rect",x0=16.,x1=26.,y0=0.,y1=9.)
    f,n=eligibility_display(f,df,mask,locale,lo=16.,hi=26.,w=9.,view="psych")
    yield "psych",f,n
    for kind in ("nv_temperature_moisture","nv_temperature_range","nv_wind_range","night","night_delta"):
        spec=SPECS[kind]
        for mode in ("percentage","relative"):
            f,n=sensitivity_figure(df,kind,np.linspace(*spec.x_range,5),np.linspace(*spec.y_range,5),percentage=mode=="percentage",relative=mode=="relative",locale=locale)
            yield kind+":"+mode,f,n
        if kind.startswith("night"):
            f,n=sensitivity_figure(df,kind,np.linspace(*spec.x_range,5),np.linspace(*spec.y_range,5),basis="nights",locale=locale)
            yield kind+":nights",f,n


def residual_audit(out):
    """Report concrete untranslated UI candidates; canonical values are not findings."""
    import ast
    root=Path(__file__).resolve().parents[1]
    scopes={"app.py":{"render_wind","render_natural_ventilation"},
            "epw_climate_analyzer/p3_ui.py":{"persistence_panel","reference_eligibility_panel","nv_sensitivity"},
            "epw_climate_analyzer/p4_ui.py":{"persistence_panel","_events"},
            "epw_climate_analyzer/sensitivity_ui.py":{"panel"},
            "epw_climate_analyzer/p66_ui.py":{"render_atlas"}}
    widgets={"caption","info","warning","error","header","subheader","markdown","selectbox","radio","checkbox","number_input","slider","expander","download_button","text_input"}
    findings=[]
    for path,names in scopes.items():
        tree=ast.parse((root/path).read_text(encoding="utf-8"))
        for fn in ast.walk(tree):
            if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)) or fn.name not in names:continue
            for node in ast.walk(fn):
                if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute) or node.func.attr not in widgets or not node.args:continue
                first=node.args[0]
                if isinstance(first,ast.Constant) and isinstance(first.value,str) and any(c.isalpha() for c in first.value):
                    findings.append({"path":path,"function":fn.name,"line":node.lineno,"widget":node.func.attr,"text":first.value})
                elif isinstance(first,ast.JoinedStr):
                    findings.append({"path":path,"function":fn.name,"line":node.lineno,"widget":node.func.attr,"text":ast.unparse(first),"kind":"formatted text review"})
    (out/"residual-ui-audit.json").write_text(json.dumps({"scope":scopes.__class__.__name__,"review_candidates":findings,"limitations":"Literal and formatted widget labels only; chart hover text, dynamic errors, table headers, Atlas shell and branch-dependent display require browser review."},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Residual UI review candidates: {len(findings)}",flush=True)


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    residual_audit(out)
    df=fixture(); rows=[]; refs={}; english_notes={}
    for locale in SUPPORTED_LOCALES:
        items=[]
        for route,fig,note in cases(df,locale):
            if (fig.layout.meta or {}).get("layout_kind")=="threshold_sensitivity":
                from epw_climate_analyzer.heatmap_presentation import apply_heatmap_presentation,CONTOURS
                apply_heatmap_presentation(fig,mode=CONTOURS)
            apply_explorer_display(fig)
            assert note.strip(),f"empty note {locale}:{route}"
            fields=physical(fig)
            if locale=="en":refs[route]=fields;english_notes[route]=note
            else:
                assert fields==refs[route],f"scientific divergence {locale}:{route}"
                assert note!=english_notes[route],f"English narrative fallback {locale}:{route}"
            item=snapshot(fig,{"source":"E2 deterministic fixture","page":"Natural Ventilation","capture locale":locale},note)
            assert validate_snapshot_content(item)
            saved=pio.from_json(item["figure"])
            printed=report_figure(saved,width_pt=500,height_pt=320)
            assert validate_figure_interpretation(printed,note,require_binding=True)
            assert physical(saved)==physical(printed),f"print scientific fields {locale}:{route}"
            items.append(item)
            rows.append({"locale":locale,"route":route,"title":item["title"],"interpretation":note})
            print("PASS scientific and capture "+locale+":"+route,flush=True)
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E2 qualification","A4","Portrait").decode("utf-8")
        (out/(locale+".html")).write_text(html,encoding="utf-8")
        pdf=pdf_report(items,"Climate Analyzer — E2 qualification","A4","Portrait")
        target=out/(locale+".pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+".txt"))],check=True)
        text=normalized((out/(locale+".txt")).read_text(encoding="utf-8"))
        for row in rows:
            if row["locale"]!=locale:continue
            assert "<p>"+escape(row["interpretation"])+"</p>" in html
            assert normalized(row["interpretation"]) in text,f"PDF narrative {locale}:{row['route']}"
            assert normalized(row["title"]) in text,f"PDF title {locale}:{row['route']}"
            row.update(html="PASS",pdf_text="PASS")
        assert items==frozen
        (out/"summary.json").write_text(json.dumps({"cases":rows},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(rows)} E2 scientific/document cases")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True)
    main(p.parse_args().output)
