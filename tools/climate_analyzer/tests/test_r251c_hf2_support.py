import pytest
from bioclimatic.probability_fields import aggregate_field,supported_contour_quads,conservation

def test_resolution_conservation():
    args=([1,1,1],[1,1,1],[True,False,None],[1,1,1],[0,2],[0,2])
    a,aa=aggregate_field(*args)
    for n in (2,4,6,12,60):
        b,bb=aggregate_field([1]*(3*n),[1]*(3*n),[v for v in args[2] for _ in range(n)],[1/n]*(3*n),args[4],args[5])
        assert b[0,0].probability==pytest.approx(a[0,0].probability)
        assert b[0,0].indeterminate==pytest.approx(1)
        assert conservation(b,bb)==pytest.approx(0,abs=1e-12)

def test_contour_support():
    x=[.5,1.5,1.5,.5];y=[.5,.5,1.5,1.5]
    for flags,count in [([True,False,True,None],0),([True,False,True,False],1)]:
        c,a=aggregate_field(x,y,flags,[1]*4,[0,1,2],[0,1,2])
        assert len(list(supported_contour_quads(c,2,2)))==count
        assert conservation(c,a)==0
