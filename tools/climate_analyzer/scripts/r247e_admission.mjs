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
const expected=new Set(['47:390','47:1280','100:390','100:1280']);
const cases=new Map(),failures=[],measurements=[];
for(const f of (await walk(process.argv[2]||'evidence')).filter(x=>path.basename(x)==='interactions.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),key=[r.years,r.width].join(':');
  assert(expected.has(key));
  const d=JSON.parse(await fs.readFile(path.join(path.dirname(f),'docker-inspect.json'),'utf8'))[0];
  assert(!d.State.OOMKilled&&d.State.Running&&d.HostConfig.Memory===1536*1024**2&&d.HostConfig.MemorySwap===1536*1024**2);
  const slot=r.candidate?'candidate':'baseline',pair=cases.get(key)||{};
  assert(!pair[slot],'duplicate browser case');
  pair[slot]=r;cases.set(key,pair);
 }catch(e){failures.push(f+' '+String(e));}
}
for(const key of expected){
 try{
  const pair=cases.get(key);assert(pair?.baseline&&pair.candidate,'missing paired phase');
  const b=pair.baseline.evidence,c=pair.candidate.evidence;
  assert.deepEqual(b.map(x=>x.operation),['initial','full','contours','full-reset']);
  assert.deepEqual(c.map(x=>x.operation),['initial','monthly-cold','full-reference','monthly','daily','contours','hybrid','daily-reset','full-reset']);
  const base=b[1].calendar.digest,shape=b[1].calendar.shape;
  for(const x of b.slice(1)){
   assert.equal(x.calendar.matrix_parity,'PASS');
   assert.equal(x.calendar.digest,base);
   assert.deepEqual(x.calendar.shape,shape);
  }
  for(const x of c.slice(1)){
   assert.equal(x.calendar.matrix_parity,'PASS');
   assert.equal(x.chart.presentation.r247e_source.sha256,base);
   assert.deepEqual(x.chart.presentation.r247e_source.shape,shape);
   if(x.calendar.progressive){
    assert.equal(x.calendar.progressive.global_zmin,c[1].calendar.progressive.global_zmin);
    assert.equal(x.calendar.progressive.global_zmax,c[1].calendar.progressive.global_zmax);
    assert.deepEqual(x.calendar.shape,x.calendar.progressive.shape);
    if(x.calendar.progressive.mode==='monthly'){
     assert.equal(x.calendar.shape[1],pair.candidate.years===47?564:1200);
     assert.equal(x.calendar.contour,false);
    }else{
     assert.equal(x.calendar.shape[1],366);
     assert.equal(x.calendar.independent_detail_parity,'PASS');
    }
   }else{
    assert.equal(x.calendar.digest,base);
    assert.deepEqual(x.calendar.shape,shape);
   }
  }
  assert.equal(c[3].calendar.independent_summary_parity,'PASS');
  assert(c[5].calendar.contour&&c[6].calendar.contour);
  assert(!c[4].calendar.contour&&!c[7].calendar.contour);
  // Comparison of like publication boundaries (warm full contour vs
  // warm exact one-year contour). Matrix size is deliberately different.
  assert(c[5].websocket_bytes<b[2].websocket_bytes*.2,'contour transfer reduction below 80%');
  measurements.push({key,baseline:b,candidate:c,contour_speedup:b[2].wall_seconds/c[5].wall_seconds,
     contour_byte_ratio:c[5].websocket_bytes/b[2].websocket_bytes});
 }catch(e){failures.push(key+' '+String(e));}
}
// Admit acceleration across the complete paired campaign, not an
// individual noisy wall-clock timing. All exactness gates remain strict.
if(measurements.length===expected.size){
 const rates=measurements.map(x=>x.contour_speedup).sort((a,b)=>a-b);
 if((rates[1]+rates[2])/2<=1)failures.push('median viewport contour speedup not demonstrated');
}
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:cases.size,failures,measurements};
await fs.writeFile('r247e-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:summary.expected,observed:summary.observed,failures,
 measurements:measurements.map(x=>({key:x.key,contour_speedup:x.contour_speedup,contour_byte_ratio:x.contour_byte_ratio,
 baseline:x.baseline.map(o=>({name:o.operation,seconds:o.wall_seconds,bytes:o.websocket_bytes,heap:o.heap?.JSHeapUsedSize,shape:o.calendar?.shape,stages:o.stages})),
 candidate:x.candidate.map(o=>({name:o.operation,seconds:o.wall_seconds,bytes:o.websocket_bytes,heap:o.heap?.JSHeapUsedSize,shape:o.calendar?.shape,stages:o.stages}))}))},null,2));
if(failures.length)process.exitCode=1;
