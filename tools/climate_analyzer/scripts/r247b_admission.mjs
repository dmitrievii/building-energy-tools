import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
async function walk(dir){
 const files=[];
 for(const x of await fs.readdir(dir,{withFileTypes:true})){
  const p=path.join(dir,x.name);if(x.isDirectory())files.push(...await walk(p));else files.push(p);
 }
 return files;
}
const expected=new Set();
for(const p of ['geosphere','dwd','meteoswiss']){
 for(const r of ['10min','hourly','daily','monthly','annual'])expected.add([p,r,1,2].join(':'));
 for(const w of [2,10,20,'all'])expected.add([p,'hourly',47,w].join(':'));
 expected.add([p,'10min',47,2].join(':'));
}
const rows=new Map(),failures=[],results=[];
for(const f of (await walk(process.argv[2]||'evidence')).filter(f=>path.basename(f)==='report.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),key=[r.provider,r.resolution,r.years,r.width].join(':');
  const e=JSON.parse(await fs.readFile(path.join(path.dirname(f),'execution.json'),'utf8'));
  const d=JSON.parse(await fs.readFile(path.join(path.dirname(f),'docker-inspect.json'),'utf8'))[0];
  assert(expected.has(key)&&['baseline','cold','warm'].includes(r.phase),'unknown case/phase');
  const pair=rows.get(key)||{};assert(!pair[r.phase],'duplicate phase');pair[r.phase]={...r,execution:e};rows.set(key,pair);
  assert(e.case===key+':'+r.phase&&e.status==='COMPLETE'&&e.report_status===r.status&&!e.supervisor_error,'invalid terminal receipt');
  assert(!d.State.OOMKilled&&!d.State.Running&&d.State.ExitCode===0&&d.HostConfig.Memory===1536*1024**2&&d.HostConfig.MemorySwap===1536*1024**2,'container admission');
  assert(['PASS','SAFE_REFUSAL'].includes(r.status),'unexpected outcome '+r.status);
 }catch(e){failures.push(f+' '+String(e));}
}
for(const key of expected){
 try{
  const p=rows.get(key);assert(p?.baseline&&p.cold&&p.warm,'missing phase');
  const {baseline:b,cold:c,warm:w}=p;
  for(const name of ['seed','station','selected','admission']){assert.deepEqual(c[name],b[name],name);assert.deepEqual(w[name],b[name],name);}
  if(b.status==='SAFE_REFUSAL'){
   assert(c.status==='SAFE_REFUSAL'&&w.status==='SAFE_REFUSAL','changed capacity requires separate qualification');
   results.push({key,status:'SAFE_REFUSAL',baseline:b,cold:c,warm:w});continue;
  }
  assert(c.status==='PASS'&&w.status==='PASS','candidate lost baseline workload');
  for(const name of ['rows','columns','dtypes','digest','observed','source_reference','capability','diagnostics','coverage']){
   assert.deepEqual(c[name],b[name],name+' cold');assert.deepEqual(w[name],c[name],name+' warm');
  }
  assert(c.transport?.network_requests>0&&c.transport.cache_hits===0,'cold source evidence');
  assert(w.transport?.cache_hits>0,'no warm reuse');
  // If all cold responses were retained and total source bytes fit the cache,
  // the exact repeat must require no network. Other cases report partial reuse.
  if(c.transport.cache_writes===c.transport.network_requests&&c.transport.network_bytes+512*c.transport.cache_writes<512*1024**2){
   assert.equal(w.transport.network_requests,0,'unexpected network on retained exact repeat');
  }
  results.push({key,status:'PASS',baseline:b,cold:c,warm:w,
    cold_ratio:c.acquisition_seconds/b.acquisition_seconds,warm_ratio:w.acquisition_seconds/b.acquisition_seconds});
 }catch(e){failures.push(key+' '+String(e));}
}
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:rows.size,failures,results};
await fs.writeFile('r247b-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:summary.expected,observed:summary.observed,failures,
  measurements:results.map(x=>({key:x.key,status:x.status,baseline:x.baseline.acquisition_seconds,cold:x.cold.acquisition_seconds,warm:x.warm.acquisition_seconds,cache_hits:x.warm.transport?.cache_hits,network_requests:x.warm.transport?.network_requests,baseline_peak:x.baseline.final?.peak,cold_peak:x.cold.final?.peak,warm_peak:x.warm.final?.peak}))},null,2));
if(failures.length)process.exitCode=1;
