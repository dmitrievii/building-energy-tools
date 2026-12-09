import fs from 'node:fs/promises';
import path from 'node:path';
const root=process.argv[2]||'evidence';
async function walk(dir){
 const out=[];
 for(const e of await fs.readdir(dir,{withFileTypes:true})){
   const p=path.join(dir,e.name);if(e.isDirectory())out.push(...await walk(p));else out.push(p);
 }
 return out;
}
const failures=[],rows=[],apps=[],seen=new Set();
const expected=new Set(),res=['10min','hourly','daily','monthly','annual'];
for(const r of res)for(const y of [1,10,25,47,100])for(const w of [1,5,10,20,50])expected.add(['synthetic',r,y,w].join(':'));
for(const p of ['geosphere','dwd','meteoswiss'])for(const r of res){
 for(const y of [1,47])expected.add([p,r,y,2].join(':'));
 if(r==='hourly')for(const w of [5,10,20,'all'])expected.add([p,r,47,w].join(':'));
}
const paths=await walk(root);
const hf1=process.env.IGE_R247A_HF1==='1';
const hf2=process.env.IGE_R247A_HF2==='1';
const replaced=new Set();
for(const [p,r] of [['geosphere','10min'],['geosphere','hourly'],['meteoswiss','hourly']]){
 for(const y of [1,47])replaced.add([p,r,y,2].join(':'));
 if(r==='hourly')for(const w of [5,10,20,'all'])replaced.add([p,r,47,w].join(':'));
}
if(hf2)for(const r of res)for(const y of [1,47])replaced.add(['meteoswiss',r,y,2].join(':'));
const executions=new Map();
for(const file of paths.filter(p=>path.basename(p)==='execution.json')){
 try{
   const e=JSON.parse(await fs.readFile(file,'utf8'));
   if(executions.has(e.case)||!replaced.has(e.case))failures.push('unexpected/duplicate execution '+e.case);
   executions.set(e.case,e);
   if(e.status!=='COMPLETE'||e.supervisor_error||e.memory_limit!==1536*1024**2||e.memory_swap!==1536*1024**2||e.container_state?.OOMKilled||e.container_state?.ExitCode!==0||e.container_state?.Running||e.docker_wait?.returncode!==0||e.docker_wait?.stdout!=='0')failures.push(e.case+' terminal execution '+e.status);
 }catch(e){failures.push(file+' '+String(e));}
}
if(hf1)for(const key of replaced)if(!executions.has(key))failures.push('missing terminal execution '+key);
for(const file of paths.filter(p=>path.basename(p)==='report.json')){
 try{
   const r=JSON.parse(await fs.readFile(file,'utf8'));
   const key=[r.provider,r.resolution,r.years,r.width].join(':');
   if(!expected.has(key)||seen.has(key))failures.push('unexpected/duplicate '+key);
   seen.add(key);
   const dir=path.dirname(file),execution=executions.get(key);
   if(hf1&&replaced.has(key)&&!execution)failures.push(key+' replacement receipt missing');
   if(execution&&execution.report_status!==r.status)failures.push(key+' report/terminal status mismatch');
   if(execution?.status==='COMPLETE'&&!r.acquisition_diagnostics?.last)failures.push(key+' acquisition journal missing');
   let b=[];
   try{b=JSON.parse(await fs.readFile(path.join(dir,'browser.json'),'utf8'));}
   catch(e){failures.push(key+' browser receipt unavailable');}
   const d=JSON.parse(await fs.readFile(path.join(dir,'docker-inspect.json'),'utf8'))[0];
   if(d.State.OOMKilled||d.State.ExitCode!==0||d.HostConfig.Memory!==1536*1024**2)failures.push(key+' container admission');
   if(!['PASS','PARTIAL','SAFE_REFUSAL'].includes(r.status))failures.push(key+' source '+r.status);
   if(r.status!=='SAFE_REFUSAL'&&r.source_identity!=='PASS')failures.push(key+' source identity missing');
   if(hf2&&r.provider==='meteoswiss'&&r.resolution==='hourly'&&r.years===47&&['20','all'].includes(String(r.width))){
     const n=String(r.width)==='all'?27:20;
     if(!['PASS','PARTIAL'].includes(r.status)||r.station!=='BER'||r.rows<402672||r.selected?.length!==n||r.columns!==n||r.source_identity!=='PASS'||r.acquisition_diagnostics?.counts?.activation_admitted!==1)failures.push(key+' mandatory large source activation');
     if(r.operations.find(o=>o.name==='histogram')?.status!=='PASS'||r.operations.find(o=>o.name==='native-export')?.status!=='PASS')failures.push(key+' mandatory scalar chart/export');
   }
   if(r.status!=='SAFE_REFUSAL'){
     const required=['preparation-cold','preparation-warm','histogram','overlay','meteogram','native-export'];
     if(['10min','hourly','daily'].includes(r.resolution))required.push('box');
     if(r.resolution!=='annual')required.push('heatmap-year');
     for(const name of required)if(r.operations.filter(o=>o.name===name).length!==1)failures.push(key+' missing/duplicate operation '+name);
   }
   for(const o of r.operations){
     if(!['PASS','SAFE_REFUSAL'].includes(o.status))failures.push(key+' '+o.name+' '+o.status);
     if(o.file){
       const hits=b.filter(x=>x.operation===o.name);
       const required=r.years===47?3:2;
       if(hits.length!==required||hits.some(x=>x.status!=='PASS')||!hits.some(x=>x.width===390&&x.network==='local')||!hits.some(x=>x.width===1280&&x.network==='local')||(required===3&&!hits.some(x=>x.width===390&&x.network==='emulated-wan')))failures.push(key+' '+o.name+' browser evidence');
     }
   }
   rows.push({...r,browser:b,evidence_origin:hf2?(r.provider==='meteoswiss'?'HF2 replacement':replaced.has(key)?'HF1 run 48308194180':'R2.47A run 48301007588'):hf1?(replaced.has(key)?'HF1 replacement':'R2.47A run 48301007588'):'R2.47A',execution:execution??null});
 }catch(e){failures.push(file+' '+String(e));}
}
for(const key of expected)if(!seen.has(key))failures.push('missing '+key);
for(const file of paths.filter(p=>path.basename(p)==='interactions.json')){
 try{
   const a=JSON.parse(await fs.readFile(file,'utf8'));
   const modes=JSON.parse(await fs.readFile(path.join(path.dirname(file),'mode-comparison.json'),'utf8'));
   const width=a[0]?.browser_memory?.viewport,rows=a[0]?.rows;
   if(a.length!==9||modes.length!==2||!a.every(x=>x.browser_memory?.viewport===width)||!modes.every(x=>x.calendar?.matrix_parity==='PASS'))failures.push(file+' incomplete real browser evidence');
   apps.push({width,rows,interactions:a,modes});
 }catch(e){failures.push(file+' '+String(e));}
}
for(const width of [390,1280])for(const rows of [411456,876600])if(apps.filter(a=>a.width===width&&a.rows===rows).length!==1)failures.push('missing/duplicate real app '+width+':'+rows);
const counts={};for(const r of rows)counts[r.status]=(counts[r.status]||0)+1;
const incidents=[...executions.values()].filter(e=>e.status!=='COMPLETE'||e.supervisor_error);
const summary={status:failures.length?'FAIL':'PASS',expected:expected.size,observed:seen.size,counts,failures,rows,apps,
  evidence_reuse:hf1?{baseline_run:48301007588,baseline_sha:'b44875a03bd44c33090fd7872d6997a3564afd7f',hf1_run:hf2?48308194180:null,hf2_new_cases:hf2?14:null,expected_retained_cases:expected.size-replaced.size,expected_replacements:replaced.size,terminal_receipts:executions.size}:null,incidents};
await fs.writeFile('r247a-summary.json',JSON.stringify(summary,null,2));
console.log(JSON.stringify({status:summary.status,expected:summary.expected,observed:summary.observed,counts,failures,evidence_reuse:summary.evidence_reuse,incidents:incidents.map(e=>({case:e.case,status:e.status,container_state:e.container_state,sampled_peak_bytes:e.sampled_peak_bytes,last_cgroup_sample:e.last_cgroup_sample,last_acquisition_event:e.last_acquisition_event,report_status:e.report_status}))},null,2));
if(failures.length)process.exitCode=1;
