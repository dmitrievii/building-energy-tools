import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
try {
 const widths=process.env.IGE_KLIMA_WIDTH?[Number(process.env.IGE_KLIMA_WIDTH)]:[1280,390];
 for(const width of widths){
  assert([1280,390].includes(width),'Unexpected test viewport');
  const p=await browser.newPage({viewport:{width,height:900}});
  await p.goto('http://127.0.0.1:8513');
  const group=g=>p.locator('.st-key-_r219_group_'+g+' details');
  const open=async(g,value)=>p.waitForFunction(({g,value})=>document.querySelector('.st-key-_r219_group_'+g+' details')?.open===value,{g,value},{timeout:30000});
  const runs=async()=>Number((await p.getByText(/^RUN=\d+$/).innerText()).split('=')[1]);
  const activate=async(label,page)=>{
   const prior=await runs();
   await p.getByRole('button',{name:label,exact:true}).click();
   await p.getByText('PAGE='+page,{exact:true}).waitFor();
   await p.getByText('RUN='+(prior+1),{exact:true}).waitFor();
   await open('Climate',true);
  };
  await p.getByText('PAGE=Climate File Source',{exact:true}).waitFor();
  assert.equal(await group('Climate').count(),0);
  await activate('Activate EPW','Overview');
  const sidebar=p.getByTestId('stSidebar');
  if(await sidebar.getAttribute('aria-expanded')==='false'){
   await p.locator('[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"] button,[data-testid="collapsedControl"] button').filter({visible:true}).first().click();
  }
  await p.waitForFunction(()=>{const s=document.querySelector('[data-testid="stSidebar"]');return s?.getAttribute('aria-expanded')==='true'&&s.getBoundingClientRect().right>100;});
  console.log(JSON.stringify({width,stage:'first_activation',page:'Overview',climate_open:true}));
  await group('Explore').locator('summary').click();await open('Explore',true);
  const prior=await runs();
  await group('Climate').locator('summary').click();await open('Climate',false);
  assert.equal(await runs(),prior,'Manual collapse must stay client-side');
  if(width<600){
   if(await sidebar.getAttribute('aria-expanded')==='true'){
    await sidebar.hover();
    const collapse=p.getByTestId('stSidebarCollapseButton');
    if(await collapse.isVisible())await collapse.click();
    else{
     const fallback=sidebar.locator('[data-testid="stSidebarHeader"] button').filter({visible:true});
     assert.equal(await fallback.count(),1,'Expected native sidebar close control');
     await fallback.click();
    }
   }
   await p.waitForFunction(()=>{const s=document.querySelector('[data-testid="stSidebar"]');return s?.getAttribute('aria-expanded')==='false'&&s.getBoundingClientRect().right<=10;});
  }
  // The actual checkbox input is covered by Streamlit's styled label.
  // Use native keyboard activation rather than forcing a hidden click.
  const unrelated=p.getByRole('checkbox',{name:'Unrelated control'});
  assert.equal(await unrelated.isChecked(),false);
  await unrelated.focus();
  await unrelated.press('Space');
  await p.getByText('RUN='+(prior+1),{exact:true}).waitFor();
  assert.equal(await unrelated.isChecked(),true,'Unrelated widget must actually commit');
  await open('Climate',false);await open('Explore',true);
  console.log(JSON.stringify({width,stage:'manual_collapse_persisted',unrelated_widget_committed:true}));
  await activate('Activate EPW','Overview');
  await open('Explore',true);
  await activate('Activate measured','Temperature');
  assert.equal(await p.getByTestId('stException').count(),0);
  console.log(JSON.stringify({width,status:'PASS',repeated_activation:true,manual_collapse:true,other_group_preserved:true}));
  await p.close();
 }
}finally{await browser.close();}
