"""Host-side supervised Docker qualification, preserving terminal evidence.
Run outside the 1536 MiB container. Never turn OOM/timeout into a safe refusal."""
import argparse
import json
import subprocess
from pathlib import Path
from time import monotonic,sleep
from scripts.r247a_incidents import atomic_json

def docker(*args,check=True):
    return subprocess.run(["docker",*args],capture_output=True,text=True,check=check)

def inspect(name):
    return json.loads(docker("inspect",name).stdout)[0]

def cgroup_path(pid):
    try:
        line=next(x for x in Path(f"/proc/{pid}/cgroup").read_text().splitlines() if x.startswith("0::"))
        return Path("/sys/fs/cgroup")/line.split("::",1)[1].lstrip("/")
    except (OSError,StopIteration):
        return None

def sample(root):
    if root is None:return None
    try:
        return {"current":int((root/"memory.current").read_text()),
                "peak":int((root/"memory.peak").read_text()),
                "events":{k:int(v) for k,v in (l.split() for l in (root/"memory.events").read_text().splitlines())}}
    except (OSError,ValueError):
        return None

def classify(state,timed_out,report):
    if state.get("OOMKilled"):return "OOM_KILLED"
    if timed_out:return "TIMEOUT"
    if state.get("Running"):return "RUNNING_AT_INSPECTION"
    if state.get("ExitCode")!=0:return "PROCESS_FAILURE"
    if not report or report.get("status")=="RUNNING":return "INCOMPLETE_RECEIPT"
    if report.get("status") not in ("PASS","PARTIAL","SAFE_REFUSAL"):return "CASE_FAILURE"
    return "COMPLETE"

def run(args):
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    name=args.name
    execution={"schema":1,"case":args.case,"timeout_seconds":args.timeout,"status":"RUNNING"}
    atomic_json(out/"execution.json",execution)
    started=monotonic();timed_out=False;last=None;samples=0;peak=0;wait=None
    try:
        docker("start",name)
        initial=inspect(name)
        root=cgroup_path(initial["State"]["Pid"])
        wait=subprocess.Popen(["docker","wait",name],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        with (out/"cgroup-samples.jsonl").open("w",encoding="utf-8") as f:
            while wait.poll() is None:
                current=sample(root)
                if current is not None:
                    last=current;samples+=1;peak=max(peak,current["peak"])
                    f.write(json.dumps({"elapsed_seconds":monotonic()-started,**current})+"\n");f.flush()
                if monotonic()-started>=args.timeout:
                    timed_out=True
                    docker("stop","--time","10",name,check=False)
                    break
                sleep(1)
        stdout,stderr=wait.communicate(timeout=30)
        current=sample(root)
        if current is not None:
            last=current;samples+=1;peak=max(peak,current["peak"])
            with (out/"cgroup-samples.jsonl").open("a",encoding="utf-8") as f:
                f.write(json.dumps({"elapsed_seconds":monotonic()-started,**current})+"\n")
        execution["docker_wait"]={"returncode":wait.returncode,"stdout":stdout.strip(),"stderr":stderr.strip()}
    except Exception as exc:
        execution["supervisor_error"]=repr(exc)
        docker("stop","--time","10",name,check=False)
    finally:
        try:
            d=inspect(name);atomic_json(out/"docker-inspect.json",[d])
            report=None
            try:report=json.loads((out/"report.json").read_text())
            except (OSError,ValueError):pass
            status=classify(d["State"],timed_out,report)
            last_event=None
            try:
                with (out/"acquisition.jsonl").open(encoding="utf-8") as f:
                    for line in f:
                        try:last_event=json.loads(line)
                        except ValueError:pass
            except OSError:pass
            execution.update(status=status,container_state=d["State"],last_acquisition_event=last_event,
                memory_limit=d["HostConfig"]["Memory"],memory_swap=d["HostConfig"]["MemorySwap"],
                sampled_peak_bytes=peak or None,memory_samples=samples,last_cgroup_sample=last,
                elapsed_seconds=monotonic()-started,report_status=report.get("status") if report else None)
        except Exception as exc:
            execution.update(status="INSPECTION_FAILURE",inspection_error=repr(exc))
        logs=docker("logs",name,check=False)
        (out/"container.log").write_text(logs.stdout+logs.stderr,encoding="utf-8")
        print(logs.stdout,flush=True)
        if logs.stderr:print(logs.stderr,flush=True)
        atomic_json(out/"execution.json",execution)
        print("R247A EXECUTION "+json.dumps(execution,default=str),flush=True)
        docker("rm","-f",name,check=False)
    return execution["status"]=="COMPLETE" and not execution.get("supervisor_error") and execution.get("memory_limit")==1536*1024**2 and execution.get("memory_swap")==1536*1024**2

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--name",required=True);p.add_argument("--out",required=True)
    p.add_argument("--case",required=True);p.add_argument("--timeout",type=int,required=True)
    raise SystemExit(0 if run(p.parse_args()) else 1)
