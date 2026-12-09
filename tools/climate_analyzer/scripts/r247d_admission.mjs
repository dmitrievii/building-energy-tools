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
const expected=new Set(["hourly:47:3","hourly:47:6","hourly:47:27","hourly:100:6","10min:47:2","10min:47:6"]);
const files=await walk(process.argv[2]||'evidence'),failures=[],scale=[],ui=[],rollback=[],seen=new Set();
for(const f of files.filter(x=>path.basename(x)==='report.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),key=[r.resolution,r.years,r.width].join(':');
  assert(expected.has(key)&&!seen.has(key),'unknown/duplicate scale case');
  seen.add(key);
  const dir=path.dirname(f),e=JSON.parse(await fs.readFile(path.join(dir,'execution.json'),'utf8'));
  const d=JSON.parse(await fs.readFile(path.join(dir,'docker-inspect.json'),'utf8'))[0];
  const browser=JSON.parse(await fs.readFile(path.join(dir,'browser.json'),'utf8'));
  assert(e.case===key&&e.status==='COMPLETE'&&e.report_status==='PASS'&&!e.supervisor_error,'terminal receipt');
  assert(!d.State.OOMKilled&&d.State.ExitCode===0&&d.HostConfig.Memory===1536*1024**2&&d.HostConfig.MemorySwap===1536*1024**2,'memory');
  assert(r.status==='PASS'&&r.source_identity==='PASS','source integrity');
  const pages=Math.ceil(r.width/2);
  assert.equal(r.operations.length,pages+1);
  assert.deepEqual(r.operations.map(o=>o.name),[...Array.from({length:pages},(_,i)=>'overview-'+(i+1)),'detail-'+pages]);
  for(const op of r.operations){
    const indices=Array.from({length:Math.min(2,r.width-(op.page-1)*2)},(_,i)=>(op.page-1)*2+i+1);
    assert.deepEqual(op.panel_ordinals,indices);
    assert.deepEqual(op.panels.map(p=>p.ordinal),indices);
    assert(op.status==='PASS'&&op.page_bytes<1024**2&&op.panels.every(p=>p.status==='PASS'&&p.vertices<=9600));
    if(op.mode==='detail')assert(op.panels.every(p=>p.mode==='exact'&&p.source_rows===p.retained_rows));
    else assert(op.panels.every(p=>p.mode==='extrema'&&p.retained_rows<=4*p.bins));
    if(op.file){
      const hits=browser.filter(x=>x.operation===op.name);
      assert.equal(hits.length,r.years===47?3:2);
      assert(hits.every(x=>x.status==='PASS'&&x.trace_count===op.trace_count));
      assert(hits.some(x=>x.width===390&&x.network==='local')&&hits.some(x=>x.width===1280&&x.network==='local'));
      if(r.years===47)assert(hits.some(x=>x.width===390&&x.network==='emulated-wan'));
    }
  }
  if(r.baseline.status==='PASS')assert(r.operations[0].page_bytes<r.baseline.serialized_bytes*.2,'transport reduction');
  else assert(r.baseline.status==='SAFE_REFUSAL');
  if(r.width<=6&&(r.resolution==='hourly'||r.width===2))assert(r.export.status==='PASS','mandatory export recovery');
  if(r.export.status==='PASS'){
    assert.equal(r.export.rows,r.rows*r.width);
    assert(r.export.timestamp_parity==='PASS'&&r.export.value_parity==='PASS'&&r.export.metadata_parity==='PASS');
    assert(r.export.bytes<=128*1024**2);
  }else assert(r.export.status==='SAFE_REFUSAL');
  scale.push({...r,browser});
 }catch(e){failures.push(f+' '+String(e));}
}
for(const k of expected)if(!seen.has(k))failures.push('missing '+k);
for(const f of files.filter(x=>path.basename(x)==='result.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),d=JSON.parse(await fs.readFile(path.join(path.dirname(f),'docker-inspect.json'),'utf8'))[0];
  assert(!d.State.OOMKilled&&d.HostConfig.Memory===1536*1024**2&&d.HostConfig.MemorySwap===1536*1024**2);
  if(f.split(path.sep).some(x=>x.startsWith('r247d-c-rollback-'))){
    assert.deepEqual(r.result.map(x=>x.operation),['overview','detail','reset']);
    assert.deepEqual(r.result.map(x=>x.mode),['extrema','exact','extrema']);
    assert(r.result.every(x=>x.source_value_parity&&x.actual_vertices===x.vertices&&!x.connectgaps));
    const e=r.exact_export;
    assert(e?.status==='PASS'&&e.rows===411456&&e.source_value_parity==='PASS'&&e.timestamp_parity==='PASS'&&e.missing===2621&&e.viewport==='detail'&&e.default_selection==='filtered');
    rollback.push(r);continue;
  }
  assert.deepEqual(r.result.map(x=>x.operation),['overview','last-page','detail','reset','single-panel']);
  assert.deepEqual(r.result.map(x=>x.panels.map(p=>p.ordinal)),[[1,2],[5,6],[5,6],[5,6],[1]]);
  assert(r.result.every(x=>x.panels.every(p=>p.source_value_parity&&p.actual_vertices===p.vertices&&!p.connectgaps)));
  assert(r.result[2].panels.every(p=>p.mode==='exact'&&p.source_rows<=168));
  const e=r.exact_export;
  assert(e?.status==='PASS'&&e.rows===6*411456&&e.source_value_parity==='PASS'&&e.timestamp_parity==='PASS'&&e.series===6&&e.viewport==='detail');
  assert.deepEqual(e.visible,[5,6]);
  ui.push(r);
 }catch(e){failures.push(f+' '+String(e));}
}
for(const w of [390,1280])if(ui.filter(x=>x.width===w).length!==1)failures.push('missing/duplicate UI '+w);
for(const w of [390,1280])if(rollback.filter(x=>x.width===w).length!==1)failures.push('missing/duplicate R247C rollback '+w);
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:seen.size,failures,scale,ui,rollback};
await fs.writeFile('r247d-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:expected.size,observed:seen.size,failures,
 scale:scale.map(x=>({years:x.years,resolution:x.resolution,width:x.width,rows:x.rows,baseline:x.baseline,
   operations:x.operations.map(o=>({name:o.name,ordinals:o.panel_ordinals,bytes:o.page_bytes,build:o.build_seconds,peak:o.memory?.peak})),export:x.export})),ui,rollback},null,2));
if(failures.length)process.exitCode=1;
