"""HF3 immutable evidence selection, complete pagination and exact archive validation."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[3]
REPO=os.environ["GITHUB_REPOSITORY"]
HEAD=os.environ["GITHUB_SHA"]
RUN=int(os.environ["GITHUB_RUN_ID"])
MANIFEST=json.loads((ROOT/"tools/climate_analyzer/validation/r247q_hf3_manifest.json").read_text())
SOURCES=MANIFEST["sources"]
ENTRIES=MANIFEST["entries"]
PREFIX=f"repos/{REPO}/actions/"
def api(path):
    return json.loads(subprocess.check_output(["gh","api",PREFIX+path],text=True))
def paginate(run,kind):
    rows=[]
    page=1
    while True:
        response=api(f"runs/{run}/{kind}?per_page=100&page={page}")
        batch=response[kind]
        rows.extend(batch)
        if len(batch)<100:
            assert len(rows)==response["total_count"], (run,kind,len(rows),response["total_count"])
            break
        page+=1
    assert len({x["id"] for x in rows})==len(rows)
    return rows
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
def job_receipt(j):
    return {k:j[k] for k in ("id","name","conclusion")}
def index_unique(rows,key,value):
    matches=[x for x in rows if x[key]==value]
    assert len(matches)==1,(key,value,len(matches))
    return matches[0]
def source_metadata(label,source):
    run=api(f"runs/{source['id']}")
    assert run["head_sha"]==source["sha"] and run["id"]==source["id"]
    assert run["status"]=="completed" and run["conclusion"]==source["conclusion"]
    jobs=paginate(source["id"],"jobs")
    arts=paginate(source["id"],"artifacts")
    assert len(jobs)==source["total_jobs"]
    assert sorted(map(job_receipt,jobs),key=lambda j:j["id"])==sorted(source["jobs"],key=lambda j:j["id"]),label
    assert len(arts)==source["total_artifacts"],label
    return jobs,arts
def check_artifact(a,run,sha):
    assert not a["expired"] and a["workflow_run"]["id"]==run and a["workflow_run"]["head_sha"]==sha
    assert a["digest"].startswith("sha256:") and len(a["digest"])==71
def download(entry,a,run,sha):
    check_artifact(a,run,sha)
    target=Path("evidence")/entry["group"]/entry["name"]
    assert not target.exists(),target
    target.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as temp:
        archive=Path(temp)/"artifact.zip"
        subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","3","--retry-all-errors","--connect-timeout","20","--max-time","180","-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json","-o",str(archive),f"https://api.github.com/{PREFIX}artifacts/{a['id']}/zip"],check=True)
        digest="sha256:"+hashlib.file_digest(archive.open("rb"),"sha256").hexdigest()
        assert digest==a["digest"], (entry["name"],digest,a["digest"])
        with zipfile.ZipFile(archive) as z:
            seen=set()
            for item in z.infolist():
                p=Path(item.filename)
                assert not p.is_absolute() and ".." not in p.parts and not stat.S_ISLNK(item.external_attr>>16)
                assert item.filename not in seen
                seen.add(item.filename)
            z.extractall(target)
    return {"name":entry["name"],"group":entry["group"],"source":entry["source"],"run":run,"head":sha,"artifact_id":a["id"],"digest":a["digest"],"job":entry["job"]}
def main():
    assert git("rev-parse",HEAD+"^")==SOURCES["hf2"]["sha"]
    assert git("rev-parse",SOURCES["hf2"]["sha"]+"^")==SOURCES["hf1"]["sha"]
    assert git("rev-parse",SOURCES["hf1"]["sha"]+"^")==SOURCES["q"]["sha"]
    assert set(git("diff","--name-only",SOURCES["hf2"]["sha"],HEAD).splitlines())==set([".github/workflows/climate-analyzer-r247q-hf3.yml","tools/climate_analyzer/scripts/r247q_hf3_evidence.py","tools/climate_analyzer/validation/r247q_hf3_manifest.json","tools/climate_analyzer/docs/R247Q_HF3_EVIDENCE_RECOVERY.md"])
    assert set(git("diff","--name-only",SOURCES["hf1"]["sha"],SOURCES["hf2"]["sha"]).splitlines())==set([".github/workflows/climate-analyzer-r247q-hf2.yml","tools/climate_analyzer/docs/R247Q_HF2_NATIVE_RECOVERY.md","tools/climate_analyzer/scripts/mem_perf_r11_endurance.mjs","tools/climate_analyzer/scripts/mem_perf_r11_native_gate.mjs","tools/climate_analyzer/scripts/mem_perf_r11_native_gate.test.mjs","tools/climate_analyzer/scripts/mem_perf_r11_profile.py","tools/climate_analyzer/tests/test_r247q_hf1.py"])
    old_manifest=json.loads((ROOT/"tools/climate_analyzer/validation/r247q_hf1_reused_jobs.json").read_text())
    assert sorted(git("diff","--name-only",SOURCES["q"]["sha"],SOURCES["hf1"]["sha"]).splitlines())==old_manifest["allowed_changed_paths"]
    module="tools/climate_analyzer/epw_climate_analyzer/measured_memory.py"
    old=git("show",SOURCES["q"]["sha"]+":"+module)
    new=(ROOT/module).read_text().strip()
    a=new.index("def bound_analysis(");b=new.index("def chart_checkpoint(",a)
    assert new[:a]+new[b:]==old
    assert all(v["result"]=="success" for v in json.loads(os.environ["NEEDS"]).values())
    meta={k:source_metadata(k,v) for k,v in SOURCES.items()}
    meta["current"]=(paginate(RUN,"jobs"),paginate(RUN,"artifacts"))
    assert api(f"runs/{RUN}")["head_sha"]==HEAD
    qjobs=meta["q"][0]
    for e in old_manifest["reused"]:
        j=index_unique(qjobs,"id",e["id"])
        assert j["name"]==e["name"] and j["conclusion"]=="success" and j["head_sha"]==SOURCES["q"]["sha"]
    assert len(old_manifest["reused"])==79
    plans=[]
    for entry in ENTRIES:
        orig=entry["original"]
        jobs,arts=meta[orig["source"]]
        j=index_unique(jobs,"id",orig["job_id"])
        a=index_unique(arts,"id",orig["artifact_id"])
        assert j["name"]==entry["job"] and j["conclusion"]==entry["conclusion"] and j["head_sha"]==SOURCES[orig["source"]]["sha"]
        assert a["name"]==entry["name"] and a["digest"]==orig["digest"]
        check_artifact(a,SOURCES[orig["source"]]["id"],SOURCES[orig["source"]]["sha"])
        label=entry["source"];jobs,arts=meta[label]
        j=index_unique(jobs,"name",entry["job"]);a=index_unique(arts,"name",entry["name"])
        run,sha=(RUN,HEAD) if label=="current" else (SOURCES[label]["id"],SOURCES[label]["sha"])
        assert j["status"]=="completed" and j["conclusion"]==entry["conclusion"] and j["head_sha"]==sha
        if label!="current":
            assert j["id"]==entry["job_id"] and a["id"]==entry["artifact_id"] and a["digest"]==entry["digest"]
        plans.append((entry,a,run,sha))
    assert len({e["name"] for e in ENTRIES})==len(ENTRIES)==101
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        receipts=list(pool.map(lambda p:download(*p),plans))
    hf1=json.loads(Path("evidence/hf1/r247q-hf1-reuse/r247q-hf1-reuse.json").read_text())
    assert hf1["status"]=="PASS" and hf1["head"]==SOURCES["hf1"]["sha"] and hf1["reused_count"]==79 and hf1["prior_head"]==SOURCES["q"]["sha"] and hf1["reused"]==old_manifest["reused"]
    hf2=json.loads(Path("evidence/hf2/r247q-hf2-targeted/r247q-hf2-targeted.json").read_text())
    assert hf2["status"]=="PASS" and hf2["head"]==SOURCES["hf2"]["sha"] and hf2["parent"]==SOURCES["hf1"]["sha"] and hf2["cycles"]==50 and hf2["figure_cases"]==14 and hf2["psychrometric_parity"] is True
    experiments=[r for r in receipts if r["group"] in ("census","b","c","d","e")]
    fresh=sum(r["source"]=="current" for r in experiments)
    assert fresh==15 and len(experiments)-fresh==82
    receipt={"status":"PASS","head":HEAD,"fresh_experiments":fresh,"retained_experiments":len(experiments)-fresh,"retained_q_jobs":79,"hf2_cycles":50,"hf2_figures":14,"artifacts":receipts}
    Path("r247q-hf3-evidence.json").write_text(json.dumps(receipt,indent=2))
    print(json.dumps({k:v for k,v in receipt.items() if k!="artifacts"},indent=2))
if __name__=="__main__":
    main()
