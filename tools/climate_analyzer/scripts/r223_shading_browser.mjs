// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/shading-browser';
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
 const group=p.locator('.st-key-_ige_i18n_language');
 const label=await unique(p,group.getByText(langs[lang][0],{exact:true}), 'language '+lang);
 await label.click();
 await settle(p);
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
async function temperature(p,lang){
 const target=p.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
 if(!(await target.filter({visible:true}).count()))await nav(p,'_r219_group_Climate');
 const button=await unique(p,target,'Temperature route');
 if(!(await button.innerText()).includes(langs[lang][3]))throw Error('Translated Temperature label mismatch '+lang);
 await button.click();await settle(p);
 await unique(p,p.getByRole('heading',{name:temperatureHeading[lang],exact:true}),'canonical Temperature renderer');
 await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
}

const degreeNames={en:'Degree days',de:'Gradtage',es:'Grados-día',ru:'Градусо-сутки'};
const metricNames={en:['Degree-hours','Degree-days'],de:['Gradstunden','Gradtage'],es:['Grados-hora','Grados-día'],ru:['Градусо-часы','Градусо-сутки']};
const captureNames={en:'Add to report',de:'Zum Bericht hinzufügen',es:'Añadir al informe',ru:'Добавить в отчёт'};
const heatNames={en:['Heating degree-hours (HGT)','Heating degree-days (HGT)'],de:['Heizgradstunden (HGT)','Heizgradtage (HGT)'],es:['Grados-hora de calefacción (HGT)','Grados-día de calefacción (HGT)'],ru:['Градусо-часы отопления (HGT)','Градусо-сутки отопления (HGT)']};
async function chooseDegree(p,lang){
 const group=p.getByTestId('stMain').locator('.st-key-temperature_analysis_type');
 const combo=await unique(p,group.getByRole('combobox'),'Temperature analysis combobox');
 await combo.click();
 const option=p.getByRole('option',{name:degreeNames[lang],exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(degreeNames[lang],{exact:true}).filter({visible:true});
 await p.waitForTimeout(500);
 if(!(await option.count())&&!(await entry.count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await option.count()===1){await option.click();await settle(p);return;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();await settle(p);return;}
   await p.waitForTimeout(150);
 }
 throw Error('Degree option not uniquely available '+lang);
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
async function chooseOption(p,key,value){
 const group=p.getByTestId('stMain').locator('.st-key-'+key);
 const combo=await unique(p,group.getByRole('combobox'),key);
 const selected=async()=>await group.getByText(value,{exact:true}).filter({visible:true}).count()>0 ||
   await combo.evaluate((e,v)=>e.value===v || e.getAttribute('aria-valuetext')===v,value).catch(()=>false);
 if(await selected())return;
 await combo.click();
 const option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(value,{exact:true}).filter({visible:true});
 async function clickExact(){
   if(await option.count()===1){await option.click();return true;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();return true;}
   return false;
 }
 async function verify(){
   await settle(p);
   if(!(await selected()))throw Error('Selection not retained '+key+' '+value+'; widget='+await group.innerText());
 }
 await p.waitForTimeout(300);
 if(await clickExact()){await verify();return;}
 if(await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 // Prefer the actual Streamlit search input, never a positional option guess.
 if(await combo.isEditable()&&await combo.evaluate(e=>e.tagName==='INPUT')){
   await combo.fill(value);
   await p.waitForTimeout(400);
   if(await clickExact()){await verify();return;}
   await combo.fill('');
   await p.waitForTimeout(200);
 }
 // Reset all rendered virtual-list viewports to the beginning before scanning.
 async function scroll(direction){
   return await p.evaluate(dir=>{
     const roots=document.querySelectorAll('[data-testid="stSelectboxVirtualDropdown"],[role="listbox"],[data-baseweb="menu"]');
     let changed=0;
     for(const root of roots)for(const e of [root,...root.querySelectorAll('div,ul')]){
       if(e.clientHeight<=0||e.scrollHeight<=e.clientHeight+8)continue;
       const old=e.scrollTop;
       e.scrollTop=dir===0?0:Math.min(e.scrollHeight-e.clientHeight,old+Math.max(20,e.clientHeight*.35));
       if(e.scrollTop!==old)changed++;
     }
     return changed;
   },direction);
 }
 await scroll(0);
 await p.waitForTimeout(300);
 const seen=new Set();
 for(let i=0;i<60;i++){
   for(const t of await p.getByRole('option').filter({visible:true}).allTextContents())seen.add(t);
   if(await clickExact()){await verify();return;}
   await scroll(1);
   await p.waitForTimeout(200);
 }
 throw Error('Option not uniquely available '+key+' '+value+'; observed options='+JSON.stringify([...seen]));
}
const catalog={};
for(const lang of Object.keys(langs))catalog[lang]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+lang+'.json','utf8'));
const labels=JSON.parse(await fs.readFile(out+'/labels.json','utf8'));
const cases={},refs={},previews={},previewRefs={};
async function radio(p,key,value){
 const group=p.getByTestId('stMain').locator('.st-key-'+key);
 const target=await unique(p,group.getByText(value,{exact:true}),key+' '+value);
 await target.click();await settle(p);
}
async function capture(p,lang,key,page,index){
 const prior=await inspect(p,lang+'-'+key);
 const primaryKey='p6_capture_'+page+'_'+index;
 const matches=prior.displayed.filter(row=>row.key===primaryKey);
 assert.equal(matches.length,1,'Missing or ambiguous selected chart '+primaryKey);
 const row=matches[0];
 if(lang==='en')refs[key]=row;
 else {assert.equal(row.arrays,refs[key].arrays,'Scientific arrays '+lang+' '+key);assert.notEqual(row.interpretation,refs[key].interpretation,'Narrative '+lang+' '+key);}
 // The global wrapper registers every Plotly chart, including geometry previews.
 // Those previews may have a different capture-button locale; count all supported
 // capture labels, then verify the exact registered ordinal and selected label.
 const capturePattern=new RegExp('^(?:'+Object.values(captureNames).join('|')+')
 const after=await inspect(p,lang+'-'+key+'-saved');
 assert.equal(after.capture.key,primaryKey);
 assert.deepEqual(after.capture.before,after.capture.saved);
 for(const field of ['figure','layout','arrays','interpretation'])assert.equal(after.capture.before[field],row[field]);
 cases[lang+':'+key]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
 console.log('PASS '+lang+' '+key);
}
async function preview(p,lang,key,expected,page,threeD){
 const chart=await unique(p,p.getByTestId('stPlotlyChart').filter({has:p.locator('.js-plotly-plot')}).first(),'geometry preview '+key);
 const graph=chart.locator('.js-plotly-plot');
 await graph.waitFor({state:'visible'});
 // Global presentation adds bold markup; compare the exact title text, not
 // arbitrary substrings. Remove only balanced outer bold wrappers.
 const info=await graph.evaluate(e=>{
   const raw=e.layout?.title?.text||e._fullLayout?.title?.text;
   let title=raw,wrappers=0;
   while(typeof title==='string'&&title.startsWith('<b>')&&title.endsWith('</b>')){
     title=title.slice(3,-4);wrappers++;
   }
   return {raw,title,wrappers,types:e.data?.map(t=>t.type)};
 });
 assert.equal(info.title,expected,'Preview title '+lang+' '+key);
 assert.ok(info.types?.length);
 assert.ok(threeD?info.types.includes('mesh3d'):info.types.every(t=>t==='scatter'),'Preview geometry type '+lang+' '+key);
 const prior=await inspect(p,lang+'-'+key+'-preview');
 const rows=prior.displayed.filter(r=>r.key==='p6_capture_'+page+'_1');
 assert.equal(rows.length,1,'Preview registry');
 const row=rows[0];
 if(lang==='en')previewRefs[key]=row.arrays;
 else assert.equal(row.arrays,previewRefs[key],'Preview physical arrays '+lang+' '+key);
 previews[lang+':'+key]={...info,arrays:row.arrays,figure:row.figure,layout:row.layout};
 await chart.screenshot({path:out+'/'+lang+'-'+key+'.png'});
 console.log('PASS PREVIEW '+lang+' '+key);
}
async function setInverted(p,wanted){
 const group=p.getByTestId('stMain').locator('.st-key-solar_path_invert');
 const native=group.locator('input[type=checkbox]');
 assert.equal(await native.count(),1,'Invert native checkbox');
 if(await native.isChecked()!==wanted){
   const label=await unique(p,group.locator('label'),'Invert visible checkbox');
   await label.click();await settle(p);
 }
 assert.equal(await native.isChecked(),wanted,'Inverted radial state');
}

try{
 const ca=await browser.newContext({acceptDownloads:true});
 const p=await ca.newPage();
 await p.goto(url);await heading(p,'en');await upload(p);
 for(const lang of Object.keys(langs)){
   await switchTo(p,lang);
   const v=k=>{assert.ok(labels[lang][k],k);return labels[lang][k];};
   const sel=(key,value)=>chooseOption(p,key,v(value));
   const rad=(key,value)=>radio(p,key,v(value));
   const page='Shading analysis',pageKey='_r220_page_Shading_analysis';
   if(!(await p.getByTestId('stSidebar').locator('.st-key-'+pageKey+' button').filter({visible:true}).count()))await nav(p,'_r219_group_Design');
   await nav(p,pageKey);
   await unique(p,p.getByRole('heading',{name:catalog[lang]['shading.geometry.heading'],exact:true}),'Shading heading');
   const group=async value=>sel('shading_design_analysis',value);
   const cap=(key,index=2)=>capture(p,lang,key,page,index);
   await group('Irradiation reduction');
   await rad('shading_analysis_geometry_view','Interactive 3D');
   await preview(p,lang,'preview-3d',catalog[lang]['shading.geometry.title3d'],page,true);
   await rad('shading_analysis_geometry_view','Plan and elevation');
   await preview(p,lang,'preview-plan',catalog[lang]['shading.geometry.title2d'],page,false);
   await cap('irradiation');
   await group('Façade orientation comparison');await cap('orientation');
   await group('Geometry sensitivity');
   for(const q of ['remaining','intercepted','total_percent','direct_percent']){await sel('r221_geometry_quantity',q);await cap('geometry-'+q);}
   await cap('comparison',4);
   await group('Seasonal and hourly shading');
   for(const metric of ['Mean shaded aperture','Shading occurrence','Intercepted direct irradiation','Direct-beam reduction']){
     await sel('shading_temporal_metric',metric);
     await sel('shading_temporal_chart','Heat map');
     await sel('shading_temporal_device','All devices');
     for(const period of ['Day','Week','Month']){await rad('shading_calendar_period',period);await cap(metric+'-'+period);}
     if(['Mean shaded aperture','Shading occurrence'].includes(metric)){await sel('shading_temporal_chart','Monthly hourly profiles');await cap(metric+'-profiles');}
     if(metric!=='Shading occurrence'){await sel('shading_temporal_chart','Monthly rose');await cap(metric+'-rose');}
   }
   await group('Geometric shading mask');
   await sel('shading_sun_path_chart_type','2D sun-path diagram');
   await setInverted(p,false);
   await cap('mask-polar');
   await setInverted(p,true);await cap('mask-inverted');
   await sel('shading_sun_path_chart_type','Technical sun-path diagram');await cap('mask-technical');
   await group('Climatic threshold sensitivity');
   for(const view of ['Hours [h]','Share of valid hours [%]','Change from reference [h]']){await rad('r221_solar_unit_hours',view);await cap('screen-'+view,1);}

 }
 await ca.close();
}catch(e){failed=true;console.error(e.stack||e);for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});}
finally{await fs.writeFile(out+'/summary.json',JSON.stringify({failed,cases,previews},null,2));await browser.close();}
if(failed)process.exit(1);
);
 const buttons=p.getByTestId('stMain').getByRole('button',{name:capturePattern}).filter({visible:true});
 const registered=prior.displayed.filter(r=>r.key.startsWith('p6_capture_'+page+'_'));
 assert.equal(await buttons.count(),registered.length,'Capture controls must match registered chart count');
 assert.equal(registered[index-1]?.key,primaryKey,'Chart order');
 const target=buttons.nth(index-1);
 assert.equal((await target.innerText()).trim(),captureNames[lang],'Selected capture label');
 await target.click();await settle(p);
 const after=await inspect(p,lang+'-'+key+'-saved');
 assert.equal(after.capture.key,primaryKey);
 assert.deepEqual(after.capture.before,after.capture.saved);
 for(const field of ['figure','layout','arrays','interpretation'])assert.equal(after.capture.before[field],row[field]);
 cases[lang+':'+key]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
 console.log('PASS '+lang+' '+key);
}
async function preview(p,lang,key,expected){
 const chart=await unique(p,p.getByTestId('stPlotlyChart').filter({has:p.locator('.js-plotly-plot')} ).first(),'geometry preview '+key);
 const graph=chart.locator('.js-plotly-plot');
 await graph.waitFor({state:'visible'});
 const info=await graph.evaluate(e=>({title:e.layout?.title?.text||e._fullLayout?.title?.text,types:e.data?.map(t=>t.type)}));
 assert.equal(info.title,expected,'Preview title '+lang+' '+key);
 assert.ok(info.types?.length);
 await chart.screenshot({path:out+'/'+lang+'-'+key+'.png'});
}

try{
 const ca=await browser.newContext({acceptDownloads:true});
 const p=await ca.newPage();
 await p.goto(url);await heading(p,'en');await upload(p);
 for(const lang of Object.keys(langs)){
   await switchTo(p,lang);
   const v=k=>{assert.ok(labels[lang][k],k);return labels[lang][k];};
   const sel=(key,value)=>chooseOption(p,key,v(value));
   const rad=(key,value)=>radio(p,key,v(value));
   const page='Shading analysis',pageKey='_r220_page_Shading_analysis';
   if(!(await p.getByTestId('stSidebar').locator('.st-key-'+pageKey+' button').filter({visible:true}).count()))await nav(p,'_r219_group_Design');
   await nav(p,pageKey);
   await unique(p,p.getByRole('heading',{name:catalog[lang]['shading.geometry.heading'],exact:true}),'Shading heading');
   const group=async value=>sel('shading_design_analysis',value);
   const cap=(key,index=1)=>capture(p,lang,key,page,index);
   await group('Irradiation reduction');
   await rad('shading_analysis_geometry_view','Interactive 3D');
   await preview(p,lang,'preview-3d',catalog[lang]['shading.geometry.title3d']);
   await rad('shading_analysis_geometry_view','Plan and elevation');
   await preview(p,lang,'preview-plan',catalog[lang]['shading.geometry.title2d']);
   await cap('irradiation');
   await group('Façade orientation comparison');await cap('orientation');
   await group('Geometry sensitivity');
   for(const q of ['remaining','intercepted','total_percent','direct_percent']){await sel('r221_geometry_quantity',q);await cap('geometry-'+q);}
   await cap('comparison',2);
   await group('Seasonal and hourly shading');
   for(const metric of ['Mean shaded aperture','Shading occurrence','Intercepted direct irradiation','Direct-beam reduction']){
     await sel('shading_temporal_metric',metric);
     await sel('shading_temporal_chart','Heat map');
     await sel('shading_temporal_device','All devices');
     for(const period of ['Day','Week','Month']){await rad('shading_calendar_period',period);await cap(metric+'-'+period);}
     if(['Mean shaded aperture','Shading occurrence'].includes(metric)){await sel('shading_temporal_chart','Monthly hourly profiles');await cap(metric+'-profiles');}
     if(metric!=='Shading occurrence'){await sel('shading_temporal_chart','Monthly rose');await cap(metric+'-rose');}
   }
   await group('Geometric shading mask');
   await sel('shading_sun_path_chart_type','2D sun-path diagram');
   const invert=await unique(p,p.locator('.st-key-solar_path_invert input[type=checkbox]'),'invert');
   if(await invert.isChecked()){await invert.uncheck();await settle(p);}
   await cap('mask-polar');
   await invert.check();await settle(p);await cap('mask-inverted');
   await sel('shading_sun_path_chart_type','Technical sun-path diagram');await cap('mask-technical');
   await group('Climatic threshold sensitivity');
   for(const view of ['Hours [h]','Share of valid hours [%]','Change from reference [h]']){await rad('r221_solar_unit_hours',view);await cap('screen-'+view);}

 }
 await ca.close();
}catch(e){failed=true;console.error(e.stack||e);for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});}
finally{await fs.writeFile(out+'/summary.json',JSON.stringify({failed,cases},null,2));await browser.close();}
if(failed)process.exit(1);
