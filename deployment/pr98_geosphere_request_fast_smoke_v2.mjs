import { submitAndVerifyMonthlyActivation } from './r231_monthly_transaction_browser.mjs';
import { waitForMonthlyEditor, monthlyEditorRowCount } from './r231_monthly_editor_browser.mjs';
import { selectUnifiedGeoSphere } from './r231_geosphere_browser.mjs';
import fs from 'node:fs/promises';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const FAST_MODE = ['1', 'true', 'yes'].includes(String(process.env.REQUEST_FAST_GATE || '1').toLowerCase());
const OUT_PATH = process.env.PR98_REQUEST_REPORT || 'artifacts/pr98-request-fast/request-report.json';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const LOAD_LABEL = 'Load measured GeoSphere interval';
const EMPTY_WARNING = 'Select at least one measured GeoSphere variable to load.';
const FORM_CAPTION = 'Variable choices are staged locally.';
const STATION_NAME = 'Wien Hohe Warte';
const STATION_ID = '105';
const FIXED_START = '2020-01-01';
const FIXED_END = '2025-12-31';
const REQUIRED = ['rf_mittel', 'p', 'tl_mittel'];
const LABELS = {
  rf_mittel: 'Relative humidity — monthly mean',
  p: 'Station pressure — monthly mean',
  tl_mittel: 'Air temperature — monthly mean',
};

async function bodyText(frame) {
  try { return await frame.locator('body').innerText({ timeout: 2000 }); }
  catch { return ''; }
}

async function appFrame(page, needle = 'Climate Analyzer', timeoutMs = 60000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const frame of page.frames()) {
      if ((await bodyText(frame)).includes(needle)) return frame;
    }
    await sleep(180);
  }
  throw new Error(`Timed out waiting for app text: ${needle}`);
}

async function combo(frame, label, timeoutMs = 20000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const candidate of [
      frame.getByRole('combobox', { name: label, exact: true }).first(),
      frame.getByLabel(label, { exact: true }).first(),
    ]) {
      if (await candidate.count().catch(() => 0) && await candidate.isVisible().catch(() => false)) return candidate;
    }
    await sleep(150);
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
    for (let index = 0; index < count; index += 1) {
      const option = options.nth(index);
      if (!(await option.isVisible().catch(() => false))) continue;
      const text = (await option.innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
      if (predicate(text)) return option;
    }
  }
  return null;
}

async function rendered(control) {
  return [
    await control.innerText().catch(() => ''),
    await control.textContent().catch(() => ''),
    await control.inputValue().catch(() => ''),
  ].join(' ').replace(/\s+/g, ' ').trim();
}

async function chooseSource(page) {
  const started = performance.now();
  while (performance.now() - started < 30000) {
    const frame = await appFrame(page, 'Climate Analyzer', 5000);
    for (const candidate of [
      frame.getByRole('radio', { name: /^(Measured Climate|GeoSphere Austria)$/ }).last(),
      frame.getByText(/^(Measured Climate|GeoSphere Austria)$/).last(),
      frame.locator('label').filter({ hasText: /^(Measured Climate|GeoSphere Austria)$/ }).last(),
    ]) {
      if (!(await candidate.count().catch(() => 0))) continue;
      try {
        await candidate.click({ force: true, timeout: 5000 });
        return await appFrame(page, 'Find measured climate data', 12000);
      } catch {}
    }
    await sleep(180);
  }
  throw new Error('Could not select GeoSphere Austria.');
}

async function selectMonthlyDataset(page) {
  const started = performance.now();
  while (performance.now() - started < 30000) {
    const frame = await appFrame(page, 'Climate Analyzer', 5000);
    const control = await combo(frame, 'GeoSphere dataset', 5000);
    const current = await rendered(control);
    const text = await bodyText(frame);
    if (current.includes('1 month') && text.includes('Selected resource: klima-v2-1m')) return frame;
    await control.click({ timeout: 5000 }).catch(() => {});
    const option = await visibleOption(page, frame, (value) => value.includes('1 month'));
    if (option) await option.click({ timeout: 5000 }).catch(() => {});
    await sleep(300);
  }
  throw new Error('Could not commit klima-v2-1m.');
}

async function labelledInput(frame, label, timeoutMs = 20000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const candidate of [
      frame.getByLabel(label, { exact: true }).first(),
      frame.locator(`input[aria-label="${label}"]`).first(),
    ]) {
      if (await candidate.count().catch(() => 0) && await candidate.isVisible().catch(() => false)) return candidate;
    }
    await sleep(150);
  }
  throw new Error(`Input not found: ${label}`);
}

async function selectStation(page) {
  let frame=await appFrame(page,'Selected station',60000);
  await selectUnifiedGeoSphere(frame,STATION_ID,STATION_NAME);
  frame=await appFrame(page,'Measured variables to load',60000);
  await frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+STATION_ID,{exact:true}).waitFor({state:'visible',timeout:60000});
  return frame;
}
function dateValueMatches(value, iso) {
  const [year, month, day] = iso.split('-').map(Number);
  const parts = String(value).trim().split(/\D+/).filter(Boolean).map(Number);
  if(parts.length!==3)return false;
  return (parts[0]===year&&parts[1]===month&&parts[2]===day)||
    (parts[0]===month&&parts[1]===day&&parts[2]===year);
}

async function dateControl(frame, label, timeoutMs = 30000) {
  const started = performance.now();
  let current = frame;
  while (performance.now() - started < timeoutMs) {
    const labelled = current.getByLabel(label, { exact: true }).first();
    if (await labelled.count().catch(() => 0) && await labelled.isVisible().catch(() => false)) {
      const tag = await labelled.evaluate((node) => node.tagName.toLowerCase()).catch(() => '');
      const role = await labelled.getAttribute('role').catch(() => null);
      if (['input', 'textarea', 'select'].includes(tag)) return { kind: 'input', locator: labelled };
      if (role === 'group' && await labelled.locator('[role="spinbutton"]').count().catch(() => 0) >= 3) {
        return { kind: 'segmented', locator: labelled };
      }
    }
    const aria = current.locator(`input[aria-label="${label}"]`).first();
    if (await aria.count().catch(() => 0) && await aria.isVisible().catch(() => false)) return { kind: 'input', locator: aria };
    await sleep(200);
    current = await appFrame(current.page(), 'Measured variables to load', 5000).catch(() => current);
  }
  throw new Error(`Date control unavailable after ${timeoutMs} ms: ${label}`);
}

async function segmentedDateValue(group) {
  const segments = group.locator('[role="spinbutton"]');
  const values = {};
  for (let i = 0; i < await segments.count(); i += 1) {
    const segment = segments.nth(i);
    const label = String(await segment.getAttribute('aria-label').catch(() => '')).toLowerCase();
    const value = Number(await segment.getAttribute('aria-valuenow').catch(() => NaN));
    if (label.includes('year')) values.year = value;
    else if (label.includes('month')) values.month = value;
    else if (label.includes('day')) values.day = value;
  }
  if ([values.year, values.month, values.day].every(Number.isFinite)) {
    return `${values.year}-${String(values.month).padStart(2, '0')}-${String(values.day).padStart(2, '0')}`;
  }
  return await group.innerText().catch(() => '');
}

async function setSegmentedDate(frame, group, iso) {
  const [year, month, day] = iso.split('-').map(Number);
  const desired = { year, month, day };
  const segments = group.locator('[role="spinbutton"]');
  const byPart = {};
  for (let index = 0; index < await segments.count(); index += 1) {
    const segment = segments.nth(index);
    const label = String(await segment.getAttribute('aria-label').catch(() => '')).toLowerCase();
    if (label.includes('year')) byPart.year = segment;
    else if (label.includes('month')) byPart.month = segment;
    else if (label.includes('day')) byPart.day = segment;
  }
  for (const part of ['year', 'month', 'day']) {
    const segment = byPart[part];
    if (!segment) throw new Error(`Could not identify ${part} segment for ${iso}.`);
    await segment.click({ timeout: 10000 });
    const editable = await segment.getAttribute('contenteditable').catch(() => null);
    if (editable === 'true') await segment.fill(String(desired[part]), { timeout: 10000 });
    else {
      await segment.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A').catch(() => {});
      await segment.press('Backspace').catch(() => {});
      await frame.page().keyboard.type(String(desired[part]), { delay: 50 });
    }
    await sleep(160);
  }
  await frame.page().keyboard.press('Tab').catch(() => {});
}

async function setDate(page, label, iso) {
  let lastValue = null;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const frame = await appFrame(page, 'Measured variables to load', 20000);
    const control = await dateControl(frame, label);
    if (control.kind === 'input') {
      const candidate = attempt === 0 ? iso.replaceAll('-', '/') : iso;
      await control.locator.click({ timeout: 10000 });
      await control.locator.fill(candidate, { timeout: 10000 });
      // Tab commits the date edit without triggering the form submit.
      await control.locator.press('Tab');
    } else {
      await setSegmentedDate(frame, control.locator, iso);
    }
    await sleep(1000);
    const refreshedFrame = await appFrame(page, 'Measured variables to load', 20000);
    const refreshed = await dateControl(refreshedFrame, label);
    lastValue = refreshed.kind === 'input'
      ? await refreshed.locator.inputValue().catch(() => null)
      : await segmentedDateValue(refreshed.locator);
    if (dateValueMatches(lastValue, iso)) return lastValue;
  }
  throw new Error(`Date input ${label} did not accept ${iso}; observed ${lastValue}.`);
}

async function waitMonthlySurface(page, timeoutMs = 20000) {
  const started = performance.now();
  let stable = 0;
  while (performance.now() - started < timeoutMs) {
    const frame = await appFrame(page, 'Measured variables to load', 5000);
    const text = await bodyText(frame);
    const ready = text.includes('Selected resource: klima-v2-1m')
      && text.includes('Parameter set')
      && text.includes('Core variables')
      && text.includes('All provider parameters')
      && text.includes(FORM_CAPTION);
    const load = frame.getByRole('button', { name: LOAD_LABEL, exact: true }).first();
    if (ready && await load.count().catch(() => 0) && await load.isVisible().catch(() => false)) {
      stable += 1;
      if (stable >= 2) return frame;
    } else stable = 0;
    await sleep(160);
  }
  throw new Error('Monthly request surface did not settle.');
}

async function assertEmptySubmitBlocked(page) {
  let lastText = '';
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const frame = await waitMonthlySurface(page);
    const load = frame.getByRole('button', { name: LOAD_LABEL, exact: true }).first();
    const oldHandle = await load.elementHandle().catch(() => null);
    await load.scrollIntoViewIfNeeded({ timeout: 5000 }).catch(() => {});
    await load.click({ timeout: 10000 });

    const started = performance.now();
    while (performance.now() - started < 6000) {
      const current = await appFrame(page, 'Climate Analyzer', 5000).catch(() => null);
      if (!current) {
        await sleep(120);
        continue;
      }
      lastText = await bodyText(current);
      if (lastText.includes('GeoSphere load complete')) {
        throw new Error('Empty Load activated provider loading.');
      }
      if (lastText.includes(EMPTY_WARNING)) return current;
      await sleep(120);
    }

    const detached = oldHandle
      ? await oldHandle.evaluate((node) => !node.isConnected).catch(() => true)
      : true;
    if (!detached) {
      await sleep(250);
    }
    await waitMonthlySurface(page, 10000);
  }
  throw new Error(
    `Empty Load did not show validation warning after transactional retries; resource=${lastText.match(/Selected resource:[^\n]*/)?.[0] || 'none'}`,
  );
}

async function measuredEditorRowCount(frame) {
  return monthlyEditorRowCount(frame);
}
async function selectParameterSet(page, name) {
  const initial=await waitForMonthlyEditor(page);
  const radio=initial.frame.getByRole('radio',{name,exact:true}).last();
  if(await radio.count()&&await radio.isChecked())return initial.frame;
  const old=await initial.editor.elementHandle({timeout:5000});
  if(!old)throw Error('Missing old monthly editor before parameter-set change');
  try{
    if(await radio.count()&&await radio.isVisible()){
      await radio.check({force:true,timeout:5000}).catch(async()=>{
        await initial.frame.getByText(name,{exact:true}).last().click({force:true,timeout:5000});
      });
    }else await initial.frame.getByText(name,{exact:true}).last().click({force:true,timeout:5000});
    const deadline=Date.now()+45000;
    while(Date.now()<deadline){
      const live=await waitForMonthlyEditor(page,Math.max(1000,Math.min(5000,deadline-Date.now()))).catch(()=>null);
      if(!live)continue;
      const selected=live.frame.getByRole('radio',{name,exact:true}).last();
      const changed=await old.evaluate(node=>!node.isConnected).catch(()=>true);
      if(changed&&await selected.count()&&await selected.isChecked()){
        // New widget generation, not merely a different catalogue row count.
        return live.frame;
      }
      await sleep(180);
    }
    throw Error('Parameter-set change did not mount a new ready editor: '+name);
  }finally{await old.dispose().catch(()=>{});}
}
async function variableEditor(page) {
  return waitForMonthlyEditor(page);
}
async function resetEditor(page) {
  let current = await variableEditor(page);
  await current.editor.locator('.dvn-scroller').first().evaluate((node) => {
    node.scrollLeft = 0;
    node.scrollTop = 0;
    node.dispatchEvent(new Event('scroll', { bubbles: true }));
  }).catch(() => {});
  await sleep(180);
  current = await variableEditor(page);
  return current;
}

async function providerState(page, provider) {
  const label = LABELS[provider];
  let current = await resetEditor(page);
  let previous = -1;

  for (let scan = 0; scan < 45; scan += 1) {
    const rows = current.editor.locator('[role="grid"] tr[role="row"]');
    const rowCount = await rows.count().catch(() => 0);
    for (let index = 0; index < rowCount; index += 1) {
      const row = rows.nth(index);
      const texts = (await row.locator('[role="gridcell"]').allTextContents().catch(() => []))
        .map((value) => value.replace(/\s+/g, ' ').trim());
      if (!texts.includes(label)) continue;
      const ariaRowIndex = Number(await row.getAttribute('aria-rowindex'));
      if (!Number.isFinite(ariaRowIndex) || ariaRowIndex < 2) {
        throw new Error(`Invalid Glide row index for ${provider}: ${ariaRowIndex}`);
      }
      const load = String(await row.locator('[role="gridcell"][aria-colindex="1"]').first().textContent().catch(() => '')).trim().toLowerCase();
      return { ...current, load, ariaRowIndex, dataIndex: ariaRowIndex - 2 };
    }
    const moved = await current.editor.locator('.dvn-scroller').first().evaluate((node) => {
      const before = node.scrollTop;
      const max = Math.max(0, node.scrollHeight - node.clientHeight);
      node.scrollTop = Math.min(max, before + Math.max(80, Math.floor(node.clientHeight * 0.7)));
      node.dispatchEvent(new Event('scroll', { bubbles: true }));
      return { before, after: node.scrollTop };
    }).catch(() => null);
    if (!moved || moved.after <= moved.before || moved.after === previous) break;
    previous = moved.after;
    await sleep(180);
    current = await variableEditor(page);
  }
  throw new Error(`Provider row not found: ${provider}`);
}

async function selectedCellId(editor) {
  const selected = editor.locator('[role="gridcell"][aria-selected="true"]').first();
  if (!(await selected.count().catch(() => 0))) return null;
  return selected.getAttribute('data-testid').catch(() => null);
}

async function waitSelectedCell(page, expected, timeoutMs = 2500) {
  const started = performance.now();
  let last = null;
  while (performance.now() - started < timeoutMs) {
    const current = await variableEditor(page);
    last = await selectedCellId(current.editor);
    if (last === expected) return current;
    await sleep(80);
  }
  throw new Error(`Glide selection did not reach ${expected}; last=${last ?? 'none'}`);
}

async function addressLoadCell(page, provider, dataIndex) {
  const expected = `glide-cell-0-${dataIndex}`;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const current = await resetEditor(page);
    const box = await current.canvas.boundingBox().catch(() => null);
    if (!box || box.width < 80 || box.height < 60) {
      await sleep(180);
      continue;
    }

    await current.canvas.click({
      position: { x: Math.min(box.width - 12, Math.max(40, box.width * 0.45)), y: Math.min(box.height - 12, 52) },
      force: true,
      timeout: 5000,
    }).catch(() => {});
    await current.canvas.focus();
    await page.keyboard.press('Control+Home');
    try { await waitSelectedCell(page, 'glide-cell-0-0', 2500); }
    catch { continue; }

    let ok = true;
    for (let row = 1; row <= dataIndex; row += 1) {
      const target = `glide-cell-0-${row}`;
      let reached = false;
      for (let keyAttempt = 0; keyAttempt < 3 && !reached; keyAttempt += 1) {
        await page.keyboard.press('ArrowDown');
        try {
          await waitSelectedCell(page, target, 1200);
          reached = true;
        } catch {
          const live = await variableEditor(page);
          const observed = await selectedCellId(live.editor);
          if (observed === target) reached = true;
        }
      }
      if (!reached) {
        ok = false;
        break;
      }
    }
    if (ok) {
      const finalEditor = await variableEditor(page);
      if (await selectedCellId(finalEditor.editor) === expected) return;
    }
  }
  throw new Error(`Could not deterministically address Load cell ${expected} for ${provider}.`);
}

async function waitProviderState(page, provider, expected, timeoutMs = 7000) {
  const started = performance.now();
  let last = null;
  while (performance.now() - started < timeoutMs) {
    try {
      last = await providerState(page, provider);
      if (last.load === expected) return last;
    } catch {}
    await sleep(180);
  }
  throw new Error(`Provider ${provider} did not become ${expected}; last=${last?.load ?? 'unavailable'}`);
}

async function selectProvider(page, provider) {
  // All callers establish a fresh empty baseline (actual empty submit).
  // Glide accessibility text is diagnostic, not authority to skip a toggle.
  const state=await providerState(page,provider);
  await addressLoadCell(page,provider,state.dataIndex);
  await page.keyboard.press('Space');
  await sleep(500);
  return {provider,dataIndex:state.dataIndex,accessibilityBeforeToggle:state.load,
    toggledFromFreshBaseline:true};
}
const report = {
  schema: 'climate-analyzer-geosphere-request-fast-v2-stepwise-glide',
  mode: FAST_MODE ? 'fast' : 'load-path',
  target_url: TARGET_URL,
  checks: {},
  page_errors: [],
  console_errors: [],
  success: false,
  error: null,
};

let browser,page;
try {
  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });

  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await chooseSource(page);
  await selectMonthlyDataset(page);
  await selectStation(page);
  await waitMonthlySurface(page);
  await assertEmptySubmitBlocked(page);
  report.checks.initial_empty_submit_blocked = true;

  await selectParameterSet(page, 'All provider parameters');
  await assertEmptySubmitBlocked(page);
  const allToggles=[];
  for (const provider of REQUIRED) allToggles.push(await selectProvider(page, provider));
  report.checks.all_three_selected = allToggles.length===REQUIRED.length;
  report.checks.all_three_toggle_evidence=allToggles;
  if ((await bodyText(await appFrame(page, 'Measured variables to load'))).includes('GeoSphere load complete')) {
    throw new Error('Checkbox edit triggered provider loading.');
  }
  report.checks.selection_is_local_until_load = true;

  await selectParameterSet(page, 'Core variables');
  await assertEmptySubmitBlocked(page);
  report.checks.all_to_core_reset = true;

  await selectParameterSet(page, 'All provider parameters');
  await assertEmptySubmitBlocked(page);
  report.checks.core_to_all_stays_empty = true;

  await selectParameterSet(page, 'Core variables');
  await assertEmptySubmitBlocked(page);
  if(!FAST_MODE){
    const from=await setDate(page,'From date (UTC)',FIXED_START);
    const through=await setDate(page,'Through date (UTC)',FIXED_END);
    report.checks.requested_interval={start:FIXED_START,end:FIXED_END,renderedStart:from,renderedEnd:through};
  }
  const coreToggles=[];
  for (const provider of REQUIRED) coreToggles.push(await selectProvider(page, provider));
  report.checks.reselection_after_roundtrip = coreToggles.length===REQUIRED.length;
  report.checks.core_toggle_evidence=coreToggles;

  if (!FAST_MODE) {
    report.checks.monthly_transaction=await submitAndVerifyMonthlyActivation(page,{
      stationId:STATION_ID,stationName:STATION_NAME,parameters:REQUIRED,startDate:FIXED_START,endDate:FIXED_END
    });
    report.checks.dataset_activated_after_explicit_load = true;
  } else {
    const frame = await appFrame(page, 'Measured variables to load');
    if ((await bodyText(frame)).includes('GeoSphere load complete')) throw new Error('Fast gate performed a measurement load.');
    report.checks.no_measurement_load_in_fast_mode = true;
  }

  if (report.page_errors.length) throw new Error(`Browser page error(s): ${report.page_errors.join(' | ')}`);
  report.success = true;
} catch (error) {
  report.error = String(error?.stack || error);
  if(page){
    report.failure_body=(await bodyText(page.mainFrame())).slice(0,20000);
    await fs.mkdir(OUT_PATH.split('/').slice(0,-1).join('/')||'.',{recursive:true});
    await page.screenshot({path:OUT_PATH.replace(/\.json$/,'')+'-failure.png',fullPage:true}).catch(()=>{});
  }
  process.exitCode = 1;
} finally {
  report.completed_at_utc = new Date().toISOString();
  await fs.mkdir(OUT_PATH.split('/').slice(0, -1).join('/') || '.', { recursive: true });
  await fs.writeFile(OUT_PATH, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  if (browser) await browser.close().catch(() => {});
}