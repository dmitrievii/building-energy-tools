// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/comparison-browser';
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
async function comparison(p){
 const target=p.getByTestId('stSidebar').locator('.st-key-_r220_page_Compare_Climates button');
 if(!(await target.filter({visible:true}).count()))await nav(p,'_r219_group_Explore');
 await nav(p,'_r220_page_Compare_Climates');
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
async function captureComparison(p,loc,key){
 await tab(p,loc,key);
 await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
 const prior=await inspect(p,loc+'-'+key);
 const rows=prior.displayed.filter(r=>r.key.startsWith('p6_capture_Compare Climates_'));
 assert.ok(rows.length>=1,'Comparison capture unavailable '+key);
 const row=rows[0];
 if(loc==='en')refs[key]=row;
 else {assert.equal(row.arrays,refs[key].arrays,loc+' '+key+' physical arrays');assert.notEqual(row.interpretation,refs[key].interpretation);}
 const buttons=p.getByTestId('stMain').getByRole('button',{name:captureNames[loc],exact:true}).filter({visible:true});
 assert.equal(await buttons.count(),rows.length);
 await buttons.first().click();await settle(p);
 const after=await inspect(p,loc+'-'+key+'-saved');
 assert.equal(after.capture.key,row.key);assert.deepEqual(after.capture.before,after.capture.saved);
 for(const field of ['figure','layout','arrays','interpretation'])assert.equal(after.capture.before[field],row[field]);
 cases[loc+':'+key]={arrays:row.arrays,interpretation:row.interpretation};
 await p.screenshot({path:out+'/'+loc+'-'+key+'.png',fullPage:true});
 console.log('PASS '+loc+' '+key);
}
try{
 for(const loc of Object.keys(langs)){
   const ctx=await browser.newContext({acceptDownloads:true});const p=await ctx.newPage();
   try{
     await p.goto(url);await heading(p,'en');await switchTo(p,loc);await heading(p,loc);await upload(p);
     await comparison(p);await basket(p,loc);
     for(const key of ['summary','temperature','humidity','solar','wind','nv','passive','quality'])await captureComparison(p,loc,key);
     await tab(p,loc,'difference');
     await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
     await p.screenshot({path:out+'/'+loc+'-difference.png',fullPage:true});
   }catch(e){failed=true;console.error(loc,e);await p.screenshot({path:out+'/'+loc+'-failure.png',fullPage:true}).catch(()=>{});}
   finally{await ctx.close();}
 }
}finally{await browser.close();await fs.writeFile(out+'/summary.json',JSON.stringify({failed,cases},null,2));}
if(failed)process.exit(1);
