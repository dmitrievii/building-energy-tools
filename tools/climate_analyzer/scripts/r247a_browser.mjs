// Standalone Plotly transport/render census, not full Streamlit wall time.
// Fresh browser context per figure/profile; no source data modification.
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
const dir=path.resolve(process.argv[2]);
const report=JSON.parse(await fs.readFile(path.join(dir,'report.json'),'utf8'));
const records=[];
const server=http.createServer(async(req,res)=>{
 try{
   const name=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname.slice(1));
   if(name===''){res.setHeader('content-type','text/html');res.end('<!doctype html><meta charset="utf-8"><div id="chart"></div>');return;}
   if(!/^[a-zA-Z0-9_-]+\.json$/.test(name))throw Error('invalid path');
   const body=await fs.readFile(path.join(dir,name));
   res.setHeader('content-type','application/json');res.setHeader('content-length',body.length);res.end(body);
 }catch{res.statusCode=404;res.end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const url='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const rootCDP=await browser.newBrowserCDPSession();
async function memory(cdp){
 const [p,dom,proc]=await Promise.all([cdp.send('Performance.getMetrics'),cdp.send('Memory.getDOMCounters'),rootCDP.send('SystemInfo.getProcessInfo')]);
 const heap=Object.fromEntries(p.metrics.filter(m=>['JSHeapUsedSize','JSHeapTotalSize'].includes(m.name)).map(m=>[m.name,m.value]));
 let rendererRSS=0,rendererCount=0;
 for(const x of proc.processInfo.filter(x=>x.type==='renderer')){
   try{const s=await fs.readFile('/proc/'+x.id+'/status','utf8');const m=s.match(/^VmRSS:\s+(\d+) kB/m);if(m){rendererRSS+=Number(m[1])*1024;rendererCount++;}}catch{}
 }
 return {...heap,...dom,rendererRSS:rendererCount?rendererRSS:null,rendererCount};
}
async function run(op,width,wan){
 const ctx=await browser.newContext({viewport:{width,height:900}});
 const page=await ctx.newPage(),cdp=await ctx.newCDPSession(page);
 const item={operation:op.name,width,network:wan?'emulated-wan':'local',status:'RUNNING',bytes:op.serialized_bytes};
 let timer=null,activeSample=null;
 try{
   await cdp.send('Performance.enable');await cdp.send('Network.enable');
   await page.goto(url);await page.addScriptTag({path:path.resolve(process.argv[3])});
   if(wan)await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:40,downloadThroughput:2500000,uploadThroughput:1250000});
   item.before=await memory(cdp);item.peak={...item.before};
   const sample=async()=>{try{const m=await memory(cdp);for(const [k,v] of Object.entries(m))if(Number.isFinite(v))item.peak[k]=Math.max(item.peak[k]??0,v);}catch{}};
   timer=setInterval(()=>{if(!activeSample)activeSample=sample().finally(()=>activeSample=null);},250);
   const started=Date.now();
   const work=page.evaluate(async({file,width})=>{
     const t=performance.now(),response=await fetch('/'+file,{cache:'no-store'});
     if(!response.ok)throw Error('figure fetch failed');
     const text=await response.text(),fetched=performance.now();
     const fig=JSON.parse(text),parsed=performance.now();
     const div=document.getElementById('chart');
     await Plotly.newPlot(div,fig.data,{...fig.layout,width:Math.max(300,width-20)},{responsive:true});
     await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
     const rendered=performance.now();
     if(!div._fullLayout||!div.calcdata||div.data.length!==fig.data.length)throw Error('incomplete graph');
     let zoom=null;
     const a=div._fullLayout.xaxis;
     if(a?.type==='date'&&a.range?.length===2){
       const lo=Date.parse(a.range[0]),hi=Date.parse(a.range[1]);
       if(Number.isFinite(lo)&&hi>lo){const z=performance.now();await Plotly.relayout(div,{'xaxis.range':[new Date(lo).toISOString(),new Date(lo+(hi-lo)/10).toISOString()]});
       await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));zoom=(performance.now()-z)/1000;}
     }
     return {fetch_seconds:(fetched-t)/1000,parse_seconds:(parsed-fetched)/1000,render_seconds:(rendered-parsed)/1000,zoom_seconds:zoom,trace_count:div.data.length,plotly_version:Plotly.version};
   },{file:op.file,width});
   let timeout;try{Object.assign(item,await Promise.race([work,new Promise((_,reject)=>timeout=setTimeout(()=>reject(Error('120 s render timeout')),120000))]));}finally{clearTimeout(timeout);}
   assert.equal(item.trace_count,op.trace_count);
   item.wall_seconds=(Date.now()-started)/1000;
   item.after=await memory(cdp);item.status='PASS';
 }catch(e){item.status='FAIL';item.error=String(e);}
 finally{clearInterval(timer);if(activeSample)await activeSample;await ctx.close();records.push(item);await fs.writeFile(path.join(dir,'browser.json'),JSON.stringify(records,null,2));console.log('R247A BROWSER '+JSON.stringify(item));}
}
try{
 for(const op of report.operations.filter(o=>o.file)){
   // Both screen sizes. WAN sensitivity on the 47-year workload; transfer
   // time is measured from fetch through text receipt, not inferred bytes.
   for(const width of [1280,390])await run(op,width,false);
   if(report.years===47)await run(op,390,true);
 }
 if(!records.length)await fs.writeFile(path.join(dir,'browser.json'),JSON.stringify([]));
}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
if(records.some(x=>x.status==='FAIL'))process.exitCode=1;
