// Hosted read-only performance measurements, separate from local CI census.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
const target=process.env.TARGET_URL||'https://building-climate-analyzer.streamlit.app/';
const out='artifacts/r247-final';
const audit=JSON.parse(await fs.readFile(out+'/live-audit/live-audit.json','utf8'));
assert(audit.runtime_preflight?.matches_expected,'host runtime must match release before measurement');
const expected=audit.expected_runtime.build_id;
const labels=JSON.parse(await fs.readFile('tools/climate_analyzer/epw_climate_analyzer/i18n/catalogs/en.json','utf8'));
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
const rows=[];let error=null;
async function until(page,probe,timeout=90000){
 const t=performance.now();
 while(performance.now()-t<timeout){
   for(const f of page.frames()){
     try{const x=await probe(f);if(x)return x;}catch{}
   }
   await new Promise(r=>setTimeout(r,150));
 }
 throw Error('Hosted readiness deadline exceeded');
}
try{
 for(const width of [1280,390])for(let repeat=1;repeat<=3;repeat++){
  const ctx=await browser.newContext({locale:'en-US',viewport:{width,height:900}});
  try{
   const page=await ctx.newPage();const start=performance.now();
   const response=await page.goto(target,{waitUntil:'domcontentloaded',timeout:90000});
   assert(response&&response.ok(),'HTTP readiness');
   const frame=await until(page,async f=>{
     const h=f.locator('.st-key-_ige_language_header [data-testid="stPopoverButton"]').first();
     return await h.isVisible()&&await h.innerText().then(s=>s.includes('EN'))?f:null;
   });
   await until(page,async f=>await f.locator('#climate-analyzer-runtime-build').first().getAttribute('data-runtime-build',{timeout:500}).then(v=>v===expected).catch(()=>false));
   const startup_ms=performance.now()-start;
   const control=frame.getByText(labels['source.mode.find'],{exact:true}).filter({visible:true}).first();
   await control.waitFor({state:'visible',timeout:90000});
   const t=performance.now();await control.click({timeout:30000});
   await until(page,async f=>await f.locator('body').innerText({timeout:500}).then(s=>/Versioned station catalog:\s*[^·\n]+?\s*·\s*[\d,]+\s+records/i.test(s)));
   const find_catalog_ms=performance.now()-t;
   assert.equal(await frame.getByTestId('stException').filter({visible:true}).count(),0);
   const body=await frame.locator('body').innerText();
   assert(!/app has gone over its resource limits/i.test(body));
   const row={width,repeat,startup_ms,find_catalog_ms,build_id:expected,http:response.status()};
   rows.push(row);console.log(JSON.stringify(row));
  }finally{await ctx.close();}
 }
}catch(e){error=String(e);throw e;}finally{
 await browser.close();
 await fs.mkdir(out,{recursive:true});
 await fs.writeFile(out+'/hosted-performance.json',JSON.stringify({status:error?'FAIL':'PASS',target,expected_build:expected,rows,error,scope:'fresh browser contexts; warm server state is not guaranteed cold; no long-term provider benchmark on shared host'},null,2));
}
assert.equal(rows.length,6);
