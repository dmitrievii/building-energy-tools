// Complete real Streamlit control interaction, not standalone Plotly timing.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const dir='artifacts/r245b';await fs.mkdir(dir,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
import * as census from './r246a_browser_probe.mjs';
const width=Number(process.env.IGE_R247A_WIDTH||1280);
const page=await browser.newPage({locale:'en-US',viewport:{width,height:900}});
const metrics=await page.context().newCDPSession(page);
await metrics.send('Performance.enable');
async function browserMemory(){
 const [p,d]=await Promise.all([metrics.send('Performance.getMetrics'),metrics.send('Memory.getDOMCounters')]);
 return {viewport:width,...Object.fromEntries(p.metrics.filter(m=>['JSHeapUsedSize','JSHeapTotalSize'].includes(m.name)).map(m=>[m.name,m.value])),...d};
}
await census.attach(page);
const evidence=[];
const integrated=process.env.IGE_R247Q_CENSUS==='1';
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
   if(!correct)return false;
   let calendar=null;
   if(view==='Heat map'){
     const idx=g.data.findIndex(t=>t.type==='heatmap');
     const t=g.data[idx],cd=g.calcdata?.[idx]?.[0],contract=t.meta?.r245c_regular_calendar;
     if(!cd?.z)return false;
     const sample=(row,col)=>cd.z[row]?.[col]??null;
     calendar={contract:contract??null,axis:g._fullLayout.xaxis.type,
       shape:[cd.z.length,cd.z[0]?.length],edges:cd.x?.length,
       first_edge:cd.x?.[0],last_edge:cd.x?.at(-1),
       sample:[sample(0,0),sample(0,1),sample(1,3),sample(cd.z.length-1,cd.z[0].length-1)],
       contour:types.includes('contour'),progressive:g._fullLayout.meta?.r247e_progressive??null};
   }
   return {...r,types,title,calendar};
 },{selector,previous,view},{timeout:180000});
 const r=await handle.jsonValue();await handle.dispose();
 if(r.calendar){
   // Verify every plotted cell, not a few sampled cells. Normalize missing
   // values to one IEEE-754 quiet NaN encoding on both runtimes.
   const digest=await page.evaluate(async run=>{
     const g=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].find(el=>el._fullLayout?.meta?.r245b_benchmark_run===run);
     const i=g.data.findIndex(t=>t.type==='heatmap');
     const z=g.calcdata[i][0].z;
     const bytes=new ArrayBuffer(z.length*z[0].length*8),view=new DataView(bytes);
     let offset=0;
     for(const row of z)for(const v of row){
       if(typeof v==='number'&&Number.isFinite(v))view.setFloat64(offset,v,true);
       else{view.setUint32(offset,0,true);view.setUint32(offset+4,0x7ff80000,true);}
       offset+=8;
     }
     return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
   },r.run);
   const canonical=r.chart.presentation.traces.find(t=>t.type==='heatmap').matrix_sha256;
   assert.equal(digest,canonical,'Browser matrix changed a scientific value or missing cell');
   r.calendar.matrix_parity='PASS';
 }
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 assert.equal(await page.getByTestId('stException').count(),0);
 r.browser_memory=await browserMemory();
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
     const r=await census.track(page,'analysis.chart',async()=>{
       await choose(view);
       return committed(previous.run,view);
     },{detail:view,boundary:'native selector to matching rendered chart'});
     const wall=(performance.now()-start)/1000;
     assert.equal(r.rows,previous.rows,'Active fixture changed');
     assert.ok(r.server_seconds>=0&&Number.isFinite(wall));
     if(view==='Duration curve'&&r.rows>=20000){
       assert.ok(r.chart.traces[0].duration,'Exact compressed duration did not reach actual application');
       assert.ok(r.chart.traces[0].vertices<r.chart.traces[0].duration.count*.5);
     }
     if(view==='Histogram'&&r.rows>=100000)assert.equal(r.chart.traces[0].reduction,'histogram');
     if(view==='Heat map'&&r.rows>=100000){
       const g=r.calendar,c=g.contract;
       if(integrated){
         assert.equal(g.progressive?.mode,'monthly');
         assert.equal(g.contour,false);
         assert.deepEqual(g.shape,[24,r.rows===411456?564:1200]);
         assert.deepEqual(r.chart.presentation.r247e_source.shape,[24,r.rows/24]);
         assert.equal(g.axis,'date');
       }else{
       assert.ok(c,'Expected compact date transport for large daily heatmap');
       assert.equal(g.contour,false,'Default large grid must not duplicate contour matrix');
       assert.equal(r.chart.presentation.mode,'Tiles');
       assert.equal(g.axis,'date');
       assert.deepEqual(g.shape,[c.rows,c.columns]);
       assert.equal(g.edges,c.columns+1);
       assert.equal(g.first_edge,Date.parse(c.first+'T00:00:00Z')-43200000);
       assert.equal(g.last_edge,Date.parse(c.last+'T00:00:00Z')+43200000);
       assert.equal(g.sample[0],null,'Missing first observation must stay missing');
       }
     }
     evidence.push({pass,view,wall_seconds:wall,...r});
     console.log('R245B FULL INTERACTION '+JSON.stringify(evidence.at(-1)));
     await fs.writeFile(dir+'/interactions.json',JSON.stringify(evidence,null,2));
     previous=r;
   }
 }
 if(previous.rows>=100000&&!integrated){
   await choose('Heat map');
   previous=await committed(previous.run,'Heat map');
   const modes=page.getByTestId('stRadio').filter({hasText:'Heat-map visualization'}).filter({visible:true});
   await modes.waitFor({state:'visible',timeout:30000});
   const comparison=[];
   for(const mode of ['Contours','Tiles']){
     const start=performance.now();
     const option=modes.getByText(mode,{exact:true}).filter({visible:true});
     assert.equal(await option.count(),1,'Expected unique native heatmap mode '+mode);
     await option.click();
     const r=await committed(previous.run,'Heat map');
     const wall=(performance.now()-start)/1000;
     assert.equal(r.chart.presentation.mode,mode);
     assert.equal(r.calendar.contour,mode==='Contours');
     assert.equal(r.calendar.matrix_parity,'PASS');
     assert.equal(!!r.calendar.contract,mode==='Tiles');
     comparison.push({mode,wall_seconds:wall,...r});
     console.log('R245C CONTROLLED HEATMAP '+JSON.stringify(comparison.at(-1)));
     await fs.writeFile(dir+'/mode-comparison.json',JSON.stringify(comparison,null,2));
     previous=r;
   }
 }
 await page.screenshot({path:dir+'/final.png',fullPage:true});
}catch(e){
 await fs.writeFile(dir+'/failure.json',JSON.stringify({error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),evidence},null,2));
 await page.screenshot({path:dir+'/failure.png',fullPage:true}).catch(()=>{});
 throw e;
}finally{await census.save();await browser.close();}
