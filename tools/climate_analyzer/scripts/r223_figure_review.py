"""F-Q15 conservative static figure-label wiring, not runtime admission."""
import ast
from collections import defaultdict
from scripts.r223_adapter_review import Index,Contracts,prove_expression,module_name,unparse
from scripts.r223_coverage_inventory import FIELDS

def verified_figure_wiring(root,inventory,catalogs,schema):
    contracts=Contracts(root);cache={};out=[]
    for site in inventory["figure_label_sites"]:
        if site["kind"]!="figure_update_review":continue
        path=site["file"]
        if path not in cache:
            tree=ast.parse((root/path).read_text(encoding="utf-8"))
            index=Index(tree,module_name(path));calls=defaultdict(list)
            for n in ast.walk(tree):
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ("update_layout","update_xaxes","update_yaxes","update_traces"):
                    calls[(n.lineno,unparse(n))].append(n)
            cache[path]=index,calls
        index,calls=cache[path]
        nodes=calls.get((site["line"],site["expression"]),[])
        if len(nodes)!=1:continue
        node=nodes[0]
        if unparse(node.func.value)!="fig" or node.args or any(k.arg is None for k in node.keywords):continue
        keys=[];valid=True
        for k in node.keywords:
            if k.arg not in FIELDS:continue
            proof=prove_expression(k.value,index.at[k.value],index,contracts)
            if not proof:valid=False;break
            keys.extend(x[0] for x in proof)
        if not valid or not keys:continue
        keys=list(dict.fromkeys(keys))
        if any(k not in schema or schema[k]["fields"] or any(not isinstance(c.get(k),str) or not c[k].strip() for c in catalogs.values()) for k in keys):continue
        out.append({"site":site,"disposition":"localized_verified","keys":keys,
                    "evidence":"Exact static figure-update keyword wiring: every inventoried text field resolves to a zero-field catalogue key in the session locale. Direct builders, rendered figure, trace arrays, and linguistic/runtime review remain independent."})
    return out
