from scripts.r247a_incidents import exception_chain,atomic_json
from scripts.r247a_container_monitor import classify
import json

def test_classification_is_strict():
    state={"OOMKilled":False,"Running":False,"ExitCode":0}
    assert classify(state,False,{"status":"PASS"})=="COMPLETE"
    assert classify(state,False,{"status":"SAFE_REFUSAL"})=="COMPLETE"
    assert classify(state,False,None)=="INCOMPLETE_RECEIPT"
    assert classify(state,False,{"status":"RUNNING"})=="INCOMPLETE_RECEIPT"
    assert classify(state,True,{"status":"PASS"})=="TIMEOUT"
    assert classify({**state,"OOMKilled":True,"ExitCode":137},False,None)=="OOM_KILLED"
    assert classify({**state,"ExitCode":137},False,None)=="PROCESS_FAILURE"
    assert classify(state,False,{"status":"FAIL"})=="CASE_FAILURE"

def test_exception_chain_and_atomic_receipt(tmp_path):
    try:
        try:raise TimeoutError("underlying")
        except TimeoutError as e:raise RuntimeError("batch exhausted") from e
    except RuntimeError as e:
        result=exception_chain(e)
    assert [r["type"] for r in result]==["RuntimeError","TimeoutError"]
    target=tmp_path/"report.json"
    atomic_json(target,{"status":"RUNNING"})
    atomic_json(target,{"status":"PASS","chain":result})
    assert json.loads(target.read_text())["chain"][1]["message"]=="underlying"
    assert not (tmp_path/"report.json.tmp").exists()
