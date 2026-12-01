// R2.25 actual browser preference round trips, separate contexts, and mobile.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/i18n/r225';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8513';
const key='ige.climate-analyzer.language.v1';
const rows=[];
const trigger=p=>p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton');
const headings={en:'Upload an EPW weather file',de:'EPW-Wetterdatei hochladen',es:'Cargar un archivo meteorológico EPW',ru:'Загрузить метеофайл EPW'};
async function check(p,locale,label){
 await p.getByRole('heading',{name:headings[locale],exact:true}).waitFor({timeout:90000});
 await p.waitForFunction(code=>document.querySelector('.st-key-_ige_language_header [data-testid="stPopoverButton"]')?.textContent.includes(code),locale.toUpperCase(),{timeout:90000});
 assert.equal(await p.getByTestId('stException').count(),0);
 rows.push({label,locale});
}
async function select(p,mode){
 const side=p.getByTestId('stSidebar');
 const box=await side.boundingBox();
 if(!box||box.x+box.width<10||await side.getAttribute('aria-expanded')==='false'){
   await p.locator('[data-testid="stSidebarCollapsedControl"] button,[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"]').filter({visible:true}).first().click({timeout:30000});
 }
 const button=p.locator('.st-key-_ige_i18n_choose_'+mode+' button');
 if(!(await button.isVisible()))await trigger(p).click();
 await button.click();
 await p.waitForFunction(([k,m])=>localStorage.getItem(k)===m,[key,mode],{timeout:90000});
 if(await button.isVisible())await p.keyboard.press('Escape');
}
async function scenario(locale,tags,expected,width=1440){
 const c=await browser.newContext({locale,viewport:{width,height:900},hasTouch:width<600});
 await c.addInitScript(tags=>Object.defineProperty(navigator,'languages',{get:()=>tags}),tags);
 const p=await c.newPage();
 try{
   await p.goto(url);
   await check(p,expected,'first visit '+tags.join(','));
   // Wait for the real bridge to deliver the browser locale before user actions.
   await p.locator('iframe[title*="ige_climate_language_v1"]').first().waitFor({state:'attached',timeout:90000});
   await select(p,'ru');await check(p,'ru','manual override');
   await p.reload();await check(p,'ru','reload manual');
   await p.close();
   const q=await c.newPage();await q.goto(url);await check(q,'ru','new tab manual');
   await select(q,'auto');await check(q,expected,'restore automatic');
   await q.reload();await check(q,expected,'reload automatic');
   await q.screenshot({path:out+'/'+locale+'-'+width+'.png'});
 }finally{await c.close();}
}
try{
 await scenario('de-AT',['de-AT','en-US'],'de',390);
 await scenario('en-US',['en-US'],'en');
 await scenario('fr-FR',['fr-FR','es-MX','de-AT'],'es');
 await scenario('fr-FR',['fr-FR','ja-JP'],'en');
 await scenario('ru-RU',['ru-RU'],'ru');
 assert.equal(rows.length,30);
 console.log('PASS 30 real browser preference checks');
}finally{
 await fs.writeFile(out+'/summary.json',JSON.stringify({rows},null,2));
 await browser.close();
}
