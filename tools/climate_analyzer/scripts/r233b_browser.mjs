// R2.33B HF1: real multinational measured catalogue, native browser events.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/r233b';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const root='http://127.0.0.1:8513';
const cats=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/en.json','utf8'));
async function idle(p){
  let quiet=0;
  for(let i=0;i<300;i++){
    assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
    if(await p.getByTestId('stStatusWidget').filter({visible:true}).count()===0){
      if(++quiet>=5)return;
    }else quiet=0;
    await p.waitForTimeout(200);
  }
  throw Error('Application did not settle');
}
function widget(p,key){return p.locator('.st-key-'+key+'__i18n_en').filter({visible:true});}
async function chooseFilter(p,key,value){
  await idle(p);
  const w=widget(p,key), combo=w.getByRole('combobox'), option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
  await combo.waitFor({timeout:120000});
  const actions=[()=>w.locator('[data-baseweb="select"]').click({timeout:8000}),
    ()=>combo.click({timeout:8000}),()=>combo.press('ArrowDown'),()=>combo.press('Enter')];
  for(const action of actions){
    if(await option.count()===1)break;
    try{await action();await option.waitFor({timeout:5000});}catch{}
  }
  await option.click({timeout:30000});
  await idle(p);
  await w.getByText(value,{exact:true}).waitFor({timeout:60000});
}
async function count(p){
  const receipt=p.locator('.st-key-_r233_measured_admission');
  await receipt.waitFor({timeout:120000});
  const m=(await receipt.innerText()).match(/([\d,]+) of ([\d,]+)/);
  assert.ok(m,'Missing admitted catalogue receipt');
  return m.slice(1).map(v=>Number(v.replaceAll(',','')));
}
async function mapState(p,expected){
  for(let i=0;i<300;i++){
    for(const f of p.frames()){
      if(!f.url().includes('streamlit_folium'))continue;
      try{
        if(!await (await f.frameElement()).isVisible())continue;
        const state=await f.evaluate(()=>{
          if(!window.L||!(window.map instanceof window.L.Map))return null;
          const groups=[],highlights=[];
          window.map.eachLayer(x=>{
            if(typeof x.getAllChildMarkers==='function'&&typeof x.getLayers==='function')groups.push(x);
            if(x.options?.className==='ige-selected-station')highlights.push(x.options.fillColor);
          });
          return {count:groups[0]?.getLayers().length,highlights,
                  allPurple:groups[0]?.getLayers().every(x=>x.options.fillColor==='#7c3aed')};
        });
        if(state?.count===expected&&state.highlights.length===1){
          assert.deepEqual(state.highlights,['#f59e0b']);
          assert.ok(state.allPurple);return state;
        }
      }catch(e){if(e.name==='AssertionError')throw e;}
    }
    await p.waitForTimeout(300);
  }
  throw Error('No matching persistent map: '+expected);
}
const evidence=[];
try{
 for(const country of ['DEU','AUT']){
  const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900}});
  const p=await context.newPage();
  try{
    await p.goto(root);
    await p.getByText(cats['source.mode.geosphere'],{exact:true}).filter({visible:true}).click({timeout:120000});
    const [initial,total]=await count(p);
    assert.equal(initial,total);
    assert.ok(total>645,'DWD and GeoSphere must both be admitted');
    await mapState(p,total);
    await chooseFilter(p,'_r233_measured_countries',country);
    const [filtered,original]=await count(p);
    assert.equal(original,total);assert.ok(filtered>100&&filtered<total);
    await mapState(p,filtered);
    if(country==='DEU'){
      await chooseFilter(p,'_r233_measured_datasets','DWD');
      assert.deepEqual(await count(p),[filtered,total]);
      await p.getByRole('button',{name:'Load measured climate data',exact:true}).waitFor({timeout:60000});
      assert.equal(await p.locator('.st-key-_r231_geosphere_station_receipt').filter({visible:true}).count(),0);
      // Official archive lists contain station 00433 in both resolutions.
      // Select its native ID via the common catalogue, not session injection.
      const picker=p.frameLocator('iframe[title*="geographic_autocomplete"]').locator('main[data-namespace="geosphere"]');
      await picker.locator('#query').fill('00433',{timeout:120000});
      await picker.locator('#results button[data-provider-id="00433"][data-exact="true"]').click({timeout:120000});
      await idle(p);
      const resolution='dwd_00433_resolution';
      await widget(p,resolution).getByText('Hourly observations',{exact:true}).waitFor({timeout:120000});
      await p.locator('.st-key-dwd_00433_60_start').waitFor({timeout:60000});
      await mapState(p,filtered);
      await chooseFilter(p,resolution,'10-minute observations');
      await p.locator('.st-key-dwd_00433_10_start').waitFor({timeout:60000});
      assert.deepEqual(await count(p),[filtered,total]);
      await mapState(p,filtered);
      await chooseFilter(p,resolution,'Hourly observations');
      await p.locator('.st-key-dwd_00433_60_start').waitFor({timeout:60000});
      assert.deepEqual(await count(p),[filtered,total]);
      await mapState(p,filtered);

    }else{
      await chooseFilter(p,'_r233_measured_datasets','GeoSphere Austria');
      assert.deepEqual(await count(p),[filtered,total]);
      await p.locator('.st-key-_r231_geosphere_station_receipt').waitFor({timeout:60000});
      await p.locator('.st-key-load_geosphere_interval button').waitFor({timeout:60000});
    }
    await p.screenshot({path:out+'/'+country+'.png',fullPage:true});
    evidence.push({country,total,filtered,status:'PASS'});
    await fs.writeFile(out+'/catalogue.json',JSON.stringify(evidence,null,2));
  }catch(e){
    await p.screenshot({path:out+'/'+country+'-failure.png',fullPage:true});
    await fs.writeFile(out+'/'+country+'-failure.txt',String(e)+'\n'+(await p.locator('body').innerText()).slice(0,20000));
    throw e;
  }finally{await context.close();}
 }
}finally{await browser.close();}
