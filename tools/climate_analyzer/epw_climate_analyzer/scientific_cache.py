"""R2.44B: session-owned scientific results, no pickle or full-frame hashing.

The activated dataset is immutable by the existing source ownership contract.
Replacing a source clears private caches through memory_lifecycle.dataset_changed.
All cache keys include source object identity; a weak reference rejects recycled
identities. Returned results are isolated from the retained scientific arrays.
"""
import weakref
from time import perf_counter
from .byte_cache import (MIB,MISS,estimate_bytes,session_pool,_session_context,
                         SessionCacheOwner,SESSION_CACHE_KEY)
from .measured_memory import active_state,cache_allowed

NAME="r244b_scientific"
BUDGET=96*MIB
ENTRIES=8

def _pool(state):
    actual,_,served=_session_context()
    if actual is not None:
        return session_pool(NAME,BUDGET,ENTRIES)
    # Standalone qualification owns an explicit private state, never a global
    # fallback containing user climate arrays.
    if served:return None
    owner=state.get(SESSION_CACHE_KEY)
    if not isinstance(owner,SessionCacheOwner):
        owner=SessionCacheOwner();state[SESSION_CACHE_KEY]=owner
    return owner.pool(NAME,BUDGET,ENTRIES,None)

def cached(dataset,namespace,key,build,clone):
    from .website_performance_probe import operation,clock,record
    def calculate():
        operation(namespace,(id(dataset),key),"build")
        started=clock()
        try:return build()
        finally:record("scientific."+namespace+".build",started,category="science")
    def copy_result(value):
        started=clock()
        try:return clone(value)
        finally:record("scientific."+namespace+".clone",started,category="cache_copy")
    state=active_state(dataset)
    if state is None:return calculate()
    pool=_pool(state)
    if pool is None:return calculate()
    identity=(id(dataset),namespace,key)
    with pool.lock:
        hit=pool.get(identity);generation=pool.generation
    if hit is not MISS and hit[0]() is dataset:
        # The retained result is never passed to a mutable chart consumer.
        if cache_allowed(hit[2]):
            operation(namespace,(id(dataset),key),"hit")
            return copy_result(hit[1])
        pool.pop_if(identity,lambda current:current is hit)
    started=perf_counter()
    try:result=calculate()
    finally:pool.record_build(perf_counter()-started)
    try:size=estimate_bytes(result)
    except (TypeError,ValueError,RecursionError):size=None
    if size is None or size>BUDGET or not cache_allowed(size*2):
        pool._reject(size)
        return result
    ref=weakref.ref(dataset)
    if pool.put(identity,(ref,result,size),size+256,generation=generation):
        return copy_result(result)
    return result

def frame(dataset,namespace,key,build):
    return cached(dataset,namespace,key,build,lambda value:value.copy(deep=True))

def inventory(state):
    owner=state.get(SESSION_CACHE_KEY)
    if not isinstance(owner,SessionCacheOwner):return {}
    return next((row for row in owner.inventory() if row["cache"]==NAME),{})
