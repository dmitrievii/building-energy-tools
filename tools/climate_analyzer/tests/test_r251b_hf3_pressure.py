"""Regression of the reference effective comfort boundary across pressure."""
import itertools
from dataclasses import replace
from bioclimatic.geometry import Parameters, geometry

def test_effective_comfort_boundary_pressure_sweep():
    for pressure,rh,wet in itertools.product(
        (60000,70000,80000,85000,90000,101325,110000),
        (40,60,80,90,100),(15,19,22)):
        polygons=geometry(replace(Parameters(),rh=rh,wet=wet),pressure)
        assert set(polygons)=={1,2,3,4,5,6,7,8,9,12,120,13,14,15,16}
        assert all(len(polygons[z])>=3 for z in polygons)
