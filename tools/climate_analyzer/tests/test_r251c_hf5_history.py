from bioclimatic.applicability import Hour,evaluate
from bioclimatic.geometry import Parameters,geometry,contains
import random

def test_history_reference_scan():
    rng=random.Random(251)
    p=Parameters()
    hours=[Hour(rng.uniform(10,38),rng.uniform(.003,.018),400,400,3) for _ in range(500)]
    polygons=geometry(p)
    comfort=[contains(polygons[1],h.temperature,h.humidity_ratio) for h in hours]
    flags=evaluate(hours)
    for i,h in enumerate(hours):
        for z in (3,4):
            if not contains(polygons[z],h.temperature,h.humidity_ratio):expected=False
            elif i<24:expected=None
            else:
                b=u=0;started=False
                for j in range(i-24,i):
                    t=hours[j].temperature
                    if (t<p.low or comfort[j]) and t<=p.high-p.mass_reduction:
                        started=True;b+=1
                    elif started and not comfort[j]:u+=1
                expected=b*(1 if z==3 else 2)>u
            assert flags[i][0][z]==expected
