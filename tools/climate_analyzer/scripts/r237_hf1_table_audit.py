"""Static inventory, not visual certification."""
import ast,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
items=[]
for path in [root/"app.py", *sorted((root/"epw_climate_analyzer").rglob("*.py"))]:
    source=path.read_text(encoding="utf-8-sig")
    try: tree=ast.parse(source)
    except SyntaxError as exc:
        items.append(dict(file=str(path.relative_to(root)),line=exc.lineno,kind="parse-error"))
        continue
    for node in ast.walk(tree):
        if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute):continue
        name=node.func.attr
        if name not in ("columns","table","dataframe","data_editor"):continue
        expr=ast.get_source_segment(source,node.args[0]) if node.args else ""
        n=None
        if node.args:
            a=node.args[0]
            if isinstance(a,ast.Constant) and isinstance(a.value,int):n=a.value
            elif isinstance(a,(ast.List,ast.Tuple)):n=len(a.elts)
        items.append(dict(file=str(path.relative_to(root)),line=node.lineno,kind=name,
                          columns=n,argument=(expr or "")[:160],
                          review=name=="columns" and (n is None or n>=4)))
# The manually inspected call sites below use the exact HF1 source lines.
# Unknown cases are emitted with context, not silently certified.
reviewed={
 ("app.py",2609):"independent metrics",
 ("app.py",5328):"independent labelled ventilation controls",
 ("app.py",5752):"independent labelled date/time controls",
 ("app.py",5843):"independent labelled series style controls",
 ("app.py",6085):"independent coverage metrics",
 ("app.py",6125):"independent metrics",
 ("epw_climate_analyzer/measured_variable_table.py",223):"independent bulk action buttons",
 ("epw_climate_analyzer/measured_variable_table.py",238):"relational table header; fixed in HF1",
 ("epw_climate_analyzer/measured_variable_table.py",241):"relational table row; fixed in HF1",
 ("epw_climate_analyzer/p6_dashboard.py",38):"independent metrics",
 ("epw_climate_analyzer/p6_dashboard.py",202):"independent labelled temperature controls",
 ("epw_climate_analyzer/future_selected_ui.py",117):"independent labelled reference/future year controls",
 ("epw_climate_analyzer/source_parity_monthly_canonical.py",382):"independent monthly metrics",
}
for item in items:
    if not item.get("review"):continue
    path=root/item["file"]
    lines=path.read_text(encoding="utf-8-sig").splitlines()
    line=item["line"]
    item["context"]="\\n".join(lines[max(0,line-3):line+18])
    item["classification"]=reviewed.get((item["file"],line),"REVIEW_REQUIRED")
    print(f'{item["file"]}:{line} — {item["classification"]}')
out=root/"artifacts"/"r237-hf1"/"global-table-inventory.json"
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding="utf-8")
print("UI inventory:",len(items),"calls;",sum(bool(i.get("review")) for i in items),"wide/dynamic column candidates")
assert not any(i["kind"]=="parse-error" for i in items)
unreviewed=[i for i in items if i.get("classification")=="REVIEW_REQUIRED"]
print("Reviewed candidates:",sum(bool(i.get("review")) for i in items)-len(unreviewed),
      "pending source classification:",len(unreviewed))
for i in unreviewed:print(i["file"],i["line"],i["context"])

