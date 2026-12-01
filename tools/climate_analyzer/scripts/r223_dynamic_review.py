"""F-Q6: exercise actual translator templates, including every plural form.

Sample rendering verifies the typed template contract, not the semantics of
arbitrary caller-supplied strings or complete runtime/linguistic coverage.
"""
from datetime import date,datetime
from decimal import Decimal
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES,get_translator
from epw_climate_analyzer.i18n.translator import plural_category

SAMPLES={"text":"⟦FQ6·ÄñЯ⟧","number":Decimal("1234.125"),"count":7,
         "date":date(2026,12,1),"datetime":datetime(2026,12,1,7,5)}
COUNTS=(0,1,2,5,11,21,22,25,Decimal("1.5"))

def render_dynamic_templates():
    results=[]
    for locale in SUPPORTED_LOCALES:
        t=get_translator(locale)
        for key,spec in t.schema.items():
            if not spec["fields"]:continue
            base={k:SAMPLES[v] for k,v in spec["fields"].items()}
            samples=COUNTS if spec["kind"]=="plural" else (None,)
            categories=set()
            for count in samples:
                fields=dict(base)
                if count is not None:
                    fields["count"]=count;categories.add(plural_category(count,locale))
                value=t.render(key,**fields)
                assert isinstance(value,str) and value.strip(),(locale,key)
                if "text" in spec["fields"].values():
                    assert SAMPLES["text"] in value,(locale,key,"missing text substitution")
                results.append({"locale":locale,"key":key,"count":str(count) if count is not None else None,"rendered":value})
            if spec["kind"]=="plural":
                assert categories==set(t.catalog[key]),(locale,key,categories)
    return {"scope":"Typed template sample rendering; not call-site, provider-content or linguistic approval.","render_count":len(results),"distinct_keys":len({r["key"] for r in results}),"results":results}
