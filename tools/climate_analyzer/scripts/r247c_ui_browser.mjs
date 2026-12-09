import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const width=Number(process.env.IGE_R247C_WIDTH||1280);
const out=process.env.IGE_R247C_OUT||'artifacts/r247c-ui';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width,height:900},locale:'en-US',acceptDownloads:true});
const result=[];
async function ready(mode){
 const h=await page.waitForFunction(mode=>{
  const g=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].find(x=>x.data?.[0]?.meta?.r247c_lod?.mode===mode);
  if(!g||!g._fullLayout)return false;
  const t=g.data[0],m=t.meta.r247c_lod;
  const firstSource=Date.UTC(1980,0,1);
  let parity=true;
  const xx=Array.from(t.x),yy=Array.from(t.y);
  for(let i=0;i<xx.length;i++){
    if(xx[i]===null){if(yy[i]!==null&&!Number.isNaN(yy[i]))parity=false;continue;}
    const j=(Date.parse(xx[i])-firstSource)/3600000;
    if(!Number.isInteger(j)||j<0||j>=411456){parity=false;continue;}
    if(j%157===0){if(yy[i]!==null&&!Number.isNaN(yy[i]))parity=false;}
    else if(typeof yy[i]!=='number'||Math.abs(yy[i]-Math.round((10+Math.sin(j*.01)*20)*10000)/10000)>1e-8)parity=false;
  }
  return {...m,actual_vertices:t.x.length,first:t.x[0],last:t.x.at(-1),connectgaps:t.connectgaps,source_value_parity:parity};
 },mode,{timeout:120000});
 const r=await h.jsonValue();await h.dispose();
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 assert.equal(r.actual_vertices,r.vertices);assert.equal(r.connectgaps,false);assert.equal(r.source_value_parity,true);
 assert.equal(await page.getByTestId('stException').count(),0);
 return r;
}
try{
 let start=performance.now();await page.goto('http://127.0.0.1:8513');
 let r=await ready('extrema');assert.equal(r.source_rows,411455);
 result.push({operation:'overview',wall_seconds:(performance.now()-start)/1000,...r});
 start=performance.now();await page.getByText('Detail period',{exact:true}).click();
 r=await ready('exact');assert(r.source_rows>0&&r.source_rows<=168);
 result.push({operation:'detail',wall_seconds:(performance.now()-start)/1000,...r});
 start=performance.now();await page.getByText('Full period',{exact:true}).click();
 r=await ready('extrema');result.push({operation:'reset',wall_seconds:(performance.now()-start)/1000,...r});
 const trigger=page.getByTestId('stPopoverButton').filter({hasText:'⇩'}).filter({visible:true}).first();
 const prepare=page.getByRole('button',{name:'Prepare download',exact:true}).filter({visible:true});
 await trigger.click();await prepare.waitFor({state:'visible',timeout:30000});
 const widget=page.locator('[class*="st-key-mem_r2_export_"][class*="_type"]').filter({visible:true}).first();
 await widget.getByText('Filtered data · CSV',{exact:true}).waitFor({state:'visible',timeout:30000});
 await prepare.click();
 const download=page.getByRole('button',{name:'Download',exact:true}).filter({visible:true});
 await download.waitFor({state:'visible',timeout:120000});
 const pending=page.waitForEvent('download',{timeout:120000});await download.click();
 const file=await pending,save=out+'/exact.csv';await file.saveAs(save);
 const csv=await fs.readFile(save,'utf8'),lines=csv.trimEnd().split(/\r?\n/);
 assert.equal(lines.length,411457);assert(lines[0].includes('source_code')&&lines[0].includes('time_kind'));
 assert(lines[1].startsWith('1980-01-01 00:00:00+00:00,'));
 assert(lines.at(-1).startsWith('2026-12-08 23:00:00+00:00,'));
 const exact_export={rows:lines.length-1,bytes:Buffer.byteLength(csv),filename:file.suggestedFilename(),status:'PASS'};
 await fs.unlink(save);
 await fs.writeFile(out+'/result.json',JSON.stringify({width,result,exact_export},null,2));
 console.log('R247C UI '+JSON.stringify({width,result,exact_export}));
}catch(e){
 await fs.writeFile(out+'/failure.json',JSON.stringify({error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),result},null,2));throw e;
}finally{await browser.close();}
