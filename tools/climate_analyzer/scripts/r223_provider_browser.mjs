// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/global-browser/provider';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8518';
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

const catalogs={};
for(const loc of Object.keys(langs))catalogs[loc]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+loc+'.json','utf8'));
async function state(p){
 const el=await unique(p,p.getByText(/^F3B:/),'request evidence');
 return JSON.parse((await el.innerText()).slice(4));
}
const cases={};
try{
 for(const resource of ['klima-v2-10min','klima-v2-1h','klima-v2-1m']){
   const context=await browser.newContext(),p=await context.newPage();
   await p.goto(url+'/?resource='+resource);await settle(p);
   let canonical=null,count=0;
   for(const loc of ['en','de','es','ru','en']){
     await switchTo(p,loc);
     const cat=catalogs[loc],before=await state(p);
     assert.equal(before.calls,count,'locale change triggered transport');
     if(canonical)assert.deepEqual(before.committed,canonical,'locale change mutated committed request');
     if(resource==='klima-v2-1m')assert.equal(before.epoch,0,'locale change reset catalogue');
     await unique(p,p.getByText(cat['provider.from_date'],{exact:true}),'localized start date');
     await unique(p,p.getByText(cat['provider.through_date'],{exact:true}),'localized end date');
     const submit=await unique(p,p.getByRole('button',{name:cat['provider.load_interval'],exact:true}),'localized submit');
     await submit.click();await settle(p);
     const after=await state(p);count++;
     assert.equal(after.calls,count,'submit must cause exactly one transport');
     assert.equal(after.committed.resource_id,resource);
     assert.equal(after.committed.station_id,'105');
     assert.equal(after.committed.start_date,'2020-01-01');
     assert.equal(after.committed.end_date,'2020-12-31');
     assert.deepEqual(after.committed.provider_parameters,[resource==='klima-v2-1m'?'tl_mittel':'tl']);
     assert.deepEqual(after.committed.quality_flags,[resource==='klima-v2-1m'?'tl_mittel_flag':'tl_flag']);
     assert.deepEqual(after.transport.variables,after.committed.provider_parameters);
     if(canonical)assert.deepEqual(after.committed,canonical);
     canonical=after.committed;cases[resource+':'+loc]={request:canonical,oneTransport:true,noLocaleTransport:true};
     await p.screenshot({path:out+'/'+resource+'-'+loc+'.png',fullPage:true});
     console.log('PASS provider '+resource+' '+loc);
   }
   await context.close();
 }
}finally{await browser.close();await fs.writeFile(out+'/summary.json',JSON.stringify(cases,null,2));}
