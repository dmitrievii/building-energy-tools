"""Reconcile technical jobs on current SHA or explicitly source-identical evidence."""
import json
import os
import subprocess
import time
from pathlib import Path

REQUIRED={
    "climate-analyzer-r223-global.yml":{"report","browser (0)","browser (1)","parity","domain (report-humidity)","domain (wind-nv)","domain (solar-sky)","domain (precipitation-utci)","domain (design-comparison)"},
    "climate-analyzer-r223-utci-q.yml":{"utci-report","browser (0)","browser (1)","compare"},
    "climate-analyzer-r223-sky.yml":{"sky-report","browser (0)","browser (1)","compare"},
    "climate-analyzer-r223-solar-final.yml":{"solar-final"},
    "climate-analyzer-r223-inventory.yml":{"inventory"},
    "climate-analyzer-r223-shell.yml":{"shell (0)","shell (1)","compare"},
}

# F-Q6 production localization is in a799481; the subsequent commits are
# audit-only. Exact changed-path checks are required before reusing a run.
# Global audit tests must include the signed-range correction at 60c0877.
REUSE={
    "climate-analyzer-r223-global.yml":("60c0877c809ce676aa0d27ee2d3c24e053d271dc",{
        "tools/climate_analyzer/scripts/r223_fq5_baseline.py","tools/climate_analyzer/docs/R223_FQ5.md"}),
    "climate-analyzer-r223-sky.yml":("a79948194e5175de035788aa7db7a3e2080bd863",{
        "tools/climate_analyzer/scripts/r223_fq5_baseline.py","tools/climate_analyzer/docs/R223_FQ5.md",
        "tools/climate_analyzer/scripts/r223_widget_review.py","tools/climate_analyzer/tests/test_i18n_fq6.py"}),
    "climate-analyzer-r223-utci-q.yml":("a79948194e5175de035788aa7db7a3e2080bd863",{
        "tools/climate_analyzer/scripts/r223_fq5_baseline.py","tools/climate_analyzer/docs/R223_FQ5.md",
        "tools/climate_analyzer/scripts/r223_widget_review.py","tools/climate_analyzer/tests/test_i18n_fq6.py"}),
}

def source_identical(workflow,sha):
    spec=REUSE.get(workflow)
    if not spec:return None
    prior,allowed=spec
    if prior==sha:return None
    if subprocess.run(["git","merge-base","--is-ancestor",prior,sha]).returncode:return None
    changed=set(subprocess.check_output(["git","diff","--name-only",prior,sha],text=True).splitlines())
    if not changed<=allowed:return None
    return prior,sorted(changed)

def gh(path):
    return json.loads(subprocess.check_output(["gh","api",path],text=True))

def main():
    repo=os.environ["GITHUB_REPOSITORY"];sha=os.environ["GITHUB_SHA"]
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==sha
    out=Path("fq5-baseline");out.mkdir(exist_ok=True)
    deadline=time.monotonic()+80*60
    while True:
        evidence={};pending=[];failed=[]
        for workflow,names in REQUIRED.items():
            runs=gh(f"repos/{repo}/actions/workflows/{workflow}/runs?head_sha={sha}&per_page=20")["workflow_runs"]
            matches=[r for r in runs if r["head_sha"]==sha]
            reuse=None
            if not matches:
                reuse=source_identical(workflow,sha)
                if reuse:
                    prior,_=reuse
                    candidates=gh(f"repos/{repo}/actions/workflows/{workflow}/runs?head_sha={prior}&per_page=20")["workflow_runs"]
                    matches=[r for r in candidates if r["head_sha"]==prior]
            if not matches:
                pending.append(workflow+": missing current-SHA or source-identical run");continue
            run=max(matches,key=lambda r:r["id"])
            jobs=gh(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
            by_name={j["name"]:j for j in jobs}
            record={"run_id":run["id"],"head_sha":run["head_sha"],"jobs":{},
                    "source_equivalence":None if reuse is None else {"verified_diff":reuse[1],"candidate_sha":sha}}
            for name in sorted(names):
                j=by_name.get(name)
                if j is None or j["status"]!="completed":
                    pending.append(workflow+":"+name);continue
                record["jobs"][name]={"id":j["id"],"conclusion":j["conclusion"]}
                if j["conclusion"]!="success":failed.append(workflow+":"+name+":"+str(j["conclusion"]))
            evidence[workflow]=record
        (out/"baseline.json").write_text(json.dumps({"candidate_sha":sha,"verified_workflows":evidence,"pending":pending,"failed":failed},indent=2)+"\n")
        print("Current-SHA evidence",json.dumps({"pending":pending,"failed":failed}),flush=True)
        if failed:raise SystemExit("Current-SHA technical qualification failed")
        if not pending:break
        if time.monotonic()>=deadline:raise SystemExit("Current-SHA evidence incomplete")
        time.sleep(60)
    print("PASS integrated, Solar, Sky, UTCI, shell and inventory technical jobs on current or explicitly source-identical evidence; final admission remains independent")
if __name__=="__main__":main()
