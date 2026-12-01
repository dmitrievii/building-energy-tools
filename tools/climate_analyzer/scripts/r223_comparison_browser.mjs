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
async function captureComparison(p,loc,key,caseKey=key,choice=null){
 await tab(p,loc,key);
 if(choice)await chooseOption(p,choice[0],catalogs[loc][choice[1]]);
 await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
 const prior=await inspect(p,loc+'-'+caseKey);
 const rows=prior.displayed.filter(r=>r.key.startsWith('p6_capture_Compare Climates_'));
 assert.ok(rows.length>=1,'Comparison capture unavailable '+key);
 const row=rows[0];
 if(loc==='en')refs[caseKey]=row;
 else {assert.ok(refs[caseKey],'English reference evidence missing for '+caseKey);assert.equal(row.arrays,refs[caseKey].arrays,loc+' '+key+' physical arrays');assert.notEqual(row.interpretation,refs[caseKey].interpretation);}
 const buttons=p.getByTestId('stMain').getByRole('button',{name:captureNames[loc],exact:true}).filter({visible:true});
 assert.equal(await buttons.count(),rows.length);
 await buttons.first().click();await settle(p);
 const after=await inspect(p,loc+'-'+caseKey+'-saved');
 assert.equal(after.capture.key,row.key);assert.deepEqual(after.capture.before,after.capture.saved);
 for(const field of ['figure','layout','arrays','interpretation'])assert.equal(after.capture.before[field],row[field]);
 cases[loc+':'+caseKey]={arrays:row.arrays,interpretation:row.interpretation};
 await p.screenshot({path:out+'/'+loc+'-'+caseKey+'.png',fullPage:true});
 console.log('PASS '+loc+' '+caseKey);
}
// Continue independent configurations after a failed route. Reopen a fresh
// real session only after a failure; do not suppress any assertion or error.
const plan=[
 ...['summary','temperature','humidity','solar','wind','nv','passive','quality','difference'].map(key=>[key,key,null,null]),
 ['temperature','temperature-duration','compare_temp_chart','compare.temp_duration'],
 ['humidity','humidity-duration','compare_moist_chart','compare.moist_duration'],
 ['humidity','psychrometric','compare_moist_chart','compare.psych'],
 ['solar','solar-duration','compare_solar_chart','compare.radiation_duration'],
 ['wind','wind-rose','compare_wind_chart','compare.rose'],
 ['nv','nv-ranking','e9d_nv_view','compare.d9_rank'],
 ['passive','passive-ranking','r223_passive_compare_chart','passive_compare.ranking']
];
const failures={};
try{
 for(const loc of Object.keys(langs)){
   let ctx=null,p=null;
   async function open(){
     ctx=await browser.newContext({acceptDownloads:true});p=await ctx.newPage();
     await p.goto(url);await heading(p,'en');await switchTo(p,loc);await heading(p,loc);await upload(p);
     await comparison(p,loc);await basket(p,loc);
   }
   for(const [tabKey,caseKey,widget,msgKey] of plan){
     try{
       if(!ctx)await open();
       await captureComparison(p,loc,tabKey,caseKey,widget?[widget,msgKey]:null);
     }catch(e){
       failed=true;failures[loc+':'+caseKey]=String(e);console.error(loc,caseKey,e);
       if(p){
         const diagnostic={url:p.url(),headings:await p.getByRole('heading').allTextContents().catch(()=>[]),tabs:await p.getByRole('tab').allTextContents().catch(()=>[]),main:await p.getByTestId('stMain').innerText().catch(()=>'' )};
         await fs.writeFile(out+'/'+loc+'-'+caseKey+'-diagnostic.json',JSON.stringify(diagnostic,null,2));
         await p.screenshot({path:out+'/'+loc+'-'+caseKey+'-failure.png',fullPage:true}).catch(()=>{});
       }
       if(ctx)await ctx.close();
       ctx=null;p=null;
     }
   }
   if(ctx)await ctx.close();
 }
}finally{await browser.close();await fs.writeFile(out+'/summary.json',JSON.stringify({failed,cases,failures},null,2));}
if(failed)process.exit(1);
