import { selectUnifiedGeoSphere } from './r231_geosphere_browser.mjs';
import fs from 'node:fs/promises';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const FIXTURE_PATH = process.env.PR83_MONTHLY_FIXTURE || 'artifacts/pr83-contract-smoke/monthly-provider.json';
const OUT_PATH = process.env.PR83_UI_REPORT || 'artifacts/pr83-contract-smoke/source-ui.json';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const MONTHLY_SOURCE = 'Official source: GeoSphere Austria Station Data-v2 (1 m)';
const MONTHLY_CONTEXT = 'About this GeoSphere monthly dataset';
const HOURLY_CONTEXT = 'About this GeoSphere hourly dataset';
const HOURLY_INFO = 'Official GeoSphere Austria availability context (translated summary)';
const HOURLY_SOURCE = 'Official source: GeoSphere Austria Station Data-v2 (1 h)';
const LEGACY_HOURLY_SOURCE = 'Authoritative source: GeoSphere Austria Stationsdaten-v2 (1 h)';
const HOURLY_VALIDITY = 'Hourly request dates use the GeoSphere resource extent. Station metadata validity is advisory; actual measurement coverage is assessed after loading.';

function occurrences(text, needle) { return text.split(needle).length - 1; }
async function bodyText(frame) { try { return await frame.locator('body').innerText({ timeout: 2000 }); } catch { return ''; } }

async function appFrame(page, needle = 'Climate Analyzer', timeoutMs = 90000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const frame of page.frames()) if ((await bodyText(frame)).includes(needle)) return frame;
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
  throw new Error(`Timed out waiting for combobox: ${label}`);
}

async function labelledInput(frame, label, timeoutMs = 60000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const candidate of [
      frame.getByLabel(label, { exact: true }).first(),
      frame.locator(`input[aria-label="${label}"]`).first(),
    ]) {
      if (await candidate.count().catch(() => 0) && await candidate.isVisible().catch(() => false)) return candidate;
    }
    await sleep(250);
  }
  throw new Error(`Timed out waiting for input: ${label}`);
}

async function rendered(control) {
  return [
    await control.innerText().catch(() => ''),
    await control.textContent().catch(() => ''),
    await control.inputValue().catch(() => ''),
  ].join(' ').replace(/\s+/g, ' ').trim();
}

async function selectVisibleOption(page, frame, controlLabel, predicate, timeoutMs = 60000) {
  const started = performance.now();
  let last = [];
  while (performance.now() - started < timeoutMs) {
    frame = await appFrame(page, 'Climate Analyzer', 5000);
    let control;
    try { control = await combo(frame, controlLabel, 5000); } catch { await sleep(250); continue; }
    try {
      await control.scrollIntoViewIfNeeded({ timeout: 3000 }).catch(() => {});
      await control.click({ timeout: 5000 });
    } catch { await sleep(250); continue; }

    const optionStarted = performance.now();
    while (performance.now() - optionStarted < 6000) {
      for (const options of [
        frame.getByRole('option'),
        page.getByRole('option'),
        frame.locator('[data-baseweb="menu"] li'),
        page.locator('[data-baseweb="menu"] li'),
      ]) {
        const count = await options.count().catch(() => 0);
        if (!count) continue;
        last = await options.allInnerTexts().catch(() => last);
        for (let i = 0; i < count; i += 1) {
          const option = options.nth(i);
          const text = (await option.innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
          if (!predicate(text) || !(await option.isVisible().catch(() => false))) continue;
          await option.click({ timeout: 8000 });
          return await appFrame(page, 'Climate Analyzer', 10000);
        }
      }
      await sleep(200);
    }
    await page.keyboard.press('Escape').catch(() => {});
    await sleep(300);
  }
  throw new Error(`Could not select ${controlLabel}; last options: ${last.join(' | ')}`);
}

async function chooseSource(page) {
  const started = performance.now();
  while (performance.now() - started < 60000) {
    const frame = await appFrame(page, 'Climate Analyzer', 10000);
    for (const candidate of [
      frame.getByRole('radio', { name: /^(Measured Climate|GeoSphere Austria)$/ }).last(),
      frame.getByText(/^(Measured Climate|GeoSphere Austria)$/).last(),
      frame.locator('label').filter({ hasText: /^(Measured Climate|GeoSphere Austria)$/ }).last(),
    ]) {
      if (!(await candidate.count().catch(() => 0))) continue;
      try {
        const tag = await candidate.evaluate((node) => node.tagName.toLowerCase()).catch(() => '');
        const type = await candidate.getAttribute('type').catch(() => null);
        if (tag === 'input' && type === 'radio') await candidate.check({ force: true, timeout: 5000 });
        else await candidate.click({ force: true, timeout: 5000 });
        return await appFrame(page, 'Find measured climate data', 15000);
      } catch {}
    }
    await sleep(400);
  }
  throw new Error('Could not select GeoSphere Austria source.');
}

async function selectDataset(page, needle, resourceId) {
  await selectVisibleOption(page, await appFrame(page), 'GeoSphere dataset', (text) => text.includes(needle));
  const started = performance.now();
  let last = '';
  while (performance.now() - started < 60000) {
    const frame = await appFrame(page, 'Climate Analyzer', 5000);
    last = await bodyText(frame);
    const controlText = await rendered(await combo(frame, 'GeoSphere dataset', 5000)).catch(() => '');
    if (controlText.includes(needle) && last.includes(`Selected resource: ${resourceId}`)) return frame;
    await sleep(300);
  }
  throw new Error(`Dataset ${needle} did not commit ${resourceId}; last resource=${last.match(/Selected resource:[^\n]*/)?.[0] || 'none'}`);
}

async function selectExactStation(page, stationName, stationId) {
  // R2.31: exact provider ID is a unified autocomplete result. The
  // geographic picker is a nested iframe; no legacy manual station list.
  let frame = await appFrame(page, 'Selected station', 60000);
  await selectUnifiedGeoSphere(frame,stationId);
  frame = await appFrame(page, 'Measured variables to load', 60000);
  const receipt = frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+String(stationId),{exact:true});
  await receipt.waitFor({state:'visible',timeout:60000});
  return frame;
}

async function waitBody(page, predicate, description, timeoutMs = 60000, stable = 2) {
  const started = performance.now();
  let passes = 0;
  let lastText = '';
  let frame;
  while (performance.now() - started < timeoutMs) {
    try {
      frame = await appFrame(page, 'Climate Analyzer', 5000);
      lastText = await bodyText(frame);
      if (predicate(lastText)) {
        passes += 1;
        if (passes >= stable) return { frame, text: lastText };
      } else passes = 0;
    } catch { passes = 0; }
    await sleep(400);
  }
  throw new Error(`Timed out waiting for ${description}; resource=${lastText.match(/Selected resource:[^\n]*/)?.[0] || 'none'}; rendered text=${lastText.slice(0,12000)}`);
}

async function expandContext(frame, label) {
  const expander = frame.getByText(label, { exact: true }).last();
  if (!(await expander.count().catch(() => 0))) throw new Error(`Missing dataset context expander: ${label}`);
  await expander.click({ force: true, timeout: 10000 });
  await sleep(350);
}

const report = {
  schema: 'climate-analyzer-pr83-source-ui-smoke-v20',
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
  if (!fixture.success) throw new Error('Monthly provider fixture is not successful.');
  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  const page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });
  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });

  await chooseSource(page);
  await selectDataset(page, '1 month', 'klima-v2-1m');
  await selectExactStation(page, fixture.station_name, fixture.station_id);
  const monthly = await waitBody(
    page,
    (text) => text.includes('Selected resource: klima-v2-1m') && text.includes('Parameter set') && text.includes(MONTHLY_CONTEXT),
    'monthly source UI',
  );
  await expandContext(monthly.frame, MONTHLY_CONTEXT);
  const monthlyExpanded = await waitBody(
    page,
    (text) => text.includes('Core variables') && text.includes('Core + additional statistics') && text.includes('All provider parameters') && occurrences(text, MONTHLY_CONTEXT) === 1 && occurrences(text, MONTHLY_SOURCE) === 1,
    'expanded monthly source UI',
  );
  if (monthlyExpanded.text.includes('Parameter catalogue')) throw new Error('Legacy monthly Parameter catalogue is still visible.');
  report.checks.monthly_context_count = occurrences(monthlyExpanded.text, MONTHLY_CONTEXT);
  report.checks.monthly_source_block_count = occurrences(monthlyExpanded.text, MONTHLY_SOURCE);

  await selectDataset(page, '1 h (long-term)', 'klima-v2-1h');
  await selectExactStation(page, fixture.station_name, fixture.station_id);
  const hourlyCollapsed = await waitBody(
    page,
    (text) => text.includes('Selected resource: klima-v2-1h') && text.includes(HOURLY_VALIDITY) && occurrences(text, HOURLY_CONTEXT) === 1 && text.includes('Full station year and EPW admission') && text.includes('Measured variables to load'),
    'collapsed hourly source UI',
    90000,
    3,
  );
  if (hourlyCollapsed.text.includes(MONTHLY_CONTEXT) || hourlyCollapsed.text.includes('Parameter set')) throw new Error('Monthly-only controls remained visible for hourly resource.');
  if (hourlyCollapsed.text.includes(LEGACY_HOURLY_SOURCE)) throw new Error('Legacy German hourly source caption is still visible.');
  // R2.31: source context remains above the station browser, now a
  // unified autocomplete with a canonical provider receipt.
  if(hourlyCollapsed.text.includes('Manual station selection')||hourlyCollapsed.text.includes('Search-result stations'))throw new Error('Removed manual station list reappeared.');
  const contextControl=hourlyCollapsed.frame.getByText(HOURLY_CONTEXT,{exact:true}).filter({visible:true});
  const stationReceipt=hourlyCollapsed.frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+String(fixture.station_id),{exact:true});
  await contextControl.waitFor({state:'visible',timeout:30000});
  await stationReceipt.waitFor({state:'visible',timeout:30000});
  const receiptHandle=await stationReceipt.elementHandle();
  const contextBeforeStation=await contextControl.evaluate((el,receipt)=>!!(el.compareDocumentPosition(receipt)&Node.DOCUMENT_POSITION_FOLLOWING),receiptHandle);
  if(!contextBeforeStation)throw new Error('Hourly dataset context is not positioned before selected station metadata.');
  const picker=hourlyCollapsed.frame.frameLocator('iframe[title*="geographic_autocomplete"]');
  await picker.locator('main[data-namespace="geosphere"][data-compact="true"][data-ready="true"]').waitFor({state:'visible',timeout:30000});
  report.checks.hourly_expander_count = occurrences(hourlyCollapsed.text, HOURLY_CONTEXT);
  report.checks.hourly_context_before_station_receipt = true;
  report.checks.unified_station_browser = true;
  report.checks.hourly_validity_advisory = true;

  await expandContext(hourlyCollapsed.frame, HOURLY_CONTEXT);
  const hourlyExpanded = await waitBody(
    page,
    (text) => text.includes('Selected resource: klima-v2-1h') && occurrences(text, HOURLY_CONTEXT) === 1 && occurrences(text, HOURLY_INFO) === 1 && occurrences(text, HOURLY_SOURCE) === 1 && occurrences(text, LEGACY_HOURLY_SOURCE) === 0,
    'expanded hourly source UI',
    60000,
    2,
  );
  if (hourlyExpanded.text.includes(MONTHLY_CONTEXT) || hourlyExpanded.text.includes('Parameter set')) throw new Error('Monthly-only controls remained visible for expanded hourly resource.');
  report.checks.hourly_context_count = occurrences(hourlyExpanded.text, HOURLY_INFO);
  report.checks.hourly_source_block_count = occurrences(hourlyExpanded.text, HOURLY_SOURCE);
  report.checks.hourly_legacy_source_count = occurrences(hourlyExpanded.text, LEGACY_HOURLY_SOURCE);

  if (report.page_errors.length) throw new Error(`Browser page error(s): ${report.page_errors.join(' | ')}`);
  report.success = true;
  await fs.mkdir('artifacts/pr83-contract-smoke', { recursive: true });
  await fs.writeFile(OUT_PATH, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
} catch (error) {
  report.error = String(error?.stack || error);
  await fs.mkdir('artifacts/pr83-contract-smoke', { recursive: true });
  await fs.writeFile(OUT_PATH, JSON.stringify(report, null, 2));
  console.error(report.error);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close().catch(() => {});
}
