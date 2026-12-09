// R2.47E paired real-application qualification, source and browser matrix parity.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const width=Number(process.env.IGE_R247E_WIDTH||1280);
const years=Number(process.env.IGE_R245B_BROWSER_YEARS||47);
const candidate=process.env.IGE_R247E_PROGRESSIVE_HEATMAP==='1';
const dir=process.env.IGE_R247E_OUT||'artifacts/r247e';
await fs.mkdir(dir,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({locale:'en-US',viewport:{width,height:900}});
const cdp=await page.context().newCDPSession(page);await cdp.send('Performance.enable');await cdp.send('Network.enable');
let ws=0;cdp.on('Network.webSocketFrameReceived',e=>ws+=e.response.opcode===2?Buffer.from(e.response.payloadData,'base64').length:Buffer.byteLength(e.response.payloadData||''));
const evidence=[],selector='.st-key-_r245b_interaction_receipt';
let previous=null,authority=null;
async function committed(view,mode,kind=null){
 const h=await page.waitForFunction(({selector,previous,view,mode,kind})=>{
  const els=[...document.querySelectorAll(selector)].filter(el=>el.getClientRects().length);
  if(els.length!==1)return false;
  let r;try{r=JSON.parse(els[0].innerText);}catch{return false;}
  if(r.run===previous)return false;
  const g=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].find(el=>el.getBoundingClientRect().width>0&&el._fullLayout?.meta?.r245b_benchmark_run===r.run&&el.data?.length);
  if(!g)return false;
  if(view==='initial')return r;
  const i=g.data.findIndex(t=>t.type==='heatmap'),ci=g.data.findIndex(t=>t.type==='contour');
  if(i<0||!g.calcdata?.[i]?.[0]?.z)return false;
  if((ci>=0)!==(mode!=='Tiles')||r.chart.presentation?.mode!==mode)return false;
  const t=g.data[i],cd=g.calcdata[i][0],p=g._fullLayout.meta.r247e_progressive??null,reg=t.meta?.r245c_regular_calendar??null;
  if(kind&&kind!=='full'&&p?.mode!==kind)return false;
  if(kind==='full'&&(!reg||p))return false;
  return {...r,calendar:{progressive:p,regular:reg,shape:[cd.z.length,cd.z[0]?.length],edges:cd.x?.length,
       first_edge:cd.x?.[0],last_edge:cd.x?.at(-1),contour:ci>=0,axis:g._fullLayout.xaxis.type}};
 },{selector,previous,view,mode,kind},{timeout:180000});
 const r=await h.jsonValue();await h.dispose();
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 if(view!=='initial'){
  const observed=await page.evaluate(async({run,kind})=>{
   const g=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].find(el=>el._fullLayout?.meta?.r245b_benchmark_run===run);
   const i=g.data.findIndex(t=>t.type==='heatmap'),ci=g.data.findIndex(t=>t.type==='contour');
   const cd=g.calcdata[i][0],z=cd.z,t=g.data[i],p=g._fullLayout.meta.r247e_progressive;
   async function digest(a){
    const bytes=new ArrayBuffer(a.length*a[0].length*8),view=new DataView(bytes);let offset=0;
    for(const row of a)for(const v of row){
     if(typeof v==='number'&&Number.isFinite(v))view.setFloat64(offset,v,true);
     else{view.setUint32(offset,0,true);view.setUint32(offset+4,0x7ff80000,true);}
     offset+=8;
    }
    return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
   }
   const out={digest:await digest(z)};
   if(ci>=0){
    // Plotly can internally interpolate missing values for its contour
    // path calculations, even while masking those gaps. Verify the input
    // matrix, not a private interpolation workspace.
    const raw=g.data[ci].z;
    let contour;
    if(raw?.bdata&&raw?.shape){
      const shape=String(raw.shape).split(',').map(Number);
      const bytes=Uint8Array.from(atob(raw.bdata),c=>c.charCodeAt(0));
      const values=new DataView(bytes.buffer);
      const size=raw.dtype==='f8'?8:raw.dtype==='f4'?4:0;
      if(!size||shape.length!==2||bytes.length!==shape[0]*shape[1]*size)throw Error('Unrecognized contour binary matrix');
      contour=Array.from({length:shape[0]},(_,i)=>Array.from({length:shape[1]},(_,j)=>size===8?values.getFloat64((i*shape[1]+j)*size,true):values.getFloat32((i*shape[1]+j)*size,true)));
    }else if(raw?.length&&raw[0]?.length)contour=raw;
    else if(g._fullData[ci]?.z?.length&&g._fullData[ci].z[0]?.length)contour=g._fullData[ci].z;
    else throw Error('Missing published contour input matrix');
    if(g._fullData[ci].connectgaps!==false)throw Error('Contour gap semantics changed');
    out.contour_digest=await digest(contour);
   }
   if(kind==='full'){
    // Independently summarize the actual original browser matrix, then
    // compare later overview and native window, not just server receipts.
    const first=Date.parse(t.meta.r245c_regular_calendar.first+'T00:00:00Z');
    const groups=[];let prior=null;
    for(let j=0;j<z[0].length;j++){
     const d=new Date(first+j*86400000).toISOString().slice(0,7);
     if(d!==prior){groups.push({first:j,last:j+1,month:d});prior=d;}else groups.at(-1).last=j+1;
    }
    const means=z.map(row=>groups.map(g=>{
     let sum=0,n=0;for(let j=g.first;j<g.last;j++){const v=row[j];if(typeof v==='number'&&Number.isFinite(v)){sum+=v;n++;}}
     return n?sum/n:null;
    }));
    const counts=z.map(row=>groups.map(g=>{let n=0;for(let j=g.first;j<g.last;j++)if(typeof row[j]==='number'&&Number.isFinite(row[j]))n++;return n;}));
    const detail=z.map(row=>row.slice(0,366)); // 1980 leap year
    const monthEdges=groups.map(g=>first+g.first*86400000-43200000).concat(first+z[0].length*86400000-43200000);
    out.authority={means,counts,detail_digest:await digest(detail),monthEdges};
   }
   if(kind==='monthly'){
    out.means=z;out.counts=t.customdata.map(row=>row.map(cell=>cell[1]));out.edges=cd.x;
   }
   return out;
  },{run:r.run,kind});
  const canonical=r.chart.presentation.traces.find(t=>t.type==='heatmap').matrix_sha256;
  assert.equal(observed.digest,canonical,'Browser matrix differs from published matrix');
  if(r.calendar.contour)assert.equal(observed.contour_digest,canonical,'Contour matrix differs from exact daily cells');
  r.calendar.matrix_parity='PASS';
  r.calendar.digest=observed.digest;
  if(kind==='full'){
   assert.deepEqual(r.calendar.shape,[24,years===47?17144:36525]);
   authority={...observed.authority,sha:observed.digest};
  }
  if(candidate){
   const source=r.chart.presentation.r247e_source;
   assert(source&&source.shape[0]===24&&source.shape[1]===(years===47?17144:36525));
   if(authority)assert.equal(source.sha256,authority.sha,'Full scientific source changed');
   if(kind==='monthly'&&authority){
    assert.deepEqual(observed.counts,authority.counts);
    assert.deepEqual(observed.edges,authority.monthEdges);
    for(let i=0;i<observed.means.length;i++)for(let j=0;j<observed.means[i].length;j++){
      const a=observed.means[i][j],b=authority.means[i][j];
      if(b===null)assert.equal(a,null);
      else assert(typeof a==='number'&&Math.abs(a-b)<=1e-10);
    }
    r.calendar.independent_summary_parity='PASS';
   }
   if(kind==='daily'&&authority){
    assert.equal(observed.digest,authority.detail_digest);
    assert.equal(r.calendar.shape[1],366);
    r.calendar.independent_detail_parity='PASS';
   }
  }
 }
 assert.equal(await page.getByTestId('stException').count(),0);
 const perf=await cdp.send('Performance.getMetrics');
 r.heap=Object.fromEntries(perf.metrics.filter(m=>['JSHeapUsedSize','JSHeapTotalSize'].includes(m.name)).map(m=>[m.name,m.value]));
 previous=r.run;return r;
}
async function chooseHeatmap(){
 const control=page.locator('.st-key-explorer_temperature_chart_type__i18n_en').filter({visible:true});
 const opt=page.getByRole('option',{name:'Heat map',exact:true}).filter({visible:true});
 const combo=control.getByRole('combobox').filter({visible:true});
 for(const open of [
  async()=>{const b=control.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:4000});},
  async()=>{await combo.focus();await combo.press('ArrowDown');},
  async()=>{await combo.click({timeout:4000});}
 ]){
  if(await opt.count()===1)break;
  try{await open();await opt.waitFor({state:'visible',timeout:3000});}catch{}
 }
 assert.equal(await opt.count(),1);await opt.click({timeout:5000});
}
async function mode(label){await page.getByTestId('stRadio').filter({hasText:'Heat-map visualization'}).filter({visible:true}).getByText(label,{exact:true}).click();}
async function calendar(label){await page.getByTestId('stRadio').filter({hasText:'Calendar display'}).filter({visible:true}).getByText(label,{exact:true}).click();}
async function measure(name,action,view,hm,kind=null){
 const started=performance.now(),bytes=ws;await action();
 const r=await committed(view,hm,kind);
 evidence.push({operation:name,wall_seconds:(performance.now()-started)/1000,websocket_bytes:ws-bytes,...r});
 console.log('R247E BROWSER '+JSON.stringify(evidence.at(-1)));
 await fs.writeFile(dir+'/interactions.json',JSON.stringify({years,width,candidate,evidence},null,2));
}
try{
 await measure('initial',()=>page.goto('http://127.0.0.1:8513'),'initial',null);
 if(candidate){
  // First show monthly, then full tiles to establish independent authority,
  // then repeat overview and detail against that authority.
  await measure('monthly-cold',chooseHeatmap,'heatmap','Tiles','monthly');
  await measure('full-reference',()=>calendar('Full daily tiles'),'heatmap','Tiles','full');
  await measure('monthly',()=>calendar('Monthly overview'),'heatmap','Tiles','monthly');
  await measure('daily',()=>calendar('Daily detail'),'heatmap','Tiles','daily');
  await measure('contours',()=>mode('Contours'),'heatmap','Contours','daily');
  await measure('hybrid',()=>mode('Tiles + contour lines'),'heatmap','Tiles + contour lines','daily');
  await measure('daily-reset',()=>mode('Tiles'),'heatmap','Tiles','daily');
  await measure('full-reset',()=>calendar('Full daily tiles'),'heatmap','Tiles','full');
 }else{
  await measure('full',chooseHeatmap,'heatmap','Tiles','full');
  await measure('contours',()=>mode('Contours'),'heatmap','Contours');
  await measure('full-reset',()=>mode('Tiles'),'heatmap','Tiles','full');
 }
 if(candidate&&process.env.IGE_R247Q_REPORT_CAPTURE==='1'){
   // Capture from a reduced monthly screen, then verify the actual saved
   // full daily report snapshot using its independent readback receipt.
   await calendar('Monthly overview');
   const shown=await committed('heatmap','Tiles','monthly');
   assert.equal(shown.calendar.independent_summary_parity,'PASS');
   const add=page.getByRole('button',{name:'Add to report',exact:true}).filter({visible:true});
   assert.equal(await add.count(),1,'Expected one actual report capture control');
   const t=performance.now();await add.click();
   const locator=page.locator('.st-key-_r247q_report_capture_receipt').filter({visible:true});
   await locator.waitFor({state:'visible',timeout:120000});
   const reportCapture=JSON.parse(await locator.innerText());
   assert.equal(reportCapture.status,'PASS');
   assert.equal(reportCapture.sha256,authority.sha);
   assert.deepEqual(reportCapture.shape,[24,years===47?17144:36525]);
   assert.equal(reportCapture.first,'1980-01-01');
   assert.equal(reportCapture.contour,false);assert.equal(reportCapture.progressive,null);
   assert.equal(reportCapture.page,'Temperature');assert.equal(reportCapture.count,1);
   reportCapture.viewport='monthly';reportCapture.wall_seconds=(performance.now()-t)/1000;
   console.log('R247Q REPORT CAPTURE '+JSON.stringify(reportCapture));
   await fs.writeFile(dir+'/interactions.json',JSON.stringify({years,width,candidate,evidence,reportCapture},null,2));
 }
 await page.screenshot({path:dir+'/final.png',fullPage:true});
}catch(e){
 const failure={error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),evidence};
 await fs.writeFile(dir+'/failure.json',JSON.stringify(failure,null,2));console.error('R247E FAILURE '+JSON.stringify(failure));
 await page.screenshot({path:dir+'/failure.png',fullPage:true}).catch(()=>{});throw e;
}finally{await browser.close();}
