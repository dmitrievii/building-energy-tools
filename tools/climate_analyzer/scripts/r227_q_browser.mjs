// Real app Overview qualification: all ten sections, CSVs, labels and chart values.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/r227-q';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const cats={};for(const l of ['en','de','es','ru'])cats[l]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+l+'.json','utf8'));
const rows=[],charts={};
const url='http://127.0.0.1:8513';
const tag=n=>'overview.label_'+String(n).padStart(3,'0');
const files=['epw_dataset_statistics.csv','epw_temperature_statistics.csv','epw_humidity_and_psychrometrics_statistics.csv','epw_solar_and_daylight_statistics.csv','epw_wind_statistics.csv','epw_sky_precipitation_and_snow_statistics.csv','epw_decision_indicators_statistics.csv','epw_monthly_summary.csv','epw_seasonal_summary.csv','epw_coldest_days.csv'];
async function visible(p,locator){await locator.waitFor({state:'visible',timeout:120000});assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);}
async function sidebar(p,open){
 const s=p.getByTestId('stSidebar');
 const isOpen=async()=>{const b=await s.boundingBox();return b&&b.x+b.width>10&&await s.getAttribute('aria-expanded')!=='false';};
 if(open&&!await isOpen())await p.locator('[data-testid="stSidebarCollapsedControl"] button,[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"]').filter({visible:true}).first().click({timeout:30000});
 if(!open&&p.viewportSize().width<600&&await isOpen()){
   const collapse=p.getByTestId('stSidebarCollapseButton');
   if(await collapse.isVisible())await collapse.click();
   else await s.locator('[data-testid="stSidebarHeader"] button').filter({visible:true}).first().click();
 }
}
async function setLocale(p,l){
 await sidebar(p,true);
 const b=p.locator('.st-key-_ige_i18n_choose_'+l+' button');
 const t=p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton');
 if(!(await b.isVisible()))await t.click();
 await b.click();
 await p.waitForFunction(c=>localStorage.getItem('ige.climate-analyzer.language.v1')===c,l,{timeout:90000});
 if(await b.isVisible())await p.keyboard.press('Escape');
 await sidebar(p,false);
}
async function chart(p,l,idx){
 const panel=p.getByTestId('stMainBlockContainer').getByRole('tabpanel').filter({visible:true});
 const metric=panel.locator('[class*="st-key-r227_metric_'+(idx===7?'Month':'Season')+'__i18n_"]');
 await visible(p,metric);
 const expected=cats[l][tag(110)];
 const selected=metric.getByRole('combobox');
 try {
   await selected.waitFor({state:'visible',timeout:30000});
   await p.waitForFunction(({key,value})=>{
     const node=document.querySelector('.st-key-'+key+' [role="combobox"]');
     return node instanceof HTMLInputElement && node.value===value;
   },{key:'r227_metric_'+(idx===7?'Month':'Season')+'__i18n_'+l,value:expected},{timeout:30000});
   assert.equal(await selected.inputValue(),expected);
 }
 catch(e) { throw Error('Canonical mean dry-bulb choice lost: '+l+' '+JSON.stringify(await metric.evaluate(el=>({text:el.innerText,html:el.outerHTML.slice(0,5000)}))),{cause:e}); }
 const fig=panel.locator('[data-testid="stPlotlyChart"] .js-plotly-plot').filter({visible:true});
 await visible(p,fig);
 const d=await fig.evaluate(e=>({x:[...e.data[0].x],y:[...e.data[0].y],title:e.layout.title?.text,xlabel:e.layout.xaxis?.title?.text,ylabel:e.layout.yaxis?.title?.text,hover:e.data[0].hovertemplate}));
 assert.ok(d.y.length>0&&d.y.every(x=>x===null||typeof x==='number'),JSON.stringify(d));
 assert.equal(d.ylabel,expected,'Chart quantity must match selected canonical metric');
 if(l!=='en'){assert.notEqual(d.xlabel,cats.en[tag(idx===7?43:44)]);assert.ok(d.hover&&!d.hover.includes('Mean dry-bulb'));}
 return d;
}
try{
 for(const width of [1280,390]){
  const c=await browser.newContext({locale:'en-US',viewport:{width,height:900},hasTouch:width<600,acceptDownloads:true});
  const p=await c.newPage();
  try{
   await p.goto(url);await sidebar(p,false);
   const main=p.getByTestId('stMainBlockContainer');
   const uploader=main.getByTestId('stFileUploader');
   await visible(p,uploader);
   await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
   await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});
   for(const l of ['en','de','es','ru']){
    if(l!=='en')await setLocale(p,l);
    const cat=cats[l],get=n=>cat[tag(n)];
    await visible(p,main.getByRole('heading',{name:get(14),exact:true}));
    for(const n of [1,3,4,14])await visible(p,main.getByRole('heading',{name:get(n),exact:true}));
    for(const n of [2,5,6,7,8,9,10,11,12,13,59,71,79,86])await visible(p,main.getByText(get(n),{exact:true}).filter({visible:true}).first());
    const body=await main.innerText();
    if(l!=='en')for(const n of [2,4,5,6,7,8,10,11,12,13,14,15,59,71,79,86]){
      const english=cats.en[tag(n)];if(english!==get(n))assert.ok(!body.includes(english),'Residual English '+english);
    }
    const observed=[];
    for(let i=0;i<10;i++){
     const tab=main.getByRole('tab',{name:get(16+i),exact:true});
     await visible(p,tab);
     // Plotly/Streamlit hover toolbars can overlap the tab strip. Use the
     // actual accessible React Aria tab activation, never a forced click.
     await p.mouse.move(1,1);
     await tab.focus();
     await tab.press('Enter');
     await p.waitForFunction(el=>el.getAttribute('aria-selected')==='true',await tab.elementHandle(),{timeout:30000});
     // Use the actual localized accessible label within the selected tab.
     // Streamlit sanitizes widget keys into CSS classes (not a literal filename).
     const section=i===9?get(120):get(16+i);
     const downloadLabel=cat['overview.download'].replace('{section}',section);
     const panel=main.getByRole('tabpanel').filter({visible:true});
     const button=panel.getByRole('button',{name:downloadLabel,exact:true}).filter({visible:true});
     await visible(p,button);
     if(width===1280){
       const [download]=await Promise.all([p.waitForEvent('download',{timeout:90000}),button.click()]);
       assert.equal(download.suggestedFilename(),files[i]);
       await fs.mkdir(out+'/'+l,{recursive:true});
       await download.saveAs(out+'/'+l+'/'+files[i]);
     }
     if(i===7||i===8){
       const data=await chart(p,l,i);
       if(l==='en')charts[width+'-'+i]=data;
       else assert.deepEqual(data.y,charts[width+'-'+i].y,'Chart numeric parity for identical canonical metric');
     }
     observed.push(get(16+i));
    }
    rows.push({width,locale:l,tabs:observed,status:'PASS'});
    await p.screenshot({path:out+'/'+width+'-'+l+'.png',fullPage:true});
    await fs.writeFile(out+'/browser.json',JSON.stringify({rows,charts},null,2));
   }
  }catch(e){await p.screenshot({path:out+'/'+width+'-failure.png',fullPage:true});await fs.writeFile(out+'/'+width+'-failure.txt',String(e)+'\n'+(await p.locator('body').innerText()).slice(0,20000));throw e;}
  finally{await c.close();}
 }
 assert.equal(rows.length,8);
}finally{await fs.writeFile(out+'/browser.json',JSON.stringify({rows,charts},null,2));await browser.close();}
