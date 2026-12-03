"""R2.32 immutable, byte-budgeted station lookup index.

Preserve R2.31 catalogue order, exact ID priority, casefolded substring
matching and candidate caps without a per-query dataframe-wide string scan.
"""
from array import array
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from heapq import nsmallest
from hashlib import sha256
import numpy as np
import pandas as pd
from .byte_cache import bounded_cache, MIB

@dataclass(frozen=True)
class CatalogueIndex:
    ids: tuple
    names: tuple
    sorted_ids: tuple
    id_positions: np.ndarray
    postings: dict

    def positions(self, term):
        if not term:
            return [], []
        low=bisect_left(self.sorted_ids,term)
        high=bisect_right(self.sorted_ids,term)
        exact=sorted(int(i) for i in self.id_positions[low:high])
        prefix=[]
        if len(term)>=2:
            # Unicode prefix range ends at the next lexicographic prefix.
            end=low
            left,right=high,len(self.sorted_ids)
            while left<right:
                middle=(left+right)//2
                if self.sorted_ids[middle].startswith(term):
                    left=middle+1
                else:
                    right=middle
            end=left
            prefix=nsmallest(3,(int(i) for i in self.id_positions[high:end]
                               if term not in self.names[int(i)]))
        names=[]
        if len(term)>=2:
            width=min(3,len(term))
            grams={term[i:i+width] for i in range(len(term)-width+1)}
            lists=[self.postings.get(g) for g in grams]
            if all(p is not None for p in lists):
                shortest=min(lists,key=len)
                # All true matches must be in the rarest posting. Verify the
                # complete substring and preserve original catalogue order.
                for raw in shortest:
                    i=int(raw)
                    if term in self.names[i]:
                        names.append(i)
                        if len(names)>=200:
                            break
        return exact+prefix,names

def catalogue_identity(catalog, namespace):
    if len(catalog) and "catalog_sha256" in catalog and namespace=="onebuilding":
        return namespace,len(catalog),str(catalog["catalog_sha256"].iloc[0])
    # Provider metadata can change while IDs remain identical. Include the
    # actual ordered fields used by matching and presentation.
    columns=[c for c in ("station_id","name","country","region","state","latitude","longitude","provider","dataset","station_group_id")
             if c in catalog]
    hashed=pd.util.hash_pandas_object(catalog[columns],index=False).to_numpy()
    return namespace,len(catalog),sha256(hashed.tobytes()).hexdigest()

@bounded_cache(name="r232_catalogue_search_index",max_bytes=48*MIB,max_entries=3,
               resource=True,singleflight=True)
def cached_catalogue_index(identity,_catalog):
    ids=tuple(_catalog["station_id"].astype("string").fillna("").str.strip().str.casefold())
    names=tuple(_catalog["name"].astype("string").fillna("").str.casefold())
    order=sorted(range(len(ids)),key=ids.__getitem__)
    positions=np.asarray(order,dtype=np.uint32)
    positions.flags.writeable=False
    posting={}
    for i,name in enumerate(names):
        grams={name[j:j+w] for w in (2,3) for j in range(len(name)-w+1)}
        for gram in grams:
            if gram not in posting:
                posting[gram]=array("I")
            posting[gram].append(i)
    arrays={g:np.frombuffer(values,dtype=np.uint32) for g,values in posting.items()}
    for values in arrays.values():
        values.flags.writeable=False
    return CatalogueIndex(ids,names,tuple(ids[i] for i in order),positions,arrays)
