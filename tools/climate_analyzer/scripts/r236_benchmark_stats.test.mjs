import test from 'node:test';
import assert from 'node:assert/strict';
import {distribution,qualify,SAMPLES} from './r236_benchmark_stats.mjs';

function fixtures(){
 return Array.from({length:SAMPLES},(_,i)=>{
   const common={country:'AUT',markers:4208,source:'bundled',refresh_running:false,elapsed_seconds:.1,passed:true,functional_passed:true};
   return {country:'AUT',sample:i+1,server:'fresh-process',browser:'fresh-context',app_entry_ms:5000+i,
      error:null,measurements:[{...common,stage:'cold',interface_ms:1500+i*50},
      {...common,stage:'warm',interface_ms:250+i*25,preloaded:'true',
        retainedWhileHidden:true,sameFrame:true,sameLifetime:true,sameCluster:true,sameViewport:true,sameHighlight:true}]};
 });
}
test('nearest rank p95, even median, no input mutation',()=>{
 const x=[5,1,3,2,4];const r=distribution(x);
 assert.deepEqual(x,[5,1,3,2,4]);assert.equal(r.min,1);assert.equal(r.median,3);assert.equal(r.p95,5);assert.equal(r.max,5);
 assert.equal(distribution([2,4]).median,3);
});
test('all five clean pairs qualify',()=>assert.equal(qualify('AUT',fixtures()).passed,true));
test('single over-limit result not hidden by median',()=>{
 const x=fixtures();x[4].measurements[0].interface_ms=2001;
 const r=qualify('AUT',x);assert.equal(r.passed,false);assert.equal(r.cold.p95,2001);assert.ok(r.cold.median<2000);
});
test('missing, duplicate, error, viewport or prefetch failure blocks admission',()=>{
 const missing=fixtures();missing.pop();assert.equal(qualify('AUT',missing).passed,false);
 const duplicate=fixtures();duplicate[4].sample=1;assert.equal(qualify('AUT',duplicate).passed,false);
 const failed=fixtures();failed[0].error='timeout';assert.equal(qualify('AUT',failed).passed,false);
 const moved=fixtures();moved[1].measurements[1].sameViewport=false;assert.equal(qualify('AUT',moved).passed,false);
 const preload=fixtures();preload[1].measurements[1].preloaded='false';assert.equal(qualify('AUT',preload).passed,false);
});

test('user latency acceptance preserves exceptions, never admits lifecycle failures',()=>{
 const x=fixtures();x[0].measurements[0].interface_ms=2586;x[0].measurements[0].passed=false;
 const r=qualify('AUT',x,{acceptLatency:true});
 assert.equal(r.passed,true);assert.equal(r.latency_status,'USER_ACCEPTED_EXCEPTIONS');assert.equal(r.latencyExceptions.length,1);
 x[0].measurements[1].sameViewport=false;assert.equal(qualify('AUT',x,{acceptLatency:true}).passed,false);
});
