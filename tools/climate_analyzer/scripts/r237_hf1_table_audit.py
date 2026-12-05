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
out=root/"artifacts"/"r237-hf1"/"global-table-inventory.json"
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding="utf-8")
print("UI inventory:",len(items),"calls;",sum(bool(i.get("review")) for i in items),"wide/dynamic column candidates")
assert not any(i["kind"]=="parse-error" for i in items)
