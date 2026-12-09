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
 // The exact filtered download must remain authoritative even when a
 // narrow detail viewport is visible. No server state or DOM injection.
 const trigger=page.getByTestId('stPopoverButton').filter({hasText:'⇩'}).filter({visible:true}).first();
 const prepare=page.getByRole('button',{name:'Prepare download',exact:true}).filter({visible:true});
 const widget=page.locator('.st-key-mem_r2_export_r247c_1_type').filter({visible:true});
 const download=page.getByRole('button',{name:'Download',exact:true}).filter({visible:true});
 await trigger.click();
 await prepare.waitFor({state:'visible',timeout:30000});
 await widget.waitFor({state:'visible',timeout:30000});
 const defaultSelection=await widget.evaluate(el=>({text:el.innerText,controls:[...el.querySelectorAll('input,[role="combobox"],button')].map(x=>({role:x.getAttribute('role'),value:x.value,expanded:x.getAttribute('aria-expanded'),label:x.getAttribute('aria-label'),text:x.innerText}))}));
 console.log('R247C EXPORT CONTROL '+JSON.stringify(defaultSelection));
 // Verify the closed native widget, rather than a descendant with an exact
 // text match (the selected text can live inside an input or a nested span).
 assert(/filtered.*csv/i.test([defaultSelection.text,...defaultSelection.controls.flatMap(c=>[c.value,c.text,c.label])].filter(Boolean).join(' ')),'Exact filtered CSV is not the selected default');
 await prepare.click();
 // Streamlit may close the popover during a script rerun. Recover through
 // the real popover trigger, not a synthetic state or download URL.
 await page.waitForFunction(()=>[...document.querySelectorAll('[data-testid="stDownloadButton"]')].some(e=>e.textContent.includes('Download'))||[...document.querySelectorAll('[data-testid="stException"],[data-testid="stAlert"]')].some(e=>/error|memory headroom|memory pressure/i.test(e.innerText)),null,{timeout:120000}).catch(()=>{});
 if(!await download.isVisible()&&!await prepare.isVisible())await trigger.click();
 await download.waitFor({state:'visible',timeout:120000});
 const pending=page.waitForEvent('download',{timeout:120000});await download.click();
 const file=await pending,save=out+'/exact.csv';await file.saveAs(save);
 const csv=await fs.readFile(save,'utf8'),lines=csv.trimEnd().split(/\r?\n/);
 assert.equal(lines.length,411457);
 const headers=lines[0].replace(/^\uFEFF/,'').split(',');
 const col=Object.fromEntries(headers.map((v,i)=>[v,i]));
 for(const k of ['timestamp','value','source_code','time_kind','unit','resolution','aggregation'])assert(Number.isInteger(col[k]),'Missing CSV field '+k);
 let missing=0;const epoch=Date.UTC(1980,0,1);
 for(let j=0;j<411456;j++){
   const cells=lines[j+1].split(',');
   assert.equal(Date.parse(cells[col.timestamp]),epoch+j*3600000,'Source timestamp '+j);
   assert.equal(cells[col.source_code],'T');
   assert.equal(cells[col.time_kind],'reference_label');
   assert.equal(cells[col.resolution],'hourly');
   assert.equal(cells[col.aggregation],'mean');
   assert.equal(cells[col.unit],'°C');
   const value=cells[col.value];
   if(j%157===0){assert.equal(value,'','Missing value changed at '+j);missing++;}
   else{assert(value!==''&&Number.isFinite(Number(value)));assert(Math.abs(Number(value)-Math.round((10+Math.sin(j*.01)*20)*10000)/10000)<=1e-8,'Value mismatch '+j);}
 }
 assert(file.suggestedFilename().endsWith('_filtered.csv'));
 const exact_export={rows:lines.length-1,bytes:Buffer.byteLength(csv),filename:file.suggestedFilename(),status:'PASS',source_value_parity:'PASS',timestamp_parity:'PASS',missing,viewport:'detail',default_selection:'filtered'};
 console.log('R247C EXACT EXPORT '+JSON.stringify(exact_export));
 await page.keyboard.press('Escape');
 if(await prepare.isVisible())await trigger.click();
 start=performance.now();await page.getByText('Full period',{exact:true}).click();
 r=await ready('extrema');result.push({operation:'reset',wall_seconds:(performance.now()-start)/1000,...r});
 await fs.unlink(save);
 await fs.writeFile(out+'/result.json',JSON.stringify({width,result,exact_export},null,2));
 console.log('R247C UI '+JSON.stringify({width,result,exact_export}));
}catch(e){
 const diagnostics={error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),result,
   exportWidgets:await page.locator('[class*="st-key-mem_r2_export_"]').evaluateAll(els=>els.map(x=>({classes:x.className,text:x.innerText,visible:!!x.getClientRects().length}))).catch(()=>[])};
 await fs.writeFile(out+'/failure.json',JSON.stringify(diagnostics,null,2));
 console.error('R247C FAILURE '+JSON.stringify(diagnostics));
 await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});
 throw e;
}finally{await browser.close();}
