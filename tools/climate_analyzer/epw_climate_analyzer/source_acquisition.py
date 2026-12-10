"""R2.47B candidate: bounded public source transport and exact disk reuse.

Only the explicit measured-source scope enables caching; metadata, fixture
fetchers and evidence capture paths retain their existing semantics. Never
cache private datasets, Python objects, errors, or incomplete downloads.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from threading import RLock
import hashlib
import json
import os
import tempfile
import time
from urllib.parse import urlsplit
import pandas as pd

MIB=1024**2
BUDGET=512*MIB
ITEM_LIMIT=64*MIB
_TTL=900
_SCOPE=ContextVar("r247b_source_scope",default=None)
_LOCK=RLock()

def enabled():
    return os.environ.get("IGE_R247B_SOURCE_ACQUISITION","1")=="1"

def current():
    return _SCOPE.get()

@contextmanager
def source_scope(*,force=False):
    previous=current()
    if previous is not None or not (force or enabled()):
        yield previous
        return
    root=Path(os.environ.get("IGE_R247B_SOURCE_CACHE",str(Path(tempfile.gettempdir())/"ige-public-source-v1")))
    receipt={"network_requests":0,"network_bytes":0,"cache_hits":0,"cache_bytes":0,"cache_writes":0,
             "cache_errors":0,"assembly_merges":0}
    scope={"root":root,"receipt":receipt,"touched":set()}
    token=_SCOPE.set(scope)
    try:
        yield scope
    except BaseException:
        # A failed identity/schema/activation check must not pin the response.
        for path in scope["touched"]:
            try:path.unlink(missing_ok=True)
            except OSError:pass
        raise
    finally:
        _SCOPE.reset(token)

def _checkpoint(stage,extra):
    from .measured_memory import checkpoint
    return checkpoint(stage,extra)

def collect_chunks(chunks,limit,*,error="Source response exceeds byte budget"):
    """Read incrementally into a bounded spool, not a list of Python chunks."""
    if current() is None:
        data=bytearray()
        for chunk in chunks:
            if len(data)+len(chunk)>limit:raise ValueError(error)
            data.extend(chunk)
        return bytes(data)
    total=0;next_check=MIB
    with tempfile.SpooledTemporaryFile(max_size=MIB,mode="w+b") as f:
        for chunk in chunks:
            if not chunk:continue
            total+=len(chunk)
            if total>limit:raise ValueError(error)
            if total>=next_check:
                _checkpoint("Source transport buffering",4*MIB)
                next_check=total+MIB
            f.write(chunk)
        _checkpoint("Source byte materialization",8*MIB+total)
        f.seek(0)
        return f.read()

def _key(provider,url,params):
    return hashlib.sha256(json.dumps([1,provider,url,dict(params or {})],sort_keys=True,separators=(",",":")).encode()).hexdigest()

def _eligible(provider,url,params):
    p=urlsplit(url)
    if p.scheme!="https" or p.username or p.password or p.fragment:return False
    if provider=="dwd":return p.netloc=="opendata.dwd.de" and p.path.endswith(".zip") and not p.query
    if provider=="meteoswiss":
        from .meteoswiss import ROOT
        return p.netloc==urlsplit(ROOT).netloc and p.path.endswith(".csv") and "_meta_" not in p.path and not p.query
    if provider=="geosphere":
        from .geosphere import GEOSPHERE_API_HOST
        return p.netloc==GEOSPHERE_API_HOST and bool(params and all(k in params for k in ("station_ids","parameters","start","end")))
    return False

def _read(path,limit):
    with path.open("rb") as f:
        header=json.loads(f.readline(512))
        n=int(header["size"])
        if n<0 or n>min(limit,ITEM_LIMIT) or path.stat().st_size>n+512:raise ValueError("Invalid cache length")
        if not 0<=time.time()-float(header["created"])<=_TTL:raise ValueError("Expired source")
        _checkpoint("Cached source byte materialization",8*MIB+n)
        data=f.read(n+1)
        if len(data)!=n or hashlib.sha256(data).hexdigest()!=header["sha256"]:raise ValueError("Source checksum mismatch")
    return data

def _write(scope,path,data):
    if not data or len(data)>ITEM_LIMIT:return
    root=scope["root"]
    # One atomic file includes metadata and payload. The lock protects
    # writers in the single application process; separate processes may
    # race eviction, but no reader can observe a partially published entry.
    with _LOCK:
        root.mkdir(parents=True,exist_ok=True)
        entries=[]
        for f in root.glob("*.source"):
            try:
                st=f.stat()
                if time.time()-st.st_mtime>_TTL:
                    f.unlink(missing_ok=True);continue
                entries.append((st.st_mtime,st.st_size,f))
            except OSError:continue
        used=sum(n for _,n,f in entries if f!=path)
        for _,n,f in sorted(entries):
            if used+len(data)+512<=BUDGET:break
            if f==path:continue
            f.unlink(missing_ok=True);used-=n
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=root,prefix=".source-",delete=False) as out:
                tmp=Path(out.name)
                out.write(json.dumps({"created":time.time(),"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}).encode()+b"\n")
                out.write(data)
                out.flush()
            os.replace(tmp,path)
        finally:
            if tmp is not None:tmp.unlink(missing_ok=True)

def request_plan(rows,fields,*,provider,flags=0):
    """Report retained and transient widths independently. Keep the qualified
    conservative global admission floor until comparative memory evidence
    permits a smaller estimate; no widening by assumption."""
    from .measured_memory import request_bytes
    width=max(1,int(fields)+int(flags))
    decoded_width=max(width,24) if provider=="meteoswiss" else max(width+4,8) if provider=="dwd" else width
    return {"rows":int(rows),"selected_width":width,"decoded_width_estimate":decoded_width,
            "selected_float64_bytes":int(rows)*width*8,
            "conservative_admission_bytes":request_bytes(rows,fields,provider=provider,flags=flags)}

def source_bytes(provider,url,params,limit,fetch):
    scope=current()
    if scope is None or not _eligible(provider,url,params):return fetch()
    receipt=scope["receipt"]
    path=scope["root"]/(_key(provider,url,params)+".source")
    try:
        data=_read(path,limit)
    except FileNotFoundError:pass
    except (OSError,ValueError,KeyError,TypeError):
        receipt["cache_errors"]+=1
        try:path.unlink(missing_ok=True)
        except OSError:pass
    else:
        scope["touched"].add(path)
        receipt["cache_hits"]+=1;receipt["cache_bytes"]+=len(data)
        return data
    data=fetch()
    receipt["network_requests"]+=1;receipt["network_bytes"]+=len(data)
    try:
        _write(scope,path,data)
        if path.exists():
            scope["touched"].add(path);receipt["cache_writes"]+=1
    except OSError:
        receipt["cache_errors"]+=1
    return data

class FrameAssembly:
    """Incrementally consolidate compatible disjoint blocks.

    Preserve exact legacy final concat semantics for incompatible dtype,
    columns, metadata or overlapping labels. No coercion, gap filling,
    early duplicate removal, or sorting before the provider's final gate.
    Binary carry prevents repeatedly copying the entire growing prefix.
    """
    def __init__(self):
        self.blocks=[]
    def add(self,frame):
        self.blocks.append((1,frame))
        if current() is None:return
        while len(self.blocks)>1:
            na,a=self.blocks[-2];nb,b=self.blocks[-1]
            if na!=nb or a.empty or b.empty or not a.columns.equals(b.columns) or not a.dtypes.equals(b.dtypes):break
            # attrs may contain nested arrays; only consolidate equal
            # metadata-free blocks. Swiss archive identity is checked before
            # stripping per-archive metadata in its own assembly path.
            if a.attrs or b.attrs:break
            if not a.index.is_monotonic_increasing or not b.index.is_monotonic_increasing or a.index[-1]>=b.index[0]:break
            nbytes=int(a.memory_usage(index=True,deep=True).sum()+b.memory_usage(index=True,deep=True).sum())
            _checkpoint("Incremental source block assembly",16*MIB+nbytes*2)
            merged=pd.concat([a,b],axis=0)
            self.blocks[-2:]=[(na+nb,merged)]
            current()["receipt"]["assembly_merges"]+=1
    def frames(self):
        return [f for _,f in self.blocks]
