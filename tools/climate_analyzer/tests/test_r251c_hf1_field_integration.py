import pytest
from bioclimatic.applicability import Hour
from bioclimatic.field_integration import ClassifiedClimate,field_matrix

def test_coordinate_and_filter_invariance():
    hours=[Hour(15+i%15,.008,400,400,3) for i in range(72)]
    c=ClassifiedClimate.build(hours)
    mask=[i>=48 for i in range(72)]
    for z in range(1,17):
        td=c.points(z,mask=mask)
        ent=c.points(z,coordinate="id",mask=mask)
        assert [(i,f) for i,x,y,f in td]==[(i,f) for i,x,y,f in ent]
        assert td==c.points(z)[48:]
        cells,account=c.field(z,[-100,100],[0,100],mask=mask)
        a=cells[0,0]
        assert a.applicable+a.rejected+a.indeterminate==account["period_hours"]==24
        assert account["excluded_hours"]==0

def test_masked_support():
    c=ClassifiedClimate.build([Hour(22,.008)])
    cells,_=c.field(1,[0,30,60],[0,20])
    assert field_matrix(cells,2,1)[0][1] is None
    with pytest.raises(ValueError):c.points(1,mask=[])
