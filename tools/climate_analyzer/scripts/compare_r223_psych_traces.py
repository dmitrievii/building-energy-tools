"""Trace-level diagnosis of exact psychrometric parity; no tolerance-based admission."""
import argparse,base64,json
from pathlib import Path
import numpy as np

def decode(v):
    if isinstance(v,dict) and "bdata" in v:
        a=np.frombuffer(base64.b64decode(v["bdata"]),dtype=np.dtype(v["dtype"]))
        if v.get("shape"):a=a.reshape(tuple(int(x.strip()) for x in str(v["shape"]).split(",")))
        return a
    return np.asarray(v,dtype=float)

def numeric_difference(a,b):
    if a==b:return None
    x,y=decode(a),decode(b)
    if x.shape!=y.shape:return {"shape_a":list(x.shape),"shape_b":list(y.shape)}
    finite=np.isfinite(x)&np.isfinite(y)
    unequal=(x!=y)&~(np.isnan(x)&np.isnan(y))
    info={"different_values":int(unequal.sum()),"different_nan_mask":int(np.count_nonzero(np.isnan(x)!=np.isnan(y))),
          "max_abs":float(np.max(np.abs(x[finite]-y[finite]))) if finite.any() else None}
    if unequal.any():
        i=int(np.flatnonzero(unequal)[0])
        info.update(first_index=i,first_a=float(x[i]),first_b=float(y[i]))
    return info

def main(root):
    differences=[]; cases=[]; legacy_differences=[]; upstream_differences=[]
    for locale in ("en","de","es","ru"):
        left,right=[json.loads((root/str(i)/(locale+"-psych-traces.json")).read_text()) for i in (0,1)]
        print(locale,"source_fields_equal",left.get("source_fields")==right.get("source_fields"),"index_equal",left.get("source_index")==right.get("source_index"),"pressure",left["pressure"],right["pressure"],flush=True)
        for k in ("source_fields","source_index","source_pressure","pressure"):
            if k not in left or k not in right or left[k]!=right[k]:
                differences.append({"locale":locale,"field":k,"missing":k not in left or k not in right})
        for section in ("source_values","upstream_legacy"):
            assert section in left and section in right, "Missing raw upstream evidence: "+section
            assert set(left[section])==set(right[section]), "Missing upstream fields"
            for field in left[section]:
                info=numeric_difference(left[section][field],right[section][field])
                if info is not None:
                    info.update(locale=locale,section=section,field=field)
                    print(json.dumps(info,ensure_ascii=False),flush=True)
                    (differences if section=="source_values" else upstream_differences).append(info)
        order=("histogram","sample_std","bandwidth","gaussian_kernel","convolution_x","convolution_y","mass_normalization")
        assert all(k in left.get("legacy_stages",{}) and k in right.get("legacy_stages",{}) for k in order),"Legacy stage evidence missing"
        changed=[k for k in order if left["legacy_stages"][k]!=right["legacy_stages"][k]]
        legacy_differences.append({"locale":locale,"first":changed[0] if changed else None,"all":changed})
        print("Legacy first divergence",locale,changed[0] if changed else "none",changed,flush=True)
        if len(left["traces"])!=len(right["traces"]):differences.append({"locale":locale,"field":"trace_count"})
        for a,b in zip(left["traces"],right["traces"]):
            if a["properties_hash"]!=b["properties_hash"]:differences.append({"locale":locale,"trace":a["index"],"name":a["name"],"field":"properties"})
            for k in sorted(set(a["arrays"])|set(b["arrays"])):
                av,bv=a["arrays"].get(k),b["arrays"].get(k)
                if av==bv:continue
                info={"locale":locale,"trace":a["index"],"name":a["name"],"field":k}
                try:
                    x,y=decode(av),decode(bv)
                    info.update(shape_a=list(x.shape),shape_b=list(y.shape))
                    if x.shape==y.shape:
                        finite=np.isfinite(x)&np.isfinite(y)
                        unequal=(x!=y)&~(np.isnan(x)&np.isnan(y))
                        info.update(different_values=int(unequal.sum()),different_nan_mask=int(np.count_nonzero(np.isnan(x)!=np.isnan(y))),
                                    max_abs=float(np.max(np.abs(x[finite]-y[finite]))) if finite.any() else None)
                        if unequal.any():
                            idx=tuple(np.argwhere(unequal)[0])
                            info.update(first_index=list(map(int,idx)),first_a=float(x[idx]),first_b=float(y[idx]))
                except (ValueError,TypeError,KeyError):pass
                differences.append(info)
                print(json.dumps(info,ensure_ascii=False),flush=True)
        cases.append(locale)
    (root/"trace-comparison.json").write_text(json.dumps({"locales":cases,"differences":differences,"legacy_differences":legacy_differences,"upstream_legacy_differences":upstream_differences},ensure_ascii=False,indent=2))
    summaries=[json.loads((root/str(i)/"summary.json").read_text()) for i in (0,1)]
    assert all(not x["failed"] and len(x["cases"])==4 for x in summaries)
    assert not differences,differences
    assert summaries[0]["cases"]==summaries[1]["cases"],"Full figure/context fingerprint mismatch"
    print("PASS 4/4 exact psychrometric runtime pairs")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);main(p.parse_args().root)
