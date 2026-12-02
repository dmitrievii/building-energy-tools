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
 const deadline=Date.now()+120000;
 const selector='#results button[data-geonameid="'+id+'"]';
 let sent=false, clicked=false, lastError;
 while(Date.now()<deadline){
   const f=await picker(p,ns,l);
   try{
     const host=f.locator('main');
     if(await host.getAttribute('data-selected')===String(id)&&await host.getAttribute('data-query')===q&&(clicked||sent)){
       if(ns==='onebuilding'||ns==='geosphere')await f.locator('#results').waitFor({state:'hidden',timeout:5000});
       else await f.locator(selector+'[aria-pressed="true"]').waitFor({timeout:5000});
       return f;
     }
     if(!sent||await f.locator('#query').inputValue()!==q){
       await f.locator('#query').fill(q,{timeout:5000});sent=true;
     }
     if(await host.getAttribute('data-query')!==q){await p.waitForTimeout(200);continue;}
     if(!clicked){
       await f.locator(selector).waitFor({state:'visible',timeout:5000});
       await f.locator(selector).click({timeout:5000});clicked=true;
     }
     await f.locator('main[data-selected="'+id+'"]').waitFor({timeout:5000});
     if(ns==='onebuilding'||ns==='geosphere')await f.locator('#results').waitFor({state:'hidden',timeout:5000});
     else await f.locator(selector+'[aria-pressed="true"]').waitFor({timeout:5000});
     return f;
   }catch(e){lastError=e;if(!/detached|Timeout|timeout/i.test(String(e)))throw e;}
 }
 throw Error('Geographic selection not committed: '+ns+' / '+q+' / '+id+' / '+lastError);
}
async function checkNearest(p,l,ns='comparison',chooseSecond=false){
 assert.equal(ns,'comparison','Nearest table is retained only by Compare Climates');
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

const rowsEvidence=[];

async function checkUnified(p,l,ns='onebuilding',expectedId=null){
 const f=await picker(p,ns,l);
 const host=f.locator('main[data-compact="true"]');
 await host.waitFor({timeout:90000});
 await f.locator('#results').waitFor({state:'hidden',timeout:90000});
 assert.equal(await p.getByText(cats[l]['geographic.nearest_note'],{exact:true}).filter({visible:true}).count(),0);
 if(expectedId!==null)assert.equal(await host.getAttribute('data-selected'),String(expectedId));
 assert.equal(await p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button').filter({visible:true}).count(),0);
 if(ns==='onebuilding'){
   // The picker receipt can arrive before the rest of the Streamlit run.
   // Wait for the dedicated, real filtered-catalog caption (not the manifest).
   const receipt=p.locator('.st-key-_r231_catalog_admission').filter({visible:true});
   await wait(p,receipt);
   await fileIdle(p);
   await p.waitForFunction(()=>{
     const nodes=[...document.querySelectorAll('.st-key-_r231_catalog_admission [data-testid="stCaptionContainer"]')];
     return nodes.some(n=>n.getClientRects().length&&n.innerText.replace(/[^0-9]/g,'')==='9804798047');
   },null,{timeout:120000}).catch(async e=>{
     throw Error('City navigation did not publish the complete catalogue: '+(await receipt.allInnerTexts()).join(' | ')+' / '+e);
   });
   assert.equal((await receipt.innerText()).replace(/[^0-9]/g,''),'9804798047');
   await wait(p,fileReceipt(p,'station_climate_choice_file'));
 }
 return f;
}
async function liveMap(p,expected=null){
 const deadline=Date.now()+120000;
 while(Date.now()<deadline){
   for(const f of p.frames()){
     if(!f.url().includes('streamlit_folium'))continue;
     try{
       const host=await f.frameElement();
       if(!await host.isVisible())continue;
       const data=await f.evaluate(()=>{
         const L=window.L;
         if(!L)return null;
         const keys=Object.keys(window).filter(k=>k==='map'||k==='map_div'||k.startsWith('map_'));
         const map=keys.map(k=>window[k]).find(x=>x instanceof L.Map);
         if(!map)return null;
         const groups=[];
         map.eachLayer(x=>{if(typeof x.getAllChildMarkers==='function'||(typeof x.getLayers==='function'&&typeof x.getVisibleParent==='function'))groups.push(x);});
         const cluster=groups.find(g=>typeof g.getLayers==='function');
         if(!cluster)return null;
         return {zoom:map.getZoom(),center:map.getCenter(),count:cluster.getLayers().length,animating:!!map._animatingZoom||!!map._panAnim?._inProgress};
       });
       if(data&&data.count>7&&!data.animating&&(!expected||expected(data)))return {f,...data};
     }catch{}
   }
   await p.waitForTimeout(300);
 }
 throw Error('Global clustered map did not become ready');
}
async function verifyWorldMap(p,namespace,lat,lon){
 await fileIdle(p);
 let m=await liveMap(p,data=>Math.abs(data.center.lat-lat)<.2&&Math.abs(data.center.lng-lon)<.2&&data.zoom===10&&(namespace==='onebuilding'?data.count===26107:data.count>100));
 assert.ok(Math.abs(m.center.lat-lat)<.2&&Math.abs(m.center.lng-lon)<.2,
    'Search did not center on locality: '+JSON.stringify(m.center));
 assert.ok(m.zoom>=9);
 if(namespace==='onebuilding')assert.equal(m.count,26107);
 else assert.ok(m.count>100,'GeoSphere map was restricted: '+m.count);
 // Ordinary user zooms must not change the admitted marker layer.
 const z=m.zoom;
 await m.f.locator('.leaflet-control-zoom-out').click();
 const zoomedOut=await liveMap(p,data=>data.count===m.count&&data.zoom===z-1);
 await fileIdle(p);
 const quietOut=await liveMap(p,data=>data.count===m.count&&data.zoom===z-1);
 assert.equal(quietOut.count,m.count);
 // Wait for the actual Leaflet animation to settle; do not use a stale
 // frame reference or click while the zoom control is disabled.
 await quietOut.f.locator('.leaflet-control-zoom-in:not(.leaflet-disabled)').click();
 await liveMap(p,data=>data.count===m.count&&data.zoom===z);
 await fileIdle(p);
 const after=await liveMap(p,data=>data.count===m.count&&data.zoom===z);
 const quietIn=after;
 assert.ok(Math.abs(quietIn.center.lat-lat)<.2&&Math.abs(quietIn.center.lng-lon)<.2,'Browser zoom changed the city center');
 rowsEvidence.push({namespace,phase:'zoom-roundtrip',count:m.count,center:quietIn.center,zoom:z,status:'PASS'});
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
 let distant=null;
 if(namespace==='onebuilding'){
   distant=await after.f.evaluate(({lat,lon})=>{
     const map=Object.keys(window).filter(k=>k==='map'||k==='map_div'||k.startsWith('map_')).map(k=>window[k]).find(x=>x instanceof L.Map);
     const layers=[];map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')layers.push(x);});
     const center=L.latLng(lat,lon);
     const markers=layers[0].getLayers().map(x=>({lat:x.getLatLng().lat,lon:x.getLatLng().lng,tooltip:x.getTooltip()?.getContent(),distance:center.distanceTo(x.getLatLng())/1000}));
     const hits=markers.filter(x=>x.distance>35&&x.distance<75&&x.tooltip&&markers.every(y=>x===y||L.latLng(x.lat,x.lon).distanceTo(L.latLng(y.lat,y.lon))>1800));
     hits.sort((a,b)=>a.distance-b.distance);
     return hits[0]||null;
   },{lat,lon});
   assert.ok(distant,'No isolated catalogue station beyond 30 km');
   const surface=after.f.locator('.leaflet-container').first();
   await surface.scrollIntoViewIfNeeded();
   for(let i=0;i<8;i++){
     const delta=await after.f.evaluate(target=>{
       const map=Object.keys(window).filter(k=>k==='map'||k==='map_div'||k.startsWith('map_')).map(k=>window[k]).find(x=>x instanceof L.Map);
       const q=map.latLngToContainerPoint([target.lat,target.lon]),s=map.getSize();
       return {x:q.x-s.x/2,y:q.y-s.y/2,w:s.x,h:s.y};
     },distant);
     if(Math.abs(delta.x)<delta.w*.24&&Math.abs(delta.y)<delta.h*.24)break;
     const b=await surface.boundingBox();
     const dx=Math.max(-delta.w*.32,Math.min(delta.w*.32,delta.x));
     const dy=Math.max(-delta.h*.32,Math.min(delta.h*.32,delta.y));
     const x=b.x+b.width*.5,y=b.y+b.height*.5;
     await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x-dx,y-dy,{steps:14});await p.mouse.up();
     await p.waitForTimeout(500);
   }
 }
 const candidate=await after.f.evaluate((target)=>{
   const map=Object.keys(window).filter(k=>k==='map'||k==='map_div'||k.startsWith('map_')).map(k=>window[k]).find(x=>x instanceof L.Map);
   const layers=[];map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')layers.push(x);});
   const markers=layers[0].getLayers().map(x=>({point:map.latLngToContainerPoint(x.getLatLng()),tooltip:x.getTooltip()?.getContent(),lat:x.getLatLng().lat,lon:x.getLatLng().lng}));
   const size=map.getSize();
   const visible=markers.filter(x=>x.point.x>30&&x.point.y>30&&x.point.x<size.x-30&&x.point.y<size.y-30);
   // Pick an isolated marker away from the city center for a reliable canvas hit.
   if(target)return visible.find(x=>x.tooltip===target.tooltip)||null;
   const candidates=visible.filter(x=>x.tooltip&&visible.every(y=>x===y||x.point.distanceTo(y.point)>15));
   candidates.sort((a,b)=>Math.hypot(b.point.x-size.x/2,b.point.y-size.y/2)-Math.hypot(a.point.x-size.x/2,a.point.y-size.y/2));
   return candidates[0]||null;
 },distant);
 assert.ok(candidate,'No isolated visible station marker available');
 const canvas=after.f.locator('.leaflet-container').first();
 await canvas.hover({position:{x:candidate.point.x,y:candidate.point.y},timeout:30000});
 await after.f.locator('.leaflet-tooltip').filter({hasText:candidate.tooltip.split(' | ')[0]+' |'}).waitFor({timeout:15000});
 await canvas.click({position:{x:candidate.point.x,y:candidate.point.y},timeout:30000});
 const receipt=namespace==='onebuilding'?fileReceipt(p,'station_climate_choice_file'):p.locator('.st-key-_r231_geosphere_station_receipt');
 let expectedIds;
 if(namespace==='onebuilding'){
   const name=candidate.tooltip.split(' | ')[1].split(' — ')[0];
   expectedIds=realRows.filter(r=>r.name===name&&Math.abs(r.latitude-candidate.lat)<.0002&&Math.abs(r.longitude-candidate.lon)<.0002).map(r=>r.station_id);
   assert.ok(expectedIds.length,'No independent catalogue identity for '+name);
   assert.ok(distant&&distant.distance>30,'Far station was not selected');
 }else{
   const expected=candidate.tooltip.match(/· ID ([^ ·]+) ·/);
   assert.ok(expected,'Missing GeoSphere marker identity');
   expectedIds=[expected[1]];
 }
 const deadline=Date.now()+120000;
 let selected='';
 while(Date.now()<deadline){
   selected=(await receipt.innerText({timeout:5000}).catch(()=>'' )).trim();
   if(expectedIds.some(id=>selected==='ID: '+id))break;
   await p.waitForTimeout(250);
 }
 assert.ok(expectedIds.some(id=>selected==='ID: '+id),'Marker selected a different provider identity: '+selected+' expected '+expectedIds.join(','));
 await fileIdle(p);
 assert.equal((await receipt.innerText()).trim(),selected,'Selection changed after settling');
 const settled=await liveMap(p,data=>data.count===m.count&&data.zoom===z);
 assert.ok(Math.abs(settled.center.lat-candidate.lat)<2&&Math.abs(settled.center.lng-candidate.lon)<2,'Map unexpectedly jumped away after selection');
 rowsEvidence.push({namespace,count:m.count,center:m.center,zoom:z,unrestrictedZoom:true,markerClick:true,selected,distanceKm:distant?.distance??null,status:'PASS'});
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
}
async function verifyMapReset(p,namespace){
 const before=await liveMap(p);
 const receipt=namespace==='onebuilding'?fileReceipt(p,'station_climate_choice_file'):
   p.locator('.st-key-_r231_geosphere_station_receipt');
 const selected=(await receipt.innerText()).trim();
 assert.ok(selected.startsWith('ID: '));
 const label=namespace==='onebuilding'?'Reset map view to filtered stations':'Reset map';
 await p.getByRole('button',{name:label,exact:true}).filter({visible:true}).click();
 const expectedZoom=namespace==='onebuilding'?2:7;
 const after=await liveMap(p,data=>data.zoom===expectedZoom&&data.count===before.count);
 await fileIdle(p);
 assert.equal(after?.zoom,expectedZoom,'Reset did not restore catalogue overview');
 assert.equal(after?.count,before.count,'Reset changed the admitted stations');
 assert.equal((await receipt.innerText()).trim(),selected,'Reset changed the selected provider station/file');
 rowsEvidence.push({namespace,phase:'map-reset',count:after.count,zoom:after.zoom,selected,status:'PASS'});
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
}
async function verifyDraftIsolation(p,namespace,queries){
  await fileIdle(p);
  const receipt=p.locator('.st-key-_r232_map_receipt_'+namespace);
  await wait(p,receipt);
  const count=Number(await receipt.innerText());
  assert.ok(Number.isInteger(count)&&count>0);
  const m=await liveMap(p);
  const mapFrame=m.f;
  await mapFrame.evaluate(()=>{
    window.__r232MapRenders=0;
    window.addEventListener('message',e=>{
      if(e.source===window.parent&&e.data?.type==='streamlit:render')window.__r232MapRenders++;
    });
  });
  const f=await picker(p,namespace,'en');
  const input=f.locator('#query'),host=f.locator('main');
  assert.equal(await host.getAttribute('data-isolated'),'true');
  const timings=[];
  for(const query of [...queries,'',...queries]){
    const started=Date.now();
    await input.fill(query);
    await f.locator('main[data-query='+JSON.stringify(query)+']').waitFor({timeout:30000});
    if(query)await f.locator('#results button').first().waitFor({timeout:30000});
    else await f.locator('#results').waitFor({state:'hidden',timeout:30000});
    timings.push({query,roundTripMs:Date.now()-started,lookupMs:Number(await host.getAttribute('data-lookup-ms')),
      inputHandlerMs:Number(await host.getAttribute('data-input-handler-ms')),cacheHit:await host.getAttribute('data-cache-hit')==='true'});
    assert.equal(Number(await receipt.innerText()),count,'Draft query reconstructed the map');
  }
  await p.waitForTimeout(700);
  assert.equal(Number(await receipt.innerText()),count,'Late draft rerun reconstructed the map');
  assert.equal(mapFrame.isDetached(),false,'Draft query remounted the map iframe');
  const after=await liveMap(p);
  assert.equal(after.f,mapFrame);
  assert.equal(after.count,m.count);
  assert.equal(after.zoom,m.zoom);
  assert.deepEqual(after.center,m.center);
  const renderMessages=await mapFrame.evaluate(()=>window.__r232MapRenders);
  assert.equal(renderMessages,0,'Draft query retransmitted map render messages');
  assert.ok(timings.slice(-queries.length).every(t=>t.cacheHit),'Repeated queries did not use result cache');
  assert.ok(timings.every(t=>Number.isFinite(t.lookupMs)&&Number.isFinite(t.inputHandlerMs)),'Missing timing evidence');
  rowsEvidence.push({namespace,phase:'draft-isolation',mapBuilds:0,mapRenderMessages:renderMessages,timings,status:'PASS'});
  await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
  return count;
}
async function recordCommitCost(p,namespace,before){
  await fileIdle(p);
  const count=Number(await p.locator('.st-key-_r232_map_receipt_'+namespace).innerText());
  assert.ok(count>before,'Explicit choice did not update the application');
  rowsEvidence.push({namespace,phase:'commit-cost',mapBuilds:count-before,target:1,
    targetMet:count-before===1});
  await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
}
async function verifyCompactKeyboard(p){
 await fileIdle(p);
 const f=await picker(p,'onebuilding','en');
 const input=f.locator('#query'), results=f.locator('#results'), focused=f.locator('#results button:focus');
 await input.click();
 await results.locator('button').first().waitFor({state:'visible',timeout:15000});
 await input.press('Escape');
 await results.waitFor({state:'hidden',timeout:15000});
 await input.press('ArrowDown');
 await focused.waitFor({state:'visible',timeout:15000});
 assert.equal(await focused.getAttribute('data-geonameid'),await results.locator('button').first().getAttribute('data-geonameid'));
 const first=await focused.getAttribute('data-geonameid');
 if(await results.locator('button').count()>1){
   await focused.press('ArrowDown');
   await f.waitForFunction(id=>document.activeElement?.dataset.geonameid&&document.activeElement.dataset.geonameid!==id,first,{timeout:15000});
   await focused.press('ArrowUp');
   await f.waitForFunction(id=>document.activeElement?.dataset.geonameid===id,first,{timeout:15000});
 }
 // Equivalent server messages may not replace the focused DOM node.
 await fileIdle(p);
 assert.equal(await focused.getAttribute('data-geonameid'),first,'Suggestion focus was lost during idle render');
 await focused.press('Escape');
 await results.waitFor({state:'hidden',timeout:15000});
 assert.equal(await f.locator('#query:focus').count(),1);
 assert.equal(await f.locator('main').getAttribute('data-selected'),'2778067');
 rows.push({width:1280,label:'autocomplete-keyboard-focus',status:'PASS'});
 await fs.writeFile(out+'/full-app.json',JSON.stringify(rows,null,2));
}
async function chooseExactFile(p,key,l,row){
 const f=await picker(p,'onebuilding',l);
 await f.locator('#query').fill(row.station_id);
 const deadline=Date.now()+120000;
 let clicked=false,lastError;
 while(Date.now()<deadline&&!clicked){
   const current=await picker(p,'onebuilding',l);
   try{
     if(await current.locator('#query').inputValue()!==row.station_id)await current.locator('#query').fill(row.station_id);
     if(await current.locator('main').getAttribute('data-query')!==row.station_id){await p.waitForTimeout(200);continue;}
     const option=current.locator('#results button[data-provider-id="'+row.station_id+'"][data-exact="true"]');
     await option.click({timeout:5000});clicked=true;
   }catch(e){lastError=e;if(!/detached|timeout/i.test(String(e)))throw e;}
 }
 assert.ok(clicked,'Exact EPW selection did not commit: '+lastError);
 const current=await picker(p,'onebuilding',l);
 await current.locator('#results').waitFor({state:'hidden',timeout:90000});
 await wait(p,fileReceipt(p,key).getByText('ID: '+row.station_id,{exact:true}));
 await fileIdle(p);
}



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
 if(ns==='onebuilding'){
   // Start with an independently reviewed multi-variant station. Selecting
   // the exact provider ID is itself part of the unified search contract.
   const groups=new Map();
   for(const row of realRows){
     if(Math.abs(row.latitude-48.2085)>.15||Math.abs(row.longitude-16.3721)>.25)continue;
     const group=[row.name,row.latitude,row.longitude].join('|');
     if(!groups.has(group))groups.set(group,[]);
     groups.get(group).push(row);
   }
   const eligible=[...groups.values()].find(g=>g.some(x=>x.station_id==='AUT_WI_Wien-Innere.Stadt.110340_TMYx.2007-2021'));
   assert.ok(eligible&&eligible.length>=2,'No independently verified multi-variant Vienna station');
   const first=eligible.find(r=>r.station_id.includes('2004-2018'));
   assert.ok(first,'Expected previously qualified alternate climate period');
   await chooseExactFile(p,key,l,first);
   const options=await openFileOptions(p,key,l);
   const labels=(await options.allTextContents()).map(s=>s.trim());
   assert.equal(new Set(labels).size,labels.length);
   for(const label of labels){
     const period=label.match(/(\d{4})–(\d{4})/);
     if(!period)continue;
     const hits=eligible.filter(r=>r.station_id.includes(period[1]+'-'+period[2]));
     if(hits.length!==1||hits[0].station_id!== 'AUT_WI_Wien-Innere.Stadt.110340_TMYx.2007-2021')continue;
     const row=hits[0];
     await p.getByRole('option',{name:label,exact:true}).filter({visible:true}).click();
     const selection={id:row.station_id,url:row.download_url,label,labels,station:row.name};
     selection.native=await assertFile(p,key,l,selection);
     await saveFileEvidence({namespace:ns,phase:'non-default-selection',...selection,status:'PASS'});
     return selection;
   }
   throw Error('No distinct non-default variant available in selected Vienna station');
 }
 assert.equal(ns,'comparison','Only comparison uses the retained station table');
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
   await checkUnified(p,'de','onebuilding',524901);const selectedStation=(await fileReceipt(p,'station_climate_choice_file').innerText()).trim();await evidence(p,'onebuilding-auto-de',width);
   for(const l of ['es','ru','en']){
    await setLocale(p,l);
    // Require canonical state and visible selection; do not reselect the city.
    f=await picker(p,'onebuilding',l);
    await f.locator('main[data-selected="524901"][data-query="Москва"]').waitFor({timeout:90000});
    await checkUnified(p,l,'onebuilding',524901);
    assert.equal((await fileReceipt(p,'station_climate_choice_file').innerText()).trim(),selectedStation);await evidence(p,'onebuilding-'+l,width);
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
   await checkUnified(p,'en','onebuilding',524901);
   await evidence(p,'restore-city',width);
   if(width===1280){
     const onebuildingBefore=await verifyDraftIsolation(p,'onebuilding',['Gr','Gra','Graz']);
     await choose(p,'onebuilding','en','Graz',2778067);
     await checkUnified(p,'en','onebuilding',2778067);
     await recordCommitCost(p,'onebuilding',onebuildingBefore);
     await verifyCompactKeyboard(p);
     await verifyWorldMap(p,'onebuilding',47.0673,15.442);
     await verifyMapReset(p,'onebuilding');
     await wait(p,p.locator('[class*="st-key-station_climate_choice_"] [role="combobox"]'));
     await evidence(p,'onebuilding-map-selection',width);
     // GeoSphere route uses real provider metadata, not a local fixture.
     await mode(p,'geosphere','en');
     const geosphereBefore=await verifyDraftIsolation(p,'geosphere',['Wi','Wie','Wien']);
     await choose(p,'geosphere','en','Wien',2761369);
     await checkUnified(p,'en','geosphere',2761369);
     await recordCommitCost(p,'geosphere',geosphereBefore);
     await verifyWorldMap(p,'geosphere',48.2085,16.3721);
     await verifyMapReset(p,'geosphere');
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
