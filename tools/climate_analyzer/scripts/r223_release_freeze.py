"""R2.23 FINAL: pinned technical evidence, residual linguistic debt retained.
Only this exact, source-equivalent release may reuse the recorded runs.
No public deployment or publication-rights decision is made here.
"""
import json
import os
import subprocess
from pathlib import Path
from r223_final_admission import evaluate, qualification_status, source_fingerprint

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "tools/climate_analyzer"
UI_SHA = "3e01d590deadb15b37ccf7f097535905c8204772"
SOLAR_SHA = "c0cd65bee008ff2653676401e336809852f01394"
RUNS = {
    "climate-analyzer-r223-solar.yml": 46674945845,
    "climate-analyzer-r223-adaptive-q.yml": 46674945912,
    "climate-analyzer-r223-hvac.yml": 46674945718,
    "climate-analyzer-r223-passive-comparison-q.yml": 46674945857,
    "climate-analyzer-r223-report.yml": 46674946006,
    "climate-analyzer-r223-comparison.yml": 46674945919,
    "climate-analyzer-r223-precipitation.yml": 46674945848,
    "climate-analyzer-r223-hvac-q.yml": 46674945743,
    "climate-analyzer-r223-sky.yml": 46674946174,
    "climate-analyzer-r223-shell.yml": 46674945870,
    "climate-analyzer-r223-global.yml": 46674946122,
    "climate-analyzer-r223-shading-q.yml": 46674945364,
    "climate-analyzer-r223-utci-q.yml": 46674945370,
    "climate-analyzer-r223-precipitation-q.yml": 46674945292,
    "climate-analyzer-r223-wind-nv.yml": 46674945198,
    "climate-analyzer-r223-comparison-q.yml": 46674945430,
    "climate-analyzer-r223-humidity-report.yml": 46674945846,
    "climate-analyzer-r223-utci.yml": 46674945415,
    "climate-analyzer-r223-inventory.yml": 46674945426
}
FOCUSED_RUN = 46674946185
SOLAR_RUN = 46670004367
AUDIT_ARTIFACT = 15502494369
RELEASE_PATHS = set([".github/workflows/climate-analyzer-r223-final.yml","tools/climate_analyzer/scripts/r223_release_freeze.py","tools/climate_analyzer/docs/R223_FINAL.md"])
UI_PATHS = set(["tools/climate_analyzer/app.py","tools/climate_analyzer/epw_climate_analyzer/i18n/ui.py","tools/climate_analyzer/epw_climate_analyzer/sidebar_layout.py","tools/climate_analyzer/scripts/r223_adapter_review.py","tools/climate_analyzer/scripts/r223_adaptive_browser.mjs","tools/climate_analyzer/scripts/r223_comparison_browser.mjs","tools/climate_analyzer/scripts/r223_fq5_chart_local.mjs","tools/climate_analyzer/scripts/r223_global_browser.mjs","tools/climate_analyzer/scripts/r223_hvac_browser.mjs","tools/climate_analyzer/scripts/r223_precipitation_browser.mjs","tools/climate_analyzer/scripts/r223_provider_browser.mjs","tools/climate_analyzer/scripts/r223_shading_browser.mjs","tools/climate_analyzer/scripts/r223_shell_browser.mjs","tools/climate_analyzer/scripts/r223_sky_browser.mjs","tools/climate_analyzer/scripts/r223_solar_browser.mjs","tools/climate_analyzer/scripts/r223_utci_browser.mjs","tools/climate_analyzer/scripts/r223_wind_nv_browser.mjs","tools/climate_analyzer/tests/test_i18n_shell.py"])
FOCUSED_JOBS = {"audit":142740080967,"browser (0)":142740080986,
                "browser (1)":142740081071,"parity":142748453997}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def git(*args):
    return subprocess.check_output(["git",*args], cwd=ROOT, text=True).strip()

def diff(prior, current):
    subprocess.check_call(["git","merge-base","--is-ancestor",prior,current],cwd=ROOT)
    return set(filter(None,git("diff","--name-only",prior,current).splitlines()))

def api(repo, suffix):
    return json.loads(subprocess.check_output(["gh","api",f"repos/{repo}/{suffix}"],text=True))

def run_evidence(repo, workflow, run_id, sha, required=None):
    run=api(repo,f"actions/runs/{run_id}")
    require(run["id"]==run_id and run["head_sha"]==sha and
            run["path"].split("@")[0]==".github/workflows/"+workflow,
            f"Wrong source/workflow for {run_id}")
    jobs=api(repo,f"actions/runs/{run_id}/jobs?per_page=100")["jobs"]
    if required is None:
        require(run["status"]=="completed" and run["conclusion"]=="success",
                f"Workflow not successful: {workflow}")
    else:
        for name,job_id in required.items():
            matches=[j for j in jobs if j["name"]==name and j["id"]==job_id]
            require(len(matches)==1 and matches[0]["status"]=="completed" and
                    matches[0]["conclusion"]=="success",f"Required job not successful: {name}")
    return {"workflow":workflow,"run_id":run_id,"head_sha":sha,
            "workflow_conclusion":run["conclusion"],
            "jobs":[{"id":j["id"],"name":j["name"],"conclusion":j["conclusion"]}
                    for j in jobs if required is None or j["name"] in required]}

def main():
    repo=os.environ["GITHUB_REPOSITORY"]
    sha=os.environ["GITHUB_SHA"]
    require(repo=="dmitrievii/building-energy-tools" and git("rev-parse","HEAD")==sha,"Wrong candidate checkout")
    release_diff=diff(UI_SHA,sha)
    solar_diff=diff(SOLAR_SHA,UI_SHA)
    require(release_diff==RELEASE_PATHS,"Release tree is not CI/documentation-only: "+str(sorted(release_diff^RELEASE_PATHS)))
    require(solar_diff==UI_PATHS,"Solar source reuse is not the reviewed selector-only delta: "+str(sorted(solar_diff^UI_PATHS)))
    evidence=[run_evidence(repo,w,r,UI_SHA) for w,r in RUNS.items()]
    evidence.append(run_evidence(repo,"climate-analyzer-r223-solar-final.yml",SOLAR_RUN,
                                 SOLAR_SHA,{"solar-final":142722314953}))
    evidence.append(run_evidence(repo,"climate-analyzer-r223-fq5.yml",FOCUSED_RUN,
                                 UI_SHA,FOCUSED_JOBS))
    artifact=api(repo,f"actions/artifacts/{AUDIT_ARTIFACT}")
    require(artifact["name"]=="r223-fq5-audit" and not artifact["expired"] and
            artifact["workflow_run"]["id"]==FOCUSED_RUN and
            artifact["workflow_run"]["head_sha"]==UI_SHA and
            artifact.get("digest")=="sha256:93f862ef51ec91fa5e7a9f5798f61ac3bbaad17b1a0dfb8c710996749f19f5ed",
            "Wrong or expired residual audit artifact")
    out=ROOT/"release-evidence";out.mkdir(exist_ok=True)
    subprocess.check_call(["gh","run","download",str(FOCUSED_RUN),"--repo",repo,
                           "--name","r223-fq5-audit","--dir",str(out/"audit")])
    audit=json.loads((out/"audit/residual-ui-audit.json").read_text(encoding="utf-8"))
    require(audit["catalog_keys"]==3506,"Unexpected translation catalogue size")
    require(not audit["coverage_inventory"]["unknown_literal_message_keys"],"Unknown localization keys")
    curated=json.loads((TOOL/"docs/R223_FQ_catalogue_review.json").read_text(encoding="utf-8"))
    review_path=TOOL/"docs/R223_FQ_review.json"
    review=json.loads(review_path.read_text(encoding="utf-8")) if review_path.exists() else {}
    result=evaluate(audit,review,{k:"success" for k in ("report","browser","parity","domain")},
                    sha,source_fingerprint(),curated)
    candidate=qualification_status(result,"candidate")
    require(candidate["gate_pass"] is True,"Technical or localization key admission blocked")
    strict=qualification_status(result,"release")
    # Explicit user-approved release policy: no silent change of strict review status.
    decision={"release":"R2.23 FINAL","candidate_sha":sha,"policy":"technical_production_with_linguistic_debt",
              "technical_pass":True,"production_admitted":True,
              "strict_linguistic_release_admitted":strict["release_admitted"],
              "runtime_linguistic_review_complete":result["runtime_review_complete"],
              "public_deployment_authorized":False,
              "verified_workflows":evidence,"selector_source_sha":UI_SHA,
              "solar_source_sha":SOLAR_SHA,"verified_release_delta":sorted(release_diff),
              "verified_solar_delta":sorted(solar_diff),"residual_audit":result}
    (out/"admission.json").write_text(json.dumps(decision,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in decision.items() if k not in ("residual_audit","verified_workflows")},indent=2))
    print("Residual review: ",result["reviewed"],"/",result["candidate_count"],
          "unresolved",result["unresolved"])
    print("PASS R2.23 FINAL technical production admission; linguistic debt retained")

if __name__=="__main__":
    main()
