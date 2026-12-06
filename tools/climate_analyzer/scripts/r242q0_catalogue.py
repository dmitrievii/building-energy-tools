"""Reacquire all official station catalogues, verify and stage a new seed.

Do not overwrite the committed seed or production files. The staged seed
is eligible for later promotion only after all official gates pass.
"""
from pathlib import Path
from hashlib import sha256
import json
from epw_climate_analyzer import measured_startup as store
from epw_climate_analyzer import measured_integration as at
from epw_climate_analyzer.dwd_provider import COLLECTIONS

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    target=out/"measured-v1.sqlite"
    snapshot=store.build_snapshot()
    errors=snapshot.get("errors",{})
    report={"errors":errors,"providers":sorted(snapshot["catalogues"])}
    try:
        if errors:raise ValueError("Official provider acquisition incomplete")
        if set(snapshot["at_meta"])!=set(at.AT_KEYS):raise ValueError("Incomplete GeoSphere native collections")
        if set(snapshot["de_meta"])!=set(COLLECTIONS):raise ValueError("Incomplete DWD native collections")
        receipt=store.write_snapshot(target,snapshot,require_complete=True)
        index=store.read_index(target)
        gaps=store.catalogue_gaps(index)
        report.update(manifest=receipt,gaps=gaps)
        if gaps:raise ValueError("Official product catalogue incomplete")
        for provider in index["catalogues"]:store.read_details(index,provider)
        report.update(status="PASS",stations=len(index["measured"]),size=target.stat().st_size,
                      sha256=sha256(target.read_bytes()).hexdigest())
    except Exception as exc:
        report.update(status="FAIL",error=str(exc))
        if target.exists():target.unlink()
    (out/"qualification.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    print(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    return report["status"]=="PASS"

if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242q0-catalogue")) else 1)
