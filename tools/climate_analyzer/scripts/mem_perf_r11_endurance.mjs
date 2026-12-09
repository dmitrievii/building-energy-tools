import { chromium } from 'playwright-core';
import fs from 'node:fs/promises';
import path from 'node:path';
const out=process.env.R11_OUTPUT || 'artifacts/mem-perf-r11/endurance.json';
const url='http://127.0.0.1:8511';
const cycles=50;
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const rows=[];
let error=null;
try {
 const sentinel=await browser.newContext();
 const page=await sentinel.newPage();
 await page.goto(url);
 const marker=page.getByText(/^Sentinel: [a-f0-9]{32}$/);
 await marker.waitFor({timeout:60000});
 const identity=await marker.innerText();
 let measurement=0;
 const sample=async()=>{
   await page.getByRole('button',{name:'Refresh measurement'}).click();
   const current=++measurement;
   await page.waitForFunction(n=>{
      const rows=Array.from(document.querySelectorAll('[data-testid="stText"]'));
      return rows.some(el=>{try{return el.innerText.startsWith('R11:')&&JSON.parse(el.innerText.slice(4)).measurement===n;}catch{return false;}});
   },current,{timeout:30000});
   const text=await page.getByText(/^R11:/).innerText();
   return JSON.parse(text.slice(4));
 };
 const initial=await sample();
 for(let i=0;i<cycles;i++){
   const ctx=await browser.newContext();
   const p=await ctx.newPage();
   try {
     await p.goto(url);
     const checkbox=p.getByRole('checkbox',{name:'Generate test chart',exact:true});
     await checkbox.waitFor({state:'attached',timeout:30000});
     // React Aria's visually hidden native input is covered by its label.
     // Click the real accessible label, not a forced click or JS mutation.
     const widget=p.getByTestId('stCheckbox').filter({hasText:'Generate test chart'}).filter({visible:true});
     const label=widget.locator('label').filter({hasText:'Generate test chart'}).filter({visible:true});
     if(await checkbox.isChecked()===false){
       if(await label.count()===1)await label.click({timeout:30000});
       else {await checkbox.focus();await checkbox.press('Space');}
     }
     await p.waitForFunction(()=>[...document.querySelectorAll('input[type="checkbox"]')].some(x=>x.checked),null,{timeout:30000});
     if(!await checkbox.isChecked())throw Error('Generate test chart was not selected');
     await p.locator('[data-testid="stPlotlyChart"] .js-plotly-plot').waitFor({timeout:30000});
     await p.waitForFunction(()=>[...document.querySelectorAll('.js-plotly-plot')].some(g=>g.data?.length&&g._fullLayout),null,{timeout:30000});
   } finally {await ctx.close();}
   let observation;
   const deadline=Date.now()+15000;
   // Wait without rerunning the sentinel during the recovery window.
   do{
     await new Promise(r=>setTimeout(r,3000));
     observation=await sample();
     if(observation.reaper.expired_reaped>=initial.reaper.expired_reaped+i+1 &&
        observation.reaper.disconnected_sessions===0 &&
        !observation.reaper.allocator_recovery_pending)break;
   }while(Date.now()<deadline);
   rows.push({cycle:i+1,...observation});
   if(observation.reaper.expired_reaped<initial.reaper.expired_reaped+i+1 ||
      observation.reaper.disconnected_sessions!==0 ||
      observation.reaper.allocator_recovery_pending ||
      observation.reaper.shutdown_failures!==0)throw Error('Session recovery incomplete at cycle '+(i+1));
   if(await marker.innerText()!==identity)throw Error("Active sentinel session identity changed");
 }
 await sentinel.close();
}catch(e){error=String(e);console.error(error);}
finally{
 await browser.close();
 const warm=rows.slice(10).map(x=>x.memory.process_anon).filter(Number.isFinite);
 await fs.mkdir(path.dirname(out),{recursive:true});
 await fs.writeFile(out,JSON.stringify({scope:'Real local browser connections on fixture; accelerated TTL; not full app endurance',cycles,completed:rows.length,error,
   warmAnonymousRangeBytes:warm.length?Math.max(...warm)-Math.min(...warm):null,
   warmFirstToLastBytes:warm.length?warm.at(-1)-warm[0]:null,rows},null,2));
}
if(error||rows.length!==cycles)process.exit(1);
