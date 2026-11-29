"""Compare D1-Q actual browser evidence between runtime configurations."""
import json
from pathlib import Path
import sys

def main():
    a,b=(json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:])
    required={f"{lang}:{metric}" for lang in ("en","de","es","ru") for metric in ("hours","days")}
    assert not a["failed"] and not b["failed"]
    assert set(a["degreeEvidence"])==set(b["degreeEvidence"])==required
    for key in sorted(required):
        x,y=a["degreeEvidence"][key],b["degreeEvidence"][key]
        for field in ("arrays","figure","layout","interpretation"):
            assert x[field]==y[field],f"{key}: runtime divergence in {field}"
        print(f"PASS {key}: arrays, full figure, layout and interpretation")
    print("PASS: 8/8 matched degree observations across native and persistent runtime")
    explorer={f"{lang}:{kind}" for lang in ("en","de","es","ru") for kind in ("profile","heatmap","histogram","duration","box","violin","diurnal","ridge","amplitude","occurrence")}
    assert set(a["explorerEvidence"])==set(b["explorerEvidence"])==explorer
    for key in sorted(explorer):
        assert a["explorerEvidence"][key]==b["explorerEvidence"][key],f"Explorer runtime divergence: {key}"
        print(f"PASS explorer {key}")
    print("PASS: 40/40 matched explorer observations")
    required={f"{lang}:{kind}" for lang in ("en","de","es","ru") for kind in ("threshold","ground","ranking","cumulative")}
    assert set(a["specificEvidence"])==set(b["specificEvidence"])==required
    for key in sorted(required):
        x,y=a["specificEvidence"][key],b["specificEvidence"][key]
        assert set(x)==set(y), f"Temperature evidence schema divergence: {key}"
        differences=[field for field in sorted(x) if x[field]!=y[field]]
        if differences:
            for field in differences:
                print(f"DIVERGENCE {key} {field}: native={str(x[field])[:300]} persistent={str(y[field])[:300]}",flush=True)
        assert not differences,f"Temperature-specific runtime divergence: {key} fields={differences}"
        print(f"PASS temperature {key}")
    print("PASS: 16/16 matched temperature-specific observations")
    required={f"{lang}:{q}:{kind}" for lang in ("en","de","es","ru") for q in ("ratio","rh") for kind in ("profile","heatmap","histogram")}
    assert set(a["humidityEvidence"])==set(b["humidityEvidence"])==required
    for key in sorted(required):
        assert a["humidityEvidence"][key]==b["humidityEvidence"][key],f"Humidity runtime divergence: {key}"
        print(f"PASS humidity {key}")
    print("PASS: 24/24 matched humidity observations")
if __name__=="__main__":
    main()
