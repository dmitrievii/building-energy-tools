import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({locale:'en-US',viewport:{width:1280,height:900}});
async function idle(){
 const deadline=Date.now()+60000;
 let quiet=0;
 await page.waitForTimeout(350);
 while(Date.now()<deadline){
  const errors=page.getByTestId('stException').filter({visible:true});
  assert.equal(await errors.count(),0,'Application exception: '+(await errors.allTextContents()).join('\n'));
  if(!await page.getByTestId('stStatusWidget').filter({visible:true}).count()){
   if(++quiet>=5)return;
  }else quiet=0;
  await page.waitForTimeout(200);
 }
 throw Error('Application did not become idle');
}
try{
 await page.goto('http://127.0.0.1:8513');
 const upload=page.getByText('Upload EPW',{exact:true}).filter({visible:true}).first();
 await upload.waitFor({timeout:120000});await idle();await upload.click();await idle();
 const uploader=page.getByTestId('stMainBlockContainer').getByTestId('stFileUploader').locator('input[type=file][accept*=".epw"]');
 assert.equal(await uploader.count(),1,'Expected exactly one main EPW upload input');
 await uploader.setInputFiles('research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
 await page.locator('.st-key-_r223_analyze_epw button').click({timeout:120000});
 await page.getByRole('tab',{name:'Dataset',exact:true}).waitFor({timeout:120000});
 await idle();
 console.log('EPW activation and Overview committed');
 const group=page.locator('.st-key-_r219_group_Climate details');
 await group.waitFor({state:'attached',timeout:120000});
 await page.waitForFunction(()=>document.querySelector('.st-key-_r219_group_Climate details')?.open===true,{},{timeout:120000});
 const temp=page.locator('.st-key-_r220_page_Temperature button').filter({visible:true});
 await temp.click({timeout:120000});
 const widget=page.locator('.st-key-temperature_analysis_type').filter({visible:true});
 await widget.waitFor({timeout:120000});await idle();
 const option=page.getByRole('option',{name:'Ground temperature',exact:true}).filter({visible:true});
 const choice=widget.getByRole('combobox').filter({visible:true});
 const trigger=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});
 for(const open of [
  async()=>{if(await trigger.count()===1&&await trigger.getAttribute('aria-expanded')!=='true')await trigger.click({timeout:4000});},
  async()=>{await choice.focus();await choice.press('ArrowDown');},
  async()=>{await choice.click({timeout:4000});}
 ]){
  if(await option.count()===1)break;
  try{await open();await option.waitFor({timeout:2500});}catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
 }
 await option.click({timeout:30000});await idle();
 const modes=page.locator('.st-key-ground_temperature_analysis').filter({visible:true});
 await modes.waitFor({timeout:120000});
 console.log('Ground temperature analysis committed');
 await page.waitForFunction(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].some(g=>g.getBoundingClientRect().width>0&&g._fullLayout?.title?.text?.includes('Monthly ground-temperature profiles')&&g.data?.length),{},{timeout:120000});
 assert.equal(await page.getByTestId('stException').count(),0);
 const proof=await page.evaluate(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(g=>g.getBoundingClientRect().width>0&&g.data?.length).map(g=>({title:g._fullLayout?.title?.text,traces:g.data.length})));
 console.log(JSON.stringify({status:'PASS',source:'ordinary EPW upload',analysis:'Ground temperature',figures:proof}));
}catch(e){console.error((await page.locator('body').innerText()).slice(-18000));await page.screenshot({path:'r247-ground-failure.png',fullPage:true});throw e;}
finally{await browser.close();}
