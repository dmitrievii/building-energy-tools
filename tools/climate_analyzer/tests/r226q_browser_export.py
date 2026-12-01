"""R2.26 Q: real Plotly browser and production Kaleido image qualification.

Fixed geometry makes seam probes reproducible. Images are evidence, not
meteorological data; no screenshot is used to modify the source matrix.
"""
from io import BytesIO
from pathlib import Path
import json
import math
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from test_r226_polar_heatmaps import figure
from epw_climate_analyzer.circular_heatmap import apply, restore
from epw_climate_analyzer.circular_contours import STATUS
from epw_climate_analyzer.i18n.settings import setting_text

OUT = Path("r226q-evidence").resolve()
SIZE = 720
RADIUS = 300
HOLE = .16


def fixed_canvas(fig):
    fig.update_layout(width=SIZE, height=SIZE, autosize=False,
        margin=dict(l=60,r=60,t=60,b=60,autoexpand=False),
        paper_bgcolor="white",plot_bgcolor="white",
        polar=dict(domain=dict(x=[0,1],y=[0,1]),bgcolor="white"))
    # Remove the scale carrier from the qualification canvas only, so that
    # a colorbar cannot change the measured polar domain.
    for trace in fig.data:
        marker=getattr(trace,"marker",None)
        if marker is not None and hasattr(marker,"showscale"):
            marker.showscale=False


def chromatic_at(png, degrees, fraction):
    a=math.radians(degrees)
    r=RADIUS*(HOLE+(1-HOLE)*fraction)
    x=round(SIZE/2+r*math.sin(a))
    y=round(SIZE/2-r*math.cos(a))
    rgb=np.asarray(Image.open(BytesIO(png)).convert("RGB"),dtype=int)
    assert rgb.shape[:2]==(SIZE,SIZE), rgb.shape
    sample=rgb[y-1:y+2,x-1:x+2]
    # Viridis bands are chromatic; a blank white seam or grey overlay is not.
    return float((sample.max(axis=2)-sample.min(axis=2)>18).mean())


def adaptive_qualification(browser, page):
    """Use production adaptive builder, global presentation and locale adapter."""
    import pandas as pd
    from epw_climate_analyzer.p3_comfort import adaptive_bands_from_running_mean
    from epw_climate_analyzer.p3_adaptive_chart import adaptive_result
    from epw_climate_analyzer.chart_presentation import ChartPresentationSettings, apply_chart_presentation
    from epw_climate_analyzer.i18n.explorer import apply_explorer_display

    days=pd.date_range("2025-01-01",periods=365)
    running=pd.Series(13-12*np.cos(np.arange(365)*2*np.pi/365),index=days)
    table=adaptive_bands_from_running_mean(running)
    results=[]
    for locale in ("en","de","es","ru"):
        for width in (420,1000):
            fig,_=adaptive_result(table,extrapolate=True,locale=locale)
            assert len(fig.data)==9
            assert sum(t.showlegend is not False for t in fig.data)==5
            assert sum(t.line.dash=="dash" for t in fig.data)==4
            assert fig.layout.meta["adaptive_extrapolated_days"]>0
            assert fig.layout.meta["adaptive_standard_days"]>0
            for group in ("adaptive-category-I","adaptive-category-II","adaptive-category-III","adaptive-neutral"):
                assert sum(t.legendgroup==group for t in fig.data)==2
            apply_chart_presentation(fig,ChartPresentationSettings())
            apply_explorer_display(fig)
            fig.update_layout(width=width,autosize=False)
            name=f"adaptive-{locale}-{width}"
            html=OUT/(name+".html")
            fig.write_html(html,include_plotlyjs=True,div_id="r226-plot",auto_open=False)
            page.set_viewport_size({"width":width+20,"height":700})
            page.goto(html.as_uri())
            page.wait_for_function("""() => {const e=document.getElementById('r226-plot');
                return e && e._fullLayout && e.querySelector('g.legend');}""")
            metrics=page.evaluate("""() => {const e=document.getElementById('r226-plot');
                const l=e._fullLayout;
                const legend=e.querySelector('g.legend');
                const rect=legend.getBoundingClientRect();
                const box=e.getBoundingClientRect();
                return {plot_height:l._size.h, legend_height:rect.height,
                        legend_bottom:rect.bottom-box.top, canvas_height:box.height,
                        entries:legend.querySelectorAll('g.traces').length};}""")
            assert metrics["plot_height"]>=220,(name,metrics)
            assert metrics["entries"]==5,(name,metrics)
            assert metrics["legend_bottom"]<=metrics["canvas_height"]+1,(name,metrics)
            (OUT/(name+"-browser.png")).write_bytes(page.locator("#r226-plot").screenshot())
            (OUT/(name+"-export.png")).write_bytes(fig.to_image(format="png",width=width,height=640))
            html.unlink()
            results.append(dict(case=name,**metrics))
            print("PASS",name,metrics,flush=True)
    return results


def main():
    OUT.mkdir(exist_ok=True)
    evidence=[]
    cases=[("month",12,False),("month",12,True),
           ("week",52,False),("week",53,True),
           ("day",365,False),("day",366,True)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":SIZE+20,"height":SIZE+20},
                              device_scale_factor=1)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        for period,n,pooled in cases:
            for guides in (False,True):
                name=f"{period}-{n}-{'pooled' if pooled else 'chronological'}-guides-{int(guides)}"
                fig,original=figure(period,n,pooled)
                apply(fig,mode="Contours",interval=5,labels=False,boundary_guides=guides)
                assert fig.layout.meta[STATUS]["mode"]=="Contours"
                assert fig.layout.meta[STATUS]["boundary_guides"]==guides
                fixed_canvas(fig)
                html=OUT/(name+".html")
                fig.write_html(html,include_plotlyjs=True,div_id="r226-plot",auto_open=False)
                page.goto(html.as_uri())
                page.wait_for_function("""() => {const e=document.getElementById('r226-plot');
                    return e && e._fullLayout && e.querySelector('g.polarlayer');}""")
                chart=page.locator("#r226-plot")
                live=page.evaluate("""() => document.getElementById('r226-plot').data
                    .filter(t=>t.meta && t.meta.circular_boundary_guides)
                    .map(t=>t.theta.length)""")
                assert live==([3*n] if guides else []), (name,live)
                browser_png=chart.screenshot(animations="disabled")
                static_png=fig.to_image(format="png",width=SIZE,height=SIZE,scale=1)
                svg=fig.to_image(format="svg",width=SIZE,height=SIZE)
                assert b"<svg" in svg and b"</svg>" in svg
                (OUT/(name+"-browser.png")).write_bytes(browser_png)
                (OUT/(name+"-export.png")).write_bytes(static_png)
                (OUT/(name+"-export.svg")).write_bytes(svg)
                # The exact seam can contain a legitimate thin stroke. Probe
                # inside both previously missing half-sectors instead.
                offsets=[-.35*360/n,.35*360/n]
                probes={}
                for kind,png in (("browser",browser_png),("export",static_png)):
                    values=[chromatic_at(png,a,r) for a in offsets for r in (.30,.50,.70)]
                    probes[kind]=values
                    assert min(values)>=.55, (name,kind,values)
                restore(fig)
                np.testing.assert_equal(np.asarray(fig.data[0].z),original)
                evidence.append(dict(case=name,guide_count=n if guides else 0,
                                     seam_probes=probes,canonical_data="unchanged"))
                # Retain raster and SVG evidence, not redundant multi-MB HTML.
                html.unlink()
                print("PASS",name,flush=True)
        adaptive=adaptive_qualification(browser,page)
        assert not errors, errors
        browser.close()
    expected={"en":"Calendar boundary guides","de":"Kalendergrenzen anzeigen",
              "es":"Mostrar límites del calendario",
              "ru":"Показывать границы календарных периодов"}
    for locale,label in expected.items():
        assert setting_text({"_ige_i18n_locale":locale},"Calendar boundary guides")==label
    (OUT/"summary.json").write_text(json.dumps({"cases":evidence,"locales":expected,"adaptive":adaptive},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(evidence)} real browser / PNG / SVG cases; 4 locales")


if __name__=="__main__":
    main()
