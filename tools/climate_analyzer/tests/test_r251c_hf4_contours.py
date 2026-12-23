from bioclimatic.probability_fields import aggregate_field,contour_segments

def test_linear_contour():
    edges=[0,1,2]
    c,_=aggregate_field([.5,1.5,1.5,.5],[.5,.5,1.5,1.5],[False,True,True,False],[1]*4,edges,edges)
    segments=list(contour_segments(c,edges,edges,.5))
    assert len(segments)==2
    assert all(x==1 for seg in segments for x,y in seg)
    assert sum(abs(a[1]-b[1]) for a,b in segments)==1
    del c[0,0]
    assert not list(contour_segments(c,edges,edges,.5))
