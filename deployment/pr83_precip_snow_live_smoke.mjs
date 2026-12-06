import assert from 'node:assert/strict';
import { clickGroupedNavigation } from './r219_navigation.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { chromium } from 'playwright-core';

const TARGET_URL = process.env.TARGET_URL || 'http://127.0.0.1:8501/';
const FIXTURE_PATH = process.env.GEOSPHERE_SMOKE_FIXTURE || 'artifacts/geosphere-precip-snow-smoke/provider-fixture.json';
const OUT_DIR = process.env.AUDIT_OUTPUT_DIR || 'artifacts/geosphere-precip-snow-smoke';
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const fixture = JSON.parse(await fs.readFile(FIXTURE_PATH, 'utf8'));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

await fs.mkdir(OUT_DIR, { recursive: true });

async function bodyText(frame) {
  try { return await frame.locator('body').innerText({ timeout: 2_000 }); }
  catch { return ''; }
}

async function appFrame(page, needle = 'Climate Analyzer', timeoutMs = 90_000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    for (const frame of page.frames()) {
      if ((await bodyText(frame)).includes(needle)) return frame;
    }
    await sleep(300);
  }
  throw new Error(`Timed out waiting for app text: ${needle}`);
}

async function chooseAndWait(page, name, expectedText, timeoutMs = 45_000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    let frame;
    try { frame = await appFrame(page, 'Climate Analyzer', 8_000); }
    catch { await sleep(350); continue; }
    const candidates = [
      frame.locator('label').filter({ hasText: name }).last(),
      frame.getByText(name, { exact: true }).last(),
      frame.getByRole('radio', { name, exact: true }).last(),
    ];
    for (const candidate of candidates) {
      if (!(await candidate.count().catch(() => 0))) continue;
      try { await candidate.click({ force: true, timeout: 5_000 }); }
      catch { continue; }
      try { return await appFrame(page, expectedText, 8_000); }
      catch { /* rerun in flight */ }
    }
    await sleep(400);
  }
  throw new Error(`Timed out selecting ${name}.`);
}

async function labelledInput(frame, label, timeoutMs = 60_000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    const labelled = frame.getByLabel(label, { exact: true }).first();
    if (await labelled.count().catch(() => 0) && await labelled.isVisible().catch(() => false)) return labelled;
    const aria = frame.locator(`input[aria-label="${label}"]`).first();
    if (await aria.count().catch(() => 0) && await aria.isVisible().catch(() => false)) return aria;
    const labels = frame.locator('label').filter({ hasText: label });
    const count = await labels.count().catch(() => 0);
    for (let i = 0; i < count; i += 1) {
      const input = labels.nth(i).locator('input').first();
      if (await input.count().catch(() => 0) && await input.isVisible().catch(() => false)) return input;
    }
    await sleep(250);
  }
  throw new Error(`Timed out waiting for visible input: ${label}`);
}

const stationId=String(fixture.station_id);
const prefix='r235_at_'+stationId+'_klima-v2-10min';
const variableKey=prefix+'_variables';
async function quiet(frame){
  let stable=0;const until=Date.now()+60000;
  while(Date.now()<until){
    const exceptions=frame.getByTestId('stException').filter({visible:true});
    assert.equal(await exceptions.count(),0,'Application exception: '+(await exceptions.allTextContents()).join(' '));
    if(!await frame.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count()){
      if(++stable>=5)return;
    }else stable=0;
    await sleep(200);
  }
  throw Error('Application rerun did not settle');
}
async function chooseNative(frame,key,value){
  const host=frame.locator('.st-key-'+key+'__i18n_en').filter({visible:true});
  await host.waitFor({state:'visible',timeout:60000});
  const option=frame.getByRole('option',{name:value,exact:true}).filter({visible:true});
  const combo=host.getByRole('combobox').filter({visible:true});
  const button=host.locator('button[aria-haspopup="listbox"]').filter({visible:true});
  const committed=async()=>await host.getByText(value,{exact:true}).filter({visible:true}).count()===1||
    await combo.inputValue().catch(()=>null)===value;
  if(await committed())return;
  for(const action of [
    async()=>{if(await button.count()===1&&await button.getAttribute('aria-expanded')!=='true')await button.click({timeout:5000});},
    async()=>{await combo.focus();await combo.press('ArrowDown');},
    async()=>{await combo.click({timeout:5000});},
    async()=>{const legacy=host.locator('[data-baseweb="select"]').filter({visible:true});if(await legacy.count()===1)await legacy.click({timeout:5000});}
  ]){
    if(await option.count()===1)break;
    try{await action();await option.waitFor({state:'visible',timeout:3500});}catch{}
  }
  assert.equal(await option.count(),1,'Native choice is not unique: '+value);
  await option.click();await quiet(frame);
  assert.ok(await committed(),'Native choice not committed: '+value);
}
async function selectStationByName(page,frame,stationName,stationId){
  // Resolve the shared measured catalogue, not the retired GeoSphere-only list.
  await chooseNative(frame,'_r233_measured_countries','AUT');
  await chooseNative(frame,'_r233_measured_datasets','GeoSphere Austria');
  const identity=frame.locator('.st-key-_r235_station_identity').filter({visible:true});
  const expected='geosphere:'+stationId;
  const deadline=Date.now()+120000;let clicked=false;
  while(Date.now()<deadline){
    if(clicked&&await identity.count()===1&&(await identity.innerText()).trim()===expected)break;
    try{
      const picker=frame.frameLocator('iframe[title*="geographic_autocomplete"]');
      const host=picker.locator('main[data-namespace="geosphere"][data-ready="true"]');
      const input=host.locator('#query');
      await input.waitFor({state:'visible',timeout:8000});
      if(await input.inputValue()!==stationId)await input.fill(stationId);
      else await input.click();
      await picker.locator('main[data-query="'+stationId+'"]').waitFor({state:'visible',timeout:8000});
      const result=host.locator('#results button[data-kind="station"][data-provider-id="'+stationId+'"][data-exact="true"]').filter({hasText:'GeoSphere Austria'});
      await result.waitFor({state:'visible',timeout:8000});
      assert.equal(await result.count(),1,'Exact provider station not unique');
      await result.click();clicked=true;await quiet(frame);
    }catch(error){if(!/timeout|detached|strict mode violation/i.test(String(error)))throw error;}
  }
  assert.ok(clicked,'Provider station was not explicitly selected');
  await identity.waitFor({state:'visible',timeout:60000});
  assert.equal((await identity.innerText()).trim(),expected);
  await frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+stationId,{exact:true}).waitFor({state:'visible',timeout:60000});
  await frame.getByRole('heading',{name:stationName,exact:true}).filter({visible:true}).first().waitFor({state:'visible',timeout:60000});
  await chooseNative(frame,'r235_at_'+stationId+'_resolution','10 min');
  await frame.locator('.st-key-_r235_at_resource').getByText('klima-v2-10min',{exact:true}).waitFor({state:'visible',timeout:60000});
  await frame.locator('.st-key-'+variableKey+'__i18n_en').filter({visible:true}).waitFor({state:'visible',timeout:60000});
  return {frame,metadata:{ID:stationId,Station:stationName,provider:'geosphere',collection:'klima-v2-10min'}};
}

function dateValueMatches(value, iso) {
  const [year, month, day] = iso.split('-').map(Number);
  const parts = String(value).split(/\D+/).filter(Boolean).map(Number);
  return parts.length===3&&((parts[0]===year&&parts[1]===month&&parts[2]===day)||
    (parts[2]===year&&parts[0]===month&&parts[1]===day));
}

async function dateControl(frame, label, timeoutMs = 60_000) {
  const suffix=label==='From date (UTC)'?'_from':'_through';
  frame=frame.locator('.st-key-'+prefix+suffix+'__i18n_en').filter({visible:true});
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    const labelled = frame.getByLabel(label, { exact: true }).first();
    if (await labelled.count().catch(() => 0) && await labelled.isVisible().catch(() => false)) {
      const tag = await labelled.evaluate((node) => node.tagName.toLowerCase()).catch(() => '');
      const role = await labelled.getAttribute('role').catch(() => null);
      if (['input', 'textarea', 'select'].includes(tag)) return { kind: 'input', locator: labelled };
      if (role === 'group' && await labelled.locator('[role="spinbutton"]').count().catch(() => 0) >= 3) return { kind: 'segmented', locator: labelled };
    }
    const aria = frame.locator(`input[aria-label="${label}"]`).first();
    if (await aria.count().catch(() => 0) && await aria.isVisible().catch(() => false)) return { kind: 'input', locator: aria };
    await sleep(250);
  }
  throw new Error(`Timed out waiting for date control: ${label}`);
}

async function segmentedDateValue(group) {
  const segments = group.locator('[role="spinbutton"]');
  const values = {};
  for (let index = 0; index < await segments.count(); index += 1) {
    const segment = segments.nth(index);
    const label = String(await segment.getAttribute('aria-label').catch(() => '')).toLowerCase();
    const value = Number(await segment.getAttribute('aria-valuenow').catch(() => NaN));
    if (!Number.isFinite(value)) continue;
    if (label.includes('year')) values.year = value;
    else if (label.includes('month')) values.month = value;
    else if (label.includes('day')) values.day = value;
  }
  if ([values.year, values.month, values.day].every(Number.isFinite)) return `${values.year}-${String(values.month).padStart(2, '0')}-${String(values.day).padStart(2, '0')}`;
  return (await group.innerText().catch(() => '')).trim();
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
    await segment.click({ timeout: 10_000 });
    const editable = await segment.getAttribute('contenteditable').catch(() => null);
    if (editable === 'true') await segment.fill(String(desired[part]), { timeout: 10_000 });
    else {
      await segment.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A').catch(() => {});
      await segment.press('Backspace').catch(() => {});
      await frame.page().keyboard.type(String(desired[part]), { delay: 50 });
    }
    await sleep(160);
  }
  await frame.page().keyboard.press('Tab').catch(() => {});
}

async function setDateInput(page, label, iso) {
  let lastValue = null;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const frame = await appFrame(page, 'Measured variables', 20_000);
    const control = await dateControl(frame, label);
    if (control.kind === 'input') {
      const candidate = attempt === 0 ? iso.replaceAll('-', '/') : iso;
      await control.locator.click({ timeout: 10_000 });
      await control.locator.fill(candidate, { timeout: 10_000 });
      await control.locator.press('Enter').catch(() => {});
      await control.locator.press('Tab').catch(() => {});
    } else await setSegmentedDate(frame, control.locator, iso);
    await sleep(1_000);
    const refreshedFrame = await appFrame(page, 'Measured variables', 20_000);
    const refreshed = await dateControl(refreshedFrame, label);
    lastValue = refreshed.kind === 'input' ? await refreshed.locator.inputValue().catch(() => null) : await segmentedDateValue(refreshed.locator);
    if (dateValueMatches(lastValue, iso)) return lastValue;
  }
  throw new Error(`Date input ${label} did not accept ${iso}; observed ${lastValue}.`);
}

async function selectLoadProvider(page,code){
  const frame=await appFrame(page,'Measured variables',60000);
  const table=frame.locator('.st-key-'+variableKey+'__i18n_en').filter({visible:true});
  const search=table.locator('.st-key-'+prefix+'_var_search input');
  await search.waitFor({state:'visible',timeout:60000});
  await search.fill(code);await search.press('Enter');await quiet(frame);
  const token=Buffer.from(code,'utf8').toString('hex');
  const row=table.locator('.st-key-'+prefix+'_row_'+token);
  await row.waitFor({state:'visible',timeout:60000});
  assert.equal(await row.count(),1,'Native variable not unique: '+code);
  const widget=row.locator('.st-key-'+prefix+'_v_'+token);
  const input=widget.locator('input[type=checkbox]');
  assert.equal(await input.count(),1);
  assert.equal(await input.isDisabled(),false,'Required native field unavailable: '+code);
  if(!await input.isChecked())await widget.locator('label').click();
  await quiet(frame);
  assert.equal(await input.isChecked(),true,'Required field not selected: '+code);
  const receipt=frame.locator('.st-key-'+prefix+'_table_receipt').filter({visible:true});
  if(await receipt.count()===1){
    const payload=JSON.parse((await receipt.innerText()).trim());
    assert.ok(payload.selected.includes(code));assert.deepEqual(payload.flags,[]);
  }
  return {code,load:true,nativeRow:token};
}
async function currentDate(frame,label){
  const c=await dateControl(frame,label);
  return c.kind==='input'?await c.locator.inputValue():await segmentedDateValue(c.locator);
}
async function chartProof(page,titlePattern){
  const frame=await appFrame(page,'Precipitation and snow',60000);
  await quiet(frame);
  const deadline=Date.now()+60000;let snapshot=[];
  while(Date.now()<deadline){
    snapshot=await frame.locator('[data-testid="stPlotlyChart"] .js-plotly-plot').evaluateAll(graphs=>graphs
      .filter(g=>g.getBoundingClientRect().width>0&&g.getBoundingClientRect().height>0)
      .map(g=>({title:String(g._fullLayout?.title?.text||'').replace(/<[^>]+>/g,'').trim(),
        traces:(g._fullData||[]).map(t=>({type:t.type,count:t.y?.length||0,finite:Array.from(t.y||[]).filter(v=>typeof v==='number'&&Number.isFinite(v)).length})),
        unit:g._fullLayout?.yaxis?.title?.text})));
    const hits=snapshot.filter(g=>titlePattern.test(g.title)&&g.traces.some(t=>t.finite>0));
    if(hits.length===1)return hits[0];
    await sleep(300);
  }
  throw Error('Missing qualified chart '+titlePattern+': '+JSON.stringify(snapshot));
}

async function visibleOption(page, frame, text) {
  for (const options of [frame.getByRole('option'), page.getByRole('option'), frame.locator('[data-baseweb="menu"] li'), page.locator('[data-baseweb="menu"] li')]) {
    const count = await options.count().catch(() => 0);
    for (let index = 0; index < count; index += 1) {
      const option = options.nth(index);
      if (!await option.isVisible().catch(() => false)) continue;
      if ((await option.innerText().catch(() => '')).trim() === text) return option;
    }
  }
  return null;
}

async function visibleOptionTexts(page, frame) {
  const values = [];
  for (const options of [frame.getByRole('option'), page.getByRole('option'), frame.locator('[data-baseweb="menu"] li'), page.locator('[data-baseweb="menu"] li')]) {
    const count = await options.count().catch(() => 0);
    for (let index = 0; index < count; index += 1) {
      const option = options.nth(index);
      if (!await option.isVisible().catch(() => false)) continue;
      const text = (await option.innerText().catch(() => '')).trim();
      if (text && !values.includes(text)) values.push(text);
    }
  }
  return values;
}

async function sidebarNavigation(page,name) {
  const started=performance.now();
  let lastError=null;
  while(performance.now()-started<120000) {
    const frame=await appFrame(page,'Climate Analyzer',10000);
    try {
      const contract=await clickGroupedNavigation(frame,name);
      report.navigation_contract=contract;
      if(process.env.R219_ALLOW_LEGACY_NAV!=='1'&&contract!=='r220-icon-tree')
        throw new Error('Candidate did not expose R2.19 navigation');
      await sleep(500);
      return;
    } catch(error) { lastError=error; await sleep(400); }
  }
  throw new Error(`Sidebar navigation item not found: ${name}; last error: ${lastError}`);
}

async function analysisCombo(frame, timeoutMs = 30_000) {
  const started = performance.now();
  while (performance.now() - started < timeoutMs) {
    const host=frame.locator('.st-key-precipitation_analysis').filter({visible:true});
    const byLabel = host.getByLabel('Analysis type', { exact: true }).first();
    if (await byLabel.count().catch(() => 0) && await byLabel.isVisible().catch(() => false)) return byLabel;
    const control = host.getByRole('combobox', { name: 'Analysis type' }).first();
    if (await control.count().catch(() => 0) && await control.isVisible().catch(() => false)) return control;
    await sleep(250);
  }
  throw new Error('Timed out waiting for visible Analysis type selectbox.');
}

async function analysisOptions(page, expected, timeoutMs = 20_000) {
  const started = performance.now();
  let lastValues = [];
  while (performance.now() - started < timeoutMs) {
    let frame; let control;
    try {
      frame = await appFrame(page, 'Precipitation and snow', 10_000);
      control = await analysisCombo(frame, 5_000);
    } catch {
      await sleep(300);
      continue;
    }
    let values = await visibleOptionTexts(page, frame);
    if (!values.length) {
      const expanded = await control.getAttribute('aria-expanded').catch(() => null);
      if (expanded !== 'true') {
        await control.press('ArrowDown').catch(()=>{});
        if(await control.getAttribute('aria-expanded')!=='true')await control.click({ timeout: 10_000 }).catch(() => {});
      }
      await sleep(350);
      values = await visibleOptionTexts(page, frame);
    }
    if (values.length) lastValues = [...new Set([...lastValues, ...values])];
    if (expected.every((value) => lastValues.includes(value))) {
      await page.keyboard.press('Escape').catch(() => {});
      return lastValues;
    }
    // Streamlit/BaseWeb virtualizes long dropdowns. ArrowDown scrolls the
    // active option into view without selecting it; gather each visible page.
    await control.press('ArrowDown').catch(() => {});
    await sleep(150);
  }
  await page.keyboard.press('Escape').catch(() => {});
  return lastValues;
}

async function selectAnalysis(page, name) {
  const started = performance.now();
  while (performance.now() - started < 30_000) {
    let frame; let control;
    try {
      frame = await appFrame(page, 'Precipitation and snow', 10_000);
      control = await analysisCombo(frame, 5_000);
    } catch {
      await sleep(300);
      continue;
    }
    let option = await visibleOption(page, frame, name);
    if (!option) {
      const expanded = await control.getAttribute('aria-expanded').catch(() => null);
      if (expanded !== 'true') {
        await control.press('ArrowDown').catch(()=>{});
        if(await control.getAttribute('aria-expanded')!=='true')await control.click({ timeout: 10_000 }).catch(() => {});
      }
      await sleep(250);
      option = await visibleOption(page, frame, name);
    }
    if (option) {
      await option.click({ timeout: 10_000 });
      await quiet(frame);
      const current=await analysisCombo(frame);
      assert.equal(await current.inputValue().catch(()=>name),name,'Analysis choice not committed');
      return;
    }
    await control.press('ArrowDown').catch(() => {});
    await sleep(150);
  }
  throw new Error(`Analysis option not found: ${name}`);
}

async function openPrecipitationPage(page) {
  await sidebarNavigation(page, 'Climate — Precipitation & snow');
  let frame;

  const started = performance.now();
  while (performance.now() - started < 90_000) {
    try {
      frame = await appFrame(page, 'Precipitation and snow', 10_000);
      const heading=frame.getByRole('heading',{name:'Precipitation and snow',exact:true}).first();
      if (!(await heading.isVisible().catch(()=>false))) throw new Error('Waiting for precipitation heading');
      await analysisCombo(frame, 5_000);
      return frame;
    } catch { /* Streamlit rerun still showing previous main content */ }
    await sleep(300);
  }
  throw new Error('Precipitation & snow navigation did not settle on a page with Analysis type.');
}

const report = { schema: 'climate-analyzer-r243q-precip-snow-live-smoke-v4', target_url: TARGET_URL, fixture, started_at_utc: new Date().toISOString(), checks: {}, page_errors: [], console_errors: [], http_errors: [], success: false, error: null };
let browser; let page;
try {
  if (!fixture.success) throw new Error(`Provider fixture failed: ${fixture.error ?? 'unknown'}`);
  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US' });
  page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });
  page.on('response', (response) => { if (response.status() >= 400) report.http_errors.push({ status: response.status(), url: response.url() }); });
  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  let frame = await chooseAndWait(page, 'Measured Climate', 'Find measured climate data');
  const station = await selectStationByName(page, frame, fixture.station_name, stationId); frame = station.frame; report.checks.station = station.metadata;
  report.checks.resource='klima-v2-10min';
  assert.equal(await frame.locator('.st-key-geosphere_resource_id').filter({visible:true}).count(),0,'Retired provider selector is visible');
  await setDateInput(page, 'From date (UTC)', fixture.ui_start_date);
  await setDateInput(page, 'Through date (UTC)', fixture.ui_end_date);
  frame=await appFrame(page,'Measured variables');
  const fromValue=await currentDate(frame,'From date (UTC)');
  const throughValue=await currentDate(frame,'Through date (UTC)');
  assert.ok(dateValueMatches(fromValue,fixture.ui_start_date));
  assert.ok(dateValueMatches(throughValue,fixture.ui_end_date));
  report.checks.date_interval = { requested_start: fixture.ui_start_date, requested_end: fixture.ui_end_date, rendered_start: fromValue, rendered_end: throughValue };
  const selected = {};
  await frame.locator('.st-key-'+prefix+'_clear_vars button').click();
  await quiet(frame);
  for(const code of fixture.required_provider_parameters)selected[code]=await selectLoadProvider(page,code);
  // Revisit each exact native row to prove the selection survived reruns.
  for(const code of fixture.required_provider_parameters)await selectLoadProvider(page,code);
  report.checks.selected_provider_parameters = selected;
  frame = await appFrame(page, 'Measured variables', 30_000);
  const receipt=frame.locator('.st-key-_r235a_request_receipt').filter({visible:true});
  if(await receipt.count()===1){
    const request=JSON.parse((await receipt.innerText()).trim());
    assert.equal(request.prefix,prefix);assert.equal(request.from,fixture.ui_start_date);assert.equal(request.through,fixture.ui_end_date);
    assert.deepEqual([...request.variables].sort(),[...fixture.required_provider_parameters].sort());
  }
  const loadButton=frame.locator('.st-key-'+prefix+'_load button').filter({visible:true});
  await loadButton.waitFor({state:'visible',timeout:60000});
  assert.equal((await loadButton.innerText()).trim(),'Load measured climate data');
  await loadButton.click({timeout:15000});
  await quiet(frame);
  // Prove the provider-backed data were committed, not merely a previous
  // precipitation view. Inspect the ordinary native download on Data Quality.
  await sidebarNavigation(page,'Data — Quality & metadata');
  frame=await appFrame(page,'Download native CSV',60000);
  const download=frame.getByRole('button',{name:'Download native CSV',exact:true}).filter({visible:true});
  const pending=page.waitForEvent('download',{timeout:120000});await download.click();
  const raw=await pending;
  assert.equal(raw.suggestedFilename(),'geosphere_klima-v2-10min_'+stationId+'.csv');
  const rawPath=path.join(OUT_DIR,'native-rr-rrm-sh.csv');await raw.saveAs(rawPath);
  const lines=(await fs.readFile(rawPath,'utf8')).replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  const header=lines.shift().split(',');
  for(const column of fixture.required_canonical_variables){
    const pos=header.indexOf(column);
    assert.ok(pos>=0,'Missing canonical source field: '+column);
    const valid=lines.map(l=>l.split(',')[pos]).filter(x=>x!==undefined&&x.trim()!==''&&Number.isFinite(Number(x))).length;
    assert.ok(valid>0,'No valid provider values in '+column);
    report.checks['native_'+column]={valid};
  }
  report.checks.native_csv={file:raw.suggestedFilename(),records:lines.length};
  frame = await openPrecipitationPage(page); report.checks.precipitation_page_opened = true;
  const expectedOptions = ['Precipitation totals','Annual precipitation indices','Precipitation variable explorer','Precipitation-record occurrence','Measured precipitation duration','Snow-cover duration','Snow-season indices'];
  if (fixture.hourly_snow_available) expectedOptions.push('Snow depth explorer');
  const options = await analysisOptions(page, expectedOptions); report.checks.analysis_options = options;
  const missing = expectedOptions.filter((value) => !options.includes(value)); if (missing.length) throw new Error(`Missing precipitation/snow analysis option(s): ${missing.join(', ')}`);
  assert.ok(!options.includes('Liquid precipitation explorer'),'Retired duplicate mode admitted');
  const scenarios=[
    ['Annual precipitation indices','Wet day ≥ 1 mm/day',/^Annual precipitation \[mm\]$/,'annual_precipitation_indices'],
    ['Measured precipitation duration','valid source-duration records',/^Measured precipitation duration.*total$/i,'measured_precipitation_duration'],
    ['Precipitation-record occurrence','recorded source intervals reach',/^Precipitation-record occurrence ≥/,'native_precipitation_occurrence'],
    ['Snow-cover duration','Native snow observations use 10-minute intervals',/^Snow-cover duration$/,'native_snow_cover_duration'],
    ['Snow-season indices','July–June analysis year',/^Snow-cover days \[d\]$/,'snow_season_indices']
  ];
  for(const [mode,description,title,key] of scenarios){
    await selectAnalysis(page,mode);await appFrame(page,description,60000);
    report.checks[key]=await chartProof(page,title);
  }
  if (report.page_errors.length) throw new Error(`Browser page error(s): ${report.page_errors.join(' | ')}`);
  await page.screenshot({ path: path.join(OUT_DIR, 'precipitation-snow-final.png'), fullPage: true }); report.success = true;
} catch (error) {
  report.error = String(error?.stack || error); if (page) await page.screenshot({ path: path.join(OUT_DIR, 'precipitation-snow-failure.png'), fullPage: true }).catch(() => {}); process.exitCode = 1;
} finally {
  report.completed_at_utc = new Date().toISOString(); await fs.writeFile(path.join(OUT_DIR, 'pr83-precip-snow-live-smoke.json'), JSON.stringify(report, null, 2)); console.log(JSON.stringify(report, null, 2)); if (browser) await browser.close().catch(() => {});
}
