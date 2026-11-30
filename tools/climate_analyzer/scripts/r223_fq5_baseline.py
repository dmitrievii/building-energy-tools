"""Reuse only immutable, actually passed F-Q4 technical evidence."""
import json
import subprocess
from pathlib import Path

BASE="ddff7e7786d9e622b6e9c90f7304f262532a8720"
ALLOWED={
    ".github/workflows/climate-analyzer-r223-fq5.yml",
    "tools/climate_analyzer/scripts/r223_adapter_review.py",
    "tools/climate_analyzer/scripts/r223_fq5_audit.py",
    "tools/climate_analyzer/scripts/r223_fq5_baseline.py",
    "tools/climate_analyzer/scripts/r223_fq5_chart_local.mjs",
    "tools/climate_analyzer/tests/test_i18n_adapter_review.py",
    "tools/climate_analyzer/docs/R223_FQ5.md",
}
RUNS={
    46520857583:{"report","browser (0)","browser (1)","parity","domain (report-humidity)","domain (wind-nv)","domain (solar-sky)","domain (precipitation-utci)","domain (design-comparison)"},
    46520857148:{"utci-report","browser (0)","browser (1)","compare"},
    46520857202:{"inventory"},
    46520857085:{"shell (0)","shell (1)","compare"},
}
def gh(path):
    return json.loads(subprocess.check_output(["gh","api",path],text=True))
def main():
    subprocess.run(["git","merge-base","--is-ancestor",BASE,"HEAD"],check=True)
    changes=set(subprocess.check_output(["git","diff","--name-only",BASE,"HEAD"],text=True).splitlines())
    assert changes<=ALLOWED,sorted(changes-ALLOWED)
    import os
    repo=os.environ["GITHUB_REPOSITORY"]
    checked={}
    for run,names in RUNS.items():
        path=f"repos/{repo}/actions/runs/{run}"
        data=gh(path)
        assert data["head_sha"]==BASE and data["status"]=="completed"
        jobs=gh(path+"/jobs?per_page=100")["jobs"]
        good={j["name"]:j["id"] for j in jobs if j["conclusion"]=="success"}
        assert names<=good.keys(),(run,names-good.keys())
        checked[str(run)]={n:good[n] for n in sorted(names)}
    out=Path("fq5-baseline");out.mkdir(exist_ok=True)
    (out/"baseline.json").write_text(json.dumps({"baseline":BASE,"changed_paths":sorted(changes),"verified_jobs":checked},indent=2)+"\n")
    print("PASS F-Q4 source-identical scientific, Unicode, global and UTCI evidence; only focused audit/qualification files changed")
if __name__=="__main__":main()
