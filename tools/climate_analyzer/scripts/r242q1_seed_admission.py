"""Verify the exact Q0 seed, not merely a new download or unverified cache."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from epw_climate_analyzer import measured_startup as store

EXPECTED="746bc1382085baa383cee3b5995d6fedda044479c2e6c0c81c526aa24d755971"
def admit(directory):
    target=directory/"measured-v1.sqlite"
    proof=json.loads((directory/"qualification.json").read_text())
    assert proof["status"]=="PASS" and proof["sha256"]==EXPECTED
    assert target.stat().st_size==2494464
    assert sha256(target.read_bytes()).hexdigest()==EXPECTED
    index=store.read_index(target)
    assert not index["errors"] and not store.catalogue_gaps(index)
    assert len(index["measured"])==8269
    for provider in index["catalogues"]:
        store.read_details(index,provider)
    result={"status":"PASS","source_run":47581038881,"source_artifact":15958577561,
        "sha256":EXPECTED,"generation":index["id"],"stations":len(index["measured"])}
    (directory/"q1_admission.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    admit(Path(sys.argv[1]))
