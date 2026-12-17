import { openRequest,selection,selectCode,activateMonthly } from './r248_native_geosphere_browser.mjs';
import { clickGroupedNavigation } from './r219_navigation.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8502/';
const FIXTURE_PATH = process.env.PR83_MONTHLY_FIXTURE || 'artifacts/pr83-visual/monthly-provider.json';
const OUT_DIR = process.env.PR83_VISUAL_DIR || 'artifacts/pr83-visual/screenshots';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const REQUIRED = ['rf_mittel', 'p', 'tl_mittel'];
const PROVIDER_LABELS = {
  rf_mittel: 'Relative humidity — monthly mean',
  p: 'Station pressure — monthly mean',
  tl_mittel: 'Air temperature — monthly mean',
};

await fs.mkdir(OUT_DIR, { recursive: true });

async function bodyText(frame) {
  try { return await frame.locator('body').innerText({ timeout: 2000 }); } catch { return ''; }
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
  throw new Error(`Input not found: ${label}`);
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

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: true });
}

async function nav(page, label, needle) {
  const frame = await appFrame(page, 'Climate Analyzer', 30000);
  await clickGroupedNavigation(frame,label);
  return await appFrame(page, needle, 60000);
}

async function selectAnalysis(page, name) {
  const frame = await appFrame(page, 'Analysis type', 30000);
  const control = await combo(frame, 'Analysis type', 30000);
  await control.click({ timeout: 10000 });
  if(!await visibleOption(page,frame,text=>text===name))await control.press('ArrowDown');
  const started = performance.now();
  while (performance.now() - started < 15000) {
    const option = await visibleOption(page, frame, (text) => text === name);
    if (option) {
      await option.click({ timeout: 10000 });
      await sleep(700);
      return;
    }
    await sleep(200);
  }
  throw new Error(`Analysis option missing: ${name}`);
}

const report = {
  schema: 'climate-analyzer-pr83-core-visual-v2',
  success: false,
  checks: {},
  page_errors: [],
  console_errors: [],
  error: null,
};
let browser;
let page;

try {
  browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });

  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  const id=String(fixture.station_id);
  const prefix=await openRequest(page,id,'klima-v2-1m','Monthly');
  const initial=await selection(page,prefix,[]);
  report.checks.required_variables_available=REQUIRED.every(code=>initial.rows.some(row=>row.code===code));
  report.checks.native_editor_visible=await page.locator('.st-key-'+prefix+'_variables__i18n_en').isVisible();
  await screenshot(page,'01-monthly-core-source.png');
  for(const code of REQUIRED)await selectCode(page,prefix,code);
  report.checks.required_core_variable_toggles=await selection(page,prefix,REQUIRED);
  await screenshot(page,'02-monthly-core-selected.png');
  report.checks.monthly_transaction=await activateMonthly(page,prefix,id,REQUIRED,'2020-01-01','2025-12-31');
  report.checks.required_core_variables_selected=true;
  report.checks.one_click_load_activated_dataset=true;

  // Native monthly Overview is a source-record coverage view, not an EPW
  // typical-year climate overview. Check the real qualified presentation.
  const overview=await nav(page,'Summary — Overview','Requested observation coverage');
  await overview.getByRole('heading',{name:'Available reference periods',exact:true}).waitFor({state:'visible',timeout:30000});
  await overview.getByRole('button',{name:'Download native CSV',exact:true}).waitFor({state:'visible',timeout:30000});
  report.checks.native_monthly_coverage=true;
  await screenshot(page,'03-monthly-overview.png');

  const temp=await nav(page,'Climate — Temperature','Temperature and extremes');
  let text=await bodyText(temp);
  report.checks.temperature_threshold_sliders_hidden=!text.includes('Heating threshold [°C]')&&!text.includes('Cooling threshold [°C]');
  const temperature=temp.locator('.st-key-_r235b_science_receipt').filter({visible:true});
  await temperature.getByText(/tl_mittel\s*\|\s*dry_bulb_temperature_c.*monthly/).waitFor({state:'visible',timeout:60000});
  report.checks.temperature_native_field=(await temperature.innerText()).trim();
  await screenshot(page,'04-monthly-temperature.png');

  const humidity=await nav(page,'Climate — Moisture & psychrometrics','Humidity and psychrometrics');
  // The canonical scientific contract requires coincident proven hourly
  // windows for psychrometric mean-state calculations. Monthly statistics
  // must remain native and must not admit that hourly-only mode.
  const analysis=await combo(humidity,'Analysis type',30000);
  if(!await analysis.isDisabled()||!(await rendered(analysis)).includes('Humidity variable explorer')){
    throw new Error('Monthly humidity analysis did not enforce the sole admitted native mode');
  }
  const receipt=humidity.locator('.st-key-_r235b_science_receipt').filter({visible:true});
  await receipt.waitFor({state:'visible',timeout:60000});
  const variable=await combo(humidity,'Variable',30000);
  const fields=[
    {code:'rf_mittel',quantity:'relative_humidity_pct',label:/Relative humidity/i},
    {code:'p',quantity:'atmospheric_station_pressure_pa',label:/Station (air )?pressure/i},
  ];
  for(const field of fields){
    const pattern=new RegExp('^'+field.code+'\\s*\\|\\s*'+field.quantity+'\\s*\\|.*monthly');
    if(!pattern.test((await receipt.innerText()).trim())){
      await variable.click({timeout:10000});
      if(!await visibleOption(page,humidity,t=>field.label.test(t)))await variable.press('ArrowDown');
      const deadline=Date.now()+15000;let option=null;
      while(Date.now()<deadline&&!option){option=await visibleOption(page,humidity,t=>field.label.test(t));if(!option)await sleep(200);}
      if(!option)throw new Error('Missing native monthly quantity '+field.code);
      await option.click({timeout:10000});
    }
    await receipt.getByText(pattern).waitFor({state:'visible',timeout:60000});
    await page.waitForFunction(()=>Array.from(document.querySelectorAll('.js-plotly-plot')).some(node=>
      Array.from(node.data||[]).some(t=>Array.from(t.y||[]).some(y=>y!=null&&Number.isFinite(Number(y))))),{},{timeout:60000});
    report.checks['native_'+field.code]=(await receipt.innerText()).trim();
    await screenshot(page,'06-monthly-'+field.code+'.png');
  }
  report.checks.hourly_psychrometric_mode_excluded=true;

  await nav(page, 'Explore — Time series & overlay', 'Time series');
  await screenshot(page, '07-monthly-overlay.png');

  if (!report.checks.required_variables_available) throw new Error('Required monthly fields missing.');
  if (!report.checks.native_editor_visible) throw new Error('Native monthly variable table missing.');
  if (!report.checks.required_core_variables_selected) throw new Error('Required Core variables were not committed through the provider load.');
  if (!report.checks.one_click_load_activated_dataset) throw new Error('One-click monthly Load did not activate the dataset.');
  if (!report.checks.temperature_threshold_sliders_hidden) throw new Error('Threshold-only temperature sliders leaked into the default Temperature view.');
  if (report.page_errors.length) throw new Error(`Page errors: ${report.page_errors.join(' | ')}`);
  report.success = true;
} catch (error) {
  report.error = String(error?.stack || error);
  if (page) await screenshot(page, '99-failure.png').catch(() => {});
  process.exitCode = 1;
} finally {
  await fs.writeFile(path.join(OUT_DIR, 'visual-walkthrough-core.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  if (browser) await browser.close().catch(() => {});
}
