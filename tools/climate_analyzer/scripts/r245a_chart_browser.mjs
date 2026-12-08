// Actual browser fetch, JSON parsing, and Plotly rendering on same CI runner.
// Local HTTP is not the public Streamlit network. Separate browser timings.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const dir='artifacts/r245a';
const server=JSON.parse(await fs.readFile(dir+'/server-timing.json','utf8'));
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width:1280,height:900}});
const evidence=[];
try{
 await page.goto('http://127.0.0.1:8515/index.html');
 for(const item of server.operations){
   const timings=await page.evaluate(async file=>{
     const root=document.getElementById('chart');
     Plotly.purge(root);
     const t0=performance.now();
     const response=await fetch(file,{cache:'no-store'});
     if(!response.ok)throw Error('Missing fixture: '+file);
     const text=await response.text();
     const t1=performance.now();
     const fig=JSON.parse(text);
     const t2=performance.now();
     await Plotly.newPlot(root,fig.data,fig.layout,{displaylogo:false});
     await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
     const t3=performance.now();
     return {transfer_seconds:(t1-t0)/1000,parse_seconds:(t2-t1)/1000,
       render_seconds:(t3-t2)/1000,traces:root._fullData?.length,plotly_version:Plotly.version};
   },item.file);
   assert.ok(timings.traces>0);
   evidence.push({mode:item.mode,chart:item.chart,...timings});
   await fs.writeFile(dir+'/browser-timing.json',JSON.stringify(evidence,null,2));
   console.log(JSON.stringify(evidence.at(-1)));
 }
}finally{await browser.close();}
