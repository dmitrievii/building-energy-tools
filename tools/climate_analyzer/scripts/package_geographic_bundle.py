"""Package the admitted B database as independent deterministic gzip parts."""
import argparse,gzip,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from epw_climate_analyzer.geographic_distribution import digest
from epw_climate_analyzer.geographic_search import SCHEMA_VERSION,connect_index

def pack(source,receipt,bundle):
    source,receipt,bundle=Path(source),Path(receipt),Path(bundle)
    meta=json.loads(receipt.read_text(encoding="utf-8"))
    assert digest(source)==meta["database_sha256"]
    assert source.stat().st_size==meta["database_bytes"]
    assert meta["schema_version"]==SCHEMA_VERSION
    db=connect_index(source)
    try:
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert db.execute("SELECT count(*) FROM place").fetchone()[0]==meta["places"]
        assert db.execute("SELECT count(*) FROM alias").fetchone()[0]==meta["aliases"]
    finally:
        db.close()
    bundle.mkdir(parents=True,exist_ok=True)
    parts=[]
    with source.open("rb") as f:
        while True:
            # At most 1 MiB in Python at once; each part covers 16 MiB raw.
            first=f.read(1024*1024)
            if not first:break
            name=f"part-{len(parts):03d}.gz"
            path=bundle/name
            with path.open("wb") as raw, gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=6) as out:
                out.write(first)
                for _ in range(15):
                    block=f.read(1024*1024)
                    if not block:break
                    out.write(block)
            parts.append(dict(name=name,bytes=path.stat().st_size,sha256=digest(path)))
    manifest={**meta,"parts":parts,"source_run":46713509773,"source_artifact":15523103820}
    (bundle/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({k:manifest[k] for k in ("places","aliases","region_aliases","database_bytes","database_sha256")},indent=2))
    print("Compressed bundle bytes:",sum(p["bytes"] for p in parts))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source");p.add_argument("receipt");p.add_argument("bundle")
    a=p.parse_args()
    pack(a.source,a.receipt,a.bundle)
