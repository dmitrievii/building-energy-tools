import { openRequest,resolution,selection,selectCode,clear,rejectEmpty } from './r248_native_geosphere_browser.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const FIXTURE_PATH = process.env.PR83_MONTHLY_FIXTURE || 'artifacts/pr83-contract-smoke/monthly-provider.json';
const OUT_DIR = process.env.PR83_VISUAL_DIR || 'artifacts/pr83-visual-walkthrough';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const MONTHLY_RESOURCE = 'klima-v2-1m';
await fs.mkdir(OUT_DIR, { recursive: true });

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: true });
}

const report = {
  schema: 'climate-analyzer-r248-native-request-visual',
  success: false,
  checks: {},
  page_errors: [],
  console_errors: [],
  error: null,
};
let browser;
let page;

try {
  if (!fixture.success) throw new Error('Monthly provider fixture is not successful.');
  if (String(fixture.station_id) !== '105') throw new Error(`Monthly fixture must resolve station 105; got ${fixture.station_id}.`);

  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });

  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  const id=String(fixture.station_id);
  const monthly=await openRequest(page,id,MONTHLY_RESOURCE,'Monthly');
  const initial=await selection(page,monthly,[]);
  report.checks.monthly_resource_stable_after_station=true;
  report.checks.initial_selection_empty=true;
  report.checks.native_variable_count=initial.rows.length;
  await screenshot(page,'01-monthly-initial-empty.png');
  await rejectEmpty(page,monthly);
  report.checks.empty_submit_validation_visible=true;
  report.checks.empty_submit_did_not_load_provider=true;
  await screenshot(page,'02-monthly-empty-submit-blocked.png');
  for(const code of fixture.selected_provider_parameters)await selectCode(page,monthly,code);
  await selection(page,monthly,fixture.selected_provider_parameters);
  await screenshot(page,'03-monthly-selected.png');
  const hourly=await resolution(page,id,'klima-v2-1h','Hourly');
  await selection(page,hourly,[]);
  await screenshot(page,'04-hourly-independent-draft.png');
  await resolution(page,id,MONTHLY_RESOURCE,'Monthly');
  await selection(page,monthly,fixture.selected_provider_parameters);
  await clear(page,monthly);await rejectEmpty(page,monthly);
  report.checks.resolution_draft_isolation=true;
  report.checks.explicit_reset_and_empty_submit=true;
  await screenshot(page,'05-monthly-cleared-roundtrip.png');

  if (report.page_errors.length) throw new Error(`Page errors: ${report.page_errors.join(' | ')}`);
  report.success = true;
} catch (error) {
  report.error = String(error?.stack || error);
  if (page) await screenshot(page, '99-failure.png').catch(() => {});
  process.exitCode = 1;
} finally {
  await fs.writeFile(path.join(OUT_DIR, 'visual-walkthrough.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  if (browser) await browser.close().catch(() => {});
}
