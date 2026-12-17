"""R2.48 full source-tree localization census; evidence, not automatic review.

Reuse the mature F-Q coverage inventory. Keep untranslated candidates,
intentional canonical identifiers, fallback decisions and rendered evidence
distinct. Never promote a static scan to production approval.
"""
import argparse
import ast
import json
from collections import Counter
from pathlib import Path
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,get_translator
from scripts.r223_coverage_inventory import coverage_inventory,location

ROOT=Path(__file__).resolve().parents[1]


def fallback_and_layout_sites(root):
    fallback=[];layout=[]
    paths=[root/"app.py",*sorted((root/"epw_climate_analyzer").rglob("*.py"))]
    for path in paths:
        parsed=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
        functions=[n for n in ast.walk(parsed) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        for n in ast.walk(parsed):
            kind=None
            if isinstance(n,ast.IfExp):
                if any(isinstance(v,ast.Constant) and v.value=="en" for v in (n.body,n.orelse)):
                    kind="conditional_english"
            elif isinstance(n,ast.Return) and isinstance(n.value,ast.Constant) and n.value.value=="en":
                kind="english_return"
            elif isinstance(n,ast.Call) and any(k.arg=="locale" and isinstance(k.value,ast.Constant) and k.value.value=="en" for k in n.keywords):
                kind="explicit_english_locale"
            if kind:
                fallback.append({**location(path,root,n,functions),"kind":kind,"expression":ast.unparse(n)})
            if isinstance(n,ast.Call):
                for k in n.keywords:
                    if k.arg=="legend":
                        layout.append({**location(path,root,n,functions),"expression":ast.unparse(k.value)})
    return fallback,layout


def run(out):
    translators={loc:get_translator(loc) for loc in SUPPORTED_LOCALES}
    schema=translators["en"].schema
    assert all(not t.missing_keys and set(t.catalog)==set(schema) for t in translators.values())
    inv=coverage_inventory(ROOT,schema)
    fallback,layout=fallback_and_layout_sites(ROOT)
    same={loc:[k for k,v in t.catalog.items() if v==translators["en"].catalog[k]]
          for loc,t in translators.items() if loc!="en"}
    result={"scope":"Entire application Python source tree and all four catalogues",
            "catalogue_keys":len(schema),"locales":list(SUPPORTED_LOCALES),
            "coverage":inv,"english_fallback_candidates":fallback,"legend_layout_candidates":layout,
            "identical_catalogue_candidates":same,
            "summary":{"files":inv["files_scanned"],"ui_sites":len(inv["ui_sites"]),
                       "widget_sites":len(inv["widget_sites"]),"figure_sites":len(inv["figure_label_sites"]),
                       "fallback_sites":len(fallback),"legend_sites":len(layout),
                       "unknown_literal_keys":len(inv["unknown_literal_message_keys"])},
            "production_admitted":False,
            "review_contract":"Static candidates require contextual and browser review; technical tokens may legitimately remain identical. No completeness percentage is inferred."}
    out.mkdir(parents=True,exist_ok=True)
    (out/"census.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result["summary"],ensure_ascii=False))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=ROOT/"artifacts/r248-localization")
    args=p.parse_args()
    result=run(args.out)
    if result["summary"]["unknown_literal_keys"]:
        raise SystemExit("Unresolved literal message keys; inspect census.json")
