import { openRequest,prepareSelection,activateRequest } from './r248_native_geosphere_browser.mjs';
import { clickGroupedNavigation, expandSidebar } from './r219_navigation.mjs';
import fs from 'node:fs/promises';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const FIXTURE_PATH = process.env.INTERANNUAL_HOURLY_FIXTURE || 'artifacts/interannual-overlay/hourly-provider.json';
const OUT_PATH = process.env.INTERANNUAL_BROWSER_REPORT || 'artifacts/interannual-overlay/browser-report.json';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function bodyText(frame) {
  try { return await frame.locator('body').innerText({ timeout: 2000 }); }
  catch { return ''; }
}

async function appFrame(page, needle = 'Climate Analyzer', timeoutMs = 90000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const frame of page.frames()) {
      if ((await bodyText(frame)).includes(needle)) return frame;
    }
    await sleep(250);
  }
  throw new Error(`Timed out waiting for app text: ${needle}`);
}

async function combo(frame, label, timeoutMs = 30000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const candidate of [
      frame.getByRole('combobox', { name: label, exact: true }).first(),
      frame.getByLabel(label, { exact: true }).first(),
    ]) {
      if (await candidate.count().catch(() => 0) && await candidate.isVisible().catch(() => false)) return candidate;
    }
    await sleep(200);
  }
  throw new Error(`Combobox not found: ${label}`);
}

async function visibleOption(page, frame, predicate) {
  for (const options of [
    frame.getByRole('option'),
    page.getByRole('option'),
    frame.locator('[data-baseweb="menu"] li'),
    page.locator('[data-baseweb="menu"] li'),
  ]) {
    const count = await options.count().catch(() => 0);
    for (let i = 0; i < count; i += 1) {
      const option = options.nth(i);
      if (!(await option.isVisible().catch(() => false))) continue;
      const text = (await option.innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
      if (predicate(text)) return option;
    }
  }
  return null;
}

async function selectComboOption(page, label, predicate) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const frame = await appFrame(page);
    const control = await combo(frame, label, 10000);
    await control.click({ timeout: 5000 });
    const option = await visibleOption(page, frame, predicate);
    if (option) {
      await option.click({ timeout: 5000 });
      await sleep(600);
      return appFrame(page);
    }
    await sleep(300);
  }
  throw new Error(`Could not select option for ${label}.`);
}

async function chooseTimeBasis(page) {
  await expandSidebar(await appFrame(page),'Data filters');
  await selectComboOption(page, 'Time basis', (text) => text.trim() === 'Interannual overlay');
  const frame = await appFrame(page);
  const control = await combo(frame, 'Time basis');
  const rendered = `${await control.textContent().catch(() => '')} ${await control.inputValue().catch(() => '')}`;
  if (!rendered.includes('Interannual overlay')) throw new Error('Interannual overlay time basis did not commit.');
}

async function openOverlay(page) {
  const frame = await appFrame(page);
  await clickGroupedNavigation(frame,'Explore — Time series & overlay');
  return appFrame(page, 'Time series and overlay', 30000);
}

async function setSeriesCountOne(page) {
  const frame = await appFrame(page, 'Time series and overlay');
  const slider = frame.getByRole('slider', { name: 'Number of series', exact: true }).first();
  if (!(await slider.count().catch(() => 0))) return;
  await slider.focus();
  await slider.press('Home');
  await sleep(500);
}

async function setResolution(page, resolution) {
  await selectComboOption(page, 'Series 1 resolution', (text) => text.trim() === resolution);
  await appFrame(page, 'Time series and overlay');
  await sleep(500);
}

async function plotSnapshot(page) {
  const frame = await appFrame(page, 'Time series and overlay');
  const plots = frame.locator('.js-plotly-plot');
  if (!(await plots.count().catch(() => 0))) throw new Error('No Plotly chart found on overlay page.');
  const plot = plots.last();
  return plot.evaluate((node) => ({
    traces: (node.data || []).map((trace) => ({
      name: trace.name,
      legendgroup: trace.legendgroup,
      visible: trace.visible ?? true,
      x: Array.from(trace.x || []).map((value) => value == null ? null : String(value)),
      y: Array.from(trace.y || []).map((value) => value == null ? null : Number(value)),
      customdata: Array.from(trace.customdata || []),
      hovertemplate: String(trace.hovertemplate || ''),
    })),
    xaxisTitle: node.layout?.xaxis?.title?.text || '',
  }));
}

function assertYears(snapshot, expectedYears, label) {
  const names = snapshot.traces.map((trace) => trace.name || '');
  for (const year of expectedYears) {
    if (!names.some((name) => name.includes(String(year)))) throw new Error(`${label}: legend does not contain ${year}: ${names.join(' | ')}`);
  }
  for (const trace of snapshot.traces) {
    if (!trace.hovertemplate.includes('Year:') || !trace.hovertemplate.includes('Value:')) {
      throw new Error(`${label}: trace hover template lost real-year/value semantics.`);
    }
  }
}

async function renderedHoverText(plot) {
  const labels = await plot.locator('.hoverlayer text').allTextContents().catch(() => []);
  return labels.join(' ').replace(/\s+/g, ' ').trim();
}

async function waitForHoverText(plot, timeoutMs = 4000) {
  const started = performance.now();
  let text = '';
  while (performance.now() - started < timeoutMs) {
    text = await renderedHoverText(plot);
    if (text.includes('Year:') && text.includes('Value:')) return text;
    await sleep(100);
  }
  return text;
}

async function exerciseHover(page) {
  const frame = await appFrame(page, 'Time series and overlay');
  const plot = frame.locator('.js-plotly-plot').last();

  const target = await plot.evaluate((node) => {
    if (!window.Plotly) throw new Error('Plotly global unavailable');
    const traces = Array.from(node.data || []);
    for (let curveNumber = 0; curveNumber < traces.length; curveNumber += 1) {
      const values = Array.from(traces[curveNumber].y || []);
      const pointNumber = values.findIndex((value) => value != null && Number.isFinite(Number(value)));
      if (pointNumber >= 0) {
        window.Plotly.Fx.hover(node, [{ curveNumber, pointNumber }]);
        return { curveNumber, pointNumber };
      }
    }
    throw new Error('No finite interannual point is available for hover exercise.');
  });

  let text = await waitForHoverText(plot, 4000);
  if (text.includes('Year:') && text.includes('Value:')) return text;

  const lines = plot.locator('.scatterlayer .trace.scatter path.js-line');
  const lineCount = await lines.count().catch(() => 0);
  for (let index = 0; index < lineCount; index += 1) {
    const box = await lines.nth(index).boundingBox().catch(() => null);
    if (!box || box.width < 4) continue;
    await page.mouse.move(box.x + box.width / 2, box.y + Math.max(1, box.height / 2));
    text = await waitForHoverText(plot, 2500);
    if (text.includes('Year:') && text.includes('Value:')) return text;
  }

  throw new Error(`Hover did not expose Year and Value for curve ${target.curveNumber}, point ${target.pointNumber}: ${text}`);
}

async function exerciseLegendToggle(page) {
  const frame = await appFrame(page, 'Time series and overlay');
  const plot = frame.locator('.js-plotly-plot').last();
  const firstLegend = plot.locator('.legend .traces').first();
  if (!(await firstLegend.count().catch(() => 0))) throw new Error('Legend item unavailable for toggle test.');
  await firstLegend.click({ timeout: 5000 });
  await sleep(350);
  const visible = await plot.evaluate((node) => node.data?.[0]?.visible ?? true);
  if (visible !== 'legendonly') throw new Error(`Legend click did not hide first yearly trace; visible=${visible}`);
  await firstLegend.click({ timeout: 5000 });
  await sleep(250);
  return true;
}

const report = { schema: 'climate-analyzer-interannual-overlay-browser-v1', fixture, checks: {}, page_errors: [], success: false, error: null };
let browser;
try {
  if (!fixture.success || fixture.resource_id !== 'klima-v2-1h') throw new Error('Invalid hourly interannual fixture.');
  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  const page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  const id=String(fixture.station_id);
  const prefix=await openRequest(page,id,'klima-v2-1h','Hourly');
  await prepareSelection(page,prefix,['tl']);
  report.checks.hourly_transaction=await activateRequest(page,prefix,id,['tl'],fixture.ui_start_date,fixture.ui_end_date,'klima-v2-1h','hourly');
  report.checks.hourly_multiyear_loaded = true;

  await chooseTimeBasis(page);
  await openOverlay(page);
  await setSeriesCountOne(page);

  await setResolution(page, 'Daily');
  const daily = await plotSnapshot(page);
  assertYears(daily, [2024, 2025], 'Daily');
  report.checks.daily_years = daily.traces.map((trace) => trace.name);
  report.checks.daily_hover = await exerciseHover(page);
  report.checks.legend_toggle = await exerciseLegendToggle(page);

  await setResolution(page, 'Monthly');
  const monthly = await plotSnapshot(page);
  assertYears(monthly, [2024, 2025], 'Monthly');
  const months = monthly.traces.flatMap((trace) => trace.x.filter(Boolean));
  if (!months.some((value) => value.includes('2000-12')) || !months.some((value) => value.includes('2000-01'))) {
    throw new Error(`Monthly calendar axis does not contain Dec and Jan positions: ${months.join(' | ')}`);
  }
  report.checks.monthly_years = monthly.traces.map((trace) => trace.name);
  report.checks.calendar_axis_title = monthly.xaxisTitle;

  if (report.page_errors.length) throw new Error(`Browser page errors: ${report.page_errors.join(' | ')}`);
  report.success = true;
} catch (error) {
  report.error = String(error?.stack || error);
  process.exitCode = 1;
} finally {
  report.completed_at_utc = new Date().toISOString();
  await fs.mkdir('artifacts/interannual-overlay', { recursive: true });
  await fs.writeFile(OUT_PATH, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  if (browser) await browser.close().catch(() => {});
}
