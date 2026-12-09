"""Strict prior-run provenance and exact changed-path reuse boundary."""
import json
import subprocess
from pathlib import Path
import os

ROOT=Path(__file__).resolve().parents[3]
manifest=json.loads((ROOT/"tools/climate_analyzer/validation/r247q_hf1_reused_jobs.json").read_text())
run=json.loads(Path("prior-run.json").read_text())
jobs=sum([json.loads(Path(f"prior-jobs-{p}.json").read_text())["jobs"] for p in (1,2)],[])
assert run["id"]==manifest["prior_run"] and run["head_sha"]==manifest["prior_head"]
assert run["status"]=="completed" and run["conclusion"]==manifest["prior_conclusion"]
assert len(jobs)==manifest["prior_total"] and len({j["id"] for j in jobs})==len(jobs)
observed={j["id"]:j for j in jobs}
assert sorted((j["id"],j["name"],j["conclusion"]) for j in jobs if j["conclusion"]!="success")==sorted((j["id"],j["name"],j["conclusion"]) for j in manifest["prior_failures"])
for expected in manifest["reused"]:
    j=observed[expected["id"]]
    assert j["name"]==expected["name"] and j["status"]=="completed" and j["conclusion"]=="success"
    assert j["head_sha"]==manifest["prior_head"]
head=os.environ["GITHUB_SHA"]
parent=subprocess.check_output(["git","rev-parse",head+"^"],cwd=ROOT,text=True).strip()
assert parent==manifest["prior_head"],"Evidence only valid for direct HF1 child"
paths=subprocess.check_output(["git","diff","--name-only",manifest["prior_head"],head],cwd=ROOT,text=True).splitlines()
assert sorted(paths)==manifest["allowed_changed_paths"],"Reuse scope changed"
module="tools/climate_analyzer/epw_climate_analyzer/measured_memory.py"
old=subprocess.check_output(["git","show",manifest["prior_head"]+":"+module],cwd=ROOT,text=True)
new=(ROOT/module).read_text()
a=new.index("def bound_analysis(");b=new.index("def chart_checkpoint(",a)
assert new[:a]+new[b:]==old,"Existing admission paths changed"
receipt={"status":"PASS","head":head,"prior_head":manifest["prior_head"],"prior_run":manifest["prior_run"],
         "reused_count":len(manifest["reused"]),"reused":manifest["reused"],"changed_paths":paths,
         "scope":"Unchanged application and original admission paths; all modified census cases rerun; all failed jobs and dependent aggregates requalified"}
Path("r247q-hf1-reuse.json").write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
