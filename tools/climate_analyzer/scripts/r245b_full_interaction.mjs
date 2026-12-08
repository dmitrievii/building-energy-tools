// Complete real Streamlit control interaction, not standalone Plotly timing.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const dir='artifacts/r245b';await fs.mkdir(dir,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({locale:'en-US',viewport:{width:1280,height:900}});
const evidence=[];
const selector='.st-key-_r245b_interaction_receipt';
const control=page.locator('.st-key-explorer_temperature_chart_type__i18n_en').filter({visible:true});
async function committed(previous,view){
 const handle=await page.waitForFunction(({selector,previous,view})=>{
   const els=[...document.querySelectorAll(selector)].filter(el=>el.getClientRects().length);
   if(els.length!==1)return false;
   let r;try{r=JSON.parse(els[0].innerText);}catch{return false;}
   if(r.run===previous)return false;
   const graphs=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(el=>el.getBoundingClientRect().width>0&&el.getBoundingClientRect().height>0&&el._fullLayout&&el.data?.length);
   const g=graphs.find(el=>el._fullLayout?.meta?.r245b_benchmark_run===r.run);
   if(!g)return false;
   const types=g.data.map(t=>t.type||'scatter');
   const title=String(g._fullLayout.title?.text||'');
   const correct=view==='initial'?true:view==='Heat map'?types.includes('heatmap'):
     view==='Duration curve'?types.includes('scatter')&&(/duration|frequency/i.test(g._fullLayout.xaxis?.title?.text||'')):
     view==='Histogram'?types.includes('histogram')||types.includes('bar'):
     view==='Monthly boxplot'?types.includes('box'):false;
   return correct?{...r,types,title}:false;
 },{selector,previous,view},{timeout:180000});
 const r=await handle.jsonValue();await handle.dispose();
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 assert.equal(await page.getByTestId('stException').count(),0);
 return r;
}
async function choose(view){
 const opt=page.getByRole('option',{name:view,exact:true}).filter({visible:true});
 const combo=control.getByRole('combobox').filter({visible:true});
 for(const open of [
   async()=>{const b=control.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:4000});},
   async()=>{await combo.focus();await combo.press('ArrowDown');},
   async()=>{await combo.click({timeout:4000});}
 ]){
   if(await opt.count()===1)break;
   try{await open();await opt.waitFor({state:'visible',timeout:3000});}catch{}
 }
 assert.equal(await opt.count(),1,'Native chart choice not uniquely available: '+view);
 await opt.click({timeout:5000});
}
try{
 const started=performance.now();
 await page.goto('http://127.0.0.1:8513');
 let previous=await committed(null,'initial');
 evidence.push({view:'initial',wall_seconds:(performance.now()-started)/1000,...previous});
 await control.waitFor({state:'visible',timeout:120000});
 for(const pass of ['cold','warm']){
   for(const view of ['Heat map','Duration curve','Histogram','Monthly boxplot']){
     const start=performance.now();
     await choose(view);
     const r=await committed(previous.run,view);
     const wall=(performance.now()-start)/1000;
     assert.equal(r.rows,previous.rows,'Active fixture changed');
     assert.ok(r.server_seconds>=0&&Number.isFinite(wall));
     if(view==='Duration curve'&&r.rows>=20000){
       assert.ok(r.chart.traces[0].duration,'Exact compressed duration did not reach actual application');
       assert.ok(r.chart.traces[0].vertices<r.chart.traces[0].duration.count*.5);
     }
     if(view==='Histogram'&&r.rows>=100000)assert.equal(r.chart.traces[0].reduction,'histogram');
     evidence.push({pass,view,wall_seconds:wall,...r});
     console.log('R245B FULL INTERACTION '+JSON.stringify(evidence.at(-1)));
     await fs.writeFile(dir+'/interactions.json',JSON.stringify(evidence,null,2));
     previous=r;
   }
 }
 await page.screenshot({path:dir+'/final.png',fullPage:true});
}catch(e){
 await fs.writeFile(dir+'/failure.json',JSON.stringify({error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),evidence},null,2));
 await page.screenshot({path:dir+'/failure.png',fullPage:true}).catch(()=>{});
 throw e;
}finally{await browser.close();}
