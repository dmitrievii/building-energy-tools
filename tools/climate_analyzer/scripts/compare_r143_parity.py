"""Fail closed on missing/mismatched cross-arm real-app evidence."""
import json
import sys
from pathlib import Path

def compare(left,right):
    for value in (left,right):
        if value.get("schema")!="R143-EF" or value.get("error") or value.get("completed")!=value.get("cycles"):
            raise AssertionError("Incomplete scientific qualification")
        if value["cycles"]<4:raise AssertionError("Insufficient cycles")
        expected={f"{n}:scientific-{stage}" for n in range(1,value["cycles"]+1)
                  for stage in ("temperature-a","wind-a","temperature-b","solar-b")}
        expected|={f"{value['cycles']+1}:{stage}" for stage in ("concurrent-a","concurrent-b","concurrent-b-after-reset")}
        if set(value["observations"])!=expected:
            raise AssertionError("Incomplete stage coverage")
    a,b=left["observations"],right["observations"]
    # Optional diagnostic receipts are compared separately; original strict
    # fingerprint equality remains mandatory, with no ignored figure fields.
    def canonical(row):
        return {k:v for k,v in row.items() if k!="property_evidence"}
    differences=[key for key in sorted(a) if canonical(a[key])!=canonical(b[key])]
    def field_changes(x,y):
        return sorted(k for k in set(x)|set(y) if x.get(k)!=y.get(k))
    diagnostics={}
    for key in differences:
        x=a[key].get("property_evidence",{})
        y=b[key].get("property_evidence",{})
        changes=[]
        for group in ("displayed","saved"):
            l,r=x.get(group,[]),y.get(group,[])
            if len(l)!=len(r):
                changes.append({"group":group,"left_count":len(l),"right_count":len(r)})
            for i,(u,v) in enumerate(zip(l,r)):
                fields=field_changes(u["fields"],v["fields"]) if group=="displayed" else field_changes(u,v)
                if fields:changes.append({"group":group,"index":i,"key":u.get("key") if group=="displayed" else None,"fields":fields})
        diagnostics[key]=changes
    if differences:
        Path("scientific-property-differences.json").write_text(json.dumps(diagnostics,indent=2,ensure_ascii=False))
        for key,changes in diagnostics.items():
            print(key,json.dumps(changes,ensure_ascii=False)[:12000])
        raise AssertionError("Scientific/report digest mismatch: "+", ".join(differences))
    print(f"PASS: {len(a)} matched observations; exact figure data/layout, report content and context")

if __name__=="__main__":
    compare(*(json.loads(Path(p).read_text()) for p in sys.argv[1:]))
