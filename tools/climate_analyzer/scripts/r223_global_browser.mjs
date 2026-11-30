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
 const appearance=await unique(a,a.getByText(catalogs.en['settings.appearance'],{exact:true}),'appearance expander');
 await appearance.click();await settle(a);
 const bg=a.locator('.st-key-chart_presentation_background');
 await (await unique(a,bg.getByRole('combobox'),'background choice')).click();
 await (await unique(a,a.getByRole('option',{name:'Transparent',exact:true}),'transparent')).click();await settle(a);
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
   const bgValue=a.locator('.st-key-chart_presentation_background').getByText(catalogs[loc]['settings.transparent'],{exact:true});
   await unique(a,bgValue,'retained transparent setting');
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['nav.compare'],exact:true}),'comparison after switch');
   const target=a.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
   if(!(await target.filter({visible:true}).count()))await nav(a,'_r219_group_Climate');
   await nav(a,'_r220_page_Temperature');
   await unique(a,a.getByRole('heading',{name:temperatureHeading[loc],exact:true}),'temperature route');
   await nav(a,'_r219_nav_Report_button');
   await unique(a,a.getByRole('heading',{name:catalogs[loc]['report.global.title'],exact:true}),'report title');
   await unique(a,a.getByRole('button',{name:catalogs[loc]['report.global.generate_html'],exact:true}),'HTML generation control');
   const after=await inspect(a,'report-'+loc);
   assert.deepEqual(after.saved,saved.saved,'saved diagrams changed '+loc);
   await heading(other,'en');
   rows[loc]={saved:after.saved.length,unchanged:true,concurrentEnglish:true};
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
 await ca.close();await cb.close();
}finally{await browser.close();await fs.writeFile(out+'/summary.json',JSON.stringify(rows,null,2));}
