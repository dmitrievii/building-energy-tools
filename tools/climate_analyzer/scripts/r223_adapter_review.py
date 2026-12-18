"""Conservative source-level localization wiring review, not linguistic approval.

Resolve actual imports and simple lexical forwarding functions rather than
assuming that any function named m/msg/show translates a label. Dynamic
placeholders, state not provably tied to the session, and all unproven sites
stay in the review queue. Never use this as a runtime or linguistic assertion.
"""
import ast
import copy
import re
import hashlib
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path

PACKAGE="epw_climate_analyzer.i18n"
DIRECT={PACKAGE,PACKAGE+".translator"}
MAPS={
    (PACKAGE+".settings","setting_text"):("_LABELS","canonical"),
    (PACKAGE+".runtime","historical_text"):("_LABELS","value"),
    (PACKAGE+".provider","provider_text"):("_MESSAGES","canonical"),
}

def module_name(path):
    return str(path).removesuffix(".py").replace("/",".")
def unparse(node):
    return ast.unparse(node) if node is not None else ""
def literal(node):
    return node.value if isinstance(node,ast.Constant) and isinstance(node.value,str) else None

class Scope:
    def __init__(self,node,parent,module):
        self.node=node;self.parent=parent;self.module=module
        self.bindings=defaultdict(list)
    def add(self,name,kind,value):
        self.bindings[name].append((kind,value))
    def lookup(self,name):
        values=self.bindings.get(name)
        if values:
            if len(values)==1:return values[0],self
            # Repeated identical imports are safe; ambiguous bindings are not.
            if all(x[0]=="import" and x==values[0] for x in values):return values[0],self
            # Repeated identical explicit assignment, e.g. get_locale(st.session_state)
            # in the report renderer. No other assignment/binding may coexist.
            if all(x[0]=="assignment" and unparse(x[1])==unparse(values[0][1]) for x in values) and values[0][0]=="assignment":
                return values[0],self
            return ("unknown",None),self
        return self.parent.lookup(name) if self.parent else (("unknown",None),self)

class Index(ast.NodeVisitor):
    def __init__(self,tree,module):
        self.scope=Scope(tree,None,module)
        self.at={}
        self.visit(tree)
    def visit(self,node):
        self.at[node]=self.scope
        return super().visit(node)
    def visit_ImportFrom(self,node):
        package=self.scope.module.rpartition(".")[0]
        try:mod=importlib.util.resolve_name("."*node.level+(node.module or ""),package) if node.level else node.module
        except (ImportError,ValueError):mod=None
        for a in node.names:self.scope.add(a.asname or a.name,"import",(mod,a.name))
    def visit_Import(self,node):
        for a in node.names:self.scope.add(a.asname or a.name.split(".")[0],"unknown",None)
    def visit_FunctionDef(self,node):
        self.scope.add(node.name,"function",node)
        old=self.scope;self.scope=Scope(node,old,old.module)
        args=node.args
        for a in [*args.posonlyargs,*args.args,*args.kwonlyargs,*([args.vararg] if args.vararg else []),*([args.kwarg] if args.kwarg else [])]:
            self.scope.add(a.arg,"unknown",None)
        for child in node.body:self.visit(child)
        self.scope=old
    visit_AsyncFunctionDef=visit_FunctionDef
    def visit_Lambda(self,node):
        old=self.scope;self.scope=Scope(node,old,old.module)
        args=node.args
        for a in [*args.posonlyargs,*args.args,*args.kwonlyargs,*([args.vararg] if args.vararg else []),*([args.kwarg] if args.kwarg else [])]:self.scope.add(a.arg,"unknown",None)
        self.visit(node.body);self.scope=old
    def visit_ClassDef(self,node):
        self.scope.add(node.name,"unknown",None)
        old=self.scope;self.scope=Scope(node,old,old.module)
        for child in node.body:self.visit(child)
        self.scope=old
    def bind(self,target,kind,value):
        if isinstance(target,ast.Name):self.scope.add(target.id,kind,value)
        elif isinstance(target,(ast.Tuple,ast.List)):
            for child in target.elts:self.bind(child,"unknown",None)
    def visit_Assign(self,node):
        for t in node.targets:self.bind(t,"assignment",node.value)
        self.generic_visit(node)
    def visit_AnnAssign(self,node):
        self.bind(node.target,"assignment",node.value);self.generic_visit(node)
    def visit_AugAssign(self,node):
        self.bind(node.target,"unknown",None);self.generic_visit(node)
    def visit_For(self,node):
        self.bind(node.target,"unknown",None);self.generic_visit(node)
    visit_AsyncFor=visit_For
    def visit_NamedExpr(self,node):
        self.bind(node.target,"unknown",None);self.generic_visit(node)
    def visit_With(self,node):
        for item in node.items:
            if item.optional_vars:self.bind(item.optional_vars,"unknown",None)
        self.generic_visit(node)
    visit_AsyncWith=visit_With
    def visit_ExceptHandler(self,node):
        if node.name:self.scope.add(node.name,"unknown",None)
        self.generic_visit(node)

def imported(scope,node):
    if not isinstance(node,ast.Name):return None
    (kind,value),_=scope.lookup(node.id)
    return value if kind=="import" else None

def session_state(node,scope,depth=0):
    if depth>3:return False
    if unparse(node)=="st.session_state":return True
    if isinstance(node,ast.Name):
        (kind,value),owner=scope.lookup(node.id)
        return kind=="assignment" and session_state(value,owner,depth+1)
    return False

def session_locale(node,scope,depth=0):
    if depth>3:return False
    if isinstance(node,ast.Name):
        (kind,value),owner=scope.lookup(node.id)
        return kind=="assignment" and session_locale(value,owner,depth+1)
    return (isinstance(node,ast.Call) and imported(scope,node.func) in ((PACKAGE,"get_locale"),(PACKAGE+".locale","get_locale"))
            and len(node.args)==1 and not node.keywords and session_state(node.args[0],scope))

def function_def(tree,name):
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    return nodes[0] if len(nodes)==1 else None
def statements(fn):
    body=fn.body if fn is not None else []
    if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):body=body[1:]
    return body

def mappings(tree,name):
    result=None
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id==name:
            if result is not None:return {}
            try:result=ast.literal_eval(node.value)
            except (ValueError,TypeError):return {}
            if not isinstance(result,dict):return {}
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and unparse(node.value.func)==name+".update":
            if result is None or len(node.value.args)!=1 or node.value.keywords:return {}
            try:result.update(ast.literal_eval(node.value.args[0]))
            except (ValueError,TypeError):return {}
    return result or {}

class Contracts:
    def __init__(self,root):
        self.root=root;self.cache={}
    def contract(self,module,name):
        key=(module,name)
        if key in self.cache:return self.cache[key]
        self.cache[key]=self.read(module,name)
        return self.cache[key]
    def read(self,module,name):
        if module in DIRECT and name=="tr":return ("direct","")
        if not isinstance(module,str) or not module.startswith(PACKAGE+"."):return None
        file=self.root/Path(module.replace(".","/")+".py")
        if not file.is_file():return None
        tree=ast.parse(file.read_text(encoding="utf-8"))
        fn=function_def(tree,name);body=statements(fn)
        if not body:return None
        index=Index(tree,module)
        # Exact, known literal map adapters. Check actual implementation and
        # actual mapping, not a prefix guess or the function name alone.
        if (module,name) in MAPS:
            mapping,param=MAPS[(module,name)]
            expected=f"key = {mapping}.get({param})"
            ret=f"return tr(key, locale=get_locale(state)) if key else {param}"
            ret2=f"return tr(key, locale=get_locale(state)) if key is not None else {param}"
            if len(body)==2 and unparse(body[0])==expected and unparse(body[1]) in (ret,ret2):
                call=body[1].value.body
                scope=index.at[call]
                if imported(scope,call.func) not in ((PACKAGE+".translator","tr"),(PACKAGE,"tr")):return None
                if imported(scope,call.keywords[0].value.func)!=(PACKAGE+".locale","get_locale"):return None
                return ("map",mappings(tree,mapping))
            return None
        # F-Q14: exact reviewed production adapter blobs. These contracts
        # describe only literal dictionary hits or zero-field message calls.
        # A changed implementation must be reviewed again, not silently trusted.
        reviewed={
            "temperature":("93c43f5c27d0be0f5fdc730e7ae37ca8dc0c37e4",{
                "analysis_label":("map_locale","ANALYSIS_KEYS"),"metric_label":("map_locale","METRIC_KEYS"),"representation_label":("map_locale","REPRESENTATION_KEYS")}),
            "humidity":("27d2c7a8d08eac6a1b3ca174784f95e8bf9da513",{
                "analysis_label":("map_locale","ANALYSES"),"psych_option":("map_locale","PSYCH_OPTIONS")}),
            "wind":("2a9bad1597c629f3c5eb3e063465941feabb4a6a",{"label":("map_locale","LABELS")}),
            "precipitation":("f75577e0dbbee9e6b4ef037ed1069e97ee028b62",{"label":("map_locale","LABELS")}),
            "design":("a77e58d97d2895b39f4a96c43d8d9523db3af29a",{"shown":("map_locale","LABELS")}),
            "hvac":("498429bfd8d9375ec5d3b68ab76f778d357fe8e8",{"shown":("map_locale","LABELS")}),
            "passive":("a911f5772ba2839637684494e0af688a5b96d052",{"shown":("map_locale","LABELS")}),
            "shading_geometry":("b33854ec48c92b7903b908275299c7e7df602548",{"shown":("map_locale","LABELS")}),
            "solar_final":("1c63a9e902655fe24ac65a2b6541d79cb392c2c9",{"label":("map_locale","LABELS")}),
            "ui":("2ef2a41cac70c5261879809a01a296636e52d321",{
                "ui_text":("direct_state",""),"group_label":("map_locale","GROUP_MESSAGES"),
                "page_label":("map_locale","PAGE_MESSAGES"),"source_label":("map_locale","SOURCE_MESSAGES")}),
            "filters":("8628642af0caa196594397412b45d6880bfe2bcf",{
                "filter_option":("map","_OPTIONS")}),
            "explorer":("2d97e74481bc612c2454d391042aa326939551cb",{
                "label":("map_locale","LABELS"),"option_label":("map_locale","LABELS")}),
            "settings":("436e454b22a663a37a86690603dd9cc9d7ca0fa5",{
                "setting_message":("prefix_state","settings.")}),
            "runtime":("3c5a021a154786ad2813b3108de9b2248eb8d0cc",{
                "historical_message":("prefix_state","historical."),
                "diagnostics_text":("prefix_state","diagnostics.")}),
            "provider":("5953f58897a57f1db07b6186de32afe72fa1a99b",{
                "provider_message":("prefix_state","provider.")}),
        }.get(module.rsplit(".",1)[-1])
        if reviewed and name in reviewed[1]:
            data=file.read_bytes()
            sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
            if sha!=reviewed[0]:return None
            typ,value=reviewed[1][name]
            if typ in ("map","map_locale"):
                mapped=mappings(tree,value)
                if module==PACKAGE+".explorer" and value=="LABELS":
                    # R2.48: the only nonliteral part of this reviewed map is
                    # the atmospheric registry. Verify its exact AST and
                    # reconstruct from the literal source-field tuples.
                    nodes=[n.value for n in tree.body if isinstance(n,ast.Assign)
                           and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
                           and n.targets[0].id=="LABELS"]
                    if len(nodes)!=1 or not isinstance(nodes[0],ast.Dict):return None
                    expected=ast.parse('{label: "source_parity.atmosphere_" + key for label, (_, _, key) in ATMOSPHERIC_QUANTITIES.items()}',mode="eval").body
                    mapped={}
                    for key,val in zip(nodes[0].keys,nodes[0].values):
                        if key is None:
                            if ast.dump(val)!=ast.dump(expected):return None
                            registry=mappings(tree,"ATMOSPHERIC_QUANTITIES")
                            if not registry or not all(isinstance(v,tuple) and len(v)==3 and all(isinstance(s,str) for s in v) for v in registry.values()):return None
                            mapped.update({k:"source_parity.atmosphere_"+v[2] for k,v in registry.items()})
                        else:
                            try:mapped[ast.literal_eval(key)]=ast.literal_eval(val)
                            except (ValueError,TypeError):return None
                if not mapped:return None
                if module==PACKAGE+".filters":mapped={k:"filters."+v for k,v in mapped.items()}
                prefixes={"precipitation":"precip.","design":"design.","hvac":"hvac.","passive":"passive.","shading_geometry":"shading.geometry.","solar_final":"solar.final."}
                short=module.rsplit(".",1)[-1]
                if short in prefixes:mapped={k:prefixes[short]+v for k,v in mapped.items()}
                # F-Q16: actual runtime admission of direct map hits only.
                # Verify the loaded module is byte-identical to the reviewed
                # candidate file, including the calendar/fallback behavior.
                if short in prefixes or short in ("temperature","humidity","wind") or (short=="explorer" and name=="option_label"):
                    from importlib import import_module
                    from epw_climate_analyzer.i18n import get_translator,SUPPORTED_LOCALES
                    actual=import_module(module)
                    if Path(actual.__file__).read_bytes()!=data:return None
                    fn=getattr(actual,name)
                    verified={}
                    for canonical,key in mapped.items():
                        try:
                            if all(not get_translator(loc).schema[key]["fields"] and fn(canonical,loc)==get_translator(loc).render(key) for loc in SUPPORTED_LOCALES):
                                verified[canonical]=key
                        except (KeyError,ValueError,TypeError):
                            continue
                    mapped=verified
                return typ,mapped
            return typ,value
        # F-Q13: admit only literal hits in exact reviewed shared label maps.
        # Fallback chains are deliberately not inferred. Each direct map hit
        # bypasses the fallback, while the English fast path preserves the
        # supplied canonical English label.
        spec={
            (PACKAGE+".journey","shown"):("LABELS","",[
                "if not isinstance(value, str):\n    return value",
                "locale = get_locale(state)",
                "if locale == 'en':\n    return value",
                "if value in LABELS:\n    return tr(LABELS[value], locale=locale)",
                "label = comparison_label(value, locale)",
                "return extended_label(state, value) if label == value else label"]),
            (PACKAGE+".extended_surface","shown"):("LABELS","",[
                "if not isinstance(value, str):\n    return value",
                "locale = get_locale(state)",
                "if locale == 'en':\n    return value",
                "key = LABELS.get(value)",
                "return tr(key, locale=locale) if key else public_label(state, value)"]),
            (PACKAGE+".public_surface","shown"):("_LABELS","public.",[
                "if not isinstance(value, str) or get_locale(state) == 'en':\n    return value",
                "key = _LABELS.get(value)",
                "return message(state, key) if key else option_label(value, get_locale(state))"]),
            (PACKAGE+".comparison","shown"):("LABELS","compare.",[
                "return msg(LABELS[value], locale) if value in LABELS else calendar_label(value, locale)"]),
        }.get((module,name))
        if spec is not None:
            map_name,prefix,expected=spec
            if [unparse(n) for n in body]!=expected:return None
            args=fn.args
            is_locale=module==PACKAGE+".comparison"
            if [a.arg for a in args.args]!=(["value","locale"] if is_locale else ["state","value"]):return None
            if args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:return None
            for n in ast.walk(fn):
                if not isinstance(n,ast.Call):continue
                if unparse(n.func)=="get_locale" and imported(index.at[n],n.func) not in ((PACKAGE,"get_locale"),(PACKAGE+".locale","get_locale")):return None
                if unparse(n.func)=="tr" and imported(index.at[n],n.func) not in ((PACKAGE,"tr"),(PACKAGE+".translator","tr")):return None
            # Verify local prefix forwarder rather than trusting its name.
            if prefix:
                forwarder="msg" if is_locale else "message"
                expected_type="prefix_locale" if is_locale else "prefix_state"
                if self.contract(module,forwarder)!=(expected_type,prefix):return None
                for n in ast.walk(fn):
                    if isinstance(n,ast.Call) and unparse(n.func)==forwarder:
                        binding,_=index.at[n].lookup(forwarder)
                        if binding!=("function",function_def(tree,forwarder)):return None
            # No map rebinding or subscript/attribute mutation may invalidate
            # the literal dictionary. Existing comparison LABELS.update calls
            # are explicitly parsed by mappings().
            for n in ast.walk(tree):
                if isinstance(n,ast.Name) and n.id==map_name and isinstance(n.ctx,(ast.Store,ast.Del)):
                    if not any(isinstance(top,ast.Assign) and len(top.targets)==1 and top.targets[0] is n for top in tree.body):return None
                if isinstance(n,(ast.Attribute,ast.Subscript)) and isinstance(n.value,ast.Name) and n.value.id==map_name and isinstance(n.ctx,(ast.Store,ast.Del)):return None
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and unparse(n.func.value)==map_name and n.func.attr not in ("get","update"):return None
                if isinstance(n,ast.Call) and unparse(n.func)==map_name+".update" and not any(isinstance(top,ast.Expr) and top.value is n for top in tree.body):return None
            mapped=mappings(tree,map_name)
            if not mapped or any(not isinstance(k,str) or not isinstance(v,str) for k,v in mapped.items()):return None
            return ("map_locale" if is_locale else "map",{k:prefix+v for k,v in mapped.items()})
        # A simple message adapter returns tr("prefix."+key, locale=locale)
        # or tr(..., locale=get_locale(state)); permit empty **kwargs forwarding.
        if len(body)!=1 or not isinstance(body[0],ast.Return) or not isinstance(body[0].value,ast.Call):return None
        call=body[0].value;scope=index.at[call]
        if imported(scope,call.func) not in ((PACKAGE+".translator","tr"),(PACKAGE,"tr")):return None
        if len(call.args)!=1 or not isinstance(call.args[0],ast.BinOp) or not isinstance(call.args[0].op,ast.Add):return None
        prefix=literal(call.args[0].left)
        if prefix is None or not isinstance(call.args[0].right,ast.Name):return None
        pos=fn.args.posonlyargs+fn.args.args
        if len(pos)<2:return None
        loc=next((k.value for k in call.keywords if k.arg=="locale"),None)
        if unparse(loc)==pos[1].arg and call.args[0].right.id==pos[0].arg:return ("prefix_locale",prefix)
        if unparse(loc)==f"get_locale({pos[0].arg})" and call.args[0].right.id==pos[1].arg:
            if imported(scope,loc.func) not in ((PACKAGE+".locale","get_locale"),(PACKAGE,"get_locale")):return None
            return ("prefix_state",prefix)
        return None

def resolve(node,scope,index,contracts,override=None,depth=0):
    if depth>3 or not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name):return None
    (kind,value),owner=scope.lookup(node.func.id)
    def get_literal(arg):
        if override is not None and isinstance(arg,ast.Name) and arg.id==override[0]:return override[1]
        # Lexically proven prefix wrapper such as tr("atlas."+key,...).
        # Both operands must resolve to literal text; no dynamic guessing.
        if isinstance(arg,ast.BinOp) and isinstance(arg.op,ast.Add):
            left,right=get_literal(arg.left),get_literal(arg.right)
            return left+right if isinstance(left,str) and isinstance(right,str) else None
        return literal(arg)
    if kind=="function":
        # Simple local wrapper m(k, **values): return msg(k, locale, **values).
        # Only zero-field UI labels are admitted; dynamic substitutions remain open.
        fn=value;body=statements(fn)
        args=fn.args.posonlyargs+fn.args.args
        if len(args)!=1 or len(node.args)!=1 or node.keywords or not body or len(body)!=1 or not isinstance(body[0],ast.Return):return None
        key=get_literal(node.args[0])
        if key is None:return None
        result=resolve(body[0].value,index.at[body[0].value],index,contracts,(args[0].arg,key),depth+1)
        if result:return result[0],result[1]+["local wrapper "+fn.name],result[2]
        return None
    if kind!="import" or not value:return None
    contract=contracts.contract(*value)
    if not contract:return None
    typ,mapping=contract
    if typ=="direct":
        if len(node.args)!=1:return None
        key=get_literal(node.args[0])
        loc=next((k.value for k in node.keywords if k.arg=="locale"),None)
        if not session_locale(loc,scope):return None
    elif typ in ("prefix_locale","map_locale"):
        if len(node.args)!=2 or not session_locale(node.args[1],scope):return None
        part=get_literal(node.args[0]);key=(mapping.get(part) if typ=="map_locale" else mapping+part) if part is not None else None
    else:
        if len(node.args)!=2 or not session_state(node.args[0],scope):return None
        part=get_literal(node.args[1])
        key=mapping.get(part) if typ=="map" else part if typ=="direct_state" else mapping+part if part is not None else None
    if not isinstance(key,str):return None
    explicit_fields=[k.arg for k in node.keywords if k.arg not in ("locale",None)]
    if explicit_fields:return None
    # Forwarded **kwargs are safe only in a simple wrapper with no actual fields.
    if any(k.arg is None for k in node.keywords) and override is None:return None
    return key,[".".join(value)],typ

# Only literal structural punctuation is allowed around translated text.
# No unreviewed words, numbers, units, arbitrary HTML or formatted data.
STRUCTURE=re.compile(r"^[\s#*·:—–/|()…+\-.,;!?]*$")

def prove_expression(node,scope,index,contracts,depth=0):
    """Prove every visible text branch, not merely the presence of a tr call."""
    if depth>8:return None
    if isinstance(node,ast.Constant) and isinstance(node.value,str):
        return [] if STRUCTURE.fullmatch(node.value) else None
    def prove(child):
        return prove_expression(child,index.at.get(child,scope),index,contracts,depth+1)
    if isinstance(node,ast.Name):
        # Follow a unique lexical assignment, never an unknown parameter,
        # ambiguous/shadowed binding, loop target or free dynamic text.
        (kind,value),owner=scope.lookup(node.id)
        if kind=="assignment" and value is not None:
            return prove_expression(value,index.at.get(value,owner),index,contracts,depth+1)
        return None
    if isinstance(node,ast.IfExp):
        a,b=prove(node.body),prove(node.orelse)
        return a+b if a and b else None
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):
        a,b=prove(node.left),prove(node.right)
        return a+b if a is not None and b is not None else None
    if isinstance(node,ast.JoinedStr):
        out=[]
        for part in node.values:
            if isinstance(part,ast.FormattedValue):
                if part.conversion!=-1 or part.format_spec is not None:return None
                part=part.value
            p=prove(part)
            if p is None:return None
            out.extend(p)
        return out
    if isinstance(node,ast.Call):
        # A finite conditional key or mapped label: prove both alternatives
        # through the original exact lexical binding and same session locale.
        for i,arg in enumerate(node.args):
            if isinstance(arg,ast.IfExp):
                if literal(arg.body) is None or literal(arg.orelse) is None:return None
                branches=[]
                for branch in (arg.body,arg.orelse):
                    call=copy.copy(node)
                    call.args=[*node.args];call.args[i]=branch
                    evidence=prove_expression(call,scope,index,contracts,depth+1)
                    if not evidence:return None
                    branches.extend(evidence)
                return branches
        result=resolve(node,scope,index,contracts)
        return [result] if result is not None else None
    return None

def verified_adapter_sites(root,inventory,catalogs,schema):
    contracts=Contracts(root)
    cache={};verified=[];unresolved=Counter()
    for site in inventory["ui_sites"]:
        category=site["classification"]
        if category not in ("localization_adapter_candidate","computed_or_user_content_review","dynamic_template_review"):continue
        path=site["file"]
        if path not in cache:
            tree=ast.parse((root/path).read_text(encoding="utf-8"))
            index=Index(tree,module_name(path))
            calls=defaultdict(list)
            for n in ast.walk(tree):
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute):
                    label=n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("label","body","page_title","data")),None)
                    if label is not None:calls[(n.lineno,n.func.attr,unparse(label))].append(label)
            cache[path]=(index,calls)
        index,calls=cache[path]
        nodes=calls.get((site["line"],site["call"],site["expression"]),[])
        if len(nodes)!=1:
            unresolved["ambiguous_site"]+=1;continue
        n=nodes[0];proof=prove_expression(n,index.at[n],index,contracts)
        if not proof:
            reason="unproven_binding_or_dynamic_value" if category=="localization_adapter_candidate" else "unproven_composite_or_dynamic_text"
            unresolved[reason]+=1;continue
        keys=list(dict.fromkeys(key for key,chain,typ in proof))
        if any(key not in schema or schema[key]["fields"] or any(not isinstance(c.get(key),str) or not c[key].strip() for c in catalogs.values()) for key in keys):
            unresolved["schema_or_dynamic_fields"]+=1;continue
        values={key:{loc:c[key] for loc,c in catalogs.items()} for key in keys}
        chain=list(dict.fromkeys(step for key,steps,typ in proof for step in steps))
        digest=hashlib.sha256(repr(sorted((key,sorted(v.items())) for key,v in values.items())).encode()).hexdigest()
        verified.append({"site":site,"disposition":"localized_verified","evidence":f"Static wiring only: exact lexical binding {' -> '.join(chain)}; all text branches proven, session locale, literal keys {', '.join(keys)}, zero dynamic fields, four catalogues ({digest}). Linguistic and runtime verification remain independent.","key":keys[0] if len(keys)==1 else keys,"keys":keys,"adapter":chain,"catalogue_values":values[keys[0]] if len(keys)==1 else values})
    return verified,dict(unresolved)
