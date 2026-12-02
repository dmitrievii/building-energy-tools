"""Actual iframe browser smoke: Unicode typing, selection, locale and mobile."""
import os
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":390,"height":844})
    page.goto(os.environ.get("R224_BROWSER_URL","http://127.0.0.1:8501"))
    frame=page.frame_locator("iframe[title*='geographic_autocomplete']")
    query=frame.locator("#query")
    expect(query).to_be_visible(timeout=60000)
    query.fill("Москва")
    choice=frame.locator("#results button").first
    expect(choice).to_contain_text("Moscow",timeout=30000)
    choice.click()
    expect(page.get_by_text("selected-id=1",exact=True)).to_be_visible(timeout=30000)
    page.get_by_text("ru",exact=True).click()
    expect(frame.locator("#heading")).to_have_text("Поиск города или населённого пункта",timeout=30000)
    expect(frame.locator("#selectedTitle")).to_contain_text("Москва",timeout=30000)
    expect(page.get_by_text("selected-id=1",exact=True)).to_be_visible()
    query.fill("北京")
    expect(frame.locator("#results button").first).to_contain_text("Beijing",timeout=30000)
    frame.locator("#results button").first.click()
    expect(page.get_by_text("selected-id=4",exact=True)).to_be_visible(timeout=30000)
    frame.locator("#clear").click()
    expect(page.get_by_text("selected-id=none",exact=True)).to_be_visible(timeout=30000)
    assert frame.locator("main").evaluate("(el) => el.scrollWidth <= el.clientWidth + 2")
    page.screenshot(path="/tmp/r224-b/mobile-search.png",full_page=True)
    browser.close()
