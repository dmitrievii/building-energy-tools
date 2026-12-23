import pytest
from bioclimatic.applicability import Hour,evaluate
from bioclimatic.field_integration import ClassifiedClimate

def test_regular_subhourly_replication():
    hours=[Hour(15+i%15,.008,400,400,3) for i in range(72)]
    a=ClassifiedClimate.build(hours)
    for n in (2,4,6,12):
        b=ClassifiedClimate.build([h for h in hours for _ in range(n)],interval_hours=1/n)
        assert tuple(b.flags[::n])==a.flags
        for z in range(1,17):
            ca,aa=a.field(z,[-100,100],[0,100])
            cb,ab=b.field(z,[-100,100],[0,100])
            assert ab["period_hours"]==pytest.approx(aa["period_hours"])
            # Non-boundary history may differ; instantaneous strategies must agree.
            if z not in (3,4,15):
                for key in ("applicable","rejected","indeterminate"):
                    assert getattr(cb[0,0],key)==pytest.approx(getattr(ca[0,0],key))
