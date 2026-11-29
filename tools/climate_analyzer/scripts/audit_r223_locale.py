"""D2B2-Q: distinguish catalog structural coverage from admitted UI/analysis scope."""
import ast
from collections import Counter
import json
from pathlib import Path
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES, get_translator
from epw_climate_analyzer.i18n.scientific import admitted_locale, TEMPERATURE_COLUMNS, MOISTURE_TEMPERATURES, HUMIDITY_COLUMNS
from epw_climate_analyzer.i18n.explorer import LABELS
import pandas as pd

ROUTES=("Time series / Profile","Heat map","Duration curve","Histogram","Monthly boxplot",
        "Monthly violin plot","Typical daily profile","Monthly occurrence classes","Ridgeline plot","Amplitude")
# This inventory is not a machine proof of linguistic completeness.
UI_CALLS={"caption","info","warning","error","success","selectbox","radio","checkbox",
          "slider","text_input","multiselect","number_input","expander","markdown","header","subheader","button"}


def audit():
    translations={lang:get_translator(lang) for lang in SUPPORTED_LOCALES}
    schema=translations["en"].schema
    status=Counter(v["status"] for v in schema.values())
    assert all(not t.missing_keys and set(t.catalog)==set(schema) for t in translations.values())
    assert set(LABELS.values()).issubset(schema)
    df=pd.DataFrame()
    monthly=pd.DataFrame()
    monthly.attrs["canonical_native_resolution"]="monthly"
    admission=[]
    for col in sorted(TEMPERATURE_COLUMNS | MOISTURE_TEMPERATURES | HUMIDITY_COLUMNS):
        for route in ROUTES:
            admission.append({"column":col,"route":route,
                "subdaily_narrative":admitted_locale(df,col,route,"ru"),
                "native_monthly_narrative":admitted_locale(monthly,col,route,"ru"),
                "note":"Admission does not establish source availability or browser qualification."})
    root=Path(__file__).resolve().parents[1]
    sources={
        "app.py":("render_extended_variable_chart","render_profile_controls","render_generic_variable_page",
                  "_render_temperature_degree_days","render_temperature","render_ground_temperature_page","render_humidity","render_bioclimatic_report"),
        "epw_climate_analyzer/p3_ui.py":("temperature_threshold_panel","condensation_panel","moisture_panel"),
        "epw_climate_analyzer/p4_ui.py":("temperature_panel","_events","_show_table","persistence_panel","multivariate_panel"),
        "epw_climate_analyzer/sensitivity_ui.py":("panel",),
    }
    candidates=[]
    for path,functions in sources.items():
        tree=ast.parse((root/path).read_text(encoding="utf-8"))
        for fn in tree.body:
            if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)) or fn.name not in functions:
                continue
            for node in ast.walk(fn):
                if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute) or node.func.attr not in UI_CALLS or not node.args:continue
                arg=node.args[0]
                if isinstance(arg,ast.Constant) and isinstance(arg.value,str):
                    candidates.append({"file":path,"function":fn.name,"line":node.lineno,"call":node.func.attr,"literal":arg.value})
                elif isinstance(arg,ast.JoinedStr):
                    candidates.append({"file":path,"function":fn.name,"line":node.lineno,"call":node.func.attr,"literal":"<f-string review>"})
    return {"catalog_keys":len(schema),"catalogs":{k:len(v.catalog) for k,v in translations.items()},
            "review_status":dict(status),"narrative_admission":admission,
            "direct_ui_literal_candidates":sorted(candidates,key=lambda x:x["line"]),
            "qualified_baseline":{"commit":"b85a22f63f7b26040abb319cb1a0387708793012","unit":35,"browser":128,"cross_runtime":64,"export":12},
            "unqualified":["humidity-specific browser and rendered export closure","psychrometric metric annotation and colourbar detail","humidity semantic class legend names","native monthly provider browser paths","ground animation/GIF visual and browser qualification","ground multiyear and provider browser paths","event-specific browser paths","table headers and diagnostics",
                "nondefault occurrence basis and heatmap render variants","full chart editor and help copy",
                "all moisture-temperature browser paths","complete report chrome and automatic report generation",
                "linguistic approval and Cloud font provisioning"]}


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    data=audit()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("PASS catalog structural coverage:",data["catalogs"])
    print("Review status:",data["review_status"])
    print("Direct UI literal candidates (review, not completeness denominator):",len(data["direct_ui_literal_candidates"]))
