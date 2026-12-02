// R2.29: real app direct station rows, canonical selection, language persistence.
// Reuse the established R2.24 full app navigation and geographic picker.
// Real app smoke test: native R2.25 language bridge and R2.24 geographic picker.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/r229';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const rows=[];
const cats={};
for(const l of ['en','de','es','ru'])cats[l]=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+l+'.json','utf8'));
const root='http://127.0.0.1:8513';
const frame=p=>p.frameLocator('iframe[title*="geographic_autocomplete"]');
const trigger=p=>p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton');
async function wait(p,loc){await loc.waitFor({state:'visible',timeout:120000});assert.equal(await p.getByTestId('stException').count(),0);}
async function locale(p,code){await p.waitForFunction(c=>document.querySelector('.st-key-_ige_language_header [data-testid="stPopoverButton"]')?.textContent.includes(c),code.toUpperCase(),{timeout:120000});}
async function setLocale(p,code,expected=code){
 const side=p.getByTestId('stSidebar');
 const box=await side.boundingBox();
 if(!box||box.x+box.width<10||await side.getAttribute('aria-expanded')==='false'){
   await p.locator('[data-testid="stSidebarCollapsedControl"] button,[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"]').filter({visible:true}).first().click({timeout:30000});
 }
 const b=p.locator('.st-key-_ige_i18n_choose_'+code+' button');
 if(!(await b.isVisible()))await trigger(p).click();
 await b.click();
 await p.waitForFunction(c=>localStorage.getItem('ige.climate-analyzer.language.v1')===c,code,{timeout:90000});
 await locale(p,expected);
 if(await b.isVisible())await p.keyboard.press('Escape');
 if(p.viewportSize().width<600){
   const collapse=p.getByTestId('stSidebarCollapseButton');
   if(await collapse.isVisible())await collapse.click();
   else {
     const fallback=side.locator('[data-testid="stSidebarHeader"] button').filter({visible:true});
     if(await fallback.count()===1)await fallback.click();
   }
   await p.waitForFunction(()=>{const s=document.querySelector('[data-testid="stSidebar"]');return !s||s.getBoundingClientRect().right<=10||s.getAttribute('aria-expanded')==='false';},{},{timeout:30000});
 }
}
async function mode(p,key,loc){
 const l=p.getByText(cats[loc]['source.mode.'+key],{exact:true}).filter({visible:true});
 await wait(p,l);await l.click();
}
async function picker(p,namespace,loc){
 // Streamlit can retain an outgoing component while mounting the new route.
 // Resolve the unique live iframe by its own namespace, locale and ready receipt.
 const deadline=Date.now()+120000;
 while(Date.now()<deadline){
   const matches=[];
   for(const h of await p.locator('iframe[title*="geographic_autocomplete"]').elementHandles()){
     try{
       if(!await h.isVisible())continue;
       const f=await h.contentFrame();
       if(f&&await f.locator('html[lang="'+loc+'"] main[data-namespace="'+namespace+'"][data-ready="true"]').count()===1)matches.push(f);
     }catch{}
   }
   if(matches.length===1)return matches[0];
   if(await p.getByTestId('stException').filter({visible:true}).count())throw Error('Application exception during picker '+namespace);
   await p.waitForTimeout(150);
 }
 throw Error('No unique ready geographic iframe: '+namespace+' / '+loc);
}
async function choose(p,ns,l,q,id){
 const f=await picker(p,ns,l);
 await f.locator('#query').fill(q);
 const result=f.locator('#results button[data-geonameid="'+id+'"]');
 await result.waitFor({timeout:90000});
 await result.click();
 await f.locator('#results button[data-geonameid="'+id+'"][aria-pressed="true"]').waitFor({timeout:90000});
 return f;
}
async function checkNearest(p,l,ns='onebuilding',chooseSecond=false){
 await wait(p,p.getByText(cats[l]['geographic.nearest_note'],{exact:true}));
 const candidates=p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button').filter({visible:true});
 await wait(p,candidates.first());
 const n=await candidates.count();
 assert.ok(n>=1&&n<=7,'Nearest physical stations: '+n);
 const primary=p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button[data-testid="stBaseButton-primary"]').filter({visible:true});
 await wait(p,primary);
 assert.equal(await primary.count(),1);
 if(chooseSecond&&n>1){
   const label=await candidates.nth(1).innerText();
   await candidates.nth(1).click();
   await wait(p,primary.filter({hasText:label}));
   assert.equal(await primary.innerText(),label);
 }
 return await primary.innerText();
}

// Resolve the mounted Leaflet iframe by its visible selected SVG station.
// Never manufacture a click event or invoke a Python callback in this test.
async function mapFrame(p,index){
 const deadline=Date.now()+90000;
 while(Date.now()<deadline){
   for(const f of p.frames()){
     if(f===p.mainFrame())continue;
     try{
       const selected=f.locator('path.ige-nearest-station-'+index+'.ige-nearest-selected');
       if(await selected.count()===1&&await selected.isVisible()){
         const host=await f.frameElement();
         if(await host.isVisible())return f;
       }
     }catch{}
   }
   if(await p.getByTestId('stException').filter({visible:true}).count())throw Error('Application exception during map selection');
   await p.waitForTimeout(200);
 }
 throw Error('Map did not highlight station index '+index);
}
async function bidirectional(p,namespace){
 const rows=p.locator('[class*="st-key-_r229_nearest_'+namespace+'_"] button').filter({visible:true});
 const primary=p.locator('[class*="st-key-_r229_nearest_'+namespace+'_"] button[data-testid="stBaseButton-primary"]').filter({visible:true});
 await wait(p,rows.nth(1));
 const count=await rows.count();
 assert.ok(count>=2&&count<=7,namespace+' needs at least two actual candidate stations');
 const labels=await rows.allTextContents();
 // Table -> selected marker, including fresh map generation.
 await rows.nth(1).click();
 await wait(p,primary.filter({hasText:labels[1].trim()}));
 let f=await mapFrame(p,1);
 assert.equal(await f.locator('path.ige-nearest-selected').count(),1);
 // Zoom out two steps so that any local candidate can be reached.
 // All local markers must remain separate, not become a cluster.
 const zoom=f.locator('.leaflet-control-zoom-out');
 await zoom.click();await zoom.click();
 const marker=f.locator('path.ige-nearest-station-0');
 await marker.waitFor({state:'visible',timeout:30000});
 await marker.hover({timeout:30000});
 const tooltip=f.locator('.leaflet-tooltip').filter({hasText:'station_idx=0 |'});
 await tooltip.waitFor({state:'visible',timeout:10000});
 await marker.click({timeout:30000});
 // Map -> canonical table selection -> new selected marker.
 await wait(p,primary.filter({hasText:labels[0].trim()}));
 assert.equal((await primary.innerText()).trim(),labels[0].trim());
 f=await mapFrame(p,0);
 assert.equal(await f.locator('path.ige-nearest-selected').count(),1);
 // Another explicit table click must not be overwritten by the old map event.
 await rows.nth(1).click();
 await wait(p,primary.filter({hasText:labels[1].trim()}));
 await mapFrame(p,1);
 assert.equal((await primary.innerText()).trim(),labels[1].trim());
 rowsEvidence.push({namespace,count,tableToMap:true,mapToTable:true,staleClickRejected:true,status:'PASS'});
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
}
const rowsEvidence=[];


const fileEvidence=[];
const realRows=JSON.parse(await fs.readFile(out+'/catalog-file-fixture.json','utf8'));
function fileWidget(p,key,l){
 return p.locator('[class*="st-key-'+key+'_"][class*="__i18n_'+l+'"]').filter({has:p.locator('[role="combobox"]')}).filter({visible:true});
}
function fileReceipt(p,key){
 return p.locator('.st-key-'+key+'_receipt').filter({visible:true});
}

const popupEvidence=[];
async function fileIdle(p){
 // Wait for a quiet application, including late map/component reruns.
 const deadline=Date.now()+60000;
 let quiet=0;
 await p.waitForTimeout(350);
 while(Date.now()<deadline){
   assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
   const busy=await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count();
   if(!busy){if(++quiet>=5)return;}else quiet=0;
   await p.waitForTimeout(200);
 }
 throw Error('Application did not become idle before file interaction');
}
async function widgetContract(p,key,l,stage){
 const data=await fileWidget(p,key,l).evaluate(el=>({
   host:el.outerHTML.slice(0,18000),
   controls:[...el.querySelectorAll('[role="combobox"],input,button,[data-baseweb="select"]')].map(e=>({
     tag:e.tagName,value:e.value,expanded:e.getAttribute('aria-expanded'),controls:e.getAttribute('aria-controls'),
     disabled:e.disabled,html:e.outerHTML.slice(0,2500)
   })),
   popups:[...document.querySelectorAll('[role="listbox"],[role="option"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]')].slice(0,30).map(e=>e.outerHTML.slice(0,2500)),
   active:document.activeElement?.outerHTML.slice(0,2500)
 })).catch(e=>({error:String(e)}));
 popupEvidence.push({key,locale:l,stage,...data});
 await fs.writeFile(out+'/native-dropdown-contract.json',JSON.stringify(popupEvidence,null,2));
}
async function openFileOptions(p,key,l){
 await fileIdle(p);
 const widget=fileWidget(p,key,l);
 const combo=widget.getByRole('combobox').filter({visible:true});
 const options=p.getByRole('option').filter({visible:true});
 // Require an actual open native popup, never set widget state from JS.
 // Use the entire BaseWeb visible control first (input focus alone may not
 // open it), then the accessible combobox and normal keyboard operation.
 const control=widget.locator('[data-baseweb="select"]').filter({visible:true});
 const actions=[
   ['visible-control',async()=>{if(await control.count()!==1)return false;await control.click({timeout:8000});return true;}],
   ['combobox',async()=>{await combo.click({timeout:8000});return true;}],
   ['keyboard',async()=>{await combo.focus();await combo.press('ArrowDown');return true;}],
   ['keyboard-enter',async()=>{await combo.focus();await combo.press('Enter');return true;}]
 ];
 await wait(p,combo);
 await widgetContract(p,key,l,'before-open');
 for(const [method,action] of actions){
   if(await options.count()>=2)return options;
   await fileIdle(p);
   if(await options.count()>=2)return options;
   try{if(!await action())continue;}catch(e){
     await widgetContract(p,key,l,method+'-action-error');
     continue;
   }
   const deadline=Date.now()+5000;
   while(Date.now()<deadline){
     assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
     if(await options.count()>=2){
       await widgetContract(p,key,l,method+'-open');
       return options;
     }
     await p.waitForTimeout(125);
   }
   await widgetContract(p,key,l,method+'-no-options');
 }
 throw Error('Native climate dropdown did not expose at least two selectable options');
}

async function assertFile(p,key,l,selection){
 const widget=fileWidget(p,key,l);
 await wait(p,widget.locator('[role="combobox"]'));
 await wait(p,fileReceipt(p,key).getByText('ID: '+selection.id,{exact:true}));
 await fileIdle(p);
 // Streamlit may put the selected value in a native input instead of a text
 // node. The server receipt is the authoritative assertion; capture the
 // native value as independent UI evidence, not getByText on an input.
 const native=await widget.evaluate(el=>({text:el.textContent,input:[...el.querySelectorAll('input')].map(e=>e.value)}));
 assert.ok([native.text,...native.input].some(v=>v.includes(selection.label)),
     'Native selected label does not match server receipt: '+JSON.stringify(native));
 return native;
}
async function chooseFileVariant(p,ns,key,l){
 const stations=p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button').filter({visible:true});
 const primary=p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button[data-testid="stBaseButton-primary"]').filter({visible:true});
 await wait(p,stations.first());
 const count=await stations.count();
 for(let i=0;i<count;i++){
   const station=(await stations.nth(i).innerText()).trim();
   const name=station.split(' — ')[0];
   const eligible=realRows.filter(r=>r.name===name);
   if(eligible.length<2)continue;
   // Clicking an already selected station causes an unnecessary full rerun.
   if((await primary.innerText()).trim()!==station){
     await stations.nth(i).click();
     await wait(p,primary.filter({hasText:station}));
   }
   await fileIdle(p);
   await p.waitForFunction(({key,ids})=>{
      const el=document.querySelector('.st-key-'+key+'_receipt');
      return el&&ids.some(id=>el.textContent.includes('ID: '+id));
   },{key,ids:eligible.map(r=>r.station_id)},{timeout:90000});
   const before=(await fileReceipt(p,key).innerText()).trim().replace(/^ID:\s*/,'');
   const options=await openFileOptions(p,key,l);
   const labels=(await options.allTextContents()).map(s=>s.trim());
   assert.equal(new Set(labels).size,labels.length,'Climate file labels must be unique');
   // Independent catalog records, not a parsed ID hidden in the option
   // label. Choose a uniquely identifiable non-default period.
   for(const label of labels){
     const period=label.match(/(\d{4})–(\d{4})/);
     if(!period)continue;
     const hits=eligible.filter(r=>r.station_id.includes(period[1]+'-'+period[2]));
     if(hits.length!==1||hits[0].station_id===before)continue;
     const row=hits[0];
     assert.ok(!label.includes(row.station_id),'Canonical ID leaked into compact label');
     const target=p.getByRole('option',{name:label,exact:true}).filter({visible:true});
     assert.equal(await target.count(),1,'Expected a unique selectable native option');
     await target.click({timeout:30000});
     const selection={id:row.station_id,url:row.download_url,label,labels,station};
     selection.native=await assertFile(p,key,l,selection);
     await saveFileEvidence({namespace:ns,phase:'non-default-selection',...selection,status:'PASS'});
     return selection;
   }
   await p.keyboard.press('Escape');
 }
 throw Error('Expected at least one nearby station with distinct real climate periods');
}
async function rememberFile(p,ns,key,selection){
 for(const l of ['ru','de','es','en']){
   await setLocale(p,l);
   if(ns==='comparison'){
     const manage=p.getByRole('tab',{name:cats[l]['compare.manage'],exact:true});
     await wait(p,manage);await manage.click();
   }
   await picker(p,ns,l);
   await assertFile(p,key,l,selection);
   await saveFileEvidence({namespace:ns,phase:'locale-persistence',locale:l,id:selection.id,status:'PASS'});
 }
}
async function saveFileEvidence(record){
 fileEvidence.push(record);
 await fs.writeFile(out+'/file-selection.json',JSON.stringify(fileEvidence,null,2));
}

async function evidence(p,label,width){
 assert.equal(await p.getByTestId('stException').count(),0);
 await p.screenshot({path:out+'/'+width+'-'+label+'.png',fullPage:true});
 rows.push({width,label,status:'PASS'});
 await fs.writeFile(out+'/full-app.json',JSON.stringify(rows,null,2));
}
try{
 for(const width of [390,1280]){
  const context=await browser.newContext({locale:'de-AT',viewport:{width,height:900},hasTouch:width<600});
  const p=await context.newPage();
  try{
   await p.goto(root);
   await locale(p,'de');
   await mode(p,'find','de');
   let f=await choose(p,'onebuilding','de','Москва',524901);
   const selectedStation=await checkNearest(p,'de','onebuilding',true);await evidence(p,'onebuilding-auto-de',width);
   for(const l of ['es','ru','en']){
    await setLocale(p,l);
    // Require canonical state and visible selection; do not reselect the city.
    f=await picker(p,'onebuilding',l);
    await f.locator('main[data-selected="524901"][data-query="Москва"]').waitFor({timeout:90000});
    await f.locator('#results button[data-geonameid="524901"][aria-pressed="true"]').waitFor({timeout:90000});
    assert.equal(await checkNearest(p,l),selectedStation);await evidence(p,'onebuilding-'+l,width);
   }
   await mode(p,'generate','en');
   f=await choose(p,'point_background','en','Wien',2761369);
   await wait(p,p.getByRole('button',{name:cats.en['geographic.apply_coordinates'],exact:true}));
   await p.getByRole('button',{name:cats.en['geographic.apply_coordinates'],exact:true}).click();
   await p.waitForFunction(()=>Math.abs(Number(document.querySelector('.st-key-ige_point_latitude input')?.value)-48.208)<.02&&Math.abs(Number(document.querySelector('.st-key-ige_point_longitude input')?.value)-16.373)<.02,{},{timeout:120000});
   await evidence(p,'generate-coordinates',width);
   const method=p.getByText(cats.en['provider.interpolation'],{exact:true}).filter({visible:true});
   await wait(p,method);await method.click();
   await choose(p,'point_interpolation','en','北京',1816670);
   await p.getByRole('button',{name:cats.en['geographic.apply_coordinates'],exact:true}).click();
   await p.waitForFunction(()=>Math.abs(Number(document.querySelector('.st-key-ige_point_latitude input')?.value)-39.904)<.03&&Math.abs(Number(document.querySelector('.st-key-ige_point_longitude input')?.value)-116.407)<.03,{},{timeout:120000});
   await evidence(p,'interpolation-coordinates',width);
   await mode(p,'find','en');
   f=await picker(p,'onebuilding','en');
   await f.locator('#results button[data-geonameid="524901"][aria-pressed="true"]').waitFor({timeout:90000});
   await evidence(p,'restore-city',width);
   if(width===1280){
     await choose(p,'onebuilding','en','Wien',2761369);
     await checkNearest(p,'en');
     await bidirectional(p,'onebuilding');
     await wait(p,p.locator('[class*="st-key-station_climate_choice_"] [role="combobox"]'));
     await evidence(p,'onebuilding-map-selection',width);
     // GeoSphere route uses real provider metadata, not a local fixture.
     await mode(p,'geosphere','en');
     await choose(p,'geosphere','en','Wien',2761369);
     await checkNearest(p,'en','geosphere');
     await bidirectional(p,'geosphere');
     await wait(p,p.locator('.st-key-geosphere_station_search input'));
     await evidence(p,'geosphere-map-selection',width);
     // Return to the EPW route before testing automatic locale.
     await mode(p,'find','en');
     await picker(p,'onebuilding','en');
   }
   await setLocale(p,'auto','de');
   await picker(p,'onebuilding','de');
   await evidence(p,'restore-auto',width);
   // Reload must preserve automatic mode. A manually selected locale is
   // checked on the actual application by the independent R2.25 suite.
   await p.reload();await locale(p,'de');
   await evidence(p,'reload-auto',width);
   if(width===1280){
     await setLocale(p,'en');
     await mode(p,'find','en');
     await choose(p,'onebuilding','en','Wien',2761369);
     const selected=await chooseFileVariant(p,'onebuilding','station_climate_choice_file','en');
     await rememberFile(p,'onebuilding','station_climate_choice_file',selected);
     // Explicitly verify the actual provider download and activated provenance.
     await fileIdle(p);
     await p.locator('.st-key-onebuilding_download_epw button').click({timeout:90000});
     const source=p.locator('.st-key-_r219_nav_Climate_source_button button');
     await wait(p,source);await source.click();
     const details=p.getByText(cats.en['source.details'],{exact:true}).filter({visible:true});
     await wait(p,details);await details.click();
     const provenance=p.getByText('station_id='+selected.id,{exact:false}).filter({visible:true}).first();
     await provenance.waitFor({timeout:120000});
     const sourceText=await provenance.innerText();
     assert.ok(sourceText.includes('requested='+selected.url),'Activated requested URL mismatch: '+sourceText);
     assert.ok(sourceText.includes('retrieved=https://climate.onebuilding.org/'),'Missing actual provider URL: '+sourceText);
     await p.getByText(cats.en['source.current'].replace('{name}',selected.id+'.epw'),{exact:true}).filter({visible:true}).first().waitFor({timeout:120000});
     await saveFileEvidence({namespace:'onebuilding',...selected,locales:['ru','de','es','en'],download:true,status:'PASS'});
     await evidence(p,'onebuilding-file-download',width);
   }
  }catch(e){
   await p.screenshot({path:out+'/'+width+'-failure.png',fullPage:true});
   const info={error:String(e),body:(await p.locator('body').innerText()).slice(0,20000),frames:[]};
   for(const f of p.frames().filter(f=>f.url().includes('geographic_autocomplete'))){
     try{info.frames.push(await f.locator('main').evaluate(el=>({data:{...el.dataset},text:el.innerText,input:el.querySelector('input')?.value})));}catch{}
   }
   await fs.writeFile(out+'/'+width+'-failure.json',JSON.stringify(info,null,2));
   throw e;
  }
  finally{await context.close();}
 }
 // Actual comparison page, with existing reviewed EPW fixture, desktop.
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900}});
 const p=await context.newPage();
 try{
  await p.goto(root);await locale(p,'en');
  await mode(p,'upload','en');
  const uploader=p.getByTestId('stMainBlockContainer').getByTestId('stFileUploader');
  await wait(p,uploader);
  await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
  await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});
  const group=p.locator('.st-key-_r219_group_Explore button');
  await wait(p,group);await group.click();
  const nav=p.locator('.st-key-_r220_page_Compare_Climates button');
  await wait(p,nav);await nav.click();
  const manage=p.getByRole('tab',{name:cats.en['compare.manage'],exact:true});
  await wait(p,manage);await manage.click();
  const enable=p.locator('.st-key-comparison_enable_station_browser').getByRole('checkbox');
  await wait(p,enable);
  // React Aria's visual checkbox is its associated label, not the hidden input.
  // Click exactly the real user-facing control and assert native checked state.
  const label=p.locator('.st-key-comparison_enable_station_browser label').filter({visible:true});
  await wait(p,label);
  if(!await enable.isChecked())await label.click({timeout:90000});
  await p.waitForFunction(()=>document.querySelector('.st-key-comparison_enable_station_browser input[type="checkbox"]')?.checked===true,{},{timeout:90000});
  await choose(p,'comparison','en','München',2867714);
  await checkNearest(p,'en','comparison',true);
  await wait(p,p.locator('[class*="st-key-_r229_comparison_file_"][class*="__i18n_en"] [role="combobox"]'));
  await evidence(p,'comparison',1280);
  const selected=await chooseFileVariant(p,'comparison','_r229_comparison_file','en');
  await rememberFile(p,'comparison','_r229_comparison_file',selected);
  await fileIdle(p);
  await p.locator('.st-key-_r229_comparison_download button').click({timeout:90000});
  const provenance=p.getByText('station_id='+selected.id,{exact:false}).filter({visible:true}).first();
  await provenance.waitFor({timeout:120000});
  const sourceText=await provenance.innerText();
  assert.ok(sourceText.includes('requested='+selected.url),'Comparison requested URL mismatch: '+sourceText);
  assert.ok(sourceText.includes('retrieved=https://climate.onebuilding.org/'),'Missing actual provider URL: '+sourceText);
  assert.ok(sourceText.includes(selected.id+'.epw'),'Comparison EPW filename mismatch: '+sourceText);
  await saveFileEvidence({namespace:'comparison',...selected,locales:['ru','de','es','en'],download:true,status:'PASS'});
  await evidence(p,'comparison-file-download',1280);
 }catch(e){await p.screenshot({path:out+'/comparison-failure.png',fullPage:true});await fs.writeFile(out+'/comparison-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000)},null,2));throw e;}
 finally{await context.close();}
}finally{
 await fs.writeFile(out+'/full-app.json',JSON.stringify(rows,null,2));
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
 await browser.close();
}
