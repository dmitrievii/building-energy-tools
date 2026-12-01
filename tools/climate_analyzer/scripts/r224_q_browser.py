"""Cross-provider browser checks with route handshake and stable GeoNames IDs."""
import json,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
out=Path("/tmp/r224-q")
evidence=[]
def save():
    (out/"browser-evidence.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
routes={"OneBuilding":"OneBuilding","GeoSphere":"GeoSphere","Compare":"Compare",
        "Generate":"point_background","Interpolate":"point_interpolation"}
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    try:
        for width in (390,1280):
            page=browser.new_page(viewport={"width":width,"height":900})
            page.goto("http://127.0.0.1:8501")
            def enter(route):
                page.get_by_text(route,exact=True).first.click()
                expect(page.get_by_text("route-ready="+route,exact=True)).to_be_visible(timeout=90000)
                frame=page.frame_locator("iframe[title*='geographic_autocomplete']")
                expect(frame.locator("main")).to_have_attribute("data-namespace",routes[route],timeout=90000)
                expect(frame.locator("#query")).to_be_enabled(timeout=90000)
                return frame
            for route in routes:
                case=dict(width=width,route=route,status="FAIL")
                try:
                    frame=enter(route)
                    q="Грац" if route=="GeoSphere" else "Москва"
                    gid=2778067 if route=="GeoSphere" else 524901
                    frame.locator("#query").fill(q)
                    expect(frame.locator("main")).to_have_attribute("data-query",q,timeout=60000)
                    choice=frame.locator(f'#results button[data-geonameid="{gid}"]')
                    expect(choice).to_be_visible(timeout=60000)
                    choice.click()
                    expect(choice).to_have_attribute("aria-pressed","true",timeout=60000)
                    if route in ("Generate","Interpolate"):
                        if route=="Generate":
                            expect(page.get_by_text("point=47.50000,14.20000",exact=True)).to_be_visible(timeout=60000)
                        page.get_by_role("button",name="Use city coordinates",exact=True).click()
                        expect(page.get_by_text(re.compile(r"^point=55\."))).to_be_visible(timeout=60000)
                    else:
                        expect(page.get_by_text(re.compile("^target="+str(gid)+";nearest="))).to_be_visible(timeout=60000)
                        if route=="GeoSphere":
                            expect(page.get_by_text("target=2778067;nearest=105;count=2",exact=True)).to_be_visible()
                        if route=="Compare":
                            match=re.search(r"variants=(\d+);expected=(\d+)",page.get_by_text(re.compile("^variants=")).inner_text())
                            assert match and match[1]==match[2]
                    expect(page.get_by_text("weather-requests=0",exact=True)).to_be_visible()
                    assert frame.locator("main").evaluate("(el)=>el.scrollWidth<=el.clientWidth+2")
                    assert page.locator('[data-testid="stException"]').count()==0
                    page.screenshot(path=str(out/f"{width}-{route}.png"),full_page=True)
                    case["status"]="PASS"
                except Exception:
                    page.screenshot(path=str(out/f"{width}-{route}-failure.png"),full_page=True)
                    try:
                        case["iframe"]=frame.locator("main").evaluate("(el)=>({namespace:el.dataset.namespace,query:el.dataset.query,input:el.querySelector('input').value,text:el.innerText})")
                    except Exception:pass
                    raise
                finally:
                    evidence.append(case);save()
            # Returning to existing provider must restore its own state.
            frame=enter("OneBuilding")
            expect(frame.locator("#query")).to_have_value("Москва")
            choice=frame.locator('#results button[data-geonameid="524901"]')
            expect(choice).to_have_attribute("aria-pressed","true",timeout=60000)
            for locale in ("de","es","ru","en"):
                page.get_by_text(locale,exact=True).first.click()
                expect(frame.locator("html")).to_have_attribute("lang",locale,timeout=60000)
                expect(choice).to_have_attribute("aria-pressed","true",timeout=60000)
                expect(page.get_by_text(re.compile("^target=524901;nearest="))).to_be_visible()
                evidence.append(dict(width=width,route="OneBuilding",locale=locale,status="PASS"));save()
            # Fast consecutive edits while an earlier query can still be in flight.
            frame.locator("#query").fill("Mo")
            page.wait_for_timeout(300)
            frame.locator("#query").fill("北京")
            expect(frame.locator("main")).to_have_attribute("data-query","北京",timeout=60000)
            beijing=frame.locator('#results button[data-geonameid="1816670"]')
            expect(beijing).to_be_visible(timeout=60000)
            beijing.click()
            expect(page.get_by_text(re.compile("^target=1816670;nearest="))).to_be_visible(timeout=60000)
            frame.locator("#clear").click()
            expect(beijing).to_have_attribute("aria-pressed","false",timeout=60000)
            expect(page.get_by_text(re.compile("^target="))).to_have_count(0,timeout=60000)
            evidence.append(dict(width=width,route="rapid-query-and-clear",status="PASS"));save()
            page.close()
    finally:
        browser.close()
        save()
