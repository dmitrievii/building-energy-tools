"""Evidence-bound review of specific global settings presentation sites.

Only reviewed source blobs, exact adapter calls and exact catalogue values
qualify. This is static label review, not a claim of full widget/runtime coverage.
"""
import ast
import hashlib

def blob_sha(path):
    data=path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def verified_settings_sites(root,inventory,catalogs,review):
    if blob_sha(root/"epw_climate_analyzer/i18n/settings.py")!=review.get("adapter_blob"):return []
    files={name:spec for name,spec in review.get("files",{}).items() if blob_sha(root/name)==spec.get("blob")}
    labels=review.get("labels",{})
    out=[]
    for site in inventory["ui_sites"]:
        spec=files.get(site["file"])
        if not spec or spec["function"]!=site["function"]:continue
        try:node=ast.parse(site["expression"],mode="eval").body
        except SyntaxError:continue
        if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name) or node.func.id!="setting_text" or len(node.args)!=2 or node.keywords:continue
        if ast.unparse(node.args[0])!="st.session_state":continue
        arg=node.args[1]
        if not isinstance(arg,ast.Constant) or not isinstance(arg.value,str):continue
        approved=labels.get(arg.value)
        if not approved:continue
        key=approved["key"]
        if set(approved["values"])!=set(catalogs) or any(catalogs[loc].get(key)!=v for loc,v in approved["values"].items()):continue
        out.append({"site":site,"disposition":"localized_verified","evidence":f"Reviewed {site['file']}:{site['line']} exact setting_text(st.session_state, {arg.value!r}) label; {key} exact EN/DE/ES/RU values and adapter/source blob matched. Label only; runtime/options not approved."})
    return out
