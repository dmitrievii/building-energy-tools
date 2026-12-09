import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import path from 'node:path';
import {performance} from 'node:perf_hooks';
const rootDir='artifacts/mem-perf-r12-hf1';
let dir=rootDir;
const preflightOnly=process.env.HF1_PREFLIGHT_ONLY==='1';
let preflightResult={status:'not-run'};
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
// Streamlit can retain stale DOM nodes during a full or fragment rerun.
// Wait for one visible target over two observations; never choose an
// arbitrary duplicate or force-click through a rerun.
async function uniqueVisible(p,locator,label,timeout=60000,enabled=false){
 const visible=locator.filter({visible:true});
 const deadline=performance.now()+timeout;
 let stable=0,count=0;
 while(performance.now()<deadline){
   await assertNoError(p);
   count=await visible.count();
   if(count===1){
     try{
       if(!enabled||await visible.isEnabled({timeout:500})){
         if(++stable>=2)return visible;
       }else stable=0;
     }catch(e){if(!/strict mode|Timeout|detached/i.test(String(e)))throw e;stable=0;}
   }else stable=0;
   await pause(125);
 }
 throw Error('Browser interaction not unique/actionable: '+label+'; visible='+count);
}
async function settle(p){
 // A short quiet window after a real action, followed by a bounded wait
 // for the running indicator(s) to disappear. Multiple stale indicators
 // are harmless; multiple actionable widgets are not.
 await p.waitForTimeout(350);
 const busy=p.locator('[data-testid="stStatusWidget"]').filter({visible:true});
 const deadline=performance.now()+60000;
 let quiet=0;
 while(performance.now()<deadline){
   await assertNoError(p);
   if(await busy.count()===0){if(++quiet>=3)return;}
   else quiet=0;
   await pause(125);
 }
 throw Error('Streamlit did not become idle');
}
async function snapshot(p,stage,cycle){
 // The ordinary service route releases the chart before inspection.
 // Capture through the qualification-only control on the current analysis page.
 const panel=p.locator('.st-key-_ige_r14_qualification_snapshot');
 const inspect=panel.locator('.st-key-_ige_r14_snapshot_inspect button');
 const inspectTarget=await uniqueVisible(p,inspect,'snapshot inspect',60000,true);
 const ts=panel.getByText(/^Snapshot captured:/).filter({visible:true});
 const previous=await ts.count()?await (await uniqueVisible(p,ts,'snapshot timestamp')).innerText():'';
 await inspectTarget.click();
 await p.waitForFunction(old=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>e.innerText.startsWith('Snapshot captured:')&&e.innerText!==old),previous,{timeout:60000});
 await settle(p);
 const downloadTarget=await uniqueVisible(p,panel.locator('.st-key-_ige_r14_snapshot_download button'),'snapshot download',60000,true);
 const download=await Promise.all([p.waitForEvent('download'),downloadTarget.click()]);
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
 if(route.group&&await target.filter({visible:true}).count()===0){
   const key='.st-key-_r219_group_'+route.group;
   const group=await uniqueVisible(p,sidebar.locator(key+' summary, '+key+':not(:has(summary)) button'),'navigation group '+route.group,60000,true);
   await group.click();
   await settle(p);
 }
 await (await uniqueVisible(p,target,'navigation '+page,60000,true)).click();
 await settle(p);
}
async function upload(p,name,buffer){
 // The concurrent parity arm starts immediately after a diagnostic snapshot
 // and a second session mount. Do not send the file to an outgoing uploader.
 await settle(p);
 const uploader=p.getByTestId('stFileUploader').filter({hasText:'Choose EPW file'});
 const heading=p.getByRole('heading',{name:'Upload an EPW weather file',exact:true});
 await uniqueVisible(p,heading,'EPW upload route');
 const host=await uniqueVisible(p,uploader,'EPW uploader');
 const input=host.locator('input[type=file]');
 if(await input.count()!==1)throw Error('EPW uploader input is not unique');
 const analyze=p.locator('.st-key-_r223_analyze_epw button');
 const receipt=host.getByText(name,{exact:true});
 const started=performance.now();
 const net=[];
 const track=response=>{
   if(response.url().includes('/upload_file/'))net.push({status:response.status(),method:response.request().method()});
 };
 const failed=request=>{
   if(request.url().includes('/upload_file/'))net.push({failure:request.failure()?.errorText,method:request.method()});
 };
 p.on('response',track);p.on('requestfailed',failed);
 try{
   if(await receipt.filter({visible:true}).count())throw Error('Stale identical filename before upload: '+name);
   await input.setInputFiles({name,mimeType:'application/octet-stream',buffer});
   // The actual server-rendered Analyze button is a stronger receipt than
   // the browser input value or client-side filename shown during upload.
   // Require the requested filename and a unique actionable submit.
   await receipt.waitFor({state:'visible',timeout:90000});
   await uniqueVisible(p,analyze,'Analyze uploaded '+name,90000,true);
   await settle(p);
   await uniqueVisible(p,receipt,'uploaded filename '+name,15000);
   const target=await uniqueVisible(p,analyze,'settled Analyze '+name,15000,true);
   await target.click({timeout:15000});
   await p.getByTestId('stSidebar').locator('.st-key-_r219_group_Climate summary, .st-key-_r219_group_Climate:not(:has(summary)) button').filter({visible:true}).waitFor({timeout:90000});
   await settle(p);
   console.log('R232 EPW upload receipt '+JSON.stringify({name,elapsedMs:Math.round(performance.now()-started),net,status:'PASS'}));
 }catch(e){
   const evidence={name,elapsedMs:Math.round(performance.now()-started),net,error:String(e),
     body:(await p.locator('body').innerText().catch(()=>'' )).slice(0,12000),
     uploaders:await uploader.count().catch(()=>0),analyze:await analyze.count().catch(()=>0)};
   console.error('R232 EPW upload failure '+JSON.stringify(evidence));
   throw e;
 }finally{p.off('response',track);p.off('requestfailed',failed);}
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
 if(await resetButton.filter({visible:true}).count()===0){
   const service=await uniqueVisible(p,p.getByTestId('stSidebar').locator('.st-key-_r219_service_button button'),'service navigation',60000,true);
   await service.click();
   await settle(p);
 }
 const consentPanel=p.locator('.st-key-mem_r12_reset_confirm');
 const consent=consentPanel.getByRole('checkbox');
 await uniqueVisible(p,consent,'reset consent');
 // Streamlit's React Aria checkbox has a visually styled label which
 // intercepts pointer events on the native input. Exercise the real
 // visible label (no forced click or JS state mutation).
 if(!(await (await uniqueVisible(p,consent,'reset consent')).isChecked())){
   await (await uniqueVisible(p,consentPanel.locator('label'),'reset consent label')).click();
   await settle(p);
 }
 if(!(await (await uniqueVisible(p,consent,'confirmed reset consent')).isChecked()))throw Error('Reset confirmation was not accepted');
 const ready=await uniqueVisible(p,resetButton,'enabled reset button',60000,true);
 await Promise.all([
   p.waitForEvent('framenavigated',{predicate:f=>f===p.mainFrame(),timeout:60000}),
   ready.click()
 ]);
 await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:90000});
 await settle(p);
}
async function selectDegreeDays(p){
 const group=p.getByTestId('stMain').locator('.st-key-temperature_analysis_type').getByTestId('stSelectbox');
 const combo=await uniqueVisible(p,group.getByRole('combobox'),'temperature analysis selector',60000,true);
 const option=p.getByRole('option',{name:'Degree days',exact:true}).filter({visible:true});
 const menuEntry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText('Degree days',{exact:true}).filter({visible:true});
 const hasPopup=async()=>await option.count()>0||await menuEntry.count()>0||await combo.getAttribute('aria-expanded')==='true';
 try{
   // Use the exposed accessible combobox rather than the implementation
   // of a particular Streamlit frontend component library.
   await combo.click();
   for(let i=0;i<8&&!(await hasPopup());i++)await pause(125);
   if(!(await hasPopup())){
     await combo.press('ArrowDown');
     for(let i=0;i<8&&!(await hasPopup());i++)await pause(125);
   }
   const deadline=performance.now()+30000;
   while(performance.now()<deadline){
     await assertNoError(p);
     if(await option.count()===1){
       await (await uniqueVisible(p,option,'Degree days option',5000,true)).click();
       await settle(p);
       return;
     }
     if(await option.count()===0&&await menuEntry.count()===1){
       await (await uniqueVisible(p,menuEntry,'Degree days popup entry',5000,true)).click();
       await settle(p);
       return;
     }
     await pause(125);
   }
   throw Error('Degree days option not uniquely available in open select popup');
 }catch(e){
   // Capture the actual widget contract instead of guessing selectors in
   // subsequent hotfixes. Bounded synthetic-fixture DOM only; no storage.
   const observed=await p.evaluate(()=>{
     const host=document.querySelector('.st-key-temperature_analysis_type');
     const nodes=Array.from(document.querySelectorAll('[role="listbox"],[role="option"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]')).slice(0,30);
     return {widget:host?.outerHTML.slice(0,20000),popups:nodes.map(n=>n.outerHTML.slice(0,4000))};
   }).catch(()=>({error:'widget DOM unavailable'}));
   await fs.writeFile(path.join(dir,'degree-widget-contract.json'),JSON.stringify(observed,null,2));
   throw e;
 }
}
async function degreePilot(p,cycle){
 await selectDegreeDays(p);
 const marker=p.getByText(/^R14 degree pilot: full /);
 await uniqueVisible(p,marker,'degree fragment marker');
 await settle(p);
 const parse=s=>s.match(/full (\d+); fragment (\d+)/).slice(1).map(Number);
 const initial=parse(await marker.innerText());
 const slider=p.locator('.st-key-degree_heating_indoor_c').getByRole('slider');
 const sliderTarget=await uniqueVisible(p,slider,'heating degree-day slider');
 await sliderTarget.focus();
 await sliderTarget.press('ArrowRight');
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
 const localCount=p.getByTestId('stMain').getByText(/^\d+ captured diagrams · [\d.]+ MiB$/).first();
 const priorCount=Number((await localCount.innerText()).match(/\d+/)[0]);
 console.log('Degree pilot cycle '+cycle+': fragment-only slider PASS; report count before '+priorCount);
 await p.getByTestId('stMain').getByRole('button',{name:'Add to report',exact:true}).first().click();
 await settle(p);
 await p.waitForFunction(n=>Array.from(document.querySelectorAll('[data-testid="stMain"] [data-testid="stCaptionContainer"]')).some(el=>{
   const m=el.innerText.match(/^(\d+) captured diagrams · [\d.]+ MiB$/);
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
async function replaceClimate(p){
 await nav(p,'Climate File Source');
 await p.getByRole('button',{name:'Choose a different climate'}).click();
 await p.getByRole('heading',{name:'Upload an EPW weather file'}).waitFor({timeout:60000});
 await settle(p);
 const remove=p.getByTestId('stFileUploader').filter({hasText:'Choose EPW file'}).getByRole('button',{name:/remove|delete/i});
 if(await remove.count()){await remove.first().click();await settle(p);}
 await upload(p,'hf1-b.epw',second);
}
async function preflight(ctx,p){
 const stages=[];
 const step=async(name,fn)=>{
   preflightResult.current=name;
   console.log('HF3C preflight START '+name);
   await fn();
   stages.push(name);
   console.log('HF3C preflight PASS '+name);
 };
 preflightResult={status:'running',stages};
 dir=path.join(rootDir,'preflight');
 await fs.mkdir(dir,{recursive:true});
 try{
   await step('EPW upload and diagnostic snapshot',async()=>{
     await upload(p,'hf1-a.epw',a);
     await snapshot(p,'epw-a',0);
   });
   await step('Temperature navigation and chart',()=>graph(p,'Temperature'));
   if(parity)await step('exact report capture',()=>science(p,'scientific-temperature-a',0));
   if(process.env.IGE_R14_DEGREE_FRAGMENT==='1')
     await step('Degree days dropdown, fragment slider and report capture',()=>degreePilot(p,0));
   else if(!parity)await step('report button and diagnostic snapshot',async()=>{
     const main=p.getByTestId('stMain');
     const counter=main.getByText(/^\d+ captured diagrams · [\d.]+ MiB$/).filter({visible:true}).first();
     const prior=Number((await counter.innerText()).match(/\d+/)[0]);
     await main.getByRole('button',{name:'Add to report',exact:true}).filter({visible:true}).first().click();
     await settle(p);
     await p.waitForFunction(n=>Array.from(document.querySelectorAll('[data-testid="stMain"] [data-testid="stCaptionContainer"]')).some(el=>{
       const m=el.innerText.match(/^(\d+) captured diagrams · [\d.]+ MiB$/);
       return m&&Number(m[1])===n+1;
     }),prior,{timeout:30000});
     await snapshot(p,'report-capture',0);
   });
   await step('Wind navigation',()=>graph(p,'Wind and Ventilation'));
   await step('EPW replacement',()=>replaceClimate(p));
   await step('Temperature and solar navigation',async()=>{
     await graph(p,'Temperature');
     await graph(p,'Solar and Radiation');
   });
   const before=await snapshot(p,'before-reset',0);
   const previous=before.session_runtime.session_reaper.last_idle_server_sample?.captured_at_utc;
   let minimumCloses;
   await step('consent, reset, no retained active EPW',async()=>{
     await reset(p);
     const v=await snapshot(p,'after-reset',0);
     if(v.session_resources.some(r=>r.resource==='active_climate_file'))throw Error('Preflight reset retained EPW');
     minimumCloses=(v.session_runtime.session_reaper.native_closes||0)+1;
   });
   await step('disconnect and zero-session cleanup',async()=>{
     await ctx.close();
     await pause(3000);
     ctx=await browser.newContext({acceptDownloads:true});
     p=await open(ctx);
     const idle=await freshIdle(p,previous,0,minimumCloses);
     if(Object.values(idle.epw_lifecycle?.alive||{}).some(n=>n>0)||idle.closed_session_refs_alive!==0)
       throw Error('Preflight retained EPW or closed session references');
   });
   preflightResult.status='passed';
   return {ctx,p};
 }catch(e){
   preflightResult.status='failed';
   preflightResult.error=String(e);
   throw e;
 }finally{
   await fs.writeFile(path.join(dir,'preflight.json'),JSON.stringify(preflightResult,null,2));
   dir=rootDir;
 }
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
 const ready=await preflight(ctx,p);
 ctx=ready.ctx;
 p=ready.p;
 // Preserve the actual cold-start observation, but keep preflight
 // samples and parity captures out of the unchanged endurance series.
 rows.splice(1);
 for(const key of Object.keys(parityRows))delete parityRows[key];
 if(preflightOnly){
   await ctx.close();
 }else{
 for(let cycle=1;cycle<=cycles;cycle++){
   await upload(p,'hf1-a.epw',a);
   await snapshot(p,'epw-a',cycle);
   await graph(p,'Temperature');
   if(parity)await science(p,'scientific-temperature-a',cycle);
   if(process.env.IGE_R14_DEGREE_FRAGMENT==='1')await degreePilot(p,cycle);
   await graph(p,'Wind and Ventilation');
   if(parity)await science(p,'scientific-wind-a',cycle);
   await snapshot(p,'graphs-a',cycle);
   await replaceClimate(p);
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
   console.log('HF3D allocator idle '+JSON.stringify({cycle,allocator:lastIdle.allocator,sessionCaches:lastIdle.session_caches,closedRefs:lastIdle.closed_session_refs_alive}));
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
 }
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
 const drift=(values)=>values.length>=2?values.at(-1)-values[0]:null;
 const warmAllocator=idle.slice(3).map(x=>x.allocator).filter(x=>x?.status==='sampled');
 const allocated=warmAllocator.map(x=>x.allocated_arena_bytes).filter(Number.isFinite);
 const free=warmAllocator.map(x=>x.free_arena_bytes).filter(Number.isFinite);
 const allocatorEvidence={sampleCount:warmAllocator.length,allocatedDrift:drift(allocated),freeDrift:drift(free),
   warmRssRange:warm.length?Math.max(...warm)-Math.min(...warm):null};
 // Provisional CI tolerance, not a platform-independent proof of no leak.
 const warmGate=warmDrift!==null&&warmDrift<=64*1024**2;
 if(!preflightOnly&&!error&&completed===cycles&&!warmGate)error='Provisional warm anonymous RSS drift gate failed';
 console.log('HF3D warm memory gate '+JSON.stringify({completed,cycles,warmDrift,warmGate,allocatorEvidence,error}));
 if(parity&&!preflightOnly)await fs.writeFile(path.join(dir,'scientific-parity.json'),JSON.stringify({schema:'R143-EF',completed,cycles,error,observations:parityRows},null,2));
 await fs.writeFile(path.join(dir,'summary.json'),JSON.stringify({schema:'R13',preflight:preflightResult,preflightOnly,scope:parity?'Real app.py, second EPW dry bulb/dew point +2 K synthetic, exact capture and concurrent reset':'Real app.py, two EPW identities, native reset/reload alternating, no PDF or UTCI; second EPW changes location label only',completed,cycles,error,baseline,lastIdle,idle,warmDrift,warmGate,allocatorEvidence,rows},null,2));
}
if(error||preflightResult.status!=='passed'||(!preflightOnly&&completed!==cycles))process.exit(1);
