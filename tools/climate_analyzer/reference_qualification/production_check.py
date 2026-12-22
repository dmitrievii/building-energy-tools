"""Differential gate against original CC oracle CSV, using production operators."""
import csv
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bioclimatic.geometry import Parameters, geometry, contains
from bioclimatic.registry import REFERENCE
from bioclimatic.applicability import Hour, evaluate

def check(path,p):
    pressure=14.69595*6894.757293168
    rows=list(csv.reader(Path(path).open()))
    h=[r for r in rows if r[0]=='H']
    d=[r for r in rows if r[0]=='D']
    assert len(h)==len(d)==8760
    hours=[Hour(*map(float,r[4:9])) for r in h]
    actual=evaluate(hours,p,pressure,cyclic=True)
    counts=[0]*16
    dispatch=[0]*16
    for row,dr,(a,b,c) in zip(h,d,actual):
        assert row[1:4]==dr[1:4]
        for z in range(1,17):
            counts[z-1]+=a[z] != (row[9][z-1]=='1')
            dispatch[z-1]+=b[z] != (dr[4][z-1]=='1')
    polygons=geometry(p,pressure)
    vertices={}
    for r in rows:
        if r[0]=='P' and r[3] in ('0','1'):
            z=int(r[1]) if int(r[2])==0 else 120
            vertices.setdefault(z,[]).append(tuple(map(float,r[4:6])))
    print(path,'independent mismatches',counts,'dispatcher mismatches',dispatch)
    print('geometry mismatches', {z:(len(v),len(polygons[z]),sum(a!=b for a,b in zip(v,polygons[z]))) for z,v in vertices.items()})
    assert not any(counts+dispatch)
    assert vertices==polygons

if __name__=='__main__':
    check(sys.argv[1],REFERENCE)
    check(sys.argv[2],Parameters())
