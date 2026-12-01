// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/solar-browser';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8513';
const langs={en:['English','Upload an EPW weather file','Climate','Temperature'],de:['Deutsch','EPW-Wetterdatei hochladen','Klima','Temperatur'],es:['Español','Cargar un archivo meteorológico EPW','Clima','Temperatura'],ru:['Русский','Загрузить метеофайл EPW','Климат','Температура']};
const temperatureHeading={en:'Temperature and extremes',de:'Temperatur und Extremwerte',es:'Temperatura y extremos',ru:'Температура и экстремальные значения'};
const evidence=[];
const degreeEvidence={};
const explorerEvidence={};
let failed=false;
async function unique(p,loc,label,timeout=90000){
 const deadline=Date.now()+timeout;
 const visible=loc.filter({visible:true});
 let stable=0;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception during '+label);
   if(await visible.count()===1){if(++stable>=2)return visible;}else stable=0;
   await p.waitForTimeout(150);
 }
 throw Error('Not uniquely visible: '+label+' count='+await visible.count());
}
async function settle(p){
 await p.waitForTimeout(500);
 const deadline=Date.now()+60000;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception');
   if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count())){
     await p.waitForTimeout(300);
     if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count()))return;
   }
   await p.waitForTimeout(150);
 }
 throw Error('Runtime did not settle');
}
async function switchTo(p,lang){
 const header=p.locator('.st-key-_ige_language_header');
 const trigger=header.getByTestId('stPopoverButton');
 const current=await unique(p,trigger,'language popover');
 const code=lang.toUpperCase();
 if((await current.innerText()).includes(code))return;
 const option=p.locator('.st-key-_ige_i18n_choose_'+lang+' button');
 if(!(await option.isVisible()))await current.click();
 for(const key of Object.keys(langs)){
   await unique(p,p.locator('.st-key-_ige_i18n_choose_'+key+' button').filter({hasText:langs[key][0]}),'language option '+key);
 }
 const label=await unique(p,option.filter({hasText:langs[lang][0]}),'language '+lang);
 await label.click();
 await settle(p);
 await unique(p,trigger.filter({hasText:code}),'selected language '+code);
}
async function heading(p,lang){
 await unique(p,p.getByRole('heading',{name:langs[lang][1],exact:true}), 'source heading '+lang);
}
async function nav(p,key){
 const target=await unique(p,p.getByTestId('stSidebar').locator('.st-key-'+key+' button'),key);
 await target.click();await settle(p);
}
async function source(p){
 await nav(p,'_r219_nav_Climate_source_button');
}
async function upload(p){
 await settle(p);
 const uploader=await unique(p,p.getByTestId('stFileUploader'),'EPW uploader');
 // Scope the hidden native input to the unique visible uploader.
 await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
 await (await unique(p,p.locator('.st-key-_r223_analyze_epw button'),'analyze EPW')).click();
 await unique(p,p.getByTestId('stSidebar').locator('.st-key-_r219_group_Climate button'),'Climate group');
 await settle(p);
}
async function temperature(p,lang){
 const target=p.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
 if(!(await target.filter({visible:true}).count()))await nav(p,'_r219_group_Climate');
 const button=await unique(p,target,'Temperature route');
 if(!(await button.innerText()).includes(langs[lang][3]))throw Error('Translated Temperature label mismatch '+lang);
 await button.click();await settle(p);
 await unique(p,p.getByRole('heading',{name:temperatureHeading[lang],exact:true}),'canonical Temperature renderer');
 await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
}

const degreeNames={en:'Degree days',de:'Gradtage',es:'Grados-día',ru:'Градусо-сутки'};
const metricNames={en:['Degree-hours','Degree-days'],de:['Gradstunden','Gradtage'],es:['Grados-hora','Grados-día'],ru:['Градусо-часы','Градусо-сутки']};
const captureNames={en:'Add to report',de:'Zum Bericht hinzufügen',es:'Añadir al informe',ru:'Добавить в отчёт'};
const heatNames={en:['Heating degree-hours (HGT)','Heating degree-days (HGT)'],de:['Heizgradstunden (HGT)','Heizgradtage (HGT)'],es:['Grados-hora de calefacción (HGT)','Grados-día de calefacción (HGT)'],ru:['Градусо-часы отопления (HGT)','Градусо-сутки отопления (HGT)']};
async function chooseDegree(p,lang){
 const group=p.getByTestId('stMain').locator('.st-key-temperature_analysis_type');
 const combo=await unique(p,group.getByRole('combobox'),'Temperature analysis combobox');
 await combo.click();
 const option=p.getByRole('option',{name:degreeNames[lang],exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(degreeNames[lang],{exact:true}).filter({visible:true});
 await p.waitForTimeout(500);
 if(!(await option.count())&&!(await entry.count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await option.count()===1){await option.click();await settle(p);return;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();await settle(p);return;}
   await p.waitForTimeout(150);
 }
 throw Error('Degree option not uniquely available '+lang);
}
async function inspect(p,name){
 const panel=p.locator('.st-key-_ige_r14_qualification_snapshot');
 const ts=panel.getByText(/^Snapshot captured:/).filter({visible:true});
 const previous=await ts.count()?await (await unique(p,ts,'snapshot timestamp')).innerText():'';
 await (await unique(p,panel.locator('.st-key-_ige_r14_snapshot_inspect button'),'snapshot inspect')).click();
 await p.waitForFunction(old=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>e.innerText.startsWith('Snapshot captured:')&&e.innerText!==old),previous,{timeout:60000});
 await settle(p);
 const target=await unique(p,panel.locator('.st-key-_ige_r14_snapshot_download button'),'snapshot download');
 const [download]=await Promise.all([p.waitForEvent('download'),target.click()]);
 const filename=out+'/'+name+'.json';
 await download.saveAs(filename);
 const value=JSON.parse(await fs.readFile(filename,'utf8'));
 if(value.snapshot_schema!=='MEM-PERF-R13-HF2'||!value.r143_parity)throw Error('Missing scientific parity evidence');
 return value.r143_parity;
}
function explorerWidget(p,key){
 return p.getByTestId('stMain').locator('.st-key-'+key+', [class~="st-key-'+key+'__i18n_en"], [class~="st-key-'+key+'__i18n_de"], [class~="st-key-'+key+'__i18n_es"], [class~="st-key-'+key+'__i18n_ru"]');
}
async function chooseOption(p,key,value){
 const group=explorerWidget(p,key);
 const combo=await unique(p,group.getByRole('combobox'),key);
 const selected=async()=>await group.getByText(value,{exact:true}).filter({visible:true}).count()>0 ||
   await combo.evaluate((e,v)=>e.value===v || e.getAttribute('aria-valuetext')===v,value).catch(()=>false);
 if(await selected())return;
 await combo.click();
 const option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(value,{exact:true}).filter({visible:true});
 async function clickExact(){
   if(await option.count()===1){await option.click();return true;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();return true;}
   return false;
 }
 async function verify(){
   await settle(p);
   if(!(await selected()))throw Error('Selection not retained '+key+' '+value+'; widget='+await group.innerText());
 }
 await p.waitForTimeout(300);
 if(await clickExact()){await verify();return;}
 if(await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 // Prefer the actual Streamlit search input, never a positional option guess.
 if(await combo.isEditable()&&await combo.evaluate(e=>e.tagName==='INPUT')){
   await combo.fill(value);
   await p.waitForTimeout(400);
   if(await clickExact()){await verify();return;}
   await combo.fill('');
   await p.waitForTimeout(200);
 }
 // Reset all rendered virtual-list viewports to the beginning before scanning.
 async function scroll(direction){
   return await p.evaluate(dir=>{
     const roots=document.querySelectorAll('[data-testid="stSelectboxVirtualDropdown"],[role="listbox"],[data-baseweb="menu"]');
     let changed=0;
     for(const root of roots)for(const e of [root,...root.querySelectorAll('div,ul')]){
       if(e.clientHeight<=0||e.scrollHeight<=e.clientHeight+8)continue;
       const old=e.scrollTop;
       e.scrollTop=dir===0?0:Math.min(e.scrollHeight-e.clientHeight,old+Math.max(20,e.clientHeight*.35));
       if(e.scrollTop!==old)changed++;
     }
     return changed;
   },direction);
 }
 await scroll(0);
 await p.waitForTimeout(300);
 const seen=new Set();
 for(let i=0;i<60;i++){
   for(const t of await p.getByRole('option').filter({visible:true}).allTextContents())seen.add(t);
   if(await clickExact()){await verify();return;}
   await scroll(1);
   await p.waitForTimeout(200);
 }
 throw Error('Option not uniquely available '+key+' '+value+'; observed options='+JSON.stringify([...seen]));
}
const catalog={};
for(const lang of Object.keys(langs))catalog[lang]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+lang+'.json','utf8'));
const cases={};
const refs={};
async function capture(p,lang,key){
  await unique(p,p.getByTestId('stPlotlyChart'),lang+' '+key);
  const prior=await inspect(p,lang+'-'+key);
  assert.equal(prior.displayed.length,1);
  const row=prior.displayed[0];
  if(lang==='en')refs[key]=row;
  else{
    assert.equal(row.arrays,refs[key].arrays,'Scientific arrays '+lang+' '+key);
    assert.notEqual(row.interpretation,refs[key].interpretation,'Narrative '+lang+' '+key);
  }
  await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:captureNames[lang],exact:true}),'capture '+key)).click();
  await settle(p);
  const after=await inspect(p,lang+'-'+key+'-saved');
  assert.deepEqual(after.capture.before,after.capture.saved);
  assert.equal(after.capture.before.arrays,row.arrays);
  assert.equal(after.capture.before.interpretation,row.interpretation);
  cases[lang+':'+key]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
  console.log('PASS '+lang+' '+key);
}
try{
 const ca=await browser.newContext({acceptDownloads:true});
 const p=await ca.newPage();
 await p.goto(url);await heading(p,'en');await upload(p);
 for(const lang of Object.keys(langs)){
   await switchTo(p,lang);
   const t=k=>catalog[lang][k];
   const solarKey='_r220_page_Solar_and_Radiation';
   if(!(await p.getByTestId('stSidebar').locator('.st-key-'+solarKey+' button').filter({visible:true}).count()))await nav(p,'_r219_group_Climate');
   await nav(p,solarKey);
   await unique(p,p.getByRole('heading',{name:t('solar.heading'),exact:true}),'solar heading');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.explorer'));
   await chooseOption(p,'solar_explorer_basis',t('solar.source'));
   await chooseOption(p,'r223_solar_source_variable',t('quantity.global_horizontal_irradiation'));
   await chooseOption(p,'explorer_solar_radiation_chart_type',t('explorer.histogram'));
   await capture(p,lang,'explorer-ghi-histogram');
   await chooseOption(p,'explorer_solar_radiation_chart_type',t('explorer.heatmap'));
   await capture(p,lang,'explorer-ghi-heatmap');
   if(lang!=='en')await unique(p,p.getByText(t('solar.explorer.single_cell'),{exact:true}),'localized heatmap cell caption');
   await chooseOption(p,'explorer_solar_radiation_chart_type',t('explorer.duration'));
   const quantileGroup=p.locator('.st-key-p4_duration_curve_percentages_input');
   await unique(p,quantileGroup.getByText(t('solar.explorer.quantile_positions'),{exact:true}),'localized quantile control');
   const qinput=await unique(p,quantileGroup.locator('input'),'quantile input');
   await qinput.fill('101');await qinput.press('Enter');await settle(p);
   if(lang!=='en')await unique(p,p.getByText(t('solar.explorer.quantile_invalid'),{exact:true}),'localized quantile error');
   await qinput.fill('0, 0.5, 1, 2, 5, 95, 98, 99, 99.5, 100');await qinput.press('Enter');await settle(p);
   await (await unique(p,p.locator('.st-key-p4_duration_quantile_reset button'),'reset quantiles')).click();await settle(p);
   await capture(p,lang,'explorer-ghi-duration');
   await chooseOption(p,'r223_solar_source_variable',t('solar.explorer.fraction'));
   await chooseOption(p,'explorer_solar_radiation_chart_type',t('explorer.occurrence'));
   await unique(p,p.getByText(t('solar.explorer.occurrence_fraction_boundaries'),{exact:true}),'localized fraction class boundaries');
   await capture(p,lang,'explorer-fraction-occurrence');
   await chooseOption(p,'solar_explorer_basis',t('solar.poa'));
   await chooseOption(p,'r223_solar_poa_variable',t('solar.explorer.poa'));
   await chooseOption(p,'explorer_solar_surface_irradiation_chart_type',t('explorer.profile'));
   await capture(p,lang,'explorer-poa-profile');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.monthly'));
   await chooseOption(p,'monthly_radiation_basis',t('solar.source'));
   for(const [id,key] of [['source-bar','solar.bar'],['source-line','solar.line'],['source-rose','solar.monthly_rose']]){
     await chooseOption(p,'monthly_radiation_style',t(key));
     if(id==='source-rose')await chooseOption(p,'monthly_radiation_rose_style',t('solar.sectors'));
     await capture(p,lang,id);
   }
   await chooseOption(p,'monthly_radiation_rose_style',t('solar.lines'));
   await capture(p,lang,'source-rose-lines');
   await chooseOption(p,'monthly_radiation_style',t('solar.bar'));
   await chooseOption(p,'monthly_radiation_basis',t('solar.poa'));
   await capture(p,lang,'poa-bar');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.sunpath'));
   await chooseOption(p,'solar_sun_path_chart_type',t('solar.sunpath.polar'));
   await chooseOption(p,'solar_sun_path_radiation_quantity','DNI');
   await capture(p,lang,'sunpath-dni');
   await chooseOption(p,'solar_sun_path_radiation_quantity',t('explorer.none'));
   await chooseOption(p,'solar_sun_path_thermal_colour',t('solar.sunpath.risk'));
   await capture(p,lang,'sunpath-risk');
   await chooseOption(p,'solar_sun_path_chart_type',t('solar.sunpath.technical'));
   await chooseOption(p,'technical_sun_thermal',t('solar.sunpath.outdoor'));
   await capture(p,lang,'sunpath-technical');
   await chooseOption(p,'solar_sun_path_chart_type',t('solar.sunpath.dome'));
   await capture(p,lang,'sunpath-dome');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.facade'));
   for(const [id,key] of [['facade-bar','solar.bar'],['facade-rose','solar.rose']]){
     await chooseOption(p,'solar_facade_chart_type',t(key));
     await capture(p,lang,id);
   }
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.facade_temp'));
   await capture(p,lang,'facade-temperature');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.tilt'));
   await chooseOption(p,'solar_tilt_view',t('explorer.heatmap'));
   await capture(p,lang,'tilt-heatmap');
   await chooseOption(p,'solar_tilt_view',t('solar.tilt_curves'));
   await capture(p,lang,'tilt-curves');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.cooling'));
   await capture(p,lang,'cooling-hours');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.scatter'));
   await capture(p,lang,'solar-scatter');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.totals'));
   await chooseOption(p,'extensive_total_quantity',t('quantity.global_horizontal_irradiation'));
   await (await unique(p,p.locator('.st-key-r221_extensive_representation').getByText(t('solar.final.period_totals'),{exact:true}),'period radio')).click();
   await settle(p);
   await capture(p,lang,'period-total');
   await (await unique(p,p.locator('.st-key-r221_extensive_representation').getByText(t('solar.final.cumulative'),{exact:true}),'cumulative radio')).click();
   await settle(p);await capture(p,lang,'cumulative-total');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.protection'));
   await chooseOption(p,'reference_screen_view',t('nv.ext.reference_total'));
   await capture(p,lang,'protection-total');
   await chooseOption(p,'reference_screen_view',t('nv.ext.reference_map'));
   await capture(p,lang,'protection-map');
   await chooseOption(p,'r223_solar_analysis',t('solar.analysis.sky'));
   await chooseOption(p,'sky_patch_quantity',t('explorer.total'));
   await chooseOption(p,'sky_patch_style',t('solar.final.hemisphere'));
   await capture(p,lang,'sky-hemisphere');
   await chooseOption(p,'sky_patch_style',t('solar.final.dome'));
   await capture(p,lang,'sky-dome');
 }
 await ca.close();
}catch(e){failed=true;console.error(e.stack||e);for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});}
finally{await fs.writeFile(out+'/summary.json',JSON.stringify({failed,cases},null,2));await browser.close();}
if(failed)process.exit(1);
