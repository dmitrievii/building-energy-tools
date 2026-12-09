"""HF1: exact property reconciliation must reject unapproved changes."""
from copy import deepcopy
from scripts.mem_perf_r11_profile import reconcile

def test_only_approved_upright_scene_change():
    old={"data":[{"type":"surface","z":[[1.,2.]]}],"layout":{"scene":{"camera":{"eye":{"x":2}}}}}
    new=deepcopy(old)
    new["layout"]["scene"]["dragmode"]="turntable"
    new["layout"]["scene"]["camera"]["up"]={"x":0,"y":0,"z":1}
    receipt=reconcile("1:surface",old,new)
    assert receipt["qualified"] and not receipt["exact_historical_json"]
    assert {tuple(d["path"]) for d in receipt["changes"]}=={("layout","scene","dragmode"),("layout","scene","camera","up")}
    for bad in ({"x":0,"y":1,"z":0},None):
        changed=deepcopy(new);changed["layout"]["scene"]["camera"]["up"]=bad
        assert not reconcile("1:surface",old,changed)["qualified"]
    changed=deepcopy(new);changed["data"][0]["z"][0][0]=42
    assert not reconcile("1:surface",old,changed)["qualified"]
    changed=deepcopy(new);changed["layout"]["scene"]["camera"]["eye"]["x"]=3
    assert not reconcile("1:surface",old,changed)["qualified"]

def test_other_figures_require_exact_json():
    old={"data":[{"type":"heatmap","z":[[1,2]]}],"layout":{"title":{"text":"Original"}}}
    assert reconcile("1:heatmap",old,old)["qualified"]
    new=deepcopy(old);new["layout"]["title"]["text"]="Changed"
    assert not reconcile("1:heatmap",old,new)["qualified"]

def test_only_documented_global_axis_scope_transition():
    old={"data":[{"type":"scatter","x":[0,1],"y":[4,5]}],
         "layout":{"xaxis":{"title":{"text":"Hour"},"range":[10.,8000.],"autorange":False}}}
    new=deepcopy(old)
    del new["layout"]["xaxis"]["range"];del new["layout"]["xaxis"]["autorange"]
    assert reconcile("2:line",old,new)["qualified"]
    assert not reconcile("1:line",old,new)["qualified"]
    assert not reconcile("2:line",old,old)["qualified"]
    wrong=deepcopy(old);wrong["layout"]["xaxis"]["range"]=[1.,99.]
    assert not reconcile("2:line",wrong,new)["qualified"]
    changed=deepcopy(new);changed["data"][0]["y"]=[4,6]
    assert not reconcile("2:line",old,changed)["qualified"]
    changed=deepcopy(new);changed["layout"]["xaxis"]["range"]=[0.,9.]
    assert not reconcile("2:line",old,changed)["qualified"]

def test_current_global_state_and_chart_local_axis_authority():
    import plotly.graph_objects as go
    from epw_climate_analyzer.chart_presentation import settings_from_state,apply_chart_presentation
    from epw_climate_analyzer.chart_overrides import apply_chart_overrides
    state={"chart_presentation_show_grid":False,"chart_presentation_axis_title":"Hour",
           "chart_presentation_axis_min":10.,"chart_presentation_axis_max":8000.}
    fig=go.Figure(go.Scatter(x=list(range(8760)),y=list(range(8760)))).update_layout(xaxis_title="Hour")
    other=go.Figure(fig)
    for chart in (fig,other):
        apply_chart_presentation(chart,settings_from_state(state))
        assert chart.layout.xaxis.range is None and chart.layout.xaxis.autorange is None
    apply_chart_overrides(fig,{"axes":{"xaxis":{"range":[10.,8000.]}}})
    assert tuple(fig.layout.xaxis.range)==(10.,8000.) and fig.layout.xaxis.autorange is False
    assert other.layout.xaxis.range is None
    assert tuple(fig.data[0].x)==tuple(range(8760))
