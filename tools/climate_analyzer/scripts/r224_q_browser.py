import json,os,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
out=Path("/tmp/r224-q")
evidence=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width in (390,1280):
        page=browser.new_page(viewport={"width":width,"height":900})
        page.goto("http://127.0.0.1:8501")
        for route in ("OneBuilding","GeoSphere","Compare","Generate","Interpolate"):
            page.get_by_text(route,exact=True).first.click()
            frame=page.frame_locator("iframe[title*='geographic_autocomplete']")
            query=frame.locator("#query")
            expect(query).to_be_visible(timeout=90000)
            text="Грац" if route=="GeoSphere" else "Москва"
            query.fill(text)
            choice=frame.locator("#results button").filter(has_text="Graz" if route=="GeoSphere" else "Moscow").first
            expect(choice).to_be_visible(timeout=60000)
            choice.click()
            if route in ("Generate","Interpolate"):
                expect(page.get_by_text("point=47.50000,14.20000",exact=True)).to_be_visible(timeout=60000) if route=="Generate" else None
                page.get_by_role("button",name="Use city coordinates",exact=True).click()
                expect(page.get_by_text(re.compile(r"^point=55\."))).to_be_visible(timeout=60000)
            else:
                gid=2778067 if route=="GeoSphere" else 524901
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
            evidence.append(dict(width=width,route=route,status="PASS"))
        page.close()
    browser.close()
(out/"browser-evidence.json").write_text(json.dumps(evidence,indent=2))
