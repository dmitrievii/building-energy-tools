"""Initial unit gates; original Java differential is a separate required gate."""
import math
from bioclimatic.geometry import Parameters, geometry, contains
from bioclimatic.applicability import Hour, evaluate, residual
from bioclimatic.registry import PARAMETERS, STRATEGIES

def test_registry():
    assert len(STRATEGIES)==16
    assert len({p['id'] for p in PARAMETERS})==len(PARAMETERS)
    assert sum(p['approved'] for p in PARAMETERS)==5

def test_pressure_is_local():
    a=geometry(pressure_pa=101325)
    b=geometry(pressure_pa=85000)
    assert len(a)==len(b)==15
    assert b[1][0][1]>a[1][0][1]
    assert geometry(pressure_pa=101325)==a

def test_boundary():
    p=[(0,0),(1,0),(1,1),(0,1)]
    assert contains(p,0,.5)
    assert not contains(p,1,.5)

def test_residual():
    assert residual(True,[True]) is False
    assert residual(True,[None]) is None
    assert residual(True,[False]) is True

def test_missing_history():
    a,d,c=evaluate([Hour(25,.008)],selected=[10])[0]
    assert a[10] is False
    a,d,c=evaluate([Hour(10,.008)],selected=[10])[0]
    assert a[10] is None and c is None
