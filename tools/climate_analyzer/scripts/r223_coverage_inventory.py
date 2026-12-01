"""F5D structural coverage inventory. A candidate is not a verified defect.

Conservative classifications are review queues, not blanket exemptions.
Only exact technical tokens are automatically classified as invariant.
"""
import ast
import re
from collections import Counter
from pathlib import Path

UI_CALLS={"caption","info","warning","error","success","selectbox","radio",
          "checkbox","slider","date_input","time_input","text_input","text_area",
          "multiselect","number_input","expander","markdown","header","subheader",
          "button","download_button","write","spinner","tabs","toggle","metric",
          "set_page_config","text","dataframe","table","code","select_slider",
          "file_uploader","form_submit_button","image"}
LOCALIZED={"tr","msg","m","ht","hm","dt","display","shown","label","ui_text",
           "setting_text","setting_message","filter_text","filter_option",
           "provider_text","provider_message","historical_text","historical_message",
           "diagnostics_text","option_label"}
INVARIANT={"EPW","CSV","JSON","PNG","SVG","PDF","HTML","ZIP","UTF-8","GHI",
           "DNI","DHI","UTCI","RSS","PID","UTC","SSP245","SSP585","GeoSphere Austria",
           "Climate Analyzer","Language"}
WIDGETS={"selectbox","multiselect","radio","select_slider"}
FIELDS={"name","legendgroup","title_text","xaxis_title","yaxis_title","legend_title",
        "hovertemplate","ticktext","text","title"}

def call_name(node):
    if isinstance(node,ast.Name):return node.id
    if isinstance(node,ast.Attribute):return node.attr
    return ""

def source(node):
    return ast.unparse(node) if node is not None else ""

def classify(node):
    if isinstance(node,ast.Constant) and isinstance(node.value,str):
        v=node.value.strip()
        if v in INVARIANT:return "exact_technical_or_product_token"
        if not re.search(r"[A-Za-z]{2,}",v):return "non_english_or_symbol_review"
        return "literal_review"
    if isinstance(node,ast.JoinedStr):return "dynamic_template_review"
    if isinstance(node,ast.Call) and call_name(node.func) in LOCALIZED:
        return "localization_adapter_candidate"
    if isinstance(node,(ast.List,ast.Tuple,ast.Dict)):return "structured_content_review"
    return "computed_or_user_content_review"

def location(path,root,node,functions):
    scopes=[f for f in functions if f.lineno<=node.lineno<=f.end_lineno]
    fn=max(scopes,key=lambda f:f.lineno).name if scopes else "<module>"
    return {"file":str(path.relative_to(root)),"function":fn,"line":node.lineno}

def inspect_tree(tree,path,root):
    functions=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    rows=[];widgets=[];figures=[];messages=[]
    for node in ast.walk(tree):
        loc=lambda:location(path,root,node,functions)
        if isinstance(node,ast.Call):
            name=call_name(node.func)
            if isinstance(node.func,ast.Attribute) and name in UI_CALLS:
                label=node.args[0] if node.args else next((k.value for k in node.keywords if k.arg in ("label","body","page_title","data")),None)
                if label is not None:
                    rows.append({**loc(),"call":name,"classification":classify(label),"expression":source(label)})
                if name in WIDGETS:
                    fmt=next((k.value for k in node.keywords if k.arg=="format_func"),None)
                    key=next((k.value for k in node.keywords if k.arg=="key"),None)
                    widgets.append({**loc(),"call":name,"classification":"formatted_native_widget_review" if fmt is not None else "native_widget_review","key":source(key),"format":source(fmt)})
            if name in ("localized_selectbox","localized_multiselect","localized_radio"):
                widgets.append({**loc(),"call":name,"classification":"shared_adapter_site","key":source(next((k.value for k in node.keywords if k.arg=="key"),None))})
            if name=="tr":
                key=node.args[0] if node.args else None
                if isinstance(key,ast.Constant) and isinstance(key.value,str):
                    messages.append({**loc(),"key":key.value})
            if name in ("update_layout","update_xaxes","update_yaxes","update_traces"):
                fields=[k.arg for k in node.keywords if k.arg in FIELDS]
                if fields:figures.append({**loc(),"kind":"figure_update_review","fields":fields,"expression":source(node)})
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t,ast.Attribute) and t.attr in FIELDS:
                    figures.append({**loc(),"kind":"attribute_write_review","fields":[t.attr],"expression":source(node)})
    return rows,widgets,figures,messages

def coverage_inventory(root,schema):
    rows=[];widgets=[];figures=[];messages=[]
    paths=[root/"app.py",*sorted((root/"epw_climate_analyzer").rglob("*.py"))]
    for path in paths:
        parsed=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
        a,b,c,d=inspect_tree(parsed,path,root)
        rows.extend(a);widgets.extend(b);figures.extend(c);messages.extend(d)
    missing=[r for r in messages if r["key"] not in schema]
    return {"files_scanned":len(paths),
            "ui_counts":dict(Counter(r["classification"] for r in rows)),
            "widget_counts":dict(Counter(r["classification"] for r in widgets)),
            "ui_sites":rows,"widget_sites":widgets,"figure_label_sites":figures,
            "literal_message_sites":messages,"unknown_literal_message_keys":missing,
            "review_contract":"Static AST inventory; receiver names can be non-Streamlit, adapters and canonical/user values require contextual review. Dynamic keys, table cells, generated text, direct builders and runtime locale parity are not proven by this inventory."}
