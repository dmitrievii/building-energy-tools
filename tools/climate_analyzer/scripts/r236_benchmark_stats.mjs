import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

export const SAMPLES=5;
export const TARGETS=Object.freeze({cold:2000,warm:500});

export function distribution(values){
 if(!values.length)return null;
 if(!values.every(v=>Number.isFinite(v)&&v>=0))throw Error('Invalid latency');
 const sorted=[...values].sort((a,b)=>a-b),n=sorted.length;
 const mean=sorted.reduce((a,b)=>a+b,0)/n;
 return {count:n,min:sorted[0],median:n%2?sorted[(n-1)/2]:(sorted[n/2-1]+sorted[n/2])/2,
   p95:sorted[Math.ceil(.95*n)-1],max:sorted[n-1],mean,
   sample_sd:n>1?Math.sqrt(sorted.reduce((sum,v)=>sum+(v-mean)**2,0)/(n-1)):null};
}

export function qualify(country,records,{acceptLatency=false}={}){
 const failures=[],latencyExceptions=[],cold=[],warm=[],entry=[];
 const require=(ok,msg)=>{if(!ok)failures.push(msg);};
 require(records.length===SAMPLES,'Exactly five independent trials required');
 for(let i=1;i<=SAMPLES;i++){
   const matches=records.filter(r=>r?.sample===i);
   if(matches.length!==1){failures.push('Sample '+i+': missing or duplicate record');continue;}
   const r=matches[0];
   require(r.country===country&&r.server==='fresh-process'&&r.browser==='fresh-context','Sample '+i+': provenance');
   require(r.error===null,'Sample '+i+': '+r.error);
   if(Number.isFinite(r.app_entry_ms)&&r.app_entry_ms>=0)entry.push(r.app_entry_ms);
   else failures.push('Sample '+i+': missing entry time');
   require(Array.isArray(r.measurements)&&r.measurements.length===2,'Sample '+i+': incomplete pair');
   for(const stage of ['cold','warm']){
     const m=(r.measurements||[]).filter(v=>v.stage===stage);
     if(m.length!==1){failures.push('Sample '+i+': missing/duplicate '+stage);continue;}
     const x=m[0],label='Sample '+i+' '+stage;
     if(Number.isFinite(x.interface_ms)&&x.interface_ms>=0){
       (stage==='cold'?cold:warm).push(x.interface_ms);
       if(x.interface_ms>TARGETS[stage])latencyExceptions.push(label+': '+x.interface_ms+' > '+TARGETS[stage]);
     }else failures.push(label+': invalid latency');
     require(x.country===country&&x.markers===4208&&['persistent','bundled'].includes(x.source)&&x.refresh_running===false&&Number.isFinite(x.elapsed_seconds)&&x.elapsed_seconds>=0&&x.elapsed_seconds<=2,label+': catalogue contract');
     require(acceptLatency?x.functional_passed===true:x.passed===true,label+': '+(acceptLatency?'functional':'original')+' qualification not passed');
     if(stage==='warm'){
       require(x.preloaded==='true',label+': asset prefetch');
       for(const key of ['retainedWhileHidden','sameFrame','sameLifetime','sameCluster','sameViewport','sameHighlight'])require(x[key]===true,label+': '+key);
     }
   }
 }
 const functionalFailures=[...failures];
 if(!acceptLatency)failures.push(...latencyExceptions);
 return {country,samples:SAMPLES,targets_ms:TARGETS,method:'five fresh server processes and browser contexts; nearest-rank empirical p95',
   cold:distribution(cold),warm:distribution(warm),app_entry:distribution(entry),
   latencyExceptions,latency_status:latencyExceptions.length?(acceptLatency?'USER_ACCEPTED_EXCEPTIONS':'FAIL'):'TARGET_PASS',
   functionalFailures,failures,passed:failures.length===0};
}
async function main(){
 const [country,dir,policy]=process.argv.slice(2);
 if(policy!==undefined&&policy!=='--accept-latency')throw Error('Unknown admission policy');
 if(!['AUT','DEU','CHE'].includes(country)||!dir)throw Error('Usage: r236_benchmark_stats.mjs AUT|DEU|CHE directory');
 const records=[];
 for(let sample=1;sample<=SAMPLES;sample++){
   try{records.push(JSON.parse(await fs.readFile(path.join(dir,'r236-benchmark-'+country+'-'+sample+'.json'),'utf8')));}
   catch(e){console.error('Evidence unavailable for sample '+sample+': '+e.message);}
 }
 const result=qualify(country,records,{acceptLatency:policy==='--accept-latency'});
 await fs.writeFile(path.join(dir,'r236-benchmark-summary-'+country+'.json'),JSON.stringify(result,null,2));
 console.log('R236 BENCHMARK SUMMARY '+JSON.stringify(result));
 if(!result.passed)process.exitCode=1;
}
if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url)await main();
