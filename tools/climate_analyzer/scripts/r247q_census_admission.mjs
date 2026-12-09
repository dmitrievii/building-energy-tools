import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
async function walk(dir){
 const out=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){
  const p=path.join(dir,e.name);if(e.isDirectory())out.push(...await walk(p));else out.push(p);
 }return out;
}
const expected=new Set(),res=['10min','hourly','daily','monthly','annual'];
for(const r of res)for(const y of [1,10,25,47,100])for(const w of [1,5,10,20,50])expected.add(['synthetic',r,y,w].join(':'));
for(const p of ['geosphere','dwd','meteoswiss'])for(const r of res){
 for(const y of [1,47])expected.add([p,r,y,2].join(':'));
 if(r==='hourly')for(const w of [5,10,20,'all'])expected.add([p,r,47,w].join(':'));
}
const paths=await walk(process.argv[2]||'evidence'),failures=[],rows=[],apps=[],seen=new Set();
const previous=JSON.parse(await fs.readFile(process.argv[3],'utf8'));
assert.equal(previous.status,'PASS');assert.equal(previous.observed,167);
const baseline=new Map(previous.rows.map(r=>[[r.provider,r.resolution,r.years,r.width].join(':'),r]));
assert.equal(baseline.size,167);
const priorQ=process.argv[4]?JSON.parse(await fs.readFile(process.argv[4],'utf8')):null;
const qBaseline=new Map();
if(priorQ){
 assert.equal(priorQ.status,'FAIL');assert.equal(priorQ.observed,167);
 assert.equal(priorQ.failures.length,1);
 assert(priorQ.failures[0].includes('meteoswiss-hourly-47-all')&&priorQ.failures[0].includes('regressed operation histogram'));
 for(const r of priorQ.rows)qBaseline.set(r.key,r);
 assert.equal(qBaseline.size,166);
}
for(const file of paths.filter(p=>path.basename(p)==='report.json')){
 try{
  const r=JSON.parse(await fs.readFile(file,'utf8')),key=[r.provider,r.resolution,r.years,r.width].join(':');
  assert(expected.has(key)&&!seen.has(key),'unknown/duplicate '+key);seen.add(key);
  const dir=path.dirname(file),e=JSON.parse(await fs.readFile(path.join(dir,'execution.json'),'utf8'));
  const d=JSON.parse(await fs.readFile(path.join(dir,'docker-inspect.json'),'utf8'))[0];
  const browser=JSON.parse(await fs.readFile(path.join(dir,'browser.json'),'utf8'));
  assert(e.case===key&&e.status==='COMPLETE'&&e.report_status===r.status&&!e.supervisor_error,'terminal receipt');
  assert(!d.State.OOMKilled&&!d.State.Running&&d.State.ExitCode===0&&d.HostConfig.Memory===1536*1024**2&&d.HostConfig.MemorySwap===1536*1024**2,'container admission');
  assert(['PASS','PARTIAL','SAFE_REFUSAL'].includes(r.status),'case outcome');
  const old=baseline.get(key);assert(old,'baseline missing');
  if(old.status!=='SAFE_REFUSAL')assert(r.status!=='SAFE_REFUSAL','previously acquired workload now refused');
  if(r.status!=='SAFE_REFUSAL'){
    assert(r.source_identity==='PASS'&&/^[a-f0-9]{64}$/.test(r.source_digest),'source integrity');
    if(r.provider!=='synthetic')assert(r.source_transport&&r.acquisition_diagnostics?.counts?.activation_admitted===1,'optimized acquisition not witnessed');
    const required=['preparation-cold','preparation-warm','histogram','overlay','meteogram','native-export'];
    if(['10min','hourly','daily'].includes(r.resolution))required.push('box');
    if(r.resolution!=='annual')required.push('heatmap-year');
    assert.deepEqual(r.operations.map(o=>o.name).sort(),required.sort());
    if(old.status!=='SAFE_REFUSAL'){
      if(r.provider==='synthetic'){assert.equal(r.rows,old.rows);assert.equal(r.columns,old.columns);}
      else{assert.equal(r.station,old.station);assert.deepEqual(r.selected,old.selected);assert(r.rows>=old.rows,'live coverage regressed');}
      for(const o of old.operations.filter(x=>x.status==='PASS'))assert(r.operations.find(x=>x.name===o.name)?.status==='PASS','regressed operation '+o.name);
    }
  }
  if(priorQ&&qBaseline.has(key)){
    const q=qBaseline.get(key);
    if(q.status!=='SAFE_REFUSAL')assert(r.status!=='SAFE_REFUSAL','R2.47Q source admission regression');
    for(const o of q.operations.filter(x=>x.status==='PASS'))assert(r.operations.find(x=>x.name===o.name)?.status==='PASS','R2.47Q operation regression '+o.name);
  }
  if(r.provider==='meteoswiss'&&r.resolution==='hourly'&&r.years===47&&['20','all'].includes(String(r.width))){
   assert(r.status!=='SAFE_REFUSAL'&&r.rows>=402672&&r.columns===(String(r.width)==='all'?27:20),'large Swiss source activation');
   assert(r.operations.find(o=>o.name==='histogram')?.status==='PASS'&&r.operations.find(o=>o.name==='native-export')?.status==='PASS');
   if(priorQ&&String(r.width)==='all'){
     for(const name of ['histogram','box','heatmap-year','native-export']){
       const o=r.operations.find(x=>x.name===name);
       assert(o?.status==='PASS'&&o.bound_admission?.kind===name&&o.bound_admission.fields===undefined,'Swiss single-field recovery '+name);
       assert(o.bound_admission.estimated_extra_bytes<607*1024**2,'full source gate charged again');
     }
     assert(r.memory_after_acquisition&&r.memory_after_binding,'missing memory attribution');
   }
  }
  for(const op of r.operations){
   assert(['PASS','SAFE_REFUSAL'].includes(op.status),op.name+' operation');
   if(op.file){
    const hits=browser.filter(x=>x.operation===op.name);
    assert.equal(hits.length,r.years===47?3:2);
    assert(hits.every(x=>x.status==='PASS'&&x.trace_count===op.trace_count));
    assert(hits.some(x=>x.width===390&&x.network==='local')&&hits.some(x=>x.width===1280&&x.network==='local'));
    if(r.years===47)assert(hits.some(x=>x.width===390&&x.network==='emulated-wan'));
   }
   if(op.route==='virtual-native-meteogram'&&op.pages)assert(op.pages.every(p=>p.length<=2),'unbounded panel publication');
  }
  rows.push({key,baseline_status:old.status,status:r.status,baseline_peak:old.final?.peak,peak:r.final?.peak,
    acquisition_baseline:old.stages?.find(s=>s.name==='live_acquisition')?.seconds,
    acquisition:r.stages?.find(s=>s.name==='live_acquisition')?.seconds,
    baseline_rows:old.rows,rows:r.rows,transport:r.source_transport,source_digest:r.source_digest,
    operations:r.operations.map(o=>{const a=old.operations.find(x=>x.name===o.name);return {name:o.name,status:o.status,baseline_status:a?.status,seconds:o.seconds,baseline_seconds:a?.seconds,bytes:o.serialized_bytes,baseline_bytes:a?.serialized_bytes,route:o.route,export_format:o.export_format,pages:o.pages?.length};}),receipt:r,browser});
 }catch(e){failures.push(file+' '+String(e));}
}
for(const k of expected)if(!seen.has(k))failures.push('missing '+k);
for(const f of paths.filter(p=>path.basename(p)==='interactions.json')){
 try{
  const a=JSON.parse(await fs.readFile(f,'utf8'));
  const d=JSON.parse(await fs.readFile(path.join(path.dirname(f),'docker-inspect.json'),'utf8'))[0];
  assert(!d.State.OOMKilled&&d.State.Running&&d.HostConfig.Memory===1536*1024**2);
  assert.equal(a.length,9);assert(a.every(x=>x.rows===a[0].rows&&Number.isFinite(x.wall_seconds)));
  for(const x of a.filter(x=>x.view==='Heat map'))assert(x.calendar.matrix_parity==='PASS'&&x.calendar.progressive?.mode==='monthly');
  const old=previous.apps.find(x=>x.width===a[0].browser_memory.viewport&&x.rows===a[0].rows);
  assert(old,'missing original application receipt');
  apps.push({width:a[0].browser_memory.viewport,rows:a[0].rows,operations:a.map(x=>({view:x.view,pass:x.pass,seconds:x.wall_seconds,baseline_seconds:old.interactions.find(y=>y.view===x.view&&y.pass===x.pass)?.wall_seconds,server_seconds:x.server_seconds,stages:x.stages,browser_memory:x.browser_memory}))});
 }catch(e){failures.push(f+' '+String(e));}
}
for(const width of [390,1280])for(const n of [411456,876600])if(apps.filter(a=>a.width===width&&a.rows===n).length!==1)failures.push('missing/duplicate real app '+width+':'+n);
const counts={};for(const r of rows)counts[r.status]=(counts[r.status]||0)+1;
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:seen.size,counts,failures,baseline_run:48317473441,prior_q_run:priorQ?48411886780:null,rows,apps};
await fs.writeFile('r247q-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:summary.expected,observed:summary.observed,counts,failures,apps,
 routes:rows.reduce((a,r)=>{for(const o of r.operations)if(o.route)a[o.route]=(a[o.route]||0)+1;return a;},{})},null,2));
if(failures.length)process.exitCode=1;
