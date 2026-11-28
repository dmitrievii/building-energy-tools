// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
const out='artifacts/i18n/browser';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8513';
const langs={en:['English','Upload an EPW weather file','Climate','Temperature'],de:['Deutsch','EPW-Wetterdatei hochladen','Klima','Temperatur'],es:['Español','Cargar un archivo meteorológico EPW','Clima','Temperatura'],ru:['Русский','Загрузить метеофайл EPW','Климат','Температура']};
const temperatureHeading={en:'Temperature and extremes',de:'Temperatur und Extremwerte',es:'Temperatura y extremos',ru:'Температура и экстремальные значения'};
const evidence=[];
let failed=false;
async function unique(p,loc,label,timeout=90000){
 const deadline=Date.now()+timeout;
 const visible=loc.filter({visible:true});
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception during '+label);
   if(await visible.count()===1)return visible;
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
 const uploader=await unique(p,p.getByTestId('stFileUploader'),'EPW uploader');
 // Scope the hidden native input to the unique visible uploader.
 await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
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
try{
 const ca=await browser.newContext(),cb=await browser.newContext();
 const a=await ca.newPage(),b=await cb.newPage();
 await Promise.all([a.goto(url),b.goto(url)]);
 await Promise.all([heading(a,'en'),heading(b,'en')]);
 for(const lang of ['de','es','ru','en']){
   await switchTo(a,lang);await heading(a,lang);await heading(b,'en');
   evidence.push('source shell and concurrent English isolation '+lang);
 }
 await switchTo(a,'de');await heading(a,'de');
 await upload(a);await temperature(a,'de');
 // Save a chart in the English analysis page; the shell language must not
 // change the active route or discard the report.
 await a.getByTestId('stMain').getByRole('button',{name:'Add to report',exact:true}).first().click();
 await settle(a);
 await unique(a,a.getByText('Bericht · 1 gespeichertes Diagramm',{exact:true}),'German report count');
 for(const lang of ['es','ru','en']){
   await switchTo(a,lang);
   await unique(a,a.getByRole('heading',{name:temperatureHeading[lang],exact:true}),'same analysis route after switch');
   const btn=await unique(a,a.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button'),'same route ID');
   if(!(await btn.innerText()).includes(langs[lang][3]))throw Error('Navigation label mismatch');
   const counts={es:'Informe · 1 diagrama guardado',ru:'Отчёт · 1 сохранённая диаграмма',en:'Report · 1 saved diagrams'};
   await unique(a,a.getByText(counts[lang],{exact:true}),'saved report retained '+lang);
   await heading(b,'en');
   evidence.push('active EPW, route and report retained '+lang);
 }
 await switchTo(a,'ru');await source(a);await heading(a,'ru');
 await unique(a,a.locator('.st-key-_r223_choose_different_climate button'),'active climate retained');
 await a.reload();await heading(a,'en');
 evidence.push('full reload defaults to English');
 await ca.close();await cb.close();
}catch(e){
 failed=true;console.error(e.stack||e);
 for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});
}finally{
 await fs.writeFile(out+'/summary.json',JSON.stringify({failed,evidence},null,2));
 await browser.close();
}
if(failed)process.exit(1);
