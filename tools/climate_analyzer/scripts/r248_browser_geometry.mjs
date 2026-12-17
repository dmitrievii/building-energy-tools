// Standalone real Plotly figure geometry, not an end-to-end Streamlit test.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const out=path.resolve('artifacts/r248-geometry');
const cases=JSON.parse(await fs.readFile(path.join(out,'cases.json'),'utf8'));
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const rows=[];
try {
 for(const c of cases)for(const width of [360,768,1280]){
  const p=await browser.newPage({viewport:{width,height:900}});
  const row={...c,width,status:'FAIL'};
  try{
   await p.goto(pathToFileURL(path.join(out,c.file)).href);
   await p.waitForFunction(()=>!!document.querySelector('.js-plotly-plot')?._fullLayout && !!document.querySelector('.legend'),{},{timeout:20000});
   await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   row.geometry=await p.evaluate(()=>{
    const graph=document.querySelector('.js-plotly-plot');
    const box=e=>{if(!e)return null;const b=e.getBoundingClientRect();return {left:b.left,right:b.right,top:b.top,bottom:b.bottom,width:b.width,height:b.height};};
    const title=box(graph.querySelector('.gtitle')),legend=box(graph.querySelector('.legend')),axis=box(graph.querySelector('.xtitle'));
    const overlap=(a,b)=>a&&b?Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)):null;
    return {title,legend,axis,chart:box(graph),titleLegendOverlap:overlap(title,legend),axisLegendOverlap:overlap(axis,legend)};
   });
   const g=row.geometry;
   if(!g.title||!g.legend||g.titleLegendOverlap>1||g.axisLegendOverlap>1)throw Error('Missing or overlapping title/legend/axis geometry');
   if(g.legend.left<g.chart.left-2||g.legend.right>g.chart.right+2||g.legend.bottom>g.chart.bottom+2)throw Error('Legend clipped outside chart');
   if(g.title.left<g.chart.left-2||g.title.right>g.chart.right+2||g.title.top<g.chart.top-2)throw Error('Title clipped outside chart');
   row.status='PASS';
  }catch(e){row.error=String(e);await p.screenshot({path:path.join(out,'failure-'+c.file.replace('.html','')+'-'+width+'.png')}).catch(()=>{});}
  finally{rows.push(row);await p.close();}
 }
}finally{
 console.log(JSON.stringify({cases:rows.length,pass:rows.filter(r=>r.status==='PASS').length,failures:rows.filter(r=>r.status!=='PASS')},null,2));
 await fs.writeFile(path.join(out,'geometry.json'),JSON.stringify({cases:rows.length,pass:rows.filter(r=>r.status==='PASS').length,rows},null,2));
 await browser.close();
}
if(rows.some(r=>r.status!=='PASS'))process.exit(1);
