"""F-Q6: verify finite explicit widget options at exact AST sites.

Native labels remain separate UI candidates. Shared widgets require both a
proven label and all options. No dynamic option sets, opaque formatter calls
or arbitrary English literals are automatically admitted.
"""
import ast
from collections import defaultdict,Counter
from scripts.r223_adapter_review import Index,Contracts,imported,session_state,resolve,prove_expression,module_name,unparse
from scripts.r223_coverage_inventory import WIDGETS
PACKAGE="epw_climate_analyzer.i18n"

def kw(node,name):
    return next((v.value for v in node.keywords if v.arg==name),None)
def scope_chain(scope):
    while scope is not None:
        yield scope
        scope=scope.parent

def builtin(scope,name):
    return not any(name in s.bindings for s in scope_chain(scope))

def finite_options(node,scope):
    try:
        values=ast.literal_eval(node)
    except (ValueError,TypeError):
        # A literal signed-integer range, optionally materialized as a list
        # or tuple, with no shadowed builtin or arbitrary evaluated expression.
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ("list","tuple") and builtin(scope,node.func.id) and len(node.args)==1 and not node.keywords:
            node=node.args[0]
        if not (isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="range" and builtin(scope,"range") and not node.keywords):return None
        try:
            bounds=[ast.literal_eval(a) for a in node.args]
            if any(type(v)!=int for v in bounds):return None
            r=range(*bounds)
            if len(r)>128:return None
            values=list(r)
        except (TypeError,ValueError,OverflowError):return None
    if not isinstance(values,(list,tuple)) or not values or len(values)>128:return None
    if any(type(v) not in (str,int,float) for v in values):return None
    if len(set(values))!=len(values):return None
    return list(values)

def widget_proof(node,index,contracts,catalogs,schema,shared):
    scope=index.at[node]
    args=node.args
    if shared:
        binding=imported(scope,node.func)
        if binding not in ((PACKAGE+".widgets","localized_selectbox"),(PACKAGE+".widgets","localized_multiselect"),(PACKAGE+".widgets","localized_radio")):return None
        if len(args)<4 or not session_state(args[1],scope):return None
        label=prove_expression(args[2],index.at[args[2]],index,contracts)
        if not label:return None
        options=args[3]
    else:
        label=[]
        options=args[1] if len(args)>1 else kw(node,"options")
    values=finite_options(options,scope)
    if values is None:return None
    fmt=kw(node,"format_func")
    proof=list(label)
    option_rows=[]
    if fmt is None:
        if any(type(v) not in (int,float) for v in values):return None
        option_rows=[{"canonical":v,"presentation":"numeric invariant"} for v in values]
    else:
        if isinstance(fmt,ast.Lambda):
            params=fmt.args
            if len(params.args)!=1 or params.posonlyargs or params.kwonlyargs or params.vararg or params.kwarg or params.defaults:return None
            param=params.args[0].arg
            if not isinstance(fmt.body,ast.Call) or not isinstance(fmt.body.func,ast.Name) or fmt.body.func.id==param:return None
            if sum(isinstance(n,ast.Name) and n.id==param for n in ast.walk(fmt.body))!=1:return None
            def formatter(value):return resolve(fmt.body,index.at[fmt.body],index,contracts,(param,value))
        elif isinstance(fmt,ast.Name):
            # Follow an exact lexical one-argument forwarding function.
            def formatter(value):
                call=ast.Call(func=fmt,args=[ast.Constant(value=value)],keywords=[])
                return resolve(call,index.at[fmt],index,contracts)
        else:return None
        if any(not isinstance(v,str) for v in values):return None
        for value in values:
            resolved=formatter(value)
            if resolved is None:return None
            key,chain,typ=resolved
            if key not in schema or schema[key]["fields"]:return None
            proof.append(resolved)
            option_rows.append({"canonical":value,"key":key,"display":{l:c.get(key) for l,c in catalogs.items()}})
    for key,chain,typ in proof:
        if key not in schema or schema[key]["fields"] or any(not isinstance(c.get(key),str) or not c[key].strip() for c in catalogs.values()):return None
    return {"options":option_rows,"label_keys":[x[0] for x in label],"shared":shared}

def verified_widget_sites(root,inventory,catalogs,schema):
    contracts=Contracts(root);cache={};verified=[];unresolved=Counter()
    for site in inventory["widget_sites"]:
        path=site["file"]
        if path not in cache:
            tree=ast.parse((root/path).read_text(encoding="utf-8"))
            index=Index(tree,module_name(path))
            calls=defaultdict(list)
            for n in ast.walk(tree):
                if not isinstance(n,ast.Call):continue
                name=n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id if isinstance(n.func,ast.Name) else ""
                if name in WIDGETS or name in ("localized_selectbox","localized_multiselect","localized_radio"):
                    calls[(n.lineno,name,unparse(kw(n,"key")))].append(n)
            cache[path]=(index,calls)
        index,calls=cache[path]
        nodes=calls.get((site["line"],site["call"],site["key"]),[])
        if len(nodes)!=1:
            unresolved["ambiguous_site"]+=1;continue
        proof=widget_proof(nodes[0],index,contracts,catalogs,schema,site["classification"]=="shared_adapter_site")
        if proof is None:
            unresolved["dynamic_or_unproven_options"]+=1;continue
        disposition="localized_verified" if any("key" in row for row in proof["options"]) or proof["shared"] else "invariant_verified"
        verified.append({"site":site,"disposition":disposition,
                         "evidence":"Exact finite widget choices and actual formatter verified; native widget label and runtime state separately reviewed. Canonical values retained.",
                         **proof})
    return verified,dict(unresolved)
