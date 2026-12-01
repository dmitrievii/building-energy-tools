"""Reconcile current-SHA integrated and specialist qualification, never old source."""
import json
import os
import subprocess
import time
from pathlib import Path

REQUIRED={
    "climate-analyzer-r223-global.yml":{"report","browser (0)","browser (1)","parity","domain (report-humidity)","domain (wind-nv)","domain (solar-sky)","domain (precipitation-utci)","domain (design-comparison)"},
    "climate-analyzer-r223-utci-q.yml":{"utci-report","browser (0)","browser (1)","compare"},
    "climate-analyzer-r223-sky.yml":{"sky-report","browser (0)","browser (1)","compare"},
    "climate-analyzer-r223-inventory.yml":{"inventory"},
    "climate-analyzer-r223-shell.yml":{"shell (0)","shell (1)","compare"},
}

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
            if not matches:
                pending.append(workflow+": missing current-SHA run");continue
            run=max(matches,key=lambda r:r["id"])
            jobs=gh(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
            by_name={j["name"]:j for j in jobs}
            record={"run_id":run["id"],"head_sha":run["head_sha"],"jobs":{}}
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
    print("PASS current-SHA integrated, Sky, UTCI, shell and inventory technical jobs; final admission remains independent")
if __name__=="__main__":main()
