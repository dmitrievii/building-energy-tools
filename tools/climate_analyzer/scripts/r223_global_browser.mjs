import {execFileSync} from "node:child_process";
// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/global-browser';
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
// F4 HF2: reuse the proven E9 selectbox interaction contract in the sidebar.
// The keyed widget may expose its selected value as input.value or
// aria-valuetext rather than as an element with visible text.
function backgroundWidget(p){
 return p.getByTestId('stSidebar').locator('[class*="st-key-chart_presentation_background__i18n_"]');
}
async function filterRange(p,loc,expected,change=false){
 const sidebar=p.getByTestId('stSidebar');
 const title=await unique(p,sidebar.getByText(catalogs[loc]['common.data_filters'],{exact:true}),'data filters '+loc);
 const details=title.locator('xpath=ancestor::details[1]');
 if(await details.count()===1&&!(await details.evaluate(e=>e.open))){
   await (await unique(p,details.locator(':scope > summary'),'filter expander '+loc)).click();await settle(p);
 }
 const host=sidebar.locator('.st-key-global_data_range_mode__i18n_'+loc);
 const combo=await unique(p,host.getByRole('combobox'),'range widget '+loc,20000);
 const label=catalogs[loc]['filters.'+expected];
 if(change){
   await combo.click();
   const option=p.getByRole('option',{name:label,exact:true});
   await p.waitForTimeout(300);
   if(!(await option.filter({visible:true}).count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
   await (await unique(p,option,'range option '+loc,15000)).click();await settle(p);
 }
 const selected=await unique(p,host.getByRole('combobox'),'retained range '+loc);
 const value=await selected.evaluate(e=>e.value||e.getAttribute('aria-valuetext'));
 assert.equal(value,label,'localized range selected value '+loc);
 const monthWidget=sidebar.locator('.st-key-global_months_hourly_source__i18n_'+loc);
 await unique(p,monthWidget.getByText(catalogs[loc]['filters.months'],{exact:true}),'months label '+loc);
 console.log('PASS localized filter range '+loc+' '+expected);
}
async function verifyMonths(p,loc,removeFebruary=false){
 const host=p.getByTestId('stSidebar').locator('.st-key-global_months_hourly_source__i18n_'+loc);
 const labels=Array.from({length:12},(_,i)=>catalogs[loc]['calendar.month_'+(i+1)+'_short']);
 const feb=labels[1];
 try{
   if(removeFebruary){
     // The closed widget must initially contain all twelve selected chips.
     for(const label of labels)await unique(p,host.getByText(label,{exact:true}),'initial month chip '+label,15000);
     const chip=await unique(p,host.getByText(feb,{exact:true}),'February selected chip',10000);
     // Scope removal to the chip itself. React Aria and BaseWeb use
     // different tag containers; require a unique interactive descendant.
     const tag=chip.locator('xpath=ancestor::*[@data-testid="stMultiSelectTag" or @data-baseweb="tag" or @role="row" or @data-rac and @role="option"][1]');
     const named=host.getByRole('button',{name:new RegExp('remove.*'+feb+'|'+feb+'.*remove','i')}).filter({visible:true});
     if(await named.count()===1)await named.click();
     else if(await tag.count()===1){
       const buttons=tag.locator('button,[role="button"],[data-baseweb="tag-close"]').filter({visible:true});
       await (await unique(p,buttons,'February chip remove',10000)).click();
     }else throw Error('February removal control not identified');
     await settle(p);
   }
   for(const [i,label] of labels.entries()){
     const count=await host.getByText(label,{exact:true}).filter({visible:true}).count();
     assert.equal(count,i===1?0:1,'selected month chip '+loc+' '+label);
   }
   console.log('PASS selected months '+loc+' 11/12; February excluded, March retained');
 }catch(e){
   console.error('MONTH WIDGET DOM '+loc+' '+(await host.count()?await host.evaluate(e=>e.outerHTML):'missing'));
   await p.screenshot({path:out+'/months-failure-'+loc+'.png',fullPage:true});
   throw e;
 }
}
async function openAppearance(p,loc){
 const title=await unique(p,p.getByTestId('stSidebar').getByText(catalogs[loc]['settings.appearance'],{exact:true}),'appearance '+loc);
 const details=title.locator('xpath=ancestor::details[1]');
 if(await details.count()===1){
   if(!(await details.evaluate(e=>e.open))){
     const summary=await unique(p,details.locator(':scope > summary'),'appearance summary '+loc,10000);
     await summary.click();await settle(p);
   }
 }else{
   const combo=backgroundWidget(p).getByRole('combobox');
   if(!(await combo.filter({visible:true}).count())){await title.click();await settle(p);}
 }
 const combo=await unique(p,backgroundWidget(p).getByRole('combobox'),'background combobox '+loc,20000);
 await combo.scrollIntoViewIfNeeded();
 return combo;
}
async function backgroundSelected(p,loc,key){
 const bg=backgroundWidget(p),label=catalogs[loc]['settings.'+key];
 const combo=bg.getByRole('combobox').filter({visible:true});
 if(await combo.count()!==1)return false;
 if(await combo.getAttribute('aria-expanded')==='true')return false;
 // Exact label on the selected control, never a hidden or open-menu option.
 if(await bg.getByText(label,{exact:true}).filter({visible:true}).count()===1)return true;
 return combo.evaluate((e,v)=>e.value===v || e.getAttribute('aria-valuetext')===v,label).catch(()=>false);
}
let backgroundStage=0;
async function backgroundDiagnostics(p,loc,stage){
 const id=String(++backgroundStage)+'-'+loc+'-'+stage;
 try{
   const state=await p.evaluate(()=>({
     widget:document.querySelector('[class*="st-key-chart_presentation_background__i18n_"]')?.outerHTML||null,
     expanders:Array.from(document.querySelectorAll('[data-testid="stSidebar"] details')).map(e=>({open:e.open,summary:e.querySelector('summary')?.innerText})),
     menus:Array.from(document.querySelectorAll('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"],[role="option"]')).slice(0,30).map(e=>e.outerHTML.slice(0,6000)),
     active:document.activeElement?.outerHTML.slice(0,3000)||null
   }));
   await fs.writeFile(out+'/background-'+id+'.json',JSON.stringify(state,null,2));
   console.log('BACKGROUND DOM '+id+' '+JSON.stringify(state).slice(0,18000));
 }catch(e){console.error('Background DOM diagnostic failed:',e.message);}
 try{await p.screenshot({path:out+'/background-'+id+'.png',fullPage:true});}
 catch(e){console.error('Background screenshot failed:',e.message);}
}
async function backgroundValue(p,loc,key){
 try{
   await openAppearance(p,loc);
   const deadline=Date.now()+20000;
   while(Date.now()<deadline){
     if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception during background verification');
     if(await backgroundSelected(p,loc,key)){
       console.log('PASS selected background '+loc+' '+key);
       return;
     }
     await p.waitForTimeout(150);
   }
   throw Error('Background selection not retained '+loc+' '+key);
 }catch(e){await backgroundDiagnostics(p,loc,'value-'+key);throw e;}
}
async function chooseBackground(p,loc,key){
 try{
   const combo=await openAppearance(p,loc),label=catalogs[loc]['settings.'+key];
   // Require an actual user interaction for every requested change.
   assert.ok(!(await backgroundSelected(p,loc,key)),'background already selected before change '+loc+' '+key);
   await combo.click();
   const option=p.getByRole('option',{name:label,exact:true}).filter({visible:true});
   const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(label,{exact:true}).filter({visible:true});
   async function clickExact(){
     if(await option.count()===1){await option.click();return true;}
     if(await option.count()===0&&await entry.count()===1){await entry.click();return true;}
     return false;
   }
   await p.waitForTimeout(350);
   let clicked=await clickExact();
   if(!clicked){
     if(await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
     await p.waitForTimeout(350);
     clicked=await clickExact();
   }
   if(!clicked&&await combo.isEditable()&&await combo.evaluate(e=>e.tagName==='INPUT')){
     await combo.fill(label);await p.waitForTimeout(400);
     clicked=await clickExact();
     if(!clicked){await combo.fill('');await p.waitForTimeout(200);}
   }
   const deadline=Date.now()+15000;
   while(!clicked&&Date.now()<deadline){clicked=await clickExact();if(!clicked)await p.waitForTimeout(200);}
   assert.ok(clicked,'Exact background menu option not available '+loc+' '+key);
   await settle(p);
   await backgroundValue(p,loc,key);
   console.log('PASS background selection '+loc+' '+key);
 }catch(e){await backgroundDiagnostics(p,loc,'select-'+key);throw e;}
}
async function assertTransparentPlot(p,loc){
 // A real Plotly graph on the Temperature route, not merely a widget label.
 // Wait for initialized graph(s) and verify their actual layout and export config.
 const plots=p.getByTestId('stMain').locator('.js-plotly-plot').filter({visible:true});
 await plots.first().waitFor({state:'visible',timeout:30000});
 await p.waitForFunction(()=>Array.from(document.querySelectorAll('[data-testid="stMain"] .js-plotly-plot')).some(g=>g._fullLayout&&g.layout),null,{timeout:30000});
 const state=await plots.evaluateAll(gs=>gs.filter(g=>g._fullLayout&&g.layout).map(g=>({
   paper:g.layout.paper_bgcolor,plot:g.layout.plot_bgcolor,
   exportFormat:g._context?.toImageButtonOptions?.format||null
 })));
 assert.ok(state.length,'no initialized temperature plot '+loc);
 for(const graph of state){
   assert.equal(String(graph.paper).replace(/\s+/g,''),'rgba(0,0,0,0)','paper transparency '+loc);
   assert.equal(String(graph.plot).replace(/\s+/g,''),'rgba(0,0,0,0)','plot transparency '+loc);
   if(graph.exportFormat!==null)assert.ok(['png','svg'].includes(graph.exportFormat),'transparent export format '+loc);
 }
 console.log('PASS rendered transparent plot '+loc+' graphs='+state.length);
}
const cases={};const refs={};
const captureNames={en:'Add to report',de:'Zum Bericht hinzufügen',es:'Añadir al informe',ru:'Добавить в отчёт'};
async function tab(p,loc,key){
 const target=await unique(p,p.getByRole('tab',{name:catalogs[loc]['compare.'+key],exact:true}),key);
 await target.click();await settle(p);
}
async function comparison(p,loc){
 const target=p.getByTestId('stSidebar').locator('.st-key-_r220_page_Compare_Climates button');
 if(!(await target.filter({visible:true}).count()))await nav(p,'_r219_group_Explore');
 await nav(p,'_r220_page_Compare_Climates');
 await unique(p,p.getByRole('heading',{name:catalogs[loc]['nav.compare'],exact:true}),'localized comparison heading');
 // The old runtime renderer had no tab strip; require the actual E9 route.
 await unique(p,p.getByRole('tab',{name:catalogs[loc]['compare.manage'],exact:true}),'E9 management tab',20000);
}
async function basket(p,loc){
 await tab(p,loc,'manage');
 const file=await fs.readFile(out+'/r223-shading-browser.epw','utf8');
 const changed=file.split(/\r?\n/).map((line,i)=>{
   if(i<8||!line.trim())return line;
   const a=line.split(',');a[6]=String(Number(a[6])+2);a[7]=String(Number(a[7])+2);return a.join(',');
 }).join('\n');
 const a=out+'/Graz-A.epw',b=out+'/Graz-B.epw';await fs.writeFile(a,file);await fs.writeFile(b,changed);
 await p.locator('.st-key-comparison_local_epw_upload input[type=file]').setInputFiles([a,b]);
 await settle(p);
 await (await unique(p,p.getByRole('button',{name:catalogs[loc]['compare.add_upload'],exact:true}),'add sources')).click();await settle(p);
}

const rows={};
try{
 const ca=await browser.newContext({acceptDownloads:true}),cb=await browser.newContext();
 const a=await ca.newPage(),other=await cb.newPage();
 await Promise.all([a.goto(url),other.goto(url)]);await heading(a,'en');await heading(other,'en');
 await upload(a);
 await backgroundValue(a,'en','white');
 await chooseBackground(a,'en','transparent');
 const temp=a.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
 if(!(await temp.filter({visible:true}).count()))await nav(a,'_r219_group_Climate');
 await nav(a,'_r220_page_Temperature');
 await filterRange(a,'en','all');
 await filterRange(a,'en','year',true);
 await verifyMonths(a,'en',true);
 await comparison(a,'en');await basket(a,'en');await tab(a,'en','summary');
 const before=await inspect(a,'before-capture');
 const button=await unique(a,a.getByTestId('stMain').getByRole('button',{name:captureNames.en,exact:true}),'capture');
 await button.click();await settle(a);
 const saved=await inspect(a,'saved');
 assert.deepEqual(saved.capture.before,saved.capture.saved);
 for(const loc of ['en','de','es','ru','en']){
   await switchTo(a,loc);
   await unique(a,a.getByText(catalogs[loc]['settings.appearance'],{exact:true}),'appearance label');
   await unique(a,a.getByText(catalogs[loc]['settings.underlay'],{exact:true}),'background label');
   await unique(a,a.getByText(catalogs[loc]['settings.export'],{exact:true}),'export settings label');
   try{await backgroundValue(a,loc,'transparent');}
   catch(e){await backgroundDiagnostics(a,loc);throw e;}
   await a.screenshot({path:out+'/appearance-'+loc+'.png',fullPage:true});
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['nav.compare'],exact:true}),'comparison after switch');
   const target=a.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
   if(!(await target.filter({visible:true}).count()))await nav(a,'_r219_group_Climate');
   await nav(a,'_r220_page_Temperature');
   await unique(a,a.getByRole('heading',{name:temperatureHeading[loc],exact:true}),'temperature route');
   await assertTransparentPlot(a,loc);
   await filterRange(a,loc,'year');
   await verifyMonths(a,loc);
   const overlay=a.getByTestId('stSidebar').locator('.st-key-_r220_page_Time_Series_and_Overlay button');
   if(!(await overlay.filter({visible:true}).count()))await nav(a,'_r219_group_Explore');
   await nav(a,'_r220_page_Time_Series_and_Overlay');
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['public.overlay_header'],exact:true}),'overlay heading '+loc);
   const overlayHost=a.locator('.st-key-overlay_display_mode__i18n_'+loc);
   await unique(a,overlayHost.getByText(catalogs[loc]['public.display_mode'],{exact:true}),'overlay display label '+loc);
   await unique(a,a.locator('.st-key-overlay_variable_0__i18n_'+loc).getByRole('combobox'),'overlay series selector '+loc);
   await unique(a,a.getByText(catalogs[loc]['public.overlay_note'],{exact:true}),'overlay interpretation '+loc);
   await a.screenshot({path:out+'/overlay-'+loc+'.png',fullPage:true});
   // Select real canonical analysis routes; assert localized runtime content.
   async function chooseAnalysis(key){
     const host=a.locator('.st-key-p4_overlay_analysis__i18n_'+loc);
     const combo=await unique(a,host.getByRole('combobox'),'overlay analysis '+loc);
     await combo.click();
     const option=a.getByRole('option',{name:catalogs[loc][key],exact:true});
     await a.waitForTimeout(300);
     if(!(await option.filter({visible:true}).count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
     await (await unique(a,option,'analysis option '+loc+' '+key,15000)).click();await settle(a);
   }
   await chooseAnalysis('public.multivariate');
   await unique(a,a.locator('.st-key-p4_multi_view__i18n_'+loc).getByRole('combobox'),'multivariate selector '+loc);
   await unique(a,a.locator('.st-key-p4_corr_quantities__i18n_'+loc).getByText(catalogs[loc]['extended.quantities'],{exact:true}),'correlation variables '+loc);
   const main=a.getByTestId('stMain');
   await unique(a,main.getByText(catalogs[loc]['extended.correlation_method'],{exact:false}),'correlation interpretation '+loc);
   await a.screenshot({path:out+'/correlation-'+loc+'.png',fullPage:true});
   await chooseAnalysis('public.event_viewer');
   await unique(a,a.locator('.st-key-p4_viewer_quantity__i18n_'+loc).getByRole('combobox'),'critical-event quantity '+loc);
   await unique(a,a.locator('.st-key-p4_viewer_direction__i18n_'+loc).getByText(catalogs[loc]['extended.event_type'],{exact:true}),'critical-event type '+loc);
   await a.screenshot({path:out+'/critical-event-'+loc+'.png',fullPage:true});
   await chooseAnalysis('public.overlay_view');
   await unique(a,a.locator('.st-key-overlay_variable_0__i18n_'+loc).getByRole('combobox'),'restored overlay '+loc);
   await nav(a,'_r219_nav_Report_button');
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['report.global.title'],exact:true}),'report title');
   await unique(a,a.getByRole('button',{name:catalogs[loc]['report.global.generate_html'],exact:true}),'HTML generation control');
   const after=await inspect(a,'report-'+loc);
   assert.deepEqual(after.saved,saved.saved,'saved diagrams changed '+loc);
   // Export the actual saved diagram; do not generate fixture-only reports.
   // The captured diagram remains immutable while the report shell follows locale.
   const mainReport=a.getByTestId('stMain');
   async function downloadReport(format){
     const key='report.global.generate_'+format,downloadKey='report.global.download_'+format;
     const generate=mainReport.getByRole('button',{name:catalogs[loc][key],exact:true});
     const download=mainReport.getByRole('button',{name:catalogs[loc][downloadKey],exact:true});
     if(await generate.filter({visible:true}).count()){
       await (await unique(a,generate,'generate '+format+' '+loc)).click();
     }
     const target=await unique(a,download,'download '+format+' '+loc,180000);
     const [event]=await Promise.all([a.waitForEvent('download',{timeout:120000}),target.click()]);
     const file=out+'/journey-'+loc+'.'+format;await event.saveAs(file);
     return fs.readFile(file);
   }
   const htmlBytes=await downloadReport('html');
   const html=htmlBytes.toString('utf8');
   assert.ok(html.includes("<html lang='"+loc+"'>"),'wrong HTML locale '+loc);
   assert.ok(html.includes("<title>"+catalogs[loc]['report.global.assessment']+"</title>"),'wrong localized report title '+loc);
   assert.ok(html.includes(catalogs[loc]['report.global.print']),'missing localized print control '+loc);
   const pdf=await downloadReport('pdf');
   assert.equal(pdf.subarray(0,5).toString('ascii'),'%PDF-','invalid PDF '+loc);
   assert.ok(pdf.length>1000,'empty PDF '+loc);
   const pdfText=execFileSync('pdftotext',['-enc','UTF-8',out+'/journey-'+loc+'.pdf','-'],{encoding:'utf8'}).normalize('NFC').replace(/\s+/gu,' ');
   assert.ok(pdfText.includes(catalogs[loc]['report.global.assessment'].normalize('NFC')),'missing localized PDF title '+loc);
   const exported=await inspect(a,'after-export-'+loc);
   assert.deepEqual(exported.saved,saved.saved,'export mutated frozen diagrams '+loc);
   await heading(other,'en');
   rows[loc]={saved:after.saved.length,unchanged:true,concurrentEnglish:true,transparentRetained:true,transparentRendered:true,filterRangeRetained:true,monthsRetained:true,htmlDownloaded:true,pdfDownloaded:true,pdfLocalizedTitle:true,capturePreservedAfterExport:true};
   await a.screenshot({path:out+'/report-'+loc+'.png',fullPage:true});
   await nav(a,'_r219_service_button');
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['nav.service'],exact:true}),'service heading');
   await unique(a,a.getByRole('button',{name:catalogs[loc]['settings.reset_session'],exact:true}),'localized reset control');
   assert.ok(await a.getByRole('button',{name:catalogs[loc]['settings.reset_session'],exact:true}).isDisabled());
   await a.screenshot({path:out+'/service-'+loc+'.png',fullPage:true});
   await (await unique(a,a.locator('.st-key-_r219_service_back button'),'service back')).click();await settle(a);
   await comparison(a,loc);await tab(a,loc,'summary');
   const again=await inspect(a,'comparison-'+loc);
   assert.equal(again.displayed[0].arrays,before.displayed[0].arrays);
   console.log('PASS cross-page locale '+loc);
 }
 // Exercise the reverse selection and restoration without changing scientific state.
 await chooseBackground(a,'en','white');
 await chooseBackground(a,'en','transparent');
 await ca.close();await cb.close();
}catch(e){
 console.error(e.stack||e);
 for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries()){
   try{await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true});}catch{}
 }
 throw e;
}finally{await browser.close();await fs.writeFile(out+'/summary.json',JSON.stringify(rows,null,2));}
