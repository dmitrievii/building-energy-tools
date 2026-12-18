// R2.48 HF1: execute the current native request surface; historical Glide
// parameter-set contracts remain covered by their retained unit regressions.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright-core';
import {openMeasured,station,resolution,draft,selectCode,clear,rejectEmpty,selection,activateMonthly} from './r248_native_geosphere_browser.mjs';
const target=process.env.TARGET_URL||'http://127.0.0.1:8501/';
const out=process.env.PR98_REQUEST_REPORT||'artifacts/pr98-request-fast/request-report.json';
const fast=['1','true','yes'].includes(String(process.env.REQUEST_FAST_GATE||'1').toLowerCase());
const id='105',required=['rf_mittel','p','tl_mittel'];
const FIXED_START = '2020-01-01';
const FIXED_END = '2025-12-31';
const report={schema:'r248-native-geosphere-request',mode:fast?'fast':'load-path',checks:{},success:false};
let browser,page;
try{
 browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 page=await browser.newPage({viewport:{width:1440,height:1100},locale:'en-US'});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto(target);await openMeasured(page);await station(page,id);
 const monthly=await resolution(page,id,'klima-v2-1m','Monthly');
 await rejectEmpty(page,monthly);report.checks.initial_empty_submit_blocked=true;
 for(const code of required)await selectCode(page,monthly,code);
 report.checks.selection=await selection(page,monthly,required);
 assert.equal(await page.locator('.st-key-_r244c_download_receipt').filter({visible:true}).count(),0);
 // Each native resolution has its own draft. Changing resolution must
 // neither silently download nor contaminate its sibling request.
 const hourly=await resolution(page,id,'klima-v2-1h','Hourly');
 await selection(page,hourly,[]);
 await resolution(page,id,'klima-v2-1m','Monthly');
 await selection(page,monthly,required);
 report.checks.resolution_draft_isolation=true;
 await page.locator('.st-key-'+monthly+'_all_vars button').click();
 const all=await draft(page,monthly,x=>x.selected.length===x.eligible.length&&x.selected.length>=required.length);
 report.checks.select_all=all.selected.length;
 await clear(page,monthly);await rejectEmpty(page,monthly);
 report.checks.clear_all_and_empty_submit_blocked=true;
 for(const code of required)await selectCode(page,monthly,code);
 await selection(page,monthly,required);
 report.checks.reselection=true;
 if(fast){assert.equal(await page.locator('.st-key-_r244c_download_receipt').filter({visible:true}).count(),0);report.checks.no_measurement_load=true;}
 else report.checks.monthly_transaction=await activateMonthly(page,monthly,id,required,FIXED_START,FIXED_END);
 assert.deepEqual(errors,[]);report.success=true;
}catch(e){report.error=String(e.stack||e);if(page){report.failure_body=(await page.locator('body').innerText()).slice(0,20000);await fs.mkdir(out.split('/').slice(0,-1).join('/')||'.',{recursive:true});await page.screenshot({path:out.replace(/\.json$/,'')+'-failure.png',fullPage:true}).catch(()=>{});}process.exitCode=1;}
finally{await fs.mkdir(out.split('/').slice(0,-1).join('/')||'.',{recursive:true});await fs.writeFile(out,JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));if(browser)await browser.close();}
