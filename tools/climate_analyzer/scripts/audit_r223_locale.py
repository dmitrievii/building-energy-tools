"""D2B2-Q: distinguish catalog structural coverage from admitted UI/analysis scope."""
import ast
from collections import Counter
import json
from pathlib import Path
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES, get_translator
from epw_climate_analyzer.i18n.scientific import admitted_locale, TEMPERATURE_COLUMNS, MOISTURE_TEMPERATURES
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
    for col in sorted(TEMPERATURE_COLUMNS | MOISTURE_TEMPERATURES):
        for route in ROUTES:
            admission.append({"column":col,"route":route,
                "subdaily_narrative":admitted_locale(df,col,route,"ru"),
                "native_monthly_narrative":admitted_locale(monthly,col,route,"ru"),
                "note":"Admission does not establish source availability or browser qualification."})
    app=Path(__file__).resolve().parents[1]/"app.py"
    tree=ast.parse(app.read_text(encoding="utf-8"))
    candidates=[]
    for fn in tree.body:
        if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)) or fn.name not in (
            "render_extended_variable_chart","render_profile_controls","render_generic_variable_page",
            "_render_temperature_degree_days","render_temperature"):
            continue
        for node in ast.walk(fn):
            if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute) or node.func.attr not in UI_CALLS or not node.args:continue
            arg=node.args[0]
            if isinstance(arg,ast.Constant) and isinstance(arg.value,str):
                candidates.append({"function":fn.name,"line":node.lineno,"call":node.func.attr,"literal":arg.value})
            elif isinstance(arg,ast.JoinedStr):
                candidates.append({"function":fn.name,"line":node.lineno,"call":node.func.attr,"literal":"<f-string review>"})
    return {"catalog_keys":len(schema),"catalogs":{k:len(v.catalog) for k,v in translations.items()},
            "review_status":dict(status),"narrative_admission":admission,
            "direct_ui_literal_candidates":sorted(candidates,key=lambda x:x["line"]),
            "unqualified":["native monthly interpretations","cumulative degree profiles",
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
