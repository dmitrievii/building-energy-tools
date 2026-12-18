import { openRequest,resolution,selection,selectCode,clear,rejectEmpty,activateMonthly } from './r248_native_geosphere_browser.mjs';
import { clickGroupedNavigation,expandSidebar } from './r219_navigation.mjs';
import fs from 'node:fs/promises';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const FIXTURE_PATH = process.env.PR83_MONTHLY_FIXTURE || 'artifacts/pr83-contract-smoke/monthly-provider.json';
const OUT_PATH = process.env.PR83_MONTHLY_LOAD_REPORT || 'artifacts/pr83-contract-smoke/monthly-selected-load.json';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const REQUIRED = ['rf_mittel', 'p', 'tl_mittel'];
const PROVIDER_LABELS = {
  rf_mittel: 'Relative humidity — monthly mean',
  p: 'Station pressure — monthly mean',
  tl_mittel: 'Air temperature — monthly mean',
};
const FORM_CAPTION = 'Variable choices are staged locally.';
const EMPTY_WARNING = 'Select at least one measured GeoSphere variable to load.';
const LOAD_LABEL = 'Load measured GeoSphere interval';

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

async function combo(frame, label, timeoutMs = 60000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const candidate of [
      frame.getByRole('combobox', { name: label, exact: true }).first(),
      frame.getByLabel(label, { exact: true }).first(),
    ]) {
      if (await candidate.count().catch(() => 0) && await candidate.isVisible().catch(() => false)) return candidate;
    }
    await sleep(250);
  }
  throw new Error(`Combobox not found: ${label}`);
}

async function rendered(control) {
  return [
    await control.innerText().catch(() => ''),
    await control.textContent().catch(() => ''),
    await control.inputValue().catch(() => ''),
  ].join(' ').replace(/\s+/g, ' ').trim();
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
      await sleep(700);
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
  const value = `${await control.textContent().catch(() => '')} ${await control.inputValue().catch(() => '')}`;
  if (!value.includes('Interannual overlay')) throw new Error('Interannual overlay time basis did not commit.');
}

async function openOverlay(page) {
  const frame = await appFrame(page);
  await clickGroupedNavigation(frame,'Explore — Time series & overlay');
  return appFrame(page, 'Time series and overlay', 30000);
}

async function seriesCountSlider(frame) {
  const labels = frame.getByText('Number of series', { exact: true });
  const labelCount = await labels.count().catch(() => 0);
  for (let index = 0; index < labelCount; index += 1) {
    const label = labels.nth(index);
    if (!(await label.isVisible().catch(() => false))) continue;
    const container = label.locator(
      'xpath=ancestor::*[descendant::*[@role="slider"] or descendant::input[@type="range"]][1]'
    );
    if (!(await container.count().catch(() => 0))) continue;
    let slider = container.locator('[role="slider"]').first();
    if (!(await slider.count().catch(() => 0))) slider = container.locator('input[type="range"]').first();
    if (await slider.count().catch(() => 0) && await slider.isVisible().catch(() => false)) return slider;
  }

  const candidates = frame.locator('[role="slider"], input[type="range"]');
  const candidateCount = await candidates.count().catch(() => 0);
  for (let index = 0; index < candidateCount; index += 1) {
    const candidate = candidates.nth(index);
    if (!(await candidate.isVisible().catch(() => false))) continue;
    const min = await candidate.getAttribute('aria-valuemin').catch(() => null) ?? await candidate.getAttribute('min').catch(() => null);
    const max = await candidate.getAttribute('aria-valuemax').catch(() => null) ?? await candidate.getAttribute('max').catch(() => null);
    if (String(min) === '1' && String(max) === '6') return candidate;
  }
  return null;
}

async function sliderNumericValue(slider) {
  const aria = await slider.getAttribute('aria-valuenow').catch(() => null);
  if (aria != null && aria !== '') return Number(aria);
  const raw = await slider.inputValue().catch(() => null);
  return raw == null || raw === '' ? NaN : Number(raw);
}

async function setSeriesCountOne(page) {
  let lastValue = NaN;
  for (let attempt = 0; attempt < 6; attempt += 1) {
    const frame = await appFrame(page, 'Time series and overlay', 10000);
    const slider = await seriesCountSlider(frame);
    if (!slider) {
      const text = (await bodyText(frame).catch(() => '')).replace(/\s+/g, ' ').trim();
      throw new Error(`Number of series slider is unavailable. Page text: ${text.slice(-900)}`);
    }
    lastValue = await sliderNumericValue(slider);
    if (lastValue === 1) {
      await sleep(700);
      return;
    }
    await slider.focus();
    await slider.press('Home', { timeout: 5000 }).catch(async () => {
      await slider.press('ArrowLeft', { timeout: 5000 });
    });
    await frame.page().keyboard.press('Tab').catch(() => {});
    await sleep(900);
  }
  const frame = await appFrame(page, 'Time series and overlay', 10000);
  const slider = await seriesCountSlider(frame);
  lastValue = slider ? await sliderNumericValue(slider) : NaN;
  if (lastValue !== 1) throw new Error(`Could not commit Number of series = 1; observed ${lastValue}.`);
}

async function inspectResolutionControl(page) {
  const frame = await appFrame(page, 'Time series and overlay', 10000);
  const control = await combo(frame, 'Series 1 resolution', 10000);
  const renderedValue = await rendered(control);
  const options = [];

  await control.click({ timeout: 5000 }).catch(() => {});
  await sleep(250);
  for (const candidates of [
    frame.getByRole('option'),
    page.getByRole('option'),
    frame.locator('[data-baseweb="menu"] li'),
    page.locator('[data-baseweb="menu"] li'),
  ]) {
    const count = await candidates.count().catch(() => 0);
    for (let index = 0; index < count; index += 1) {
      const option = candidates.nth(index);
      if (!(await option.isVisible().catch(() => false))) continue;
      const value = (await option.innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
      if (value && !options.includes(value)) options.push(value);
    }
  }
  await page.keyboard.press('Escape').catch(() => {});
  return { rendered: renderedValue, visible_options: options };
}

async function plotSnapshot(page, timeoutMs = 30000) {
  const started = performance.now();
  let lastBody = '';
  while (performance.now() - started < timeoutMs) {
    const frame = await appFrame(page, 'Time series and overlay', 10000);
    const plots = frame.locator('.js-plotly-plot');
    const count = await plots.count().catch(() => 0);
    if (count) {
      const plot = plots.last();
      const snapshot = await plot.evaluate((node) => ({
        traces: (node.data || []).map((trace) => ({
          name: String(trace.name || ''),
          legendgroup: String(trace.legendgroup || ''),
          mode: String(trace.mode || ''),
          x: Array.from(trace.x || []).map((value) => value == null ? null : String(value)),
          y: Array.from(trace.y || []).map((value) => value == null ? null : Number(value)),
          customdata: Array.from(trace.customdata || []),
          hovertemplate: String(trace.hovertemplate || ''),
        })),
        tickformat: String(node.layout?.xaxis?.tickformat || ''),
        dtick: node.layout?.xaxis?.dtick ?? null,
        xaxisTitle: String(node.layout?.xaxis?.title?.text || ''),
      })).catch(() => null);
      if (snapshot && snapshot.traces.length) return snapshot;
    }
    lastBody = (await bodyText(frame).catch(() => '')).replace(/\s+/g, ' ').trim();
    await sleep(250);
  }
  throw new Error(`Native monthly Plotly chart did not render within ${timeoutMs} ms. Page text: ${lastBody.slice(-1200)}`);
}

function assertNativeMonthlyInterannual(snapshot) {
  const expectedYears = [2020, 2021, 2022, 2023, 2024, 2025];
  if (snapshot.traces.length !== expectedYears.length) {
    throw new Error(`Expected 6 Native monthly yearly traces, got ${snapshot.traces.length}: ${snapshot.traces.map((trace) => trace.name).join(' | ')}`);
  }
  for (const year of expectedYears) {
    const matches = snapshot.traces.filter((trace) => trace.name.includes(String(year)));
    if (matches.length !== 1) throw new Error(`Expected exactly one Native monthly trace for ${year}, got ${matches.length}.`);
    const trace = matches[0];
    if (!trace.mode.includes('markers')) throw new Error(`Native monthly ${year} trace must expose markers; mode=${trace.mode}`);
    const positions = trace.x.filter(Boolean);
    if (positions.length !== 12) throw new Error(`Native monthly ${year} trace has ${positions.length} calendar positions, expected 12.`);
    const months = positions.map((value) => {
      const match = String(value).match(/2000-(\d{2})-/);
      return match ? Number(match[1]) : NaN;
    });
    if (months.join(',') !== '1,2,3,4,5,6,7,8,9,10,11,12') {
      throw new Error(`Native monthly ${year} calendar positions are not Jan-Dec: ${positions.join(' | ')}`);
    }
    const custom = trace.customdata.filter((row) => Array.isArray(row) && row[0] != null);
    if (custom.length !== 12) throw new Error(`Native monthly ${year} customdata has ${custom.length} rows, expected 12.`);
    for (const row of custom) {
      if (Number(row[0]) !== year) throw new Error(`Native monthly ${year} customdata lost real-year identity: ${JSON.stringify(row)}`);
      if (!String(row[1] || '').startsWith(`${year}-`)) throw new Error(`Native monthly ${year} source timestamp is not real-year provenance: ${JSON.stringify(row)}`);
      if (String(row[3] || '') !== 'Native') throw new Error(`Native monthly ${year} resolution provenance is not Native: ${JSON.stringify(row)}`);
    }
    if (!trace.hovertemplate.includes('Year:') || !trace.hovertemplate.includes('Source:') || !trace.hovertemplate.includes('Value:')) {
      throw new Error(`Native monthly ${year} hover template lost Year/Source/Value semantics.`);
    }
  }
  if (snapshot.tickformat !== '%b') throw new Error(`Native monthly x-axis tickformat must be %b, got ${snapshot.tickformat}.`);
  if (String(snapshot.dtick) !== 'M1') throw new Error(`Native monthly x-axis dtick must be M1, got ${snapshot.dtick}.`);
  if (snapshot.xaxisTitle !== 'Calendar position') throw new Error(`Native monthly x-axis title changed: ${snapshot.xaxisTitle}`);
  return expectedYears;
}

async function renderedHoverText(plot) {
  const labels = await plot.locator('.hoverlayer text').allTextContents().catch(() => []);
  return labels.join(' ').replace(/\s+/g, ' ').trim();
}

async function waitForHoverText(plot, timeoutMs = 5000) {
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
    throw new Error('No finite Native monthly point is available for hover exercise.');
  });
  const text = await waitForHoverText(plot, 5000);
  if (!text.includes('Year:') || !text.includes('Value:')) {
    throw new Error(`Native monthly hover did not expose Year and Value for curve ${target.curveNumber}, point ${target.pointNumber}: ${text}`);
  }
  return text;
}

const report = {
  schema: 'climate-analyzer-monthly-selected-load-smoke-v12-rerender-synchronized',
  target_url: TARGET_URL,
  fixture,
  checks: {},
  page_errors: [],
  console_errors: [],
  success: false,
  error: null,
};

let browser;

try {
  if (!fixture.success || String(fixture.station_id) !== '105') {
    throw new Error('Monthly fixture must resolve station 105 successfully.');
  }
  if (!(Number(fixture.valid_dew_point_months) > 0)) {
    throw new Error('Monthly fixture does not prove dew-point capability.');
  }
  if (!(Number(fixture.measured_station_pressure_months) > 0)) {
    throw new Error('Monthly fixture does not prove measured station pressure.');
  }

  browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1100 },
    locale: 'en-US',
  });
  const page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => {
    if (message.type() === 'error') report.console_errors.push(message.text());
  });

  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  const id=String(fixture.station_id);
  const prefix=await openRequest(page,id,'klima-v2-1m','Monthly');
  await selection(page,prefix,[]);await rejectEmpty(page,prefix);
  report.checks.initial_selection_zero=true;
  report.checks.empty_selection_warning=true;
  report.checks.empty_submit_did_not_activate_dataset=true;
  for(const code of REQUIRED)await selectCode(page,prefix,code);
  report.checks.selected_provider_parameters=await selection(page,prefix,REQUIRED);
  const hourly=await resolution(page,id,'klima-v2-1h','Hourly');
  await selection(page,hourly,[]);
  await resolution(page,id,'klima-v2-1m','Monthly');
  await selection(page,prefix,REQUIRED);
  await clear(page,prefix);await rejectEmpty(page,prefix);
  for(const code of REQUIRED)await selectCode(page,prefix,code);
  await selection(page,prefix,REQUIRED);
  report.checks.resolution_draft_isolation=true;
  report.checks.explicit_reset_and_reselection=true;
  report.checks.monthly_transaction=await activateMonthly(page,prefix,id,REQUIRED,'2020-01-01','2025-12-31');
  report.checks.canonical_dataset_activated=true;
  report.checks.dew_point_contract_from_fixture=true;
  report.checks.measured_station_pressure_contract_from_fixture=true;

  await chooseTimeBasis(page);
  await openOverlay(page);
  await setSeriesCountOne(page);
  report.checks.resolution_ui = await inspectResolutionControl(page);
  const nativeMonthly = await plotSnapshot(page);
  report.checks.native_monthly_years = assertNativeMonthlyInterannual(nativeMonthly);
  report.checks.native_monthly_trace_names = nativeMonthly.traces.map((trace) => trace.name);
  report.checks.native_monthly_positions_per_year = Object.fromEntries(
    nativeMonthly.traces.map((trace) => [trace.legendgroup, trace.x.filter(Boolean).length]),
  );
  report.checks.native_monthly_axis = { tickformat: nativeMonthly.tickformat, dtick: nativeMonthly.dtick };
  report.checks.native_monthly_hover = await exerciseHover(page);

  if (report.page_errors.length) {
    throw new Error(`Browser page error(s): ${report.page_errors.join(' | ')}`);
  }
  report.success = true;
} catch (error) {
  report.error = String(error?.stack || error);
  process.exitCode = 1;
} finally {
  report.completed_at_utc = new Date().toISOString();
  await fs.mkdir('artifacts/pr83-contract-smoke', { recursive: true });
  await fs.writeFile(OUT_PATH, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  if (browser) await browser.close().catch(() => {});
}
