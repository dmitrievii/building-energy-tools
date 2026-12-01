// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const out='artifacts/i18n/fq5-chart-local';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8517';
const langs={en:['English','Upload an EPW weather file','Climate','Temperature'],de:['Deutsch','EPW-Wetterdatei hochladen','Klima','Temperatur'],es:['Español','Cargar un archivo meteorológico EPW','Clima','Temperatura'],ru:['Русский','Загрузить метеофайл EPW','Климат','Температура']};
const temperatureHeading={en:'Temperature and extremes',de:'Temperatur und Extremwerte',es:'Temperatura y extremos',ru:'Температура и экстремальные значения'};
const evidence=[];
const degreeEvidence={};
const explorerEvidence={};
let failed=false;
async function unique(p,loc,label,timeout=90000){
 const deadline=Date.now()+timeout;
 const visible=loc.filter({visible:true});
 let stable=0;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception during '+label);
   if(await visible.count()===1){if(++stable>=2)return visible;}else stable=0;
   await p.waitForTimeout(150);
 }
 throw Error('Not uniquely visible: '+label+' count='+await visible.count());
}
async function settle(p){
 await p.waitForTimeout(500);
 const deadline=Date.now()+60000;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception');
   if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count())){
     await p.waitForTimeout(300);
     if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count()))return;
   }
   await p.waitForTimeout(150);
 }
 throw Error('Runtime did not settle');
}
async function switchTo(p,lang){
 const header=p.locator('.st-key-_ige_language_header');
 const trigger=header.getByTestId('stPopoverButton');
 const current=await unique(p,trigger,'language popover');
 const code=lang.toUpperCase();
 if((await current.innerText()).includes(code))return;
 const option=p.locator('.st-key-_ige_i18n_choose_'+lang+' button');
 if(!(await option.isVisible()))await current.click();
 for(const key of Object.keys(langs)){
   await unique(p,p.locator('.st-key-_ige_i18n_choose_'+key+' button').filter({hasText:langs[key][0]}),'language option '+key);
 }
 const label=await unique(p,option.filter({hasText:langs[lang][0]}),'language '+lang);
 await label.click();
 await settle(p);
 await unique(p,trigger.filter({hasText:code}),'selected language '+code);
}
async function heading(p,lang){
 await unique(p,p.getByRole('heading',{name:langs[lang][1],exact:true}), 'source heading '+lang);
}
async function nav(p,key){
 const target=await unique(p,p.getByTestId('stSidebar').locator('.st-key-'+key+' button'),key);
 await target.click();await settle(p);
}
async function source(p){
 await nav(p,'_r219_nav_Climate_source_button');
}
async function upload(p){
 await settle(p);
 const uploader=await unique(p,p.getByTestId('stFileUploader'),'EPW uploader');
 // Scope the hidden native input to the unique visible uploader.
 // Controlled provider fields exercise sky/light data independently of the EPW
 // provider's optional observations. Preserve timestamps and physical solar data.
 const input=await fs.readFile('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw','utf8');
 const lines=input.split(/\r?\n/);
 const fixture=lines.map((line,i)=>{
   if(i<8||!line.trim())return line;
   const a=line.split(',');if(a.length<35)throw Error('Malformed EPW fixture row');
   const h=Number(a[3])-1,m=Number(a[1]),d=Number(a[2]);
   const light=Math.max(0,Math.sin(Math.PI*(h-6)/12));
   a[6]=String((m===6||m===7?29:9)+6*Math.sin(Math.PI*(h-6)/12));
   a[7]=String(Number(a[6])-8);a[8]='50';a[12]='350';
   a[13]=String(Math.round(600*light));a[14]=String(Math.round(650*light));a[15]=String(Math.round(100*light));
   a[20]='180';a[21]=d===5&&h===5?'0':'2';
   return a.join(',');
 }).join('\n');
 const file=out+'/r223-shading-browser.epw';await fs.writeFile(file,fixture);
 await uploader.locator('input[type=file]').setInputFiles(file);
 await (await unique(p,p.locator('.st-key-_r223_analyze_epw button'),'analyze EPW')).click();
 await unique(p,p.getByTestId('stSidebar').locator('.st-key-_r219_group_Climate button'),'Climate group');
 await settle(p);
}
async function inspect(p,name){
 const panel=p.locator('.st-key-_ige_r14_qualification_snapshot');
 const ts=panel.getByText(/^Snapshot captured:/).filter({visible:true});
 const previous=await ts.count()?await (await unique(p,ts,'snapshot timestamp')).innerText():'';
 await (await unique(p,panel.locator('.st-key-_ige_r14_snapshot_inspect button'),'snapshot inspect')).click();
 await p.waitForFunction(old=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>e.innerText.startsWith('Snapshot captured:')&&e.innerText!==old),previous,{timeout:60000});
 await settle(p);
 const target=await unique(p,panel.locator('.st-key-_ige_r14_snapshot_download button'),'snapshot download');
 const [download]=await Promise.all([p.waitForEvent('download'),target.click()]);
 const filename=out+'/'+name+'.json';
 await download.saveAs(filename);
 const value=JSON.parse(await fs.readFile(filename,'utf8'));
 if(value.snapshot_schema!=='MEM-PERF-R13-HF2'||!value.r143_parity)throw Error('Missing scientific parity evidence');
 return value.r143_parity;
}

const catalogs={};
for(const loc of Object.keys(langs))catalogs[loc]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+loc+'.json','utf8'));
function explorerWidget(p,key){
 return p.getByTestId('stMain').locator('.st-key-'+key+', [class~="st-key-'+key+'__i18n_en"], [class~="st-key-'+key+'__i18n_de"], [class~="st-key-'+key+'__i18n_es"], [class~="st-key-'+key+'__i18n_ru"]');
}
async function chooseOption(p,key,value){
 const combo=await unique(p,explorerWidget(p,key).getByRole('combobox'),key);
 await combo.click();
 const option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(value,{exact:true}).filter({visible:true});
 await p.waitForTimeout(500);
 if(!(await option.count())&&!(await entry.count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await option.count()===1){await option.click();await settle(p);return;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();await settle(p);return;}
   await p.waitForTimeout(150);
 }
 throw Error('Option not uniquely available '+key+' '+value);
}
const customTitle='F-Q5 chart title · Ö · ñ · Т';
function allowedTitleModels(title){return [title,'<b>'+title+'</b>','<b><b>'+title+'</b></b>'];}
const titleModels=allowedTitleModels(customTitle);
assert.ok(titleModels.includes('<b><b>'+customTitle+'</b></b>'));
for(const wrong of ['<i>'+customTitle+'</i>','<b>'+customTitle,'<b class="x">'+customTitle+'</b>',customTitle+' ',customTitle.replace('Т','T'),'<b>Other '+customTitle+'</b>'])
  assert.ok(!titleModels.includes(wrong),'Unexpectedly admitted title mutation');
const rows={};
async function widgetKey(p,prefix,suffix=''){
 const match=p.getByTestId('stMain').locator('[class*="st-key-'+prefix+'"]').filter({visible:true});
 const keys=await match.evaluateAll((elements,{prefix,suffix})=>[...new Set(elements.flatMap(e=>Array.from(e.classList).filter(c=>c.startsWith('st-key-'+prefix)).map(c=>c.replace(/__i18n_(en|de|es|ru)$/,'')).filter(c=>c.endsWith(suffix))))],{prefix,suffix});
 assert.equal(keys.length,1,'Unique widget key '+prefix+' '+suffix+': '+JSON.stringify(keys));
 return keys[0];
}
async function selectedOption(p,key,label){
 const host=await unique(p,explorerWidget(p,key),'widget '+key);
 const combo=await unique(p,host.getByRole('combobox'),'selected '+key);
 const observed=await host.evaluate(e=>({
   text:e.innerText,html:e.outerHTML,
   inputs:Array.from(e.querySelectorAll('input,[role="combobox"]')).map(x=>({value:x.value,aria:x.getAttribute('aria-valuetext')}))
 }));
 const selected=await host.getByText(label,{exact:true}).filter({visible:true}).count()===1 ||
     await combo.evaluate((e,v)=>e.value===v||e.getAttribute('aria-valuetext')===v,label);
 if(!selected)console.error('EXPLORER SELECTION TRACE '+key+' '+JSON.stringify(observed));
 assert.ok(selected,'Selected value not retained '+label);
 console.log('PASS selected '+key+' '+label);
}
async function checkTiles(p,loc,key,change=false){
 const host=await unique(p,p.getByTestId('stMain').locator('.'+key+'__i18n_'+loc),'locale-owned heat-map mode '+loc);
 const label=catalogs[loc]['settings.tiles'];
 await unique(p,host.getByText(catalogs[loc]['settings.heat_mode'],{exact:true}),'heat-map settings label '+loc);
 const option=await unique(p,host.getByText(label,{exact:true}),'Tiles option '+loc);
 if(change){await option.click();await settle(p);}
 const radio=host.getByRole('radio',{name:label,exact:true});
 const checked=await radio.count()===1?await radio.isChecked():await option.locator('xpath=ancestor::label[1]').locator('input[type=radio]').isChecked();
 const graph=await unique(p,p.getByTestId('stMain').locator('.js-plotly-plot').filter({visible:true}),'heatmap graph '+loc);
 const rendered=await graph.evaluate(g=>({mode:g.layout?.meta?.r219_heatmap_presentation?.mode??null,traces:g.data?.map(t=>t.type)??[]}));
 const backend=await inspect(p,'heatmap-mode-'+loc+(change?'-changed':'-retained'));
 // Report context uses Python JSON float serialization; compare raw metadata
 // plus the previously captured exact array/figure evidence, not a JS-recreated hash.
 console.log('HEATMAP MODE TRACE '+loc+' '+JSON.stringify({checked,rendered,context:backend.displayed[0]?.context_fields?.['heatmap presentation']??null}));
 assert.ok(checked,'Tiles selection lost '+loc);
 assert.equal(rendered.mode,'Tiles','Backend mode did not reach actual figure '+loc);
 assert.ok(rendered.traces.includes('heatmap')&&!rendered.traces.includes('contour'),'Actual tile geometry '+loc);
}
async function editTitle(p,loc,toggle,change=false){
 const titleKey=toggle.replace('st-key-_r220_toggle_','st-key-_r220_edit_')+'_title';
 const host=p.getByTestId('stMain').locator('.'+titleKey);
 if(!(await host.filter({visible:true}).count())){
   await (await unique(p,p.getByTestId('stMain').locator('.'+toggle+' button'),'chart editor toggle')).click();await settle(p);
 }
 const input=await unique(p,host.getByRole('textbox'),'chart title input '+loc);
 await unique(p,host.getByText(catalogs[loc]['settings.chart_title'],{exact:true}),'chart title label '+loc);
 if(change){
   // Use real keyboard input and commit both Enter and focus departure.
   // The previous fill/Enter proved only the local DOM input, not a server rerun.
   await input.click();
   await input.press('ControlOrMeta+A');
   await input.press('Backspace');
   await input.pressSequentially(customTitle,{delay:25});
   await input.press('Enter');
   await settle(p);
   await (await unique(p,host.getByText(catalogs[loc]['settings.chart_title'],{exact:true}),'title label')).click();
   await p.getByTestId('stMain').getByRole('heading',{name:temperatureHeading[loc],exact:true}).click();
   await settle(p);
 }
 assert.equal(await (await unique(p,host.getByRole('textbox'),'retained chart title')).inputValue(),customTitle);
 const graph=await unique(p,p.getByTestId('stMain').locator('.js-plotly-plot').filter({visible:true}),'actual chart');
 const observed=async()=>graph.evaluate(g=>({
   layout:typeof g.layout?.title==='string'?g.layout.title:g.layout?.title?.text??null,
   full:typeof g._fullLayout?.title==='string'?g._fullLayout.title:g._fullLayout?.title?.text??null,
   svg:Array.from(g.querySelectorAll('.gtitle')).map(e=>e.textContent),
   meta:g.layout?.meta?.r220_chart_overrides??null,
   canonical:g.layout?.meta?.r220_canonical_labels??null
 }));
 // The backend snapshot is independent of the Plotly JS DOM. It proves that
 // the title preference made it into the actual registered report context.
 const backend=await inspect(p,'title-backend-'+loc+(change?'-changed':'-retained'));
 assert.equal(backend.displayed.length,1);
 const fields=backend.displayed[0].context_fields||{};
 const expected=createHash('sha256').update(JSON.stringify({title:customTitle}),'utf8').digest('hex');
 const actual=fields['chart presentation overrides'];
 console.log('TITLE TRACE '+loc+' '+JSON.stringify({expected,actual,graph:await observed()}));
 assert.equal(actual,expected,'Backend title override did not reach the registered chart '+loc);
 // HF1 proved that Plotly wraps the exact title in nested bold markup.
 // Admit only the plain string or one/two balanced, attribute-free <b> wrappers.
 // Do not strip arbitrary HTML, normalize Unicode, or relax the backend digest.
 const models=allowedTitleModels(customTitle);
 try{
   await p.waitForFunction(({title,models})=>Array.from(document.querySelectorAll('[data-testid="stMain"] .js-plotly-plot')).some(g=>{
      const layout=typeof g.layout?.title==='string'?g.layout.title:g.layout?.title?.text;
      const full=typeof g._fullLayout?.title==='string'?g._fullLayout.title:g._fullLayout?.title?.text;
      return models.includes(layout)&&models.includes(full)&&
        g.layout?.meta?.r220_chart_overrides?.title===title&&
        Array.from(g.querySelectorAll('.gtitle')).some(e=>e.textContent===title&&e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0);
   }),{title:customTitle,models},{timeout:20000});
 }catch(e){console.error('TITLE RENDER FAILURE '+loc+' '+JSON.stringify(await observed()));throw e;}
 const rendered=await observed();
 assert.ok(models.includes(rendered.layout)&&models.includes(rendered.full),'Plotly title model '+loc);
 assert.equal(rendered.meta?.title,customTitle,'Exact raw override metadata '+loc);
 assert.deepEqual(rendered.svg,[customTitle],'Exact visible SVG title '+loc);
 console.log('PASS title model, exact backend override and visible SVG '+loc);
}
async function temperature(p,loc){
 const key='_r220_page_Temperature';
 if(!(await p.getByTestId('stSidebar').locator('.st-key-'+key+' button').filter({visible:true}).count()))await nav(p,'_r219_group_Climate');
 await nav(p,key);
 await unique(p,p.getByRole('heading',{name:temperatureHeading[loc],exact:true}),'Temperature route '+loc);
}
try{
 const ca=await browser.newContext({acceptDownloads:true});const p=await ca.newPage();
 await p.goto(url);await heading(p,'en');await upload(p);await temperature(p,'en');
 await chooseOption(p,'explorer_temperature_chart_type',catalogs.en['explorer.heatmap']);
 await unique(p,p.getByTestId('stPlotlyChart'),'temperature heat map');
 const heatKey=await widgetKey(p,'_r219_hm_','_mode');
 const editKey=await widgetKey(p,'_r220_toggle_');
 await checkTiles(p,'en',heatKey,true);
 const initial=await inspect(p,'initial-tiles');
 assert.equal(initial.displayed.length,1);
 await editTitle(p,'en',editKey,true);
 const changed=await inspect(p,'custom-title');
 assert.equal(changed.displayed[0].arrays,initial.displayed[0].arrays,'Chart title edit changed arrays');
 await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:catalogs.en['common.add_to_report'],exact:true}),'capture chart')).click();
 await settle(p);
 const saved=await inspect(p,'saved');
 assert.deepEqual(saved.capture.before,saved.capture.saved);
 assert.equal(saved.saved.length,1);
 for(const loc of ['en','de','es','ru','en']){
   await switchTo(p,loc);
   await unique(p,p.getByTestId('stMain').locator('.st-key-explorer_temperature_chart_type__i18n_'+loc),'locale-owned chart selector '+loc);
   await selectedOption(p,'explorer_temperature_chart_type',catalogs[loc]['explorer.heatmap']);
   assert.equal(await widgetKey(p,'_r219_hm_','_mode'),heatKey,'Heat-map identity changed '+loc);
   assert.equal(await widgetKey(p,'_r220_toggle_'),editKey,'Chart editor identity changed '+loc);
   await checkTiles(p,loc,heatKey);
   await editTitle(p,loc,editKey);
   const live=await inspect(p,'chart-'+loc);
   assert.equal(live.displayed.length,1);
   assert.equal(live.displayed[0].arrays,changed.displayed[0].arrays,'Scientific arrays changed '+loc);
   assert.deepEqual(live.saved,saved.saved,'Saved report changed '+loc);
   await nav(p,'_r219_nav_Report_button');
   await unique(p,p.getByRole('heading',{name:catalogs[loc]['report.global.title'],exact:true}),'report '+loc);
   const report=await inspect(p,'report-'+loc);
   assert.deepEqual(report.saved,saved.saved,'Saved report changed on report route '+loc);
   await temperature(p,loc);
   await unique(p,p.getByTestId('stMain').locator('.st-key-explorer_temperature_chart_type__i18n_'+loc),'returned locale-owned chart selector '+loc);
   await selectedOption(p,'explorer_temperature_chart_type',catalogs[loc]['explorer.heatmap']);
   assert.equal(await widgetKey(p,'_r219_hm_','_mode'),heatKey);
   assert.equal(await widgetKey(p,'_r220_toggle_'),editKey);
   await checkTiles(p,loc,heatKey);await editTitle(p,loc,editKey);
   rows[loc]={identity:true,tiles:true,customTitle:true,arrays:true,immutableCapture:true,navigation:true};
   console.log('PASS chart-local identity, tile mode, custom Unicode title, arrays and capture '+loc);
   await p.screenshot({path:out+'/chart-'+loc+'.png',fullPage:true});
 }
 await ca.close();
}catch(e){
 console.error(e.stack||e);
 for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});
 throw e;
}finally{await fs.writeFile(out+'/summary.json',JSON.stringify(rows,null,2));await browser.close();}
