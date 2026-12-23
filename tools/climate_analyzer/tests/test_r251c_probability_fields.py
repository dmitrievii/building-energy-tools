import pytest
from bioclimatic.probability_fields import aggregate_field

def test_duration_weighted_and_unknown():
    cells,account=aggregate_field([1,1,1,2,float('nan')],[1]*5,[True,False,None,True,True],[.25,.75,2,1,3],[0,2],[0,2])
    c=cells[0,0]
    assert c.applicable==1.25
    assert c.rejected==.75
    assert c.indeterminate==2
    assert c.probability==.625
    assert account=={"period_hours":7,"excluded_hours":3}

def test_unknown_is_not_zero():
    cells,_=aggregate_field([1],[1],[None],[1],[0,2,4],[0,2])
    assert cells[0,0].probability is None
    assert (1,0) not in cells

def test_invalid_duration():
    with pytest.raises(ValueError):
        aggregate_field([1],[1],[True],[0],[0,2],[0,2])
