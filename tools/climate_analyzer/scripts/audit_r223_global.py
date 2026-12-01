"""Repository-wide residual UI literal inventory; candidates are not a completeness score."""
import ast,json,re
from collections import Counter
from pathlib import Path
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,get_translator
from scripts.r223_coverage_inventory import coverage_inventory
from scripts.r223_settings_review import verified_settings_sites
from scripts.r223_adapter_review import verified_adapter_sites
from scripts.r223_widget_review import verified_widget_sites
from scripts.r223_verified_contracts import verified_contract_sites
from scripts.r223_figure_review import verified_figure_wiring
from scripts.r223_dynamic_review import render_dynamic_templates
ROOT=Path(__file__).resolve().parents[1]
UI={"caption","info","warning","error","success","selectbox","radio","checkbox","slider","date_input","time_input","text_input","text_area","multiselect","number_input","expander","markdown","header","subheader","button","download_button","write","spinner","tabs","toggle","metric","set_page_config"}
def audit():
    translations={loc:get_translator(loc) for loc in SUPPORTED_LOCALES}
    schema=translations["en"].schema
    assert all(not t.missing_keys and set(t.catalog)==set(schema) for t in translations.values())
    candidates=[]
    for path in [ROOT/"app.py",*sorted((ROOT/"epw_climate_analyzer").rglob("*.py"))]:
        tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
        functions=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        for n in ast.walk(tree):
            if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Attribute) or n.func.attr not in UI:continue
            arg=n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("label","page_title","body")),None)
            if arg is None:continue
            if isinstance(arg,ast.Constant) and isinstance(arg.value,str):value=arg.value
            elif isinstance(arg,ast.JoinedStr):value=ast.unparse(arg)
            else:continue
            if not re.search(r"[A-Za-z]{2,}",value):continue
            scopes=[f for f in functions if f.lineno<=n.lineno<=f.end_lineno]
            fn=max(scopes,key=lambda f:f.lineno).name if scopes else "<module>"
            candidates.append({"file":str(path.relative_to(ROOT)),"function":fn,"line":n.lineno,"call":n.func.attr,"literal":value})
    identical={loc:[k for k,v in t.catalog.items() if v==translations["en"].catalog[k]] for loc,t in translations.items() if loc!="en"}
    inventory=coverage_inventory(ROOT,schema)
    review_path=ROOT/"docs/R223_FQ_settings_review.json"
    reviewed=verified_settings_sites(ROOT,inventory,{loc:t.catalog for loc,t in translations.items()},json.loads(review_path.read_text(encoding="utf-8"))) if review_path.exists() else []
    adapter_rows,adapter_remaining=verified_adapter_sites(ROOT,inventory,{loc:t.catalog for loc,t in translations.items()},schema)
    widget_rows,widget_remaining=verified_widget_sites(ROOT,inventory,{loc:t.catalog for loc,t in translations.items()},schema)
    contract_ui,contract_figures=verified_contract_sites(ROOT,inventory,{loc:t.catalog for loc,t in translations.items()},schema)
    static_figures=verified_figure_wiring(ROOT,inventory,{loc:t.catalog for loc,t in translations.items()},schema)
    contract_figures.extend(r for r in static_figures if not any(r['site']==v['site'] for v in contract_figures))
    return {"coverage_inventory":inventory,"verified_settings_sites":reviewed+adapter_rows+contract_ui,"verified_figure_sites":contract_figures,"verified_contract_review":{"ui":contract_ui,"figure":contract_figures},"verified_widget_sites":widget_rows,"widget_review":{"verified":widget_rows,"unresolved_reasons":widget_remaining},"adapter_wiring_review":{"verified":adapter_rows,"unresolved_reasons":adapter_remaining},"catalog_keys":len(schema),"review_status":dict(Counter(v["status"] for v in schema.values())),"identical_to_english_review":identical,"identical_catalogue_values":{loc:{k:translations[loc].catalog[k] for k in keys} for loc,keys in identical.items()},"candidate_counts":dict(Counter(c["file"] for c in candidates)),"candidates":candidates,"scope":"Static literal candidates, including diagnostics and canonical identifiers; dynamic text, table contents, chart presentation and runtime overrides need separate browser review. No completeness percentage is inferred."}
if __name__=="__main__":
    result=audit()
    out=ROOT/"artifacts/i18n/global";out.mkdir(parents=True,exist_ok=True)
    (out/"residual-ui-audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    dynamic=render_dynamic_templates()
    (out/"dynamic-template-rendering.json").write_text(json.dumps(dynamic,ensure_ascii=False,indent=2),encoding="utf-8")
    print("PASS dynamic template renderings",dynamic["render_count"],"keys",dynamic["distinct_keys"])
    print("PASS finite widget option sites",len(result["verified_widget_sites"]))
    print("PASS catalog structural parity",result["catalog_keys"],"keys")
    print("REVIEW",len(result["candidates"]),"direct literal candidates")
    coverage=result["coverage_inventory"]
    print("REVIEW",coverage["files_scanned"],"files; UI",coverage["ui_counts"],"; widgets",coverage["widget_counts"])
    print("REVIEW",len(coverage["figure_label_sites"]),"figure label sites;",len(coverage["unknown_literal_message_keys"]),"unknown literal message key candidates")
