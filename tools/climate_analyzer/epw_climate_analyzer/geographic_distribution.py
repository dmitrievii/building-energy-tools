"""Offline distribution of a pinned SQLite snapshot in bounded compressed chunks."""
from __future__ import annotations

from contextlib import contextmanager
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from functools import lru_cache

from .geographic_search import GazetteerUnavailable, connect_index, SCHEMA_VERSION

_CHUNK=1024*1024
_MAX_DB=1024*1024*1024
_LOCK=threading.Lock()


def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(_CHUNK),b""):
            h.update(b)
    return h.hexdigest()


def read_manifest(bundle):
    try:
        meta=json.loads((bundle/"manifest.json").read_text(encoding="utf-8"))
        sha=meta["database_sha256"]
        if (meta["schema_version"]!=SCHEMA_VERSION or len(sha)!=64
                or any(c not in "0123456789abcdef" for c in sha)
                or not 0<meta["database_bytes"]<=_MAX_DB
                or not 1<=len(meta["parts"])<=128):
            raise ValueError("Invalid bundle manifest")
        for i,part in enumerate(meta["parts"]):
            if part["name"]!=f"part-{i:03d}.gz" or not 0<part["bytes"]<=20*1024*1024:
                raise ValueError("Invalid bundle part")
        return meta
    except (OSError,ValueError,TypeError,KeyError) as exc:
        raise GazetteerUnavailable("Invalid or missing geographic distribution") from exc


def unpack(bundle, target):
    """Stream decompression, digest and atomic installation; no network."""
    bundle,target=Path(bundle),Path(target)
    meta=read_manifest(bundle)
    target.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(target.parent).free < meta["database_bytes"]+16*_CHUNK:
        raise GazetteerUnavailable("Insufficient disk space for geographic index")
    h=hashlib.sha256()
    size=0
    fd,tmp=tempfile.mkstemp(prefix=".geo-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as out:
            for part in meta["parts"]:
                source=bundle/part["name"]
                if source.stat().st_size!=part["bytes"] or digest(source)!=part["sha256"]:
                    raise GazetteerUnavailable("Geographic bundle part checksum mismatch")
                with gzip.open(source,"rb") as f:
                    for b in iter(lambda:f.read(_CHUNK),b""):
                        size+=len(b)
                        if size>meta["database_bytes"]:
                            raise GazetteerUnavailable("Geographic bundle exceeds expected size")
                        h.update(b)
                        out.write(b)
        if size!=meta["database_bytes"] or h.hexdigest()!=meta["database_sha256"]:
            raise GazetteerUnavailable("Geographic database checksum mismatch")
        db=connect_index(tmp)
        db.close()
        os.replace(tmp,target)
        return target
    except (OSError,ValueError,EOFError) as exc:
        raise GazetteerUnavailable("Geographic bundle installation failed") from exc
    finally:
        Path(tmp).unlink(missing_ok=True)


@lru_cache(maxsize=2)
def _verified(path, sha, size, mtime):
    return digest(path)==sha


def installed_index(bundle):
    bundle=Path(bundle)
    meta=read_manifest(bundle)
    cache=Path(os.environ.get("IGE_GEOGRAPHIC_CACHE_DIR",str(Path(tempfile.gettempdir())/"ige-geographic")))
    target=cache/(meta["database_sha256"]+".sqlite3")
    with _LOCK:
        if target.is_file():
            stat=target.stat()
            if stat.st_size==meta["database_bytes"] and _verified(target,meta["database_sha256"],stat.st_size,stat.st_mtime_ns):
                return target
        target=unpack(bundle,target)
        stat=target.stat()
        _verified(target,meta["database_sha256"],stat.st_size,stat.st_mtime_ns)
        return target
