import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({locale:'en-US',viewport:{width:1280,height:900}});
try{
 await page.goto('http://127.0.0.1:8513');
 const upload=page.getByText('Upload EPW',{exact:true}).filter({visible:true}).first();
 await upload.waitFor({timeout:120000});await upload.click();
 await page.getByTestId('stFileUploader').locator('input[type=file]').setInputFiles('research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
 await page.locator('.st-key-_r223_analyze_epw button').click({timeout:120000});
 const group=page.locator('.st-key-_r219_group_Climate details');
 await group.waitFor({state:'attached',timeout:120000});
 await page.waitForFunction(()=>document.querySelector('.st-key-_r219_group_Climate details')?.open===true,{},{timeout:120000});
 const temp=page.locator('.st-key-_r220_page_Temperature button').filter({visible:true});
 await temp.click({timeout:120000});
 const choice=page.locator('.st-key-temperature_analysis_type').filter({visible:true}).getByRole('combobox');
 await choice.waitFor({timeout:120000});
 await choice.click();
 await page.getByRole('option',{name:'Ground temperature',exact:true}).click({timeout:30000});
 const modes=page.locator('.st-key-ground_temperature_analysis').filter({visible:true});
 await modes.waitFor({timeout:120000});
 await page.waitForFunction(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].some(g=>g.getBoundingClientRect().width>0&&g._fullLayout?.title?.text?.includes('Monthly ground-temperature profiles')&&g.data?.length),{},{timeout:120000});
 assert.equal(await page.getByTestId('stException').count(),0);
 const proof=await page.evaluate(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(g=>g.getBoundingClientRect().width>0&&g.data?.length).map(g=>({title:g._fullLayout?.title?.text,traces:g.data.length})));
 console.log(JSON.stringify({status:'PASS',source:'ordinary EPW upload',analysis:'Ground temperature',figures:proof}));
}catch(e){console.error((await page.locator('body').innerText()).slice(-18000));await page.screenshot({path:'r247-ground-failure.png',fullPage:true});throw e;}
finally{await browser.close();}
