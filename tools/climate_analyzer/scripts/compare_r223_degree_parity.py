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
        assert a["specificEvidence"][key]==b["specificEvidence"][key],f"Temperature-specific runtime divergence: {key}"
        print(f"PASS temperature {key}")
    print("PASS: 16/16 matched temperature-specific observations")
if __name__=="__main__":
    main()
