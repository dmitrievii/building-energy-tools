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
const expected=new Set(["hourly:47:1","hourly:47:2","hourly:47:3","hourly:100:1","hourly:100:2","10min:47:1","10min:47:2"]);
const files=await walk(process.argv[2]||'evidence'),failures=[],scale=[],ui=[],seen=new Set();
for(const f of files.filter(x=>path.basename(x)==='report.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),key=[r.resolution,r.years,r.width].join(':');
  assert(expected.has(key)&&!seen.has(key),'unknown/duplicate scale case');
  seen.add(key);
  const dir=path.dirname(f),e=JSON.parse(await fs.readFile(path.join(dir,'execution.json'),'utf8'));
  const d=JSON.parse(await fs.readFile(path.join(dir,'docker-inspect.json'),'utf8'))[0];
  const browser=JSON.parse(await fs.readFile(path.join(dir,'browser.json'),'utf8'));
  assert(e.case===key&&e.status==='COMPLETE'&&e.report_status==='PASS'&&!e.supervisor_error,'terminal receipt');
  assert(!d.State.OOMKilled&&d.State.ExitCode===0&&d.HostConfig.Memory===1536*1024**2,'memory');
  assert(r.status==='PASS'&&r.source_identity==='PASS','source integrity');
  assert.deepEqual(r.operations.map(o=>o.name),['baseline','overview','detail']);
  const [b,o,detail]=r.operations;
  assert(o.status==='PASS'&&detail.status==='PASS','progressive view not admitted');
  assert(o.lod.length===r.width&&o.lod.every(x=>x.mode==='extrema'&&x.retained_rows<=4*x.bins&&x.vertices<=8*x.bins));
  assert(detail.lod.length===r.width&&detail.lod.every(x=>x.mode==='exact'&&x.source_rows===x.retained_rows));
  if(b.status==='PASS'){
    assert(r.exact_export.status==='PASS'&&r.exact_export.digest===b.export_digest,'exact export identity');
    assert(o.serialized_bytes<b.serialized_bytes*.2,'transport reduction less than 80%');
  }else assert(b.status==='SAFE_REFUSAL');
  for(const op of r.operations.filter(x=>x.file)){
    const hits=browser.filter(x=>x.operation===op.name);
    assert.equal(hits.length,r.years===47?3:2,'missing browser experiments');
    assert(hits.every(x=>x.status==='PASS'&&x.trace_count===op.trace_count),'browser render failure');
    assert(hits.some(x=>x.width===390&&x.network==='local')&&hits.some(x=>x.width===1280&&x.network==='local'));
    if(r.years===47)assert(hits.some(x=>x.width===390&&x.network==='emulated-wan'));
  }
  scale.push({...r,browser});
 }catch(e){failures.push(f+' '+String(e));}
}
for(const k of expected)if(!seen.has(k))failures.push('missing '+k);
for(const f of files.filter(x=>path.basename(x)==='result.json')){
 try{
  const r=JSON.parse(await fs.readFile(f,'utf8')),d=JSON.parse(await fs.readFile(path.join(path.dirname(f),'docker-inspect.json'),'utf8'))[0];
  assert(!d.State.OOMKilled&&d.HostConfig.Memory===1536*1024**2);
  assert.deepEqual(r.result.map(x=>x.operation),['overview','detail','reset']);
  assert.deepEqual(r.result.map(x=>x.mode),['extrema','exact','extrema']);
  assert(r.result.every(x=>x.actual_vertices===x.vertices&&!x.connectgaps&&x.source_value_parity===true));
  assert(r.exact_export?.status==='PASS'&&r.exact_export.rows===411456&&r.exact_export.source_value_parity==='PASS'&&r.exact_export.timestamp_parity==='PASS'&&r.exact_export.missing===Math.floor((411456-1)/157)+1&&r.exact_export.viewport==='detail'&&r.exact_export.default_selection==='filtered','full filtered download identity');
  ui.push(r);
 }catch(e){failures.push(f+' '+String(e));}
}
for(const w of [390,1280])if(ui.filter(x=>x.width===w).length!==1)failures.push('missing/duplicate UI '+w);
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:seen.size,failures,scale,ui};
await fs.writeFile('r247c-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:expected.size,observed:seen.size,failures,
  scale:scale.map(x=>({years:x.years,resolution:x.resolution,width:x.width,rows:x.rows,
    operations:x.operations.map(o=>({name:o.name,status:o.status,bytes:o.serialized_bytes,vertices:o.vertices,build:o.build_seconds,serialize:o.serialize_seconds,peak:o.memory?.peak})),export:x.exact_export})),ui},null,2));
if(failures.length)process.exitCode=1;
