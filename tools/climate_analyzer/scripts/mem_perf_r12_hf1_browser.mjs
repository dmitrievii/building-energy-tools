import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import path from 'node:path';
import {performance} from 'node:perf_hooks';
const dir='artifacts/mem-perf-r12-hf1';
await fs.mkdir(dir,{recursive:true});
const source=await fs.readFile('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw','utf8');
// Two distinct valid payloads: identical weather data, distinct location label.
// This isolates lifetime/cache ownership rather than comparing scientific outputs.
const a=Buffer.from(source);
const b=Buffer.from(source.replace(/^(LOCATION,)[^,\r\n]+/i,'$1HF1-second-source'));
if(a.equals(b))throw Error('Second EPW payload identical');
const parity=process.env.IGE_R143_PARITY==='1';
// Keep original lifecycle fixture unchanged. The parity-only second source
// is a deliberately nonphysical perturbation of dry bulb and dew point by
// +2 K, not an observed weather file or a new scientific reference.
const second=parity?Buffer.from(b.toString().split(/\r?\n/).map((line,i)=>{
 if(i<8||!line.trim())return line;
 const f=line.split(',');
 for(const k of [6,7]){
   const t=Number(f[k]);
   if(!Number.isFinite(t)||t>=99)throw Error('Unexpected EPW temperature in fixture');
   f[k]=(t+2).toFixed(2);
 }
 return f.join(',');
}).join('\n')):b;
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8513';
const rows=[];
const parityRows={};
let error=null,completed=0,baseline=null,lastIdle=null,initial=null;
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const cycles=Number(process.env.HF1_CYCLES||20);
async function assertNoError(p){
 const err=p.locator('[data-testid="stException"]');
 if(await err.count())throw Error('App exception: '+(await err.first().innerText()).slice(0,500));
}
async function open(ctx){
 const p=await ctx.newPage();
 await p.goto(url);
 await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:90000});
 await assertNoError(p);
 return p;
}
async function settle(p){
 await p.waitForTimeout(350);
 await p.locator('[data-testid="stStatusWidget"]').waitFor({state:'hidden',timeout:60000});
 await assertNoError(p);
}
async function snapshot(p,stage,cycle){
 // The ordinary service route releases the chart before inspection.
 // Capture through the qualification-only control on the current analysis page.
 const panel=p.locator('.st-key-_ige_r14_qualification_snapshot');
 const inspect=panel.locator('.st-key-_ige_r14_snapshot_inspect button');
 await inspect.waitFor({state:'visible',timeout:60000});
 const ts=panel.getByText(/^Snapshot captured:/);
 const previous=await ts.count()?await ts.first().innerText():'';
 await inspect.click();
 await p.waitForFunction(old=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>e.innerText.startsWith('Snapshot captured:')&&e.innerText!==old),previous,{timeout:60000});
 const download=await Promise.all([p.waitForEvent('download'),panel.locator('.st-key-_ige_r14_snapshot_download button').click()]);
 const filename=path.join(dir,String(cycle).padStart(2,'0')+'_'+stage+'.json');
 await download[0].saveAs(filename);
 const v=JSON.parse(await fs.readFile(filename,'utf8'));
 if(parity&&v.r143_parity&&['scientific-temperature-a','scientific-wind-a','scientific-temperature-b','scientific-solar-b','concurrent-a','concurrent-b','concurrent-b-after-reset'].includes(stage)){
   if(!v.r143_parity.displayed.length)throw Error('Missing rendered scientific figures: '+stage);
   parityRows[cycle+':'+stage]=v.r143_parity;
 }
 if(v.snapshot_schema!=='MEM-PERF-R13-HF2')throw Error('Wrong runtime schema');
 if(process.env.IGE_R143_PERSISTENT_APP==='1'){
   const stats=v.runtime?.persistent_runtime||{};
   if((stats.wrapper_compositions||0)>1|| (stats.persistent_compositions||0)>1)
     throw Error('Persistent compatibility recomposed: '+JSON.stringify(stats));
   if(stage==='graphs-b'&&((stats.persistent_compositions||0)!==1||!(stats.persistent_reuses>0)))
     throw Error('Persistent reuse not demonstrated: '+JSON.stringify(stats));
 }

 rows.push({cycle,stage,memory:v.memory,epw:v.epw_lifecycle,session:v.session_cache_summary,
            reaper:v.session_runtime.session_reaper,processes:v.container_processes,library:v.library_footprint,
            allocator:v.allocator,retiredReferences:v.retired_reference_diagnostics,
            persistentRuntime:v.runtime?.persistent_runtime});
 return v;
}
const NAV_ROUTES={
 'Temperature':{key:'_r220_page_Temperature',group:'Climate'},
 'Wind and Ventilation':{key:'_r220_page_Wind_and_Ventilation',group:'Climate'},
 'Solar and Radiation':{key:'_r220_page_Solar_and_Radiation',group:'Climate'},
 'Climate File Source':{key:'_r219_nav_Climate_source_button'}
};
async function nav(p,page){
 const route=NAV_ROUTES[page];
 if(!route)throw Error('Unknown qualification route: '+page);
 const sidebar=p.getByTestId('stSidebar');
 const target=sidebar.locator('.st-key-'+route.key+' button');
 if(route.group&&!(await target.isVisible())){
   await sidebar.locator('.st-key-_r219_group_'+route.group+' button').click();
   await settle(p);
 }
 await target.click({timeout:60000});
 await settle(p);
}
async function upload(p,name,buffer){
 const uploader=p.getByTestId('stFileUploader').filter({hasText:'Choose EPW file'});
 await uploader.locator('input[type=file]').setInputFiles({name,mimeType:'application/octet-stream',buffer});
 await p.getByRole('button',{name:'Analyze this EPW'}).click({timeout:90000});
 await p.getByTestId('stSidebar').locator('.st-key-_r219_group_Climate button').waitFor({timeout:90000});
 await settle(p);
}
async function graph(p,label){
 await nav(p,label);
 await p.locator('[data-testid="stPlotlyChart"]').first().waitFor({timeout:90000});
 await settle(p);
}
async function science(p,stage,cycle){
 // Identify the actual selected record, including deduplication.
 const previous=await snapshot(p,stage+'-before',cycle);
 const button=p.getByRole('button',{name:'Add to report',exact:true}).first();
 await button.waitFor({timeout:60000});
 await button.click();
 await settle(p);
 const v=await snapshot(p,stage,cycle);
 const e=v.r143_parity, capture=e.capture;
 if(!capture||capture.sequence!==(previous.r143_parity.capture?.sequence||0)+1)
   throw Error('Report callback not executed at '+stage);
 if(capture.before.complete!==capture.saved.complete)
   throw Error('Exact callback/report mismatch at '+stage+': '+JSON.stringify(capture));
 if(capture.count!==e.saved.length||!e.saved.some(x=>x.complete===capture.saved.complete))
   throw Error('Saved report record missing at '+stage);
 const current=e.displayed.find(x=>x.key===capture.key);
 if(!current)throw Error('Captured chart absent after rerun at '+stage);
 const fields=['arrays','data','layout','figure','context','interpretation'];
 const changed=fields.filter(k=>current[k]!==capture.before[k]);
 const contextKeys=[...new Set([...Object.keys(current.context_fields),...Object.keys(capture.before.context_fields)])]
   .filter(k=>current.context_fields[k]!==capture.before.context_fields[k]);
 console.log('R143 capture '+stage+' rerun changes '+JSON.stringify({changed,contextKeys}));
 // Exact source/saved context is mandatory. Post-rerun context changes
 // are separately visible and must match across the two arms.
 if(changed.some(k=>k!=='context'))
   throw Error('Scientific rerun mismatch at '+stage+': '+JSON.stringify({changed,contextKeys,before:capture.before,after:current}));
 return v;
}
async function reset(p){
 const resetButton=p.locator('.st-key-mem_r12_reset button');
 if(!(await resetButton.isVisible())){
   await p.getByTestId('stSidebar').locator('.st-key-_r219_service_button button').click();
   await settle(p);
 }
 const consentPanel=p.locator('.st-key-mem_r12_reset_confirm');
 const consent=consentPanel.getByRole('checkbox');
 await consent.waitFor({state:'visible',timeout:60000});
 // Streamlit's React Aria checkbox has a visually styled label which
 // intercepts pointer events on the native input. Exercise the real
 // visible label (no forced click or JS state mutation).
 if(!(await consent.isChecked())){
   await consentPanel.locator('label').click({timeout:60000});
   await settle(p);
 }
 if(!(await consent.isChecked()))throw Error('Reset confirmation was not accepted');
 await resetButton.waitFor({state:'visible',timeout:60000});
 if(!(await resetButton.isEnabled()))throw Error('Reset still disabled after confirmation');
 await Promise.all([
   p.waitForEvent('framenavigated',{predicate:f=>f===p.mainFrame(),timeout:60000}),
   resetButton.click()
 ]);
 await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:90000});
 await settle(p);
}
async function freshIdle(p,previous,cycle,minimumCloses){
 const deadline=performance.now()+20000;
 let value;
 do{
   await pause(1200);
   value=await snapshot(p,'idle-observer',cycle);
   const idle=value.session_runtime.session_reaper.last_idle_server_sample;
   if(idle&&idle.captured_at_utc!==previous&&idle.active_sessions===0&&
      idle.native_closes>=minimumCloses&&idle.session_caches.owners===0&&idle.session_caches.entries===0)return idle;
 }while(performance.now()<deadline);
 throw Error('No new zero-session idle sample');
}
try{
 let ctx=await browser.newContext({acceptDownloads:true});
 let p=await open(ctx);
 initial=await snapshot(p,'cold-start',0);
 for(let cycle=1;cycle<=cycles;cycle++){
   await upload(p,'hf1-a.epw',a);
   await snapshot(p,'epw-a',cycle);
   await graph(p,'Temperature');
   if(parity)await science(p,'scientific-temperature-a',cycle);
   if(process.env.IGE_R14_DEGREE_FRAGMENT==='1'){
     const group=p.getByTestId('stSelectbox').filter({hasText:'Analysis type'});
     const combo=group.getByRole('combobox');
     await combo.click();
     // BaseWeb select portals may not expose role=option for every build.
     await p.getByText('Degree days',{exact:true}).last().click({timeout:30000});
     const marker=p.getByText(/^R14 degree pilot: full /);
     await marker.waitFor();
     await settle(p);
     const parse=s=>s.match(/full (\d+); fragment (\d+)/).slice(1).map(Number);
     const initial=parse(await marker.innerText());
     const slider=p.locator('.st-key-degree_heating_indoor_c').getByRole('slider');
     await slider.waitFor({state:'visible',timeout:60000});
     await slider.focus();
     await slider.press('ArrowRight');
     console.log('Degree pilot cycle '+cycle+': awaiting fragment counter increment');
     await p.waitForFunction(n=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>{
       const m=e.innerText.match(/R14 degree pilot: full (\d+); fragment (\d+)/);
       return m&&Number(m[2])>n;
     }),initial[1],{timeout:30000});
     const after=parse(await marker.innerText());
     if(after[0]!==initial[0])throw Error('Degree interaction executed full app');
     // A fragment rerun intentionally does not refresh the sidebar basket
     // count. The figure's own report count reads the same authoritative
     // session report list and is rendered within the fragment.
     const localCount=p.getByTestId('stMain').getByText(/^Report: \d+ saved diagram\(s\)\.$/).first();
     const priorCount=Number((await localCount.innerText()).match(/\d+/)[0]);
     console.log('Degree pilot cycle '+cycle+': fragment-only slider PASS; report count before '+priorCount);
     await p.getByTestId('stMain').getByRole('button',{name:'Add to report',exact:true}).first().click();
     await settle(p);
     await p.waitForFunction(n=>Array.from(document.querySelectorAll('[data-testid="stMain"] [data-testid="stCaptionContainer"]')).some(el=>{
       const m=el.innerText.match(/^Report: (\d+) saved diagram\(s\)\.$/);
       return m&&Number(m[1])===n+1;
     }),priorCount,{timeout:30000});
     const afterSave=parse(await marker.innerText());
     if(afterSave[0]!==initial[0])throw Error('Degree report capture executed full app');
     console.log('Degree pilot cycle '+cycle+': fragment-local report capture PASS; count '+(priorCount+1));
     // Keep the lifecycle fixture independent of intentionally saved report data.
     await settle(p);
     const pilot=await snapshot(p,'degree-fragment',cycle);
     if(!pilot.r14_pilot.native_owner||!pilot.r14_pilot.degree_fragment)throw Error('Pilot not activated');
   }
   await graph(p,'Wind and Ventilation');
   if(parity)await science(p,'scientific-wind-a',cycle);
   await snapshot(p,'graphs-a',cycle);
   await nav(p,'Climate File Source');
   await p.getByRole('button',{name:'Choose a different climate'}).click();
   await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:60000});
   await settle(p);
   const remove=p.getByTestId('stFileUploader').filter({hasText:'Choose EPW file'}).getByRole('button',{name:/remove|delete/i});
   if(await remove.count()){await remove.first().click();await settle(p);}
   await upload(p,'hf1-b.epw',second);
   await snapshot(p,'epw-b',cycle);
   await graph(p,'Temperature');
   if(parity)await science(p,'scientific-temperature-b',cycle);
   await graph(p,'Solar and Radiation');
   if(parity)await science(p,'scientific-solar-b',cycle);
   const before=await snapshot(p,'graphs-b',cycle);
   const previous=before.session_runtime.session_reaper.last_idle_server_sample?.captured_at_utc;
   if(cycle%2===0)await reset(p);
   else await p.reload();
   await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:90000});
   const reload=await snapshot(p,'reload',cycle);
   if(reload.session_resources.some(r=>r.resource==='active_climate_file'))throw Error('Reload retained EPW');
   const afterReload=reload.session_runtime.session_reaper;
   const minimumCloses=(afterReload.native_closes||0)+1;
   await ctx.close();
   // No observer connected during native shutdown and recovery.
   await pause(3000);
   ctx=await browser.newContext({acceptDownloads:true});
   p=await open(ctx);
   lastIdle=await freshIdle(p,previous,cycle,minimumCloses);
   if(!baseline)baseline=lastIdle;
   const live=lastIdle.epw_lifecycle?.alive||{};
   if(Object.values(live).some(n=>n>0))throw Error('Retained EPW objects at zero sessions: '+JSON.stringify(live));
   if(lastIdle.closed_session_refs_alive!==0)throw Error('Closed AppSessions still reachable: '+lastIdle.closed_session_refs_alive+' '+JSON.stringify(lastIdle.retired_reference_diagnostics));
   completed++;
   console.log("Completed real EPW cycle",completed,"idle anon",lastIdle.memory.process_anon,"retained",JSON.stringify(lastIdle.epw_lifecycle?.alive||{}));
 }
 if(process.env.IGE_R143_PERSISTENT_APP!==undefined){
   // Separate from the sequential RSS drift series. Both matrix arms test
   // the same two real users before closing their browser contexts.
   const other=await browser.newContext({acceptDownloads:true});
   try{
     const q=await open(other);
     await Promise.all([upload(p,'r143-first.epw',a),upload(q,'r143-second.epw',second)]);
     await Promise.all([graph(p,'Temperature'),graph(q,'Temperature')]);
     const sideA=p.getByTestId('stSidebar'),sideB=q.getByTestId('stSidebar');
     const readA=await sideA.innerText(),readB=await sideB.innerText();
     if(readA.includes('HF1-second-source')||!readB.includes('HF1-second-source'))
       throw Error('Concurrent EPW location isolation failed');
     const observedA=parity?await science(p,'concurrent-a',cycles+1):await snapshot(p,'concurrent-a',cycles+1);
     const observedB=parity?await science(q,'concurrent-b',cycles+1):await snapshot(q,'concurrent-b',cycles+1);
     if(parity){
       const first=observedA.r143_parity, other=observedB.r143_parity;
       if(first.displayed[0].arrays===other.displayed[0].arrays)throw Error('Distinct EPW temperatures produced identical numerical chart arrays');
       const expectedA=parityRows['1:scientific-temperature-a'].displayed[0].arrays;
       const expectedB=parityRows['1:scientific-temperature-b'].displayed[0].arrays;
       if(first.displayed[0].arrays!==expectedA||other.displayed[0].arrays!==expectedB)
         throw Error('Concurrent data differ from independent reference');
       await reset(p);
       const after=await snapshot(q,'concurrent-b-after-reset',cycles+1);
       if(JSON.stringify(after.r143_parity)!==JSON.stringify(other))throw Error('Reset of A modified B chart or report');
     }
     if(observedA.session_runtime.active_sessions<2||observedB.session_runtime.active_sessions<2)
       throw Error('Two concurrent sessions not observed');
     if(!observedA.session_cache_summary.owners||!observedB.session_cache_summary.owners)
       throw Error('Concurrent cache ownership not observed');
     console.log('R143 two concurrent EPW sessions: location isolation PASS');
   }finally{await other.close();}
 }
 await ctx.close();
}catch(e){
 error=String(e);console.error(e?.stack||error);
 for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries()){
   await p.screenshot({path:path.join(dir,'failure-'+i+'.png'),fullPage:true}).catch(()=>{});
 }
}
finally{
 await browser.close();
 const idle=[...new Map(rows.filter(r=>r.stage==='idle-observer').map(r=>r.reaper.last_idle_server_sample).filter(Boolean).map(x=>[x.captured_at_utc,x])).values()];
 const warm=idle.slice(3).map(x=>x.memory.process_anon).filter(Number.isFinite);
 const warmDrift=warm.length>=2?warm.at(-1)-warm[0]:null;
 // Provisional CI tolerance, not a platform-independent proof of no leak.
 const warmGate=warmDrift!==null&&warmDrift<=64*1024**2;
 if(!error&&completed===cycles&&!warmGate)error='Provisional warm anonymous RSS drift gate failed';
 if(parity)await fs.writeFile(path.join(dir,'scientific-parity.json'),JSON.stringify({schema:'R143-EF',completed,cycles,error,observations:parityRows},null,2));
 await fs.writeFile(path.join(dir,'summary.json'),JSON.stringify({schema:'R13',scope:parity?'Real app.py, second EPW dry bulb/dew point +2 K synthetic, exact capture and concurrent reset':'Real app.py, two EPW identities, native reset/reload alternating, no PDF or UTCI; second EPW changes location label only',completed,cycles,error,baseline,lastIdle,idle,warmDrift,warmGate,rows},null,2));
}
if(error||completed!==cycles)process.exit(1);
