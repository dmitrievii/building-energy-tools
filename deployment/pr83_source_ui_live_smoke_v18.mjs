// Current canonical source UI parity, using the exact station from the
// independently acquired monthly provider fixture.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright-core';
import {openMeasured,station,resolution,draft,selectCode,clear,selection} from './r248_native_geosphere_browser.mjs';
const fixture=JSON.parse(await fs.readFile(process.env.PR83_MONTHLY_FIXTURE||'artifacts/pr83-contract-smoke/monthly-provider.json','utf8'));
const out=process.env.PR83_UI_REPORT||'artifacts/pr83-contract-smoke/source-ui.json';
const report={schema:'r248-native-source-ui',fixture,checks:{},success:false};
let browser,page;
try{
 assert.equal(fixture.success,true);const id=String(fixture.station_id);
 browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
 page=await browser.newPage({locale:'en-US',viewport:{width:1440,height:1100}});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto(process.env.TARGET_URL||'http://127.0.0.1:8501/');
 await openMeasured(page);await station(page,id);
 const monthly=await resolution(page,id,'klima-v2-1m','Monthly');
 let m=await draft(page,monthly);assert.ok(m.rows.length>0);
 for(const code of fixture.selected_provider_parameters)assert.ok(m.rows.some(r=>r.code===code),'Missing monthly field '+code);
 const table=page.locator('.st-key-'+monthly+'_variables__i18n_en');
 await table.getByText('Technical details',{exact:true}).click();
 await page.getByText('klima-v2-1m',{exact:true}).filter({visible:true}).last().waitFor();
 await table.getByText('Technical details',{exact:true}).click();
 const hourly=await resolution(page,id,'klima-v2-1h','Hourly');
 let h=await draft(page,hourly);assert.ok(h.rows.some(r=>r.code==='tl'));
 assert.ok(!h.rows.some(r=>r.code==='tl_mittel'),'Monthly parameter leaked into hourly table');
 assert.equal(await page.locator('.st-key-'+monthly+'_variables__i18n_en').filter({visible:true}).count(),0);
 await page.locator('.st-key-_r235_station_identity').getByText('geosphere:'+id,{exact:true}).waitFor();
 assert.equal(await page.locator('.st-key-ige_h1_load_year button').filter({visible:true}).count(),0,'Station-year audit must remain in service');
 await resolution(page,id,'klima-v2-1m','Monthly');await selection(page,monthly,[]);
 report.checks={monthly_fields:m.rows,hourly_fields:h.rows,provider_identity:id,resource_transition:true,monthly_hourly_isolation:true};
 assert.deepEqual(errors,[]);report.success=true;
}catch(e){report.error=String(e.stack||e);if(page)report.failure_body=(await page.locator('body').innerText()).slice(0,20000);process.exitCode=1;}
finally{await fs.mkdir(out.split('/').slice(0,-1).join('/')||'.',{recursive:true});await fs.writeFile(out,JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));if(browser)await browser.close();}
