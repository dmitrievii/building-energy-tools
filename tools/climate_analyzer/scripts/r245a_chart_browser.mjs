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
let rawBoxes=null;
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
       render_seconds:(t3-t2)/1000,traces:root._fullData?.length,plotly_version:Plotly.version,
       duration_vertices:fig.data[0]?.meta?.r245b_duration?fig.data[0].y.length:null,
       boxes:root._fullData?.[0]?.type==='box'?root.calcdata[0].map(v=>[v.q1,v.med,v.q3,v.lf,v.uf]):null};
   },item.file);
   assert.ok(timings.traces>0);
   if(item.chart==='box'){
     assert.ok(timings.boxes?.length>0);
     if(item.mode==='raw')rawBoxes=timings.boxes;
     else{
       assert.equal(timings.boxes.length,rawBoxes.length,'Monthly box count changed');
       for(let i=0;i<rawBoxes.length;i++)for(let j=0;j<5;j++)
         assert.ok(Number.isFinite(timings.boxes[i][j])&&Math.abs(timings.boxes[i][j]-rawBoxes[i][j])<=1e-10,
           'Plotly quartile/fence parity: '+JSON.stringify({i,j,raw:rawBoxes[i][j],reduced:timings.boxes[i][j]}));
       timings.box_parity='PASS';
     }
   }
   delete timings.boxes;
   evidence.push({mode:item.mode,chart:item.chart,...timings});
   await fs.writeFile(dir+'/browser-timing.json',JSON.stringify(evidence,null,2));
   console.log(JSON.stringify(evidence.at(-1)));
 }
}finally{await browser.close();}
