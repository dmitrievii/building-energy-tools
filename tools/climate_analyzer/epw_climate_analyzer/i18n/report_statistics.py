"""F2 frozen numerical report records and locale-dependent presentation."""
from .translator import tr
from .formatting import format_number

def m(key,locale="en",**fields):
    return tr("report.stats."+key,locale=locale,**fields)
def n(value,locale,decimals=1,grouping=True):
    return format_number(float(value),locale=locale,decimals=decimals,grouping=grouping)
def render_fields(fields,locale):
    return {k:n(v[0],locale,v[1],v[2] if len(v)>2 else True) if isinstance(v,(tuple,list)) else str(v) for k,v in fields.items()}
def record(label,key,fields,valid,total):
    return {"label":label,"message":key,"fields":fields,"valid":int(valid),"selected":int(total)}
def display_record(row,locale):
    fields=render_fields(row["fields"],locale)
    if fields.get("unit")=="tenths":fields["unit"]=m("tenths",locale)
    return [m(row["label"],locale),m(row["message"],locale,**fields),n(row["valid"],locale,0)+" / "+n(row["selected"],locale,0)]
def display_records(rows,locale):
    return [display_record(r,locale) for r in rows]
def finding(key,**fields):
    return {"message":key,"fields":fields}
def findings_text(rows,locale):
    return "\n\n".join(m(r["message"],locale,**render_fields(r["fields"],locale)) for r in rows)

def standard_title(entry,locale):
    if entry[1]=="Shading analysis":
        # Retain previously qualified E8 naming.
        from .shading_integration import standard_title as shading_title
        return shading_title(entry,locale)
    return tr("report.standard."+entry[0],locale=locale)
