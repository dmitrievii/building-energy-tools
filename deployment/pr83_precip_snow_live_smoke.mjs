import {openRequest,prepareSelection,activateRequest} from './r248_native_geosphere_browser.mjs';
import {selectNativeMultiselect,closeNativePopup} from './r248_native_controls.mjs';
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

// No page-wide caption is used to synchronize source or analysis controls.

// Locate the actual canonical widget, including when the app is embedded in
// the Streamlit Cloud iframe. Text captions are not readiness signals.
async function widgetFrame(page,selector,timeoutMs=60000){
  const deadline=Date.now()+timeoutMs;
  let diagnostic=[];
  while(Date.now()<deadline){
    const hits=[];
    diagnostic=[];
    for(const frame of page.frames()){
      try{
        const nodes=frame.locator(selector).filter({visible:true});
        const count=await nodes.count();
        diagnostic.push({url:frame.url(),count});
        if(count===1)hits.push(frame);
        const errors=frame.getByTestId('stException').filter({visible:true});
        if(await errors.count())throw Error('Application exception: '+(await errors.allTextContents()).join(' '));
      }catch(e){if(!/detached|execution context was destroyed/i.test(String(e)))throw e;}
    }
    if(hits.length===1){await quiet(hits[0]);if(await hits[0].locator(selector).filter({visible:true}).count()===1)return hits[0];}
    await sleep(200);
  }
  throw Error('Canonical widget not uniquely ready: '+selector+' '+JSON.stringify(diagnostic));
}

const stationId=String(fixture.station_id);
const prefix='r235_at_'+stationId+'_klima-v2-10min';
const variableKey=prefix+'_variables';
const tableSelector='.st-key-'+variableKey+'__i18n_en';
const analysisSelector='.st-key-precipitation_analysis';
const navSelector='section[data-testid="stSidebar"] .st-key-_r219_nav_Climate_source_button';
const tableFrame=page=>widgetFrame(page,tableSelector);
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
  if(key==='_r233_measured_countries'||key==='_r233_measured_datasets'){
    await selectNativeMultiselect(frame,key,'en',value);
    await quiet(frame);await closeNativePopup(frame);return;
  }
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
  // Station identity is asserted above against the exact provider ID.
  // The compact metadata table replaces the former ID caption and name heading.
  const receipt=frame.locator('.st-key-_r231_geosphere_station_metadata').filter({visible:true});
  await receipt.locator('[data-testid="stDataFrame"]').waitFor({state:'visible',timeout:60000});
  await chooseNative(frame,'r235_at_'+stationId+'_resolution','10 min');
  // The exact station + collection-qualified table key proves resource
  // selection without requiring a technical caption in the public UI.
  await frame.locator('.st-key-'+variableKey+'__i18n_en').filter({visible:true}).waitFor({state:'visible',timeout:60000});
  return {frame,metadata:{ID:stationId,Station:stationName,provider:'geosphere',collection:'klima-v2-10min'}};
}

function dateValueMatches(value, iso) {
  const [year, month, day] = iso.split('-').map(Number);
  const parts = String(value).split(/\D+/).filter(Boolean).map(Number);
  return parts.length===3&&((parts[0]===year&&parts[1]===month&&parts[2]===day)||
    (parts[2]===year&&parts[0]===month&&parts[1]===day));
}

async function dateControl(frame,label,timeoutMs=60000){
  const suffix=label==='From date (UTC)'?'_from':'_through';
  const base='.st-key-'+prefix+suffix;
  const host=frame.locator(base+'__i18n_en,'+base).filter({visible:true});
  await host.waitFor({state:'visible',timeout:timeoutMs});
  assert.equal(await host.count(),1,'Expected one canonical date widget '+suffix);
  const deadline=Date.now()+timeoutMs;
  while(Date.now()<deadline){
    // React Aria segmented dates and older native text inputs have
    // different DOM shapes; identify the live field by widget identity.
    const groups=host.locator('[role="group"]').filter({has:host.locator('[role="spinbutton"]')}).filter({visible:true});
    for(let i=0;i<await groups.count();i++){
      const group=groups.nth(i);
      if(await group.locator('[role="spinbutton"]').count()===3)return {kind:'segmented',locator:group};
    }
    const spin=host.locator('[role="spinbutton"]').filter({visible:true});
    if(await spin.count()===3)return {kind:'segmented',locator:host};
    const input=host.locator('input:not([type="hidden"])').filter({visible:true});
    if(await input.count()===1)return {kind:'input',locator:input};
    await sleep(200);
  }
  throw Error('Canonical date control not found: '+suffix+' '+await host.evaluate(el=>el.outerHTML.slice(0,7000)));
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
    const frame = await tableFrame(page);
    const control = await dateControl(frame, label);
    if (control.kind === 'input') {
      const candidate = attempt === 0 ? iso.replaceAll('-', '/') : iso;
      await control.locator.click({ timeout: 10_000 });
      await control.locator.fill(candidate, { timeout: 10_000 });
      await control.locator.press('Enter').catch(() => {});
      await control.locator.press('Tab').catch(() => {});
    } else await setSegmentedDate(frame, control.locator, iso);
    await quiet(frame);
    const refreshedFrame=await tableFrame(page);
    const refreshed = await dateControl(refreshedFrame, label);
    lastValue = refreshed.kind === 'input' ? await refreshed.locator.inputValue().catch(() => null) : await segmentedDateValue(refreshed.locator);
    if (dateValueMatches(lastValue, iso)) return lastValue;
  }
  throw new Error(`Date input ${label} did not accept ${iso}; observed ${lastValue}.`);
}

async function selectLoadProvider(page,code){
  const frame=await tableFrame(page);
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
  if(TARGET_URL.startsWith('http://127.0.0.1:'))await receipt.waitFor({state:'visible',timeout:60000});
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
  const frame=await widgetFrame(page,analysisSelector);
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
    const frame=await widgetFrame(page,navSelector,10000);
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

async function analysisCombo(frame,timeoutMs=30000){
  const host=frame.locator(analysisSelector).filter({visible:true});
  await host.waitFor({state:'visible',timeout:timeoutMs});
  assert.equal(await host.count(),1,'Multiple canonical analysis controls');
  const control=host.getByRole('combobox').filter({visible:true});
  await control.waitFor({state:'visible',timeout:timeoutMs});
  assert.equal(await control.count(),1);
  return control;
}
async function analysisSelected(frame,value){
  return frame.locator(analysisSelector).filter({visible:true}).evaluate((el,v)=>{
    const controls=[...el.querySelectorAll('button[aria-haspopup="listbox"],[role="combobox"],[data-baseweb="select"]')];
    return controls.some(c=>c.getAttribute('aria-expanded')!=='true'&&
      (String(c.value??'').trim()===v||[...c.querySelectorAll('*')].some(n=>n.childElementCount===0&&n.textContent.trim()===v)||c.textContent.trim()===v));
  },value).catch(()=>false);
}
async function openAnalysis(frame){
  const control=await analysisCombo(frame);
  const host=frame.locator(analysisSelector).filter({visible:true});
  const button=host.locator('button[aria-haspopup="listbox"]').filter({visible:true});
  if(await visibleOptionTexts(frame.page(),frame).then(x=>x.length))return control;
  const actions=[
    async()=>{if(await button.count()===1&&await button.getAttribute('aria-expanded')!=='true')await button.click({timeout:4000});},
    async()=>{await control.focus();await control.press('ArrowDown');},
    async()=>{await control.click({timeout:4000});}
  ];
  for(const action of actions){
    try{await action();}catch(e){if(!/timeout|detached/i.test(String(e)))throw e;}
    for(let i=0;i<10;i++){if((await visibleOptionTexts(frame.page(),frame)).length)return control;await sleep(150);}
  }
  throw Error('Canonical analysis popup did not open');
}
async function analysisOptions(page,expected,timeoutMs=30000){
  const frame=await widgetFrame(page,analysisSelector);
  const control=await openAnalysis(frame);
  const values=new Set(),deadline=Date.now()+timeoutMs;
  let stable=0;
  while(Date.now()<deadline){
    const previous=values.size;
    for(const value of await visibleOptionTexts(page,frame))values.add(value);
    stable=values.size===previous?stable+1:0;
    if(stable>=8&&expected.every(v=>values.has(v)))break;
    await control.press('ArrowDown').catch(()=>{});await sleep(150);
  }
  await page.keyboard.press('Escape');await quiet(frame);
  return [...values];
}
async function selectAnalysis(page,name){
  const frame=await widgetFrame(page,analysisSelector);
  if(await analysisSelected(frame,name))return;
  const control=await openAnalysis(frame);
  const deadline=Date.now()+30000;
  while(Date.now()<deadline){
    const option=await visibleOption(page,frame,name);
    if(option){
      await option.click({timeout:10000});await quiet(frame);
      const refreshed=await widgetFrame(page,analysisSelector);
      assert.ok(await analysisSelected(refreshed,name),'Analysis choice not committed: '+name);
      return;
    }
    await control.press('ArrowDown').catch(()=>{});await sleep(150);
  }
  throw Error('Analysis option not found: '+name);
}

async function openPrecipitationPage(page) {
  await sidebarNavigation(page, 'Climate — Precipitation & snow');
  let frame;

  const started = performance.now();
  while (performance.now() - started < 90_000) {
    try {
      frame = await widgetFrame(page,analysisSelector,10000);
      const heading=frame.getByRole('heading',{name:'Precipitation and snow',exact:true}).first();
      if (!(await heading.isVisible().catch(()=>false))) throw new Error('Waiting for precipitation heading');
      await analysisCombo(frame, 5_000);
      return frame;
    } catch { /* Streamlit rerun still showing previous main content */ }
    await sleep(300);
  }
  throw new Error('Precipitation & snow navigation did not settle on a page with Analysis type.');
}

const report = { schema: 'climate-analyzer-r243q-precip-snow-live-smoke-v6', target_url: TARGET_URL, fixture, started_at_utc: new Date().toISOString(), checks: {}, page_errors: [], console_errors: [], http_errors: [], success: false, error: null };
let browser; let page;
try {
  if (!fixture.success) throw new Error(`Provider fixture failed: ${fixture.error ?? 'unknown'}`);
  browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'en-US',acceptDownloads:true });
  page = await context.newPage();
  page.on('pageerror', (error) => report.page_errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') report.console_errors.push(message.text()); });
  page.on('response', (response) => { if (response.status() >= 400) report.http_errors.push({ status: response.status(), url: response.url() }); });
  await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  let frame;
  if(TARGET_URL.startsWith('http://127.0.0.1:')||TARGET_URL.startsWith('http://localhost:')){
    const native=await openRequest(page,stationId,'klima-v2-10min','10 min');
    assert.equal(native,prefix);
    await page.getByRole('heading',{name:fixture.station_name,exact:true}).filter({visible:true}).first().waitFor({state:'visible',timeout:60000});
    report.checks.station={ID:stationId,Station:fixture.station_name,provider:'geosphere',collection:'klima-v2-10min'};
    report.checks.resource='klima-v2-10min';
    assert.equal(await page.locator('.st-key-geosphere_resource_id').filter({visible:true}).count(),0,'Retired provider selector is visible');
    report.checks.selected_provider_parameters=await prepareSelection(page,prefix,fixture.required_provider_parameters);
    report.checks.native_transaction=await activateRequest(page,prefix,stationId,fixture.required_provider_parameters,fixture.ui_start_date,fixture.ui_end_date,'klima-v2-10min','10min');
    const request=report.checks.native_transaction.request;
    report.checks.date_interval={requested_start:fixture.ui_start_date,requested_end:fixture.ui_end_date,rendered_start:request.from,rendered_end:request.through};
  }else{
    // Public deployment does not expose qualification-only receipts.
    // Keep the actual native-control and exact CSV checks on that surface.
    frame=await widgetFrame(page,navSelector,120000);
    await clickGroupedNavigation(frame,'Start — Climate source');
    frame=await widgetFrame(page,'.st-key-climate_source_mode__i18n_en',120000);
  await frame.locator('.st-key-climate_source_mode__i18n_en').getByText('Measured climate',{exact:true}).click();
  frame=await widgetFrame(page,' .st-key-_r233_measured_countries__i18n_en'.trim());
  const station = await selectStationByName(page, frame, fixture.station_name, stationId); frame = station.frame; report.checks.station = station.metadata;
  report.checks.resource='klima-v2-10min';
  assert.equal(await frame.locator('.st-key-geosphere_resource_id').filter({visible:true}).count(),0,'Retired provider selector is visible');
  await setDateInput(page, 'From date (UTC)', fixture.ui_start_date);
  await setDateInput(page, 'Through date (UTC)', fixture.ui_end_date);
  frame=await tableFrame(page);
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
  frame = await tableFrame(page);
  const receipt=frame.locator('.st-key-_r235a_request_receipt').filter({visible:true});
  if(TARGET_URL.startsWith('http://127.0.0.1:'))await receipt.waitFor({state:'visible',timeout:60000});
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
  }
  // Prove the provider-backed data were committed, not merely a previous
  // precipitation view. Inspect the ordinary native download on Data Quality.
  await sidebarNavigation(page,'Data — Quality & metadata');
  frame=await widgetFrame(page,'.st-key-r243q_native_source_csv',120000);
  const download=frame.locator('.st-key-r243q_native_source_csv').getByRole('button',{name:'Download native CSV',exact:true}).filter({visible:true});
  const pending=page.waitForEvent('download',{timeout:120000});await download.click();
  const raw=await pending;
  assert.equal(raw.suggestedFilename(),'geosphere_klima-v2-10min_'+stationId+'.csv');
  const rawPath=path.join(OUT_DIR,'native-rr-rrm-sh.csv');await raw.saveAs(rawPath);
  const lines=(await fs.readFile(rawPath,'utf8')).replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  const header=lines.shift().split(',');
  assert.equal(header[0],'timestamp','Missing native timestamp column');
  const stamps=lines.map(row=>Date.parse(row.split(',')[0]));
  assert.ok(stamps.length>0&&stamps.every(Number.isFinite),'Native timestamps not parseable');
  assert.equal(new Set(stamps).size,stamps.length,'Duplicate source labels');
  const from=Date.parse(fixture.ui_start_date+'T00:00:00Z');
  const until=Date.parse(fixture.ui_end_date+'T00:00:00Z')+86400000;
  assert.ok(stamps.every(t=>t>=from&&t<until&&(t-from)%600000===0),'Native source range or cadence changed');
  assert.ok(stamps.every((t,i)=>i===0||t>stamps[i-1]),'Source labels not chronological');
  assert.ok(!header.some(c=>c.startsWith('quality_flag__')),'Unrequested quality flags exported');
  for(const column of fixture.required_canonical_variables){
    const pos=header.indexOf(column);
    assert.ok(pos>=0,'Missing canonical source field: '+column);
    const valid=lines.map(l=>l.split(',')[pos]).filter(x=>x!==undefined&&x.trim()!==''&&Number.isFinite(Number(x))).length;
    assert.ok(valid>0,'No valid provider values in '+column);
    assert.equal(valid,fixture.native_valid_records[column],'Source record count differs from independent provider probe: '+column);
    report.checks['native_'+column]={valid};
  }
  report.checks.native_csv={file:raw.suggestedFilename(),records:lines.length};
  frame = await openPrecipitationPage(page); report.checks.precipitation_page_opened = true;
  const expectedOptions = ['Precipitation totals','Annual precipitation indices','Precipitation variable explorer','Precipitation-record occurrence','Measured precipitation duration','Snow-cover duration','Snow-season indices'];
  if (fixture.hourly_snow_available) expectedOptions.push('Snow depth explorer');
  const options = await analysisOptions(page, expectedOptions); report.checks.analysis_options = options;
  const missing = expectedOptions.filter((value) => !options.includes(value)); if (missing.length) throw new Error(`Missing precipitation/snow analysis option(s): ${missing.join(', ')}`);
  assert.ok(!options.includes('Liquid precipitation explorer'),'Retired duplicate mode admitted');
  if (!fixture.hourly_snow_available) assert.ok(!options.includes('Snow depth explorer'),'Hourly snow explorer admitted without strict-complete hourly snow');
  const scenarios=[
    ['Annual precipitation indices','Wet day ≥ 1 mm/day',/^Annual precipitation \[mm\]$/,'annual_precipitation_indices'],
    ['Measured precipitation duration','valid source-duration records',/^Measured precipitation duration.*total$/i,'measured_precipitation_duration'],
    ['Precipitation-record occurrence','recorded source intervals reach',/^Precipitation-record occurrence ≥/,'native_precipitation_occurrence'],
    ['Snow-cover duration','Native snow observations use 10-minute intervals',/^Snow-cover duration$/,'native_snow_cover_duration'],
    ['Snow-season indices','July–June analysis year',/^Snow-cover days \[d\]$/,'snow_season_indices']
  ];
  for(const [mode,description,title,key] of scenarios){
    await selectAnalysis(page,mode);
    const actual=await widgetFrame(page,analysisSelector);
    // Scientific explanatory text is a required assertion, not a page
    // readiness gate. First prove the selected mode and rendered figure.
    const figure=await chartProof(page,title);
    await actual.getByText(description,{exact:false}).filter({visible:true}).first().waitFor({state:'visible',timeout:30000});
    report.checks[key]=figure;
  }
  if (report.page_errors.length) throw new Error(`Browser page error(s): ${report.page_errors.join(' | ')}`);
  await page.screenshot({ path: path.join(OUT_DIR, 'precipitation-snow-final.png'), fullPage: true }); report.success = true;
} catch (error) {
  report.error=String(error?.stack||error);
  if(page){
    report.widget_diagnostics=[];
    for(const frame of page.frames()){
      try{report.widget_diagnostics.push({url:frame.url(),widgets:await frame.locator('[class*="st-key-"]').evaluateAll(nodes=>nodes.filter(e=>e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0).map(e=>Array.from(e.classList).filter(c=>c.startsWith('st-key-'))).flat().slice(0,300)),text:(await bodyText(frame)).slice(0,5000)});}catch{}
    }
    await page.screenshot({path:path.join(OUT_DIR,'precipitation-snow-failure.png'),fullPage:true}).catch(()=>{});
  }
  process.exitCode=1;
} finally {
  report.completed_at_utc = new Date().toISOString(); await fs.writeFile(path.join(OUT_DIR, process.env.GEOSPHERE_SMOKE_REPORT||'pr83-precip-snow-live-smoke.json'), JSON.stringify(report, null, 2)); console.log(JSON.stringify(report, null, 2)); if (browser) await browser.close().catch(() => {});
}
