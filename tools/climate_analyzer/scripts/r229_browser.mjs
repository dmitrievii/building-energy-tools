import { waitForEpwOverview,returnToSourceAfterEpw } from '../../../deployment/r219_navigation.mjs';
import { selectNativeMultiselect,removeNativeMultiselect,closeNativePopup } from '../../../deployment/r248_native_controls.mjs';
// R2.29: real app direct station rows, canonical selection, language persistence.
// Reuse the established R2.24 full app navigation and geographic picker.
// Real app smoke test: native R2.25 language bridge and R2.24 geographic picker.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as performanceCensus from './r246a_browser_probe.mjs';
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
// Streamlit 1.63 collapses the sidebar when the viewport becomes narrow.
 // aria-expanded changes before the 300 ms transform/width transition ends.
 // Do not infer the existence of an expand button from a transient rectangle.
const sidebarExpandSelector='[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"] button,[data-testid="collapsedControl"] button';
async function sidebarState(p){
 return p.evaluate(selector=>{
  const side=document.querySelector('[data-testid="stSidebar"]');
  const r=side?.getBoundingClientRect();
  const expand=[...document.querySelectorAll(selector)].find(e=>{
    const b=e.getBoundingClientRect(),s=getComputedStyle(e);
    return b.width>0&&b.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&b.right>0&&b.left<innerWidth;
  });
  return {expanded:side?.getAttribute('aria-expanded'),right:r?.right??null,width:r?.width??null,
          expand:!!expand,viewport:innerWidth};
 },sidebarExpandSelector);
}
async function ensureSidebarOpen(p){
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
  const remaining=Math.max(1,deadline-Date.now());
  const handle=await p.waitForFunction(selector=>{
   const s=document.querySelector('[data-testid="stSidebar"]');
   const r=s?.getBoundingClientRect();
   if(s?.getAttribute('aria-expanded')==='true'&&r.right>100&&r.width>100)return 'open';
   if(s?.getAttribute('aria-expanded')==='false'&&[...document.querySelectorAll(selector)].some(e=>{
      const b=e.getBoundingClientRect(),c=getComputedStyle(e);
      return b.width>0&&b.height>0&&b.right>0&&b.left<innerWidth&&c.visibility!=='hidden'&&c.display!=='none';
   }))return 'collapsed';
   return false;
  },sidebarExpandSelector,{timeout:remaining});
  const state=await handle.jsonValue();await handle.dispose();
  if(state==='open'){
   // The resize breakpoint can dispatch a delayed collapse. Require
   // hit-testable native geometry before handing control to setLocale.
   try{
    await trigger(p).scrollIntoViewIfNeeded({timeout:Math.min(2500,remaining)});
    await trigger(p).click({trial:true,timeout:Math.min(2500,remaining)});
    if((await sidebarState(p)).expanded==='true')return;
   }catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
   continue;
  }
  // A native breakpoint transition may remove the button between observation
  // and click. Re-read state instead of waiting 30s for an absent control.
  try{await p.locator(sidebarExpandSelector).filter({visible:true}).first().click({timeout:Math.min(2000,remaining)});}
  catch(e){if(!String(e).includes('Timeout'))throw e;}
 }
 throw Error('Sidebar did not become open: '+JSON.stringify(await sidebarState(p)));
}
async function ensureSidebarClosed(p){
 const side=p.getByTestId('stSidebar');
 if(await side.getAttribute('aria-expanded')==='true'){
   const collapse=p.getByTestId('stSidebarCollapseButton');
   // The native control may be styled for pointer hover; use the actual button.
   await side.hover();
   if(await collapse.isVisible())await collapse.click();
   else {
     const fallback=side.locator('[data-testid="stSidebarHeader"] button').filter({visible:true});
     assert.equal(await fallback.count(),1,'Expected a native sidebar close control');
     await fallback.click();
   }
 }
 await p.waitForFunction(()=>{
   const s=document.querySelector('[data-testid="stSidebar"]');
   return !!s&&s.getAttribute('aria-expanded')==='false'&&s.getBoundingClientRect().right<=10;
 },{},{timeout:30000});
}
async function setLocale(p,code,expected=code){
 const b=p.locator('.st-key-_ige_i18n_choose_'+code+' button');
 const deadline=Date.now()+90000;
 let activated=false,lastError;
 while(Date.now()<deadline&&!activated){
  await fileIdle(p);
  try{
   await ensureSidebarOpen(p);
   if(!(await b.isVisible())){
    if(await trigger(p).getAttribute('aria-expanded')!=='true')
      await trigger(p).click({timeout:4000});
   }
   await b.click({timeout:5000});
   activated=true;
  }catch(e){
   if(!/Timeout|detached|Sidebar did not become open/i.test(String(e)))throw e;
   lastError=String(e);
   // Native callback may have committed just before the old element detached.
   activated=await p.evaluate(c=>localStorage.getItem('ige.climate-analyzer.language.v1')===c,code);
   if(!activated)await p.keyboard.press('Escape');
  }
 }
 assert.ok(activated,'Native language control did not commit: '+code+' '+lastError+' '+JSON.stringify(await sidebarState(p)));
 await p.waitForFunction(c=>localStorage.getItem('ige.climate-analyzer.language.v1')===c,code,{timeout:90000});
 await locale(p,expected);
 await fileIdle(p);
 if(await b.isVisible())await p.keyboard.press('Escape');
 if(p.viewportSize().width<600)await ensureSidebarClosed(p);
}
async function mode(p,key,loc){
 // Locale and source mode are server-owned. A header can be visible
 // before the corresponding widget tree is committed after a rerun.
 await fileIdle(p);
 await locale(p,loc);
 const label=cats[loc]['source.mode.'+key];
 const l=p.getByText(label,{exact:true}).filter({visible:true});
 const radio=p.getByRole('radio',{name:label,exact:true});
 await wait(p,l);
 if(await radio.count()!==1||!await radio.isChecked())await l.click({timeout:30000});
 await fileIdle(p);
 if(await radio.count()===1)assert.ok(await radio.isChecked(),'Source mode did not commit: '+key+' / '+loc);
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
 const states=[];
 for(const f of p.frames().filter(f=>f.url().includes('geographic_autocomplete'))){
  try{states.push(await f.locator('main').evaluate(el=>({lang:el.ownerDocument.documentElement.lang,...el.dataset})));}catch{}
 }
 throw Error('No unique ready geographic iframe: '+namespace+' / '+loc+' '+JSON.stringify(states));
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
       if(ns==='onebuilding'||ns==='geosphere'||ns==='comparison')await f.locator('#results').waitFor({state:'hidden',timeout:5000});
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
     if(ns==='onebuilding'||ns==='geosphere'||ns==='comparison')await f.locator('#results').waitFor({state:'hidden',timeout:5000});
     else await f.locator(selector+'[aria-pressed="true"]').waitFor({timeout:5000});
     return f;
   }catch(e){lastError=e;if(!/detached|Timeout|timeout/i.test(String(e)))throw e;}
 }
 throw Error('Geographic selection not committed: '+ns+' / '+q+' / '+id+' / '+lastError);
}
const rowsEvidence=[];

const visualEvidence=[];
async function qualifySearchVisual(p,ns,l){
 const f=await picker(p,ns,l);
 // Sample readiness and live reference geometry atomically: a prior native
 // style receipt alone is not proof that the adjacent widget is still visible.
 const handle=await f.waitForFunction(()=>{
   const el=document.querySelector('main[data-style-source="native"]');
   const frame=window.frameElement;
   if(!el||!frame)return null;
   const doc=frame.ownerDocument,win=doc.defaultView;
   const row=frame.closest('[data-testid="stHorizontalBlock"]');
   if(!row)return null;
   const visible=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
   const native=[...row.querySelectorAll('[data-testid="stMultiSelect"],[data-testid="stSelectbox"]')].find(visible);
   if(!native)return null;
   const label=native.querySelector('[data-testid="stWidgetLabel"]');
   if(!label||!visible(label))return null;
   const labelText=label.querySelector("p")||label;
   const input=el.querySelector('#query'),heading=el.querySelector('#heading');
   const s=getComputedStyle(input),h=getComputedStyle(heading),n=win.getComputedStyle(labelText);
   const lr=label.getBoundingClientRect(),wr=native.getBoundingClientRect();
   const boxes=[...native.querySelectorAll('div,button,[role=combobox]')].map(e=>({r:e.getBoundingClientRect(),s:win.getComputedStyle(e)})).filter(({r,s})=>r.width>=wr.width*.8&&r.height>=28&&r.height<=80&&r.top>=lr.bottom-2&&(s.backgroundColor!=='transparent'&&s.backgroundColor!=='rgba(0, 0, 0, 0)'||parseFloat(s.borderTopWidth)>0)).sort((a,b)=>a.r.top-b.r.top||Number(b.s.backgroundColor!=='rgba(0, 0, 0, 0)')-Number(a.s.backgroundColor!=='rgba(0, 0, 0, 0)')||b.r.width-a.r.width||b.r.height-a.r.height);
   const box=boxes[0],ir=input.getBoundingClientRect();
   if(!box||!ir.width||!ir.height)return null;
   return {ns:el.dataset.namespace,locale:document.documentElement.lang,source:el.dataset.styleSource,
     revision:Number(el.dataset.styleRevision||0),
     isolated:el.dataset.isolated,label:{font:h.fontFamily,size:h.fontSize,weight:h.fontWeight},nativeLabel:{font:n.fontFamily,size:n.fontSize,weight:n.fontWeight},
     field:{height:ir.height,background:s.backgroundColor,radius:s.borderRadius,size:s.fontSize},
     nativeField:{height:box.r.height,background:box.s.backgroundColor,radius:box.s.borderRadius},
     verticalDelta:window.frameElement.getBoundingClientRect().top+ir.top-box.r.top};
 },null,{timeout:30000});
 const data=await handle.jsonValue();await handle.dispose();
 assert.equal(data.ns,ns);assert.equal(data.locale,l);
 visualEvidence.push(data);
 await fs.writeFile(out+'/r235hf3-visual-parity.json',JSON.stringify(visualEvidence,null,2));
 assert.deepEqual(data.label,data.nativeLabel,'Native label typography mismatch');
 assert.ok(Math.abs(data.field.height-data.nativeField.height)<=1,'Native field height mismatch');
 assert.equal(data.field.background,data.nativeField.background);
 assert.equal(data.field.radius,data.nativeField.radius);
 assert.ok(Math.abs(data.verticalDelta)<=3,'Search and native controls not aligned: '+JSON.stringify(data));
 assert.equal(data.isolated,'true');
 return data;
}
async function qualifyDelayedSearchStyle(p,ns,l){
 const f=await picker(p,ns,l);
 const initial=await qualifySearchVisual(p,ns,l);
 const before=await f.locator('main').getAttribute('data-query');
 const frame=await f.frameElement();
 await frame.evaluate(el=>{
   const row=el.closest('[data-testid="stHorizontalBlock"]');
   const widgets=[...row.querySelectorAll('[data-testid="stMultiSelect"],[data-testid="stSelectbox"]')];
   if(!widgets.length)throw Error('Missing native widgets');
   el.__r236TestHidden=widgets.map(w=>[w,w.style.getPropertyValue('display'),w.style.getPropertyPriority('display')]);
   for(const [w] of el.__r236TestHidden)w.style.setProperty('display','none','important');
 });
 try{
   // Do not race a 250 ms timer against the sampler. Observe the actual
   // unavailable state, then restore the native siblings in a finally block.
   await f.evaluate(()=>window.dispatchEvent(new Event('resize')));
   await f.locator('main[data-style-source="pending"]').waitFor({timeout:10000});
 }finally{
   await frame.evaluate(el=>{
     for(const [w,v,priority] of el.__r236TestHidden||[]){
       if(v)w.style.setProperty('display',v,priority);else w.style.removeProperty('display');
     }
     delete el.__r236TestHidden;
   });
 }
 await f.waitForFunction(revision=>{
   const main=document.querySelector('main[data-style-source="native"]');
   return main&&Number(main.dataset.styleRevision)>revision;
 },initial.revision,{timeout:30000});
 const recovered=await qualifySearchVisual(p,ns,l);
 assert.ok(recovered.revision>initial.revision,'No fresh visual synchronization after restoration');
 assert.equal(await f.locator('main').getAttribute('data-query'),before);
 visualEvidence.push({ns,locale:l,phase:'delayed-reference-recovery',beforeRevision:initial.revision,afterRevision:recovered.revision,status:'PASS'});
 await fs.writeFile(out+'/r235hf3-visual-parity.json',JSON.stringify(visualEvidence,null,2));
}

async function checkUnified(p,l,ns='onebuilding',expectedId=null){
 const f=await picker(p,ns,l);
 const host=f.locator('main[data-compact="true"]');
 await host.waitFor({timeout:90000});
 await f.locator('#results').waitFor({state:'hidden',timeout:90000});
 assert.equal(await p.getByText(cats[l]['geographic.nearest_note'],{exact:true}).filter({visible:true}).count(),0);
 if(expectedId!==null)assert.equal(await host.getAttribute('data-selected'),String(expectedId));
 assert.equal(await p.locator('[class*="st-key-_r229_nearest_'+ns+'_"] button').filter({visible:true}).count(),0);
 if(ns==='onebuilding'||ns==='comparison'){
   // The picker receipt can arrive before the rest of the Streamlit run.
   // Wait for the dedicated, real filtered-catalog caption (not the manifest).
   const receiptKey=ns==='onebuilding'?'_r231_catalog_admission':'_r232_comparison_catalog_admission';
   const receipt=p.locator('.st-key-'+receiptKey).filter({visible:true});
   await wait(p,receipt);
   await fileIdle(p);
   await p.waitForFunction(key=>{
     const nodes=[...document.querySelectorAll('.st-key-'+key+' [data-testid="stCaptionContainer"]')];
     return nodes.some(n=>n.getClientRects().length&&n.innerText.replace(/[^0-9]/g,'')==='9804798047');
   },receiptKey,{timeout:120000}).catch(async e=>{
     throw Error('City navigation did not publish the complete catalogue: '+(await receipt.allInnerTexts()).join(' | ')+' / '+e);
   });
   assert.equal((await receipt.innerText()).replace(/[^0-9]/g,''),'9804798047');
   await wait(p,fileReceipt(p,ns==='onebuilding'?'station_climate_choice_file':'_r229_comparison_file'));
 }
 return f;
}
async function liveMap(p,expected=null,pollMs=300){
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
         const highlights=[];
         map.eachLayer(x=>{
           if(x.options?.className==='ige-selected-station'){
             const point=x.getLatLng(),pane=map.getPane(x.options.pane);
             highlights.push({index:x.options.igeStationIndex,lat:point.lat,lon:point.lng,
               fill:x.options.fillColor,radius:x.getRadius(),interactive:x.options.interactive,
               pane:x.options.pane,pointerEvents:pane?.style.pointerEvents});
           }
         });
         return {zoom:map.getZoom(),center:map.getCenter(),count:cluster.getLayers().length,
           highlights,clusterStamp:L.stamp(cluster),animating:!!map._animatingZoom||!!map._panAnim?._inProgress,
           viewportReady:window.__r236ViewportReady!==false};
       });
       if(data&&data.count>7&&!data.animating&&data.viewportReady&&(!expected||expected(data)))return {f,...data};
     }catch{}
   }
   await p.waitForTimeout(pollMs);
 }
 throw Error('Global clustered map did not become ready');
}
async function verifyHighlight(p,namespace,expected=null){
 await fileIdle(p);
 const m=await liveMap(p,data=>data.highlights.length===1&&(!expected||expected.lat===undefined||
   (Math.abs(data.highlights[0].lat-expected.lat)<.0002&&Math.abs(data.highlights[0].lon-expected.lon)<.0002)));
 const h=m.highlights[0];
 assert.equal(h.fill,'#f59e0b','Selected station must be yellow');
 assert.equal(h.radius,10);
 assert.equal(h.interactive,false);
 assert.equal(h.pane,'igeSelectedStation');
 assert.equal(h.pointerEvents,'none');
 const base=await m.f.evaluate(index=>{
   const map=window.map;
   const groups=[];map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')groups.push(x);});
   const markers=groups[0].getLayers();
   const selected=markers.find(x=>x.getTooltip()?.getContent().startsWith('station_idx='+index+' | '));
   return {allPurple:markers.every(x=>x.options.fillColor==='#7c3aed'),
     tooltip:selected?.getTooltip()?.getContent(),lat:selected?.getLatLng().lat,lon:selected?.getLatLng().lng,
     dynamicGroups:(window.feature_group||[]).map(g=>g.getLayers().length),
     activeDynamicGroups:(window.feature_group||[]).filter(g=>map.hasLayer(g)).length,
     detachedDynamicGroups:(window.feature_group||[]).filter(g=>!map.hasLayer(g)).length};
 },h.index);
 assert.ok(base.allPurple,'Base cluster styling was modified');
 assert.ok(base.tooltip,'Highlight is not an admitted base station');
 assert.ok(Math.abs(base.lat-h.lat)<.0002&&Math.abs(base.lon-h.lon)<.0002,'Highlight coordinates do not match base station');
 assert.deepEqual(base.dynamicGroups,[1],'Only one marker may be in the dynamic feature group');
 assert.equal(base.activeDynamicGroups,1,'Expected exactly one registered active overlay');
 assert.equal(base.detachedDynamicGroups,0,'Detached highlight references accumulated');
 if(expected?.tooltip)assert.equal(base.tooltip,expected.tooltip,'Clicked station does not own highlight');
 if(expected?.providerId)assert.ok(base.tooltip.includes('· ID '+expected.providerId+' ·'),'GeoSphere highlight identity mismatch');
 if(expected?.name)assert.ok(base.tooltip.split(' | ')[1].startsWith(expected.name+' — '),'EPW highlight name mismatch');
 return {...m,highlight:h,tooltip:base.tooltip,registry:{active:base.activeDynamicGroups,detached:base.detachedDynamicGroups}};
}
async function verifyRepeatedHighlights(p,namespace,initial,candidate,receipt,originalIds){
 // Real user clicks alternate between two independently identified stations
 // within the existing viewport. Do not fire synthetic Leaflet events.
 const alternate=await initial.f.evaluate(({selectedTooltip,fixtures,provider})=>{
   const map=window.map,groups=[];
   map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')groups.push(x);});
   const size=map.getSize();
   const visible=groups[0].getLayers().map(x=>{
     const loc=x.getLatLng(),point=map.latLngToContainerPoint(loc);
     return {lat:loc.lat,lon:loc.lng,point,tooltip:x.getTooltip()?.getContent()};
   }).filter(x=>x.tooltip&&x.point.x>30&&x.point.y>30&&x.point.x<size.x-30&&x.point.y<size.y-30);
   for(const hit of visible){
     if(hit.tooltip===selectedTooltip||!visible.every(other=>other===hit||hit.point.distanceTo(other.point)>22))continue;
     const name=hit.tooltip.split(' | ')[1]?.split(' — ')[0];
     const ids=provider==='geosphere'?[hit.tooltip.match(/· ID ([^ ·]+) ·/)?.[1]].filter(Boolean):
       fixtures.filter(r=>r.name===name&&Math.abs(r.latitude-hit.lat)<.0002&&Math.abs(r.longitude-hit.lon)<.0002).map(r=>r.station_id);
     if(ids.length)return {...hit,ids};
   }
   return null;
 },{selectedTooltip:candidate.tooltip,fixtures:namespace==='geosphere'?[]:realRows,provider:namespace});
 assert.ok(alternate,'No independently identified alternate visible station for highlight lifecycle');
 const steps=[];
 let current=initial;
 for(const target of [alternate,{...candidate,ids:originalIds},alternate,{...candidate,ids:originalIds}]){
   const point=await current.f.evaluate(t=>window.map.latLngToContainerPoint([t.lat,t.lon]),target);
   const surface=current.f.locator('.leaflet-container').first();
   await surface.hover({position:{x:point.x,y:point.y},timeout:30000});
   await current.f.locator('.leaflet-tooltip').filter({hasText:target.tooltip.split(' | ')[0]+' |'}).waitFor({timeout:15000});
   await surface.click({position:{x:point.x,y:point.y},timeout:30000});
   const deadline=Date.now()+90000;
   let selected='';
   while(Date.now()<deadline){
     selected=(await receipt.innerText({timeout:5000}).catch(()=>'' )).trim();
     if(target.ids.some(id=>selected==='ID: '+id))break;
     await p.waitForTimeout(200);
   }
   assert.ok(target.ids.some(id=>selected==='ID: '+id),'Repeated click selected wrong station: '+selected);
   const next=await verifyHighlight(p,namespace,target);
   assert.equal(next.f,initial.f,'Repeated selection remounted the map');
   assert.equal(next.clusterStamp,initial.clusterStamp,'Repeated selection rebuilt base cluster');
   assert.equal(next.count,initial.count);
   assert.equal(next.zoom,initial.zoom);
   assert.ok(Math.abs(next.center.lat-initial.center.lat)<.00001&&Math.abs(next.center.lng-initial.center.lng)<.00001,
     'Repeated selection changed viewport');
   assert.notEqual(next.highlight.index,current.highlight.index);
   assert.equal(next.registry.detached,0);
   steps.push({selected,index:next.highlight.index,...next.registry});
   current=next;
 }
 const result={namespace,phase:'highlight-lifecycle',steps,baseCount:initial.count,status:'PASS'};
 console.log('R232 HF2A HIGHLIGHT LIFECYCLE '+JSON.stringify(result));
 rowsEvidence.push(result);
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
 return current;
}
async function verifyWorldMap(p,namespace,lat,lon){
 await fileIdle(p);
 let m=await liveMap(p,data=>Math.abs(data.center.lat-lat)<.2&&Math.abs(data.center.lng-lon)<.2&&data.zoom===10&&(namespace!=='geosphere'?data.count===26107:data.count>100));
 assert.ok(Math.abs(m.center.lat-lat)<.2&&Math.abs(m.center.lng-lon)<.2,
    'Search did not center on locality: '+JSON.stringify(m.center));
 assert.ok(m.zoom>=9);
 if(namespace!=='geosphere')assert.equal(m.count,26107);
 else assert.ok(m.count>100,'GeoSphere map was restricted: '+m.count);
 const selectedReceipt=namespace==='geosphere'?p.locator('.st-key-_r231_geosphere_station_receipt'):
   fileReceipt(p,namespace==='comparison'?'_r229_comparison_file':'station_climate_choice_file');
 const selectedId=(await selectedReceipt.innerText()).trim().replace(/^ID:\s*/,'');
 const selectedRow=realRows.find(x=>x.station_id===selectedId);
 const initial=await verifyHighlight(p,namespace,namespace==='geosphere'?{providerId:selectedId}:
   selectedRow?{lat:selectedRow.latitude,lon:selectedRow.longitude,name:selectedRow.name}:null);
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
 if(namespace!=='geosphere'){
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
 const candidate=await after.f.evaluate(({target,selectedTooltip})=>{
   const map=Object.keys(window).filter(k=>k==='map'||k==='map_div'||k.startsWith('map_')).map(k=>window[k]).find(x=>x instanceof L.Map);
   const layers=[];map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')layers.push(x);});
   const markers=layers[0].getLayers().map(x=>({point:map.latLngToContainerPoint(x.getLatLng()),tooltip:x.getTooltip()?.getContent(),lat:x.getLatLng().lat,lon:x.getLatLng().lng}));
   const size=map.getSize();
   const visible=markers.filter(x=>x.tooltip!==selectedTooltip&&x.point.x>30&&x.point.y>30&&x.point.x<size.x-30&&x.point.y<size.y-30);
   // Pick an isolated marker away from the city center for a reliable canvas hit.
   if(target)return visible.find(x=>x.tooltip===target.tooltip)||null;
   const candidates=visible.filter(x=>x.tooltip&&visible.every(y=>x===y||x.point.distanceTo(y.point)>15));
   candidates.sort((a,b)=>Math.hypot(b.point.x-size.x/2,b.point.y-size.y/2)-Math.hypot(a.point.x-size.x/2,a.point.y-size.y/2));
   return candidates[0]||null;
 },{target:distant,selectedTooltip:initial.tooltip});
 assert.ok(candidate,'No isolated visible station marker available');
 const beforeClick=await verifyHighlight(p,namespace,initial.highlight);
 await beforeClick.f.evaluate(()=>{
   const map=window.map;
   map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')window.__r232HF2BaseCluster=x;});
   window.__r232HF2BaseMarker=window.__r232HF2BaseCluster.getLayers()[0];
   window.__r232HF2RenderSizes=[];
   window.addEventListener('message',e=>{
     if(e.source!==window.parent||e.data?.type!=='streamlit:render')return;
     const args=e.data.args||{};
     window.__r232HF2RenderSizes.push({baseScriptBytes:new TextEncoder().encode(args.script||'').length,
       dynamicScriptBytes:new TextEncoder().encode(args.feature_group||'').length});
   });
 });
 const canvas=after.f.locator('.leaflet-container').first();
 await canvas.hover({position:{x:candidate.point.x,y:candidate.point.y},timeout:30000});
 await after.f.locator('.leaflet-tooltip').filter({hasText:candidate.tooltip.split(' | ')[0]+' |'}).waitFor({timeout:15000});
 await canvas.click({position:{x:candidate.point.x,y:candidate.point.y},timeout:30000});
 const receipt=namespace!=='geosphere'?fileReceipt(p,namespace==='comparison'?'_r229_comparison_file':'station_climate_choice_file'):p.locator('.st-key-_r231_geosphere_station_receipt');
 let expectedIds;
 if(namespace!=='geosphere'){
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
 const settled=await verifyHighlight(p,namespace,candidate);
 assert.equal(settled.count,m.count);
 assert.equal(settled.zoom,z);
 assert.equal(settled.f,beforeClick.f,'Station click remounted map');
 assert.equal(settled.clusterStamp,beforeClick.clusterStamp,'Station click recreated cluster');
 const update=await settled.f.evaluate(()=>{
   const groups=[];window.map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')groups.push(x);});
   return {sameCluster:groups[0]===window.__r232HF2BaseCluster,
     sameBaseMarker:groups[0].getLayers()[0]===window.__r232HF2BaseMarker,renders:window.__r232HF2RenderSizes};
 });
 assert.ok(update.sameCluster&&update.sameBaseMarker,'Global marker object identity changed');
 assert.ok(update.renders.length&&update.renders.every(x=>x.dynamicScriptBytes>0&&x.dynamicScriptBytes<4096),'Dynamic marker update is not constant-sized');
 assert.ok(Math.abs(settled.center.lat-candidate.lat)<2&&Math.abs(settled.center.lng-candidate.lon)<2,'Map unexpectedly jumped away after selection');
 assert.notEqual(settled.highlight.index,initial.highlight.index,'Previous station remains highlighted');
 await verifyRepeatedHighlights(p,namespace,settled,candidate,receipt,expectedIds);
 const lifecycleUpdate=await settled.f.evaluate(()=>{
   const groups=[];window.map.eachLayer(x=>{if(typeof x.getVisibleParent==='function'&&typeof x.getLayers==='function')groups.push(x);});
   return {sameCluster:groups[0]===window.__r232HF2BaseCluster,
     sameBaseMarker:groups[0].getLayers()[0]===window.__r232HF2BaseMarker,renders:window.__r232HF2RenderSizes};
 });
 assert.ok(lifecycleUpdate.sameCluster&&lifecycleUpdate.sameBaseMarker,'Repeated clicks replaced base marker objects');
 assert.ok(lifecycleUpdate.renders.length>=5&&lifecycleUpdate.renders.every(x=>x.dynamicScriptBytes>0&&x.dynamicScriptBytes<4096),'Repeated updates exceeded dynamic overlay budget');
 const highlightEvidence={namespace,phase:'selected-highlight-click',selected,previousIndex:initial.highlight.index,
   selectedIndex:settled.highlight.index,baseCount:m.count,...lifecycleUpdate,status:'PASS'};
 console.log('R232 HF2 HIGHLIGHT '+JSON.stringify(highlightEvidence));
 rowsEvidence.push(highlightEvidence);
 rowsEvidence.push({namespace,count:m.count,center:m.center,zoom:z,unrestrictedZoom:true,markerClick:true,selected,distanceKm:distant?.distance??null,status:'PASS'});
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
}
async function verifyMapReset(p,namespace){
 const before=await verifyHighlight(p,namespace);
 const receipt=namespace!=='geosphere'?fileReceipt(p,namespace==='comparison'?'_r229_comparison_file':'station_climate_choice_file'):
   p.locator('.st-key-_r231_geosphere_station_receipt');
 const selected=(await receipt.innerText()).trim();
 assert.ok(selected.startsWith('ID: '));
 const label=namespace!=='geosphere'?'Reset map view to filtered stations':'Reset map';
 await p.getByRole('button',{name:label,exact:true}).filter({visible:true}).click();
 const expectedZoom=namespace!=='geosphere'?2:7;
 await liveMap(p,data=>data.zoom===expectedZoom&&data.count===before.count);
 const after=await verifyHighlight(p,namespace,before.highlight);
 assert.equal(after.highlight.index,before.highlight.index,'Reset changed highlighted station');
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
    const lookup=await host.getAttribute('data-lookup-ms'),handler=await host.getAttribute('data-input-handler-ms');
    assert.ok(lookup!==null&&lookup.trim()!==''&&handler!==null&&handler.trim()!=='','Missing measured timing attributes');
    timings.push({query,roundTripMs:Date.now()-started,lookupMs:Number(lookup),
      inputHandlerMs:Number(handler),cacheHit:await host.getAttribute('data-cache-hit')==='true'});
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
  assert.deepEqual(after.highlights,m.highlights,'Draft query changed selected highlight');
  assert.equal(after.clusterStamp,m.clusterStamp,'Draft query recreated base cluster');
  const renderMessages=await mapFrame.evaluate(()=>window.__r232MapRenders);
  assert.equal(renderMessages,0,'Draft query retransmitted map render messages');
  assert.ok(timings.slice(-queries.length).every(t=>t.cacheHit),'Repeated queries did not use result cache');
  assert.ok(timings.every(t=>Number.isFinite(t.lookupMs)&&Number.isFinite(t.inputHandlerMs)&&t.lookupMs>=0&&t.inputHandlerMs>=0),'Missing timing evidence');
  const warm=timings.filter(t=>t.query&&t.cacheHit);
  const uncached=timings.filter(t=>t.query&&!t.cacheHit);
  assert.ok(warm.length>=queries.length&&uncached.length>=1,'Cold/warm query evidence is incomplete');
  const peak=(samples,key)=>samples.length?Math.max(...samples.map(t=>t[key])):null;
  const summary={namespace,phase:'draft-isolation',mapBuilds:0,mapRenderMessages:renderMessages,
    warmLookupMaxMs:peak(warm,'lookupMs'),uncachedLookupMaxMs:peak(uncached,'lookupMs'),
    inputHandlerMaxMs:peak(timings,'inputHandlerMs'),roundTripMaxMs:peak(timings,'roundTripMs'),
    thresholds:{warmLookupMs:50,inputHandlerMs:16},timings};
  summary.targetMet=summary.warmLookupMaxMs<=50&&summary.inputHandlerMaxMs<=16;
  summary.status=summary.targetMet?'PASS':'FAIL';
  rowsEvidence.push(summary);
  console.log('R232 SEARCH PERFORMANCE '+JSON.stringify(summary));
  await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
  assert.ok(summary.targetMet,'Autocomplete latency target failed: '+JSON.stringify(summary));
  return count;
}
async function recordCommitCost(p,namespace,before){
  await fileIdle(p);
  const count=Number(await p.locator('.st-key-_r232_map_receipt_'+namespace).innerText());
  assert.ok(count>before,'Explicit choice did not update the application');
  const evidence={namespace,phase:'commit-cost',mapBuilds:count-before,target:1,
    targetMet:count-before===1};
  rowsEvidence.push(evidence);
  console.log('R232 SEARCH COMMIT '+JSON.stringify(evidence));
  await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
  assert.ok(evidence.targetMet,'Committed selection exceeded one map reconstruction: '+JSON.stringify(evidence));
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
async function chooseExactFile(p,ns,key,l,row){
 const f=await picker(p,ns,l);
 await f.locator('#query').fill(row.station_id);
 const deadline=Date.now()+120000;
 let clicked=false,lastError;
 while(Date.now()<deadline&&!clicked){
   const current=await picker(p,ns,l);
   try{
     if(await current.locator('#query').inputValue()!==row.station_id)await current.locator('#query').fill(row.station_id);
     if(await current.locator('main').getAttribute('data-query')!==row.station_id){await p.waitForTimeout(200);continue;}
     const option=current.locator('#results button[data-provider-id="'+row.station_id+'"][data-exact="true"]');
     await option.click({timeout:5000});clicked=true;
   }catch(e){lastError=e;if(!/detached|timeout/i.test(String(e)))throw e;}
 }
 assert.ok(clicked,'Exact EPW selection did not commit: '+lastError);
 const current=await picker(p,ns,l);
 await current.locator('#results').waitFor({state:'hidden',timeout:90000});
 await wait(p,fileReceipt(p,key).getByText('ID: '+row.station_id,{exact:true}));
 await verifyHighlight(p,ns,{lat:row.latitude,lon:row.longitude,name:row.name});
 await fileIdle(p);
}



const fileEvidence=[];
const swissOnly=process.env.IGE_R233C3_BROWSER==='1';
const r235Country=process.env.IGE_R235_BROWSER_COUNTRY||'';
const continuityOnly=process.env.IGE_R235A_BROWSER==='1';
const compareOnly=process.env.IGE_R235C_BROWSER==='1';
const epwReleaseOnly=process.env.IGE_R235Q_EPW_BROWSER==='1';
const navigationCensusOnly=process.env.IGE_R246A_NAVIGATION==='1';
const realRows=performanceCensus.requiresCatalogueFixture({navigationCensusOnly,swissOnly,r235Country,continuityOnly,compareOnly})
 ?JSON.parse(await fs.readFile(out+'/catalog-file-fixture.json','utf8')):[];
function fileWidget(p,key,l){
 const exact=p.locator('.st-key-'+key+'__i18n_'+l);
 // Measured filter keys are direct locale-specific keys (unlike the
 // EPW variant keys which include a physical-station suffix).
 if(key.startsWith('_r233_measured_'))return exact.filter({visible:true});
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
   const exceptions=p.getByTestId('stException').filter({visible:true});
   assert.equal(await exceptions.count(),0,'Application exception: '+(await exceptions.allTextContents()).join('\n'));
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
async function measuredVariableReceipt(p,key){
 const loc=p.locator('.st-key-'+key.replace(/_variables$/,'_table_receipt')).filter({visible:true});
 await wait(p,loc);return JSON.parse((await loc.innerText()).trim());
}
async function awaitMeasuredSelection(p,key,code,selected=true){
 // Fragment updates are asynchronous. A visible receipt can still be the
 // previous render, and the optimistic native checkbox is not a commit.
 // Require the exact server acknowledgement; never click again blindly.
 const selector='.st-key-'+key.replace(/_variables$/,'_table_receipt');
 await p.waitForFunction(({selector,code,selected})=>{
   const els=[...document.querySelectorAll(selector)].filter(el=>el.getClientRects().length);
   if(els.length!==1)return false;
   try{return JSON.parse(els[0].innerText).selected.includes(code)===selected;}catch{return false;}
 },{selector,code,selected},{timeout:60000});
 const receipt=await measuredVariableReceipt(p,key);
 assert.equal(receipt.selected.includes(code),selected,'Selection not committed: '+code);
 return receipt;
}
async function assertMeasuredVariable(p,key,value){
 return awaitMeasuredSelection(p,key,value.split(' [')[0]);
}
const responsiveChecked=new WeakSet();
async function qualifyResponsiveVariableTable(p,prefix,token,key,code,language){
 if(responsiveChecked.has(p))return;
 responsiveChecked.add(p);
 const old=p.viewportSize();
 const transitions={before:await sidebarState(p)};
 const grid=p.locator('.st-key-'+prefix+'_r237_responsive_grid');
 try {
  await p.setViewportSize({width:390,height:900});
  await p.waitForFunction(()=>innerWidth===390,{},{timeout:30000});
  // Streamlit's sidebar breakpoint and 300 ms transition must settle.
  await p.waitForTimeout(350);
  await grid.waitFor({state:'visible',timeout:30000});
  // Exercise native mobile language controls before resizing back to desktop.
  await setLocale(p,language==='de'?'en':'de');await fileIdle(p);
  assert.ok((await measuredVariableReceipt(p,key)).selected.includes(code));
  await setLocale(p,language);await fileIdle(p);
  assert.ok((await measuredVariableReceipt(p,key)).selected.includes(code));
  transitions.mobile=await sidebarState(p);
  const result=await grid.evaluate(el=>{
   const blocks=[...el.querySelectorAll('[data-testid="stHorizontalBlock"]')];
   const rects=blocks.slice(0,2).map(b=>[...b.querySelectorAll(':scope > [data-testid="stColumn"]')].map(c=>{const r=c.getBoundingClientRect();return {x:r.x,w:r.width};}));
   return {rects,width:el.clientWidth,scroll:el.scrollWidth,page:document.documentElement.scrollWidth,viewport:innerWidth};
  });
  assert.ok(result.rects.length===2&&result.rects.every(r=>r.length===6),JSON.stringify(result));
  assert.ok(result.rects[0].every((r,i)=>Math.abs(r.x-result.rects[1][i].x)<2&&Math.abs(r.w-result.rects[1][i].w)<2),JSON.stringify(result));
  assert.ok(result.scroll>result.width&&result.width<=390,JSON.stringify(result));
  const label=grid.locator('.st-key-'+prefix+'_v_'+token+' label');
  await label.click();await awaitMeasuredSelection(p,key,code,false);await fileIdle(p);
  await label.click();await awaitMeasuredSelection(p,key,code,true);await fileIdle(p);
  await grid.screenshot({path:out+'/r237-hf1-mobile-'+prefix+'.png'});
  await fs.writeFile(out+'/r237-hf1-mobile-'+prefix+'.json',JSON.stringify(result,null,2));
 }finally{
  await p.setViewportSize(old);
  await p.waitForFunction(w=>innerWidth===w,old.width,{timeout:30000});
  await p.waitForTimeout(350);
  transitions.afterResize=await sidebarState(p);
 }
 await ensureSidebarOpen(p);
 await locale(p,language);
 assert.ok((await measuredVariableReceipt(p,key)).selected.includes(code));
 transitions.desktopRestored=await sidebarState(p);
 await fs.writeFile(out+'/r237-hf2-sidebar-'+prefix+'.json',JSON.stringify(transitions,null,2));
}
async function chooseMeasuredVariable(p,key,l,value){
 const prefix=key.replace(/_variables$/,'');
 const code=value.split(' [')[0];
 const table=p.locator('.st-key-'+key+'__i18n_'+l).filter({visible:true});await wait(p,table);
 const before=process.env.IGE_R244F_BROWSER==='1'?await measuredVariableReceipt(p,key):null;
 const search=table.locator('.st-key-'+prefix+'_var_search input');
 await wait(p,search);await search.fill(code);await search.press('Enter');await fileIdle(p);
 const token=Buffer.from(code,'utf8').toString('hex');
 const row=table.locator('.st-key-'+prefix+'_row_'+token);await wait(p,row);
 const check=row.locator('.st-key-'+prefix+'_v_'+token+' input[type=checkbox]');
 if(!await check.isChecked())await row.locator('.st-key-'+prefix+'_v_'+token+' label').click();
 await fileIdle(p);
 const receipt=await assertMeasuredVariable(p,key,value);
 if(before){
   assert.ok(Number.isInteger(before.full_runs)&&before.full_runs>0,'Missing full-run qualification counter');
   assert.equal(receipt.full_runs,before.full_runs,'Variable search/selection executed the full application');
   const body=await row.innerText();
   assert.ok(!/Dataset support; station availability unknown|Datensatz unterstützt; Station unbekannt|Resource metadata|Datensatzmetadaten/.test(body),'Repeated availability diagnostics in normal row');
 }
 assert.ok(receipt.flags.length===0,'QC must be off by default');
 const meta=receipt.rows.find(r=>r.code===code);
 assert.ok(meta&&meta.name&&meta.name!==code&&meta.unit&&meta.statistic);
 if(process.env.IGE_R237_HF1_MOBILE==='1')await qualifyResponsiveVariableTable(p,prefix,token,key,code,l);
}
async function qualifyOptionalQC(p,key,l,value){
 const prefix=key.replace(/_variables$/,'');const code=value.split(' [')[0];
 const receipt=await assertMeasuredVariable(p,key,value);
 const meta=receipt.rows.find(r=>r.code===code);
 const token=Buffer.from(code,'utf8').toString('hex');
 const table=p.locator('.st-key-'+key+'__i18n_'+l).filter({visible:true});
 const search=table.locator('.st-key-'+prefix+'_var_search input');
 await search.fill(code);await search.press('Enter');await fileIdle(p);
 const control=table.locator('.st-key-'+prefix+'_q_'+token);
 if(!meta.quality){assert.equal(await control.count(),0);return;}
 const check=control.locator('input[type=checkbox]');
 if(process.env.IGE_R244F_HF1_BROWSER==='1'){
   const row=table.locator('.st-key-'+prefix+'_row_'+token);
   const compact=await row.evaluate(el=>{
     const block=el.querySelector('[data-testid="stHorizontalBlock"]');
     const cols=block.querySelectorAll(':scope > [data-testid="stColumn"]');
     const qc=cols[cols.length-1];
     return {captions:qc.querySelectorAll('[data-testid="stCaptionContainer"]').length,
             checkboxes:qc.querySelectorAll('input[type="checkbox"]').length,
             height:qc.getBoundingClientRect().height};
   });
   assert.equal(compact.captions,0,'QC code must not occupy a second line');
   assert.equal(compact.checkboxes,1);
 }
 assert.equal(await check.isChecked(),false);
 await control.locator('label').click();await fileIdle(p);
 assert.deepEqual((await measuredVariableReceipt(p,key)).flags,[meta.quality]);
 await setLocale(p,'de');await fileIdle(p);
 assert.deepEqual((await measuredVariableReceipt(p,key)).flags,[meta.quality]);
 await setLocale(p,l);await fileIdle(p);
 await table.locator('.st-key-'+prefix+'_var_search input').fill(code);
 await table.locator('.st-key-'+prefix+'_var_search input').press('Enter');await fileIdle(p);
 await control.locator('label').click();await fileIdle(p);
 assert.deepEqual((await measuredVariableReceipt(p,key)).flags,[]);
}
async function chooseMeasuredFilter(p,key,l,value){
 if(key==='_r233_measured_countries'||key==='_r233_measured_datasets'){
   await fileIdle(p);
   const result=await selectNativeMultiselect(p,key,l,value);
   await fileIdle(p);
   await closeNativePopup(p);
   await widgetContract(p,key,l,'measured-committed-popup-closed');
   return result;
 }
 if(key.endsWith('_variables')){
   // Route by the real visible table, not by whether a diagnostic receipt
   // happened to be enabled or mounted before the next browser operation.
   const prefix=key.replace(/_variables$/,'');
   const table=p.locator('.st-key-'+key+'__i18n_'+l).filter({visible:true});
   const search=table.locator('.st-key-'+prefix+'_var_search input');
   await fileIdle(p);
   if(await search.count()===1){
     await wait(p,search);
     return chooseMeasuredVariable(p,key,l,value);
   }
   if(process.env.IGE_R236_FINAL_CLOUD==='1'){
     // In the production profile the table is mandatory, including its
     // canonical selection/QC receipt. Do not retry an obsolete multiselect.
     await wait(p,search);
     return chooseMeasuredVariable(p,key,l,value);
   }
   if(await p.locator('.st-key-'+prefix+'_table_receipt').count())return chooseMeasuredVariable(p,key,l,value);
 }
 // HF3: the HF2 artifact (15718684893) contains live React Aria
 // stMultiSelect controls, not BaseWeb. Use actual accessible native
 // interactions, keeping BaseWeb only as an older-runtime fallback.
 const deadline=Date.now()+90000;
 const selected=()=>fileWidget(p,key,l).getByText(value,{exact:true}).filter({visible:true});
 const option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const opened=()=>option.count().then(n=>n===1);
 let lastError;
 while(Date.now()<deadline){
   await fileIdle(p);
   const host=fileWidget(p,key,l);
   try{
     await host.waitFor({state:'visible',timeout:8000});
     if(await selected().count()===1){
       await widgetContract(p,key,l,'measured-already-committed');
       return;
     }
     const combo=host.getByRole('combobox').filter({visible:true});
     await combo.waitFor({state:'visible',timeout:8000});
     assert.equal(await combo.count(),1,'Expected one native measured combobox');
     await widgetContract(p,key,l,'measured-before-open');
     const racButton=host.locator('button[aria-haspopup="listbox"]').filter({visible:true});
     const baseweb=host.locator('[data-baseweb="select"]').filter({visible:true});
     const actions=[
       ['react-aria-button',async()=>{
         if(await racButton.count()!==1)return false;
         if(await racButton.getAttribute('aria-expanded')==='true')return false;
         await racButton.click({timeout:5000});return true;
       }],
       ['keyboard-arrow-down',async()=>{
         await combo.focus({timeout:5000});
         await combo.press('ArrowDown',{timeout:5000});return true;
       }],
       ['native-input',async()=>{await combo.click({timeout:5000});return true;}],
       ['legacy-baseweb',async()=>{
         if(await baseweb.count()!==1)return false;
         await baseweb.click({timeout:5000});return true;
       }],
       ['native-type',async()=>{await combo.fill(value,{timeout:5000});return true;}]
     ];
     let method='already-open';
     for(const [name,action] of actions){
       if(await opened())break;
       try{
         if(!await action())continue;
         method=name;
         await option.waitFor({state:'visible',timeout:2500});
       }catch(e){
         await widgetContract(p,key,l,'measured-'+name+'-not-open');
       }
     }
     // One option is valid for a single admitted provider. Never use an
     // arbitrary first option, a synthetic DOM event, or direct state writes.
     assert.equal(await option.count(),1,'Native measured option is not uniquely visible');
     await widgetContract(p,key,l,'measured-'+method+'-open');
     await option.click({timeout:5000});
     await selected().waitFor({state:'visible',timeout:8000});
     // React Aria exposes committed tags separately from search input.
     // Require a visible tag, not merely a matching typed string.
     const tags=host.getByTestId('stMultiSelectTagsContainer').filter({visible:true});
     if(await tags.count()===1){
       await tags.getByText(value,{exact:true}).filter({visible:true}).waitFor({state:'visible',timeout:8000});
     }
     await fileIdle(p);
     await selected().waitFor({state:'visible',timeout:8000});
     await widgetContract(p,key,l,'measured-committed');
     console.log('R233A HF3 NATIVE FILTER',JSON.stringify({key,locale:l,value,method,status:'PASS'}));
     return;
   }catch(e){
     lastError=e;
     const snapshot=await p.locator('[class*="st-key-_r233_measured_"]').evaluateAll(els=>els.map(el=>({
       className:el.className,text:el.textContent?.slice(0,500),html:el.outerHTML.slice(0,12000)
     })));
     popupEvidence.push({key,locale:l,stage:'measured-retry',error:String(e),snapshot});
     await fs.writeFile(out+'/native-dropdown-contract.json',JSON.stringify(popupEvidence,null,2));
     await p.keyboard.press('Escape').catch(()=>{});
   }
 }
 throw Error('Measured native multiselect did not commit '+key+' / '+value+': '+lastError);
}

async function openFileOptions(p,key,l,{minimum=2,expected=null}={}){
 await fileIdle(p);
 const widget=fileWidget(p,key,l);
 const combo=widget.getByRole('combobox').filter({visible:true});
 const options=p.getByRole('option').filter({visible:true});
 const ready=async()=>await options.count()>=minimum&&(!expected||await p.getByRole('option',{name:expected,exact:true}).filter({visible:true}).count()===1);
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
   if(await ready())return options;
   await fileIdle(p);
   if(await ready())return options;
   try{if(!await action())continue;}catch(e){
     await widgetContract(p,key,l,method+'-action-error');
     continue;
   }
   const deadline=Date.now()+5000;
   while(Date.now()<deadline){
     assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
     if(await ready()){
       await widgetContract(p,key,l,method+'-open');
       return options;
     }
     await p.waitForTimeout(125);
   }
   await widgetContract(p,key,l,method+'-no-options');
 }
 throw Error('Native climate dropdown did not expose required options: '+JSON.stringify({key,locale:l,minimum,expected}));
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
 if(ns==='onebuilding'||ns==='comparison'){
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
   await chooseExactFile(p,ns,key,l,first);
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
 throw Error('Unsupported catalogue browser namespace: '+ns);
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
   const row=realRows.find(x=>x.station_id===selection.id);
   assert.ok(row,'Missing independent station fixture');
   await verifyHighlight(p,ns,{lat:row.latitude,lon:row.longitude,name:row.name});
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

async function verifyMeasuredProgress(p,provider){
 if(process.env.IGE_R244C_BROWSER!=='1')return;
 const locator=p.locator('.st-key-_r244c_download_receipt').filter({visible:true});
 await wait(p,locator);
 const receipt=JSON.parse((await locator.innerText()).trim());
 assert.equal(receipt.provider,provider);
 assert.equal(receipt.phase,'success');
 assert.ok(Number.isInteger(receipt.total)&&receipt.total>0);
 assert.equal(receipt.completed,receipt.total);
 assert.equal(receipt.unit,provider==='geosphere'?'batches':'archives');
 assert.ok(receipt.events>=5);
 await fs.writeFile(out+'/r244c-progress-'+provider+'.json',JSON.stringify(receipt,null,2));
}
async function swissBrowser(){
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900},acceptDownloads:true});
 const p=await context.newPage();await performanceCensus.attach(p);const results=[];
 try{
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});
   if(process.env.IGE_R236_BROWSER==='1')await qualifyColdWarmStartup(p,'CHE');
   else {await mode(p,'geosphere','en');await picker(p,'geosphere','en');}
   if(process.env.IGE_R235HF3_BROWSER==='1'){await fileIdle(p);await qualifySearchVisual(p,'geosphere','en');}
   const networkReceipt=p.locator('.st-key-_r233c3_network_admission').filter({visible:true});
   await wait(p,networkReceipt);
   const networks=await networkReceipt.innerText();
   if(r235Country==='CHE'){
     await waitCatalogueAdmission(p);
   }
   for(const name of ['smn','nbcn','nbcn-precip','smn-precip','nime','tot'])
     assert.ok(networks.includes('meteoswiss:'+name+':'),'Missing Swiss catalogue '+name);
   await chooseMeasuredFilter(p,'_r233_measured_countries','en','CHE');
   await chooseMeasuredFilter(p,'_r233_measured_datasets','en','MeteoSwiss — SwissMetNet');
   const receipt=p.locator('.st-key-_r233c3_station_identity').filter({visible:true});
   async function station(id,network,label){
     assert.match(id,/^[A-Z0-9]{3,5}$/,'Invalid test station identifier');
     const expected='meteoswiss:'+network+':'+id;
     const deadline=Date.now()+120000;
     let clicked=false;
     while(Date.now()<deadline){
       const f=await picker(p,'geosphere','en');
       if(clicked&&await receipt.count()===1&&(await receipt.innerText()).trim()===expected){
         results.push({network,station:id,exactProviderId:true,canonicalIdentity:expected,status:'PASS'});
         await fs.writeFile(out+'/swiss-browser.json',JSON.stringify(results,null,2));
         return;
       }
       try{
         const input=f.locator('#query');
         if(await input.inputValue()!==id)await input.fill(id,{timeout:5000});
         await f.locator('main[data-query="'+id+'"]').waitFor({state:'visible',timeout:8000});
         // HF1: BER also matches legitimate partial names (Engelberg etc).
         // Only the exact native ID plus the selected network is eligible.
         const row=f.locator('#results button[data-kind="station"][data-provider-id="'+id+'"][data-exact="true"]').filter({hasText:label});
         await row.waitFor({state:'visible',timeout:8000});
         assert.equal(await row.count(),1,'Expected one exact provider/network station');
         const candidates=await f.locator('#results button').evaluateAll(nodes=>nodes.map(node=>({
           providerId:node.getAttribute('data-provider-id'),exact:node.getAttribute('data-exact'),
           kind:node.getAttribute('data-kind'),text:node.textContent
         })));
         await fs.writeFile(out+'/swiss-station-contract.json',JSON.stringify({expected,candidates},null,2));
         await row.click({timeout:5000});clicked=true;await fileIdle(p);
       }catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
     }
     throw Error('Swiss station selection did not commit: '+expected);
   }
   await station('BER','smn','SwissMetNet');
   const highlight=await verifyHighlight(p,'geosphere',{providerId:'BER'});
   async function selectNative(widget,value){
     const opt=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
     const combo=widget.getByRole('combobox').filter({visible:true});
     const actions=[
       async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:5000});},
       async()=>{await combo.focus();await combo.press('ArrowDown');},
       async()=>{await combo.click({timeout:5000});},
       async()=>{const c=widget.locator('[data-baseweb="select"]').filter({visible:true});if(await c.count()===1)await c.click({timeout:5000});}
     ];
     for(const action of actions){
       if(await opt.count()===1)break;
       try{await action();await opt.waitFor({state:'visible',timeout:3500});}catch{}
     }
     assert.equal(await opt.count(),1,'Native Swiss option not uniquely available: '+value);
     await opt.click();await fileIdle(p);
   }
   const key='r233c3_smn_BER';
   const resolutionReceipt=p.locator('.st-key-_r233c3_selected_resolution').filter({visible:true});
   for(const [display,res] of [['10 min','t'],['Hourly','h'],['Daily','d'],['Monthly','m'],['Annual','y']]){
     const expected='meteoswiss:smn:BER:'+res;
     const committed=resolutionReceipt.getByText(expected,{exact:true});
     if(!await committed.isVisible()){
       await selectNative(p.locator('.st-key-'+key+'_resolution__i18n_en').filter({visible:true}),display);
     }
     await wait(p,committed);
     await wait(p,p.locator('.st-key-'+key+'_'+res+'_variables__i18n_en').filter({visible:true}));
     assert.equal((await receipt.innerText()).trim(),'meteoswiss:smn:BER');
     await verifyHighlight(p,'geosphere',{providerId:'BER'});
     results.push({network:'smn',station:'BER',resolution:res,committed:expected,status:'PASS'});
     await fs.writeFile(out+'/swiss-browser.json',JSON.stringify(results,null,2));
   }
   await chooseMeasuredFilter(p,key+'_y_variables','en','tre200y0 [°C]');
   for(const language of ['de','es','ru','en']){
     await setLocale(p,language);await picker(p,'geosphere',language);await fileIdle(p);
     assert.equal((await receipt.innerText()).trim(),'meteoswiss:smn:BER');
     await wait(p,resolutionReceipt.getByText('meteoswiss:smn:BER:y',{exact:true}));
     await assertMeasuredVariable(p,key+'_y_variables','tre200y0 [°C]');
     await verifyHighlight(p,'geosphere',{providerId:'BER'});
   }
   if(process.env.IGE_R235HF1_BROWSER==='1')await qualifyOptionalQC(p,key+'_y_variables','en','tre200y0 [°C]');
   await performanceCensus.track(p,'download.measured.annual',async()=>{
     await p.locator('.st-key-'+key+'_y_load button').click();
     await fileIdle(p);
     await verifyMeasuredProgress(p,'meteoswiss');
   },{detail:'CHE',boundary:'click to provider success plus quiet guard'});
   const download=await nativeSourceButton(p);
   const pending=p.waitForEvent('download',{timeout:120000});await download.click();
   const file=await pending;assert.equal(file.suggestedFilename(),'meteoswiss_smn_BER_y.csv');
   const saved=out+'/swiss-native.csv';await file.saveAs(saved);
   const csv=await fs.readFile(saved,'utf8');
   const [header,...data]=csv.trim().split(/\r?\n/);
   assert.equal(header,'reference_timestamp_utc,tre200y0','Export must retain selected source field and native reference labels');
   assert.ok(data.length>=2,'Expected multi-year native annual observations');
   const valid=[];const years=new Set();
   for(const line of data){
     const columns=line.split(',');
     assert.equal(columns.length,2,'Unexpected native CSV columns');
     const [reference,value]=columns;
     assert.match(reference,/^\d{4}-01-01[ T]00:00:00(?:\+00:00|Z)$/,'Expected original UTC annual reference labels');
     const year=reference.slice(0,4);
     assert.ok(!years.has(year),'Duplicate annual observation label');
     years.add(year);
     if(value.trim()!==''){
       assert.ok(Number.isFinite(Number(value)),'Non-numeric annual temperature');
       valid.push(Number(value));
     }
   }
   assert.ok(valid.length>0,'Live export contains no numeric annual observations');
   results.push({network:'smn',station:'BER',resolution:'y',locales:['en','de','es','ru'],
     download:true,records:data.length,numericRecords:valid.length,referenceYears:[...years],
     minimum:Math.min(...valid),maximum:Math.max(...valid),status:'PASS'});
   await fs.writeFile(out+'/swiss-browser.json',JSON.stringify(results,null,2));
   await p.screenshot({path:out+'/swiss-native-loaded.png',fullPage:true});
   await qualifyPhysicalDomain(p,'CHE',csv);
 }catch(e){
   await p.screenshot({path:out+'/swiss-failure.png',fullPage:true});
   await fs.writeFile(out+'/swiss-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000),popups:await p.getByRole('option').allTextContents()},null,2));
   throw e;
 }finally{await context.close();}
}

// R2.37: qualify the committed native selector and the rendered scientific
// figure, rather than a global busy indicator that includes chart UI work.
// R2.43C HF1: source archive belongs to Data Quality; chart exports use
// exactly the production popover. Never expose a qualification-only download.
// Native client expanders and historical server group buttons share a
// canonical identity. Select only the actual header, never descendant pages.
function navigationGroup(p,g){
 const k='.st-key-_r219_group_'+g;
 return p.locator(k+' summary, '+k+':not(:has(summary)) button').filter({visible:true});
}
async function groupExpanded(p,g){
 const k='.st-key-_r219_group_'+g;
 const details=p.locator(k+' details');
 if(await details.count())return details.first().evaluate(e=>e.open);
 return (await navigationGroup(p,g).innerText()).includes('▾');
}
async function nativeSourceButton(p){
 const page=p.locator('.st-key-_r220_page_Data_Quality button').filter({visible:true});
 const group=navigationGroup(p,'Explore');
 await wait(p,group);
 if(!await page.isVisible()){await group.click();await fileIdle(p);}
 await wait(p,page);await page.click();await fileIdle(p);
 const button=p.getByRole('button',{name:'Download native CSV',exact:true}).filter({visible:true});
 await wait(p,button);return button;
}
// Read the actual native control (React Aria or BaseWeb), including native
// input values and selected option labels. innerText of the Streamlit host
// alone omits these values in the disabled React Aria rendering path.
async function explorerControlSnapshot(widget){
 return await widget.evaluate(el=>{
   const normalize=x=>String(x??'').replace(/\s+/g,' ').trim();
   const visible=e=>!!(e.getBoundingClientRect().width&&e.getBoundingClientRect().height);
   const disabled=e=>e.disabled===true||e.matches(':disabled')||e.getAttribute('aria-disabled')==='true'||
      (e.hasAttribute('data-disabled')&&e.getAttribute('data-disabled')!=='false')||
      !!e.closest('[aria-disabled="true"],[data-disabled="true"]');
   const controls=[...el.querySelectorAll('button,[role="combobox"],input,select,[data-baseweb="select"]')].map(e=>{
     const labelled=(e.getAttribute('aria-labelledby')||'').split(/\s+/).map(id=>document.getElementById(id)?.textContent);
     const labels=[e.value,e.getAttribute('aria-valuetext'),e.getAttribute('aria-label'),e.getAttribute('title'),
       e.textContent,...labelled,...Array.from(e.selectedOptions||[],o=>o.textContent),
       ...Array.from(e.querySelectorAll('*')).filter(n=>n.childElementCount===0).map(n=>n.textContent)];
     return {tag:e.tagName,role:e.getAttribute('role'),visible:visible(e),disabled:disabled(e),
       expanded:e.getAttribute('aria-expanded'),labels:[...new Set(labels.map(normalize).filter(Boolean))]};
   });
   return {controls,hostText:normalize(el.textContent),renderedText:normalize(el.innerText),
     leafLabels:[...new Set([...el.querySelectorAll('*')].filter(n=>n.childElementCount===0)
       .map(n=>normalize(n.textContent)).filter(Boolean))],html:el.outerHTML.slice(0,14000)};
 }).catch(e=>({error:String(e),controls:[],leafLabels:[]}));
}
async function waitExplorerControl(p,widget,label,{locked=false}={}){
 const deadline=Date.now()+25000;
 let snapshot;
 while(Date.now()<deadline){
   await wait(p,widget);
   snapshot=await explorerControlSnapshot(widget);
   const controls=snapshot.controls||[];
   const selected=controls.some(c=>c.expanded!=='true'&&c.labels.includes(label))||
      snapshot.leafLabels.includes(label);
   const visibleInteractive=controls.filter(c=>c.visible&&(c.tag==='BUTTON'||c.tag==='INPUT'||c.tag==='SELECT'||c.role==='combobox'));
   const provenLock=controls.some(c=>c.disabled)&&
      !visibleInteractive.some(c=>!c.disabled);
   if(selected&&(!locked||provenLock)){
      console.log('R243C NATIVE CONTROL '+JSON.stringify({label,locked,controls}));
      return snapshot;
   }
   await p.waitForTimeout(180);
 }
 throw Error('Canonical native control mismatch '+JSON.stringify({label,locked,snapshot}));
}
async function canonicalExport(p,kind){
 const trigger=p.getByTestId('stPopoverButton').filter({hasText:'⇩'}).filter({visible:true}).first();
 const prepare=p.getByRole('button',{name:'Prepare download',exact:true}).filter({visible:true});
 await wait(p,trigger);
 if(!await prepare.isVisible())await trigger.click();
 await wait(p,prepare);
 // Match the key class token even when Streamlit appends another CSS class.
 const widget=p.locator('[class*="st-key-mem_r2_export_"][class*="_type"]').filter({visible:true}).first();
 await wait(p,widget);
 await selectExplorerOption(p,widget,kind,async()=>{
   await fileIdle(p);
   if(!await prepare.isVisible())await trigger.click();
   return waitExplorerControl(p,widget,kind);
 });
 if(!await prepare.isVisible()){await trigger.click();await wait(p,prepare);}
 await prepare.click();
 const download=p.getByRole('button',{name:'Download',exact:true}).filter({visible:true});
 await fileIdle(p);
 if(!await prepare.isVisible()&&!await download.isVisible())await trigger.click();
 await wait(p,download);
 const pending=p.waitForEvent('download',{timeout:120000});
 await download.click();const file=await pending;
 assert.ok(file.suggestedFilename().endsWith('.csv'));
 await p.keyboard.press('Escape');
 if(await prepare.isVisible())await trigger.click();
 console.log('R243C CANONICAL EXPORT '+JSON.stringify({kind,filename:file.suggestedFilename()}));
 return file;
}
async function assertLockedControl(p,widget,label){
 return waitExplorerControl(p,widget,label,{locked:true});
}

async function selectExplorerOption(p,widget,value,committed){
 const deadline=Date.now()+60000;
 const opt=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const combo=widget.getByRole('combobox').filter({visible:true});
 const selected=async()=>await widget.evaluate((el,v)=>{
   // The closed control, not a stale portal option, owns the selection.
   const controls=[...el.querySelectorAll('button[aria-haspopup="listbox"],[role="combobox"],[data-baseweb="select"]')];
   return controls.some(c=>c.getAttribute('aria-expanded')!=='true'&&
      (String(c.value??'').trim()===v||[...c.querySelectorAll('*')].some(n=>n.childElementCount===0&&n.textContent.trim()===v)||c.textContent.trim()===v));
 },value).catch(()=>false);
 const openers=[
   async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:4000});},
   async()=>{await combo.focus();await combo.press('ArrowDown');},
   async()=>{await combo.click({timeout:4000});},
   async()=>{const b=widget.locator('[data-baseweb="select"]').filter({visible:true});if(await b.count()===1)await b.click({timeout:4000});}
 ];
 let lastError;
 while(Date.now()<deadline){
  await wait(p,widget);
  if(await selected())return await committed();
  for(const action of openers){
   if(await opt.count()===1)break;
   try{await action();await opt.waitFor({state:'visible',timeout:2500});}
   catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;lastError=String(e);}
  }
  try{
   if(await opt.count()===1){
    await opt.click({timeout:4000});
    return await committed();
   }
  }catch(e){
   if(!/Timeout|detached/i.test(String(e))||String(e).includes('Canonical chart did not commit'))throw e;
   lastError=String(e);
  }
  // Recover a disappearing React-Aria portal through the native control;
  // no forced clicks, no session-state writes, no bypass of figure receipt.
  await p.keyboard.press('Escape');
  await fileIdle(p);
 }
 throw Error('Native explorer option did not commit: '+value+' '+lastError);
}
async function waitExplorerFigure(p,view,resolution,{aggregation='Native',comparison=null,heatmapPeriod=null}={}){
 const deadline=Date.now()+120000;
 const receipt=p.locator('.st-key-_r237_canonical_receipt').filter({visible:true});
 const token=view+' | '+resolution+' | record_statistics';
 while(Date.now()<deadline){
   const exceptions=p.getByTestId('stException').filter({visible:true});
   assert.equal(await exceptions.count(),0,'Application exception: '+(await exceptions.allTextContents()).join('\n'));
   // Take one DOM snapshot: a rerun can insert an outgoing and incoming
   // element between count() and innerText(). Never accept duplicate receipts.
   const texts=await receipt.allInnerTexts();
   const lines=texts.length===1?texts[0].split('\n').map(x=>x.trim()).filter(Boolean):[];
   if(lines.length===1&&lines[0].endsWith(' | '+token)){
     const proof=await p.evaluate(({view,aggregation,resolution,comparison,heatmapPeriod})=>{
       const graphs=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(el=>el.getBoundingClientRect().width>0&&el.getBoundingClientRect().height>0&&el._fullLayout&&el.data?.length);
       if(graphs.length!==1)return null;
       const g=graphs[0],l=g._fullLayout,types=g.data.map(t=>t.type||'scatter');
       const title=String(l.title?.text||'');
       const axis=l.xaxis||{};
       const valid=view==='Time series / Profile'?types.includes('scatter')&&title.includes(' · '+aggregation+' · '):
         view==='Heat map'?types.some(x=>x==='heatmap'||x==='contour'):
         view==='Histogram'?types.includes('histogram'):
         view==='Monthly boxplot'?types.includes('box'):
         view==='Monthly violin plot'?types.includes('violin'):
         view==='Duration curve'?types.includes('scatter')&&String(axis.title?.text||'').includes('frequency'):false;
       if(!valid)return null;
       if(comparison&&l.yaxis?.title?.text!==comparison)return null;
       if(heatmapPeriod==='Month'&&g.data.find(t=>t.type==='heatmap')?.x?.length!==12)return null;
       if(view==='Time series / Profile'&&aggregation==='Native'&&resolution==='annual'){
         const ticks=axis.ticktext||[];
         if(axis.type!=='date'||axis.title?.text!=='Year'||!ticks.length||!ticks.every(x=>/^\d{4}$/.test(String(x))))return null;
       }
       const heat=(g._fullData||g.data).find(t=>t.type==='heatmap');
       return {title,types,axisType:axis.type,axisTitle:axis.title?.text,ticktext:Array.from(axis.ticktext||[]).slice(0,20),
         yAxisTitle:l.yaxis?.title?.text,yAxisType:l.yaxis?.type,
         ...(heat?{heatmapRows:heat.y?.length,heatmapColumns:heat.x?.length,hourRange:Array.from(l.yaxis?.range||[])}:{}),
         chart:view,aggregation,resolution};
     },{view,aggregation,resolution,comparison,heatmapPeriod});
     if(proof){
       // The next interaction must target a live, enabled native control,
       // not an outgoing Streamlit element. The chart and receipt are both
       // verified above; an exception is still a hard failure.
       assert.equal(await exceptions.count(),0);
       console.log('R237 EXPLORER FIGURE '+JSON.stringify(proof));
       return proof;
     }
   }
   await p.waitForTimeout(100);
 }
 throw Error('Canonical chart did not commit and render: '+token+' / '+aggregation+' receipt='+JSON.stringify(await receipt.allInnerTexts())+' graphs='+JSON.stringify(await p.evaluate(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(el=>el.getBoundingClientRect().width>0&&el.getBoundingClientRect().height>0).map(g=>({title:g._fullLayout?.title?.text,types:g.data?.map(t=>t.type)})))));
}
async function qualifyPhysicalDomain(p,country,sourceCsv=null){
 if(process.env.IGE_R235B_SCIENCE!=='1')return;
 const spec=country==='DEU'?{page:'Precipitation and Snow',code:'JA_RR',quantity:'total_precipitation_depth_mm'}:
   country==='AUT'?{page:'Temperature',code:'tl_mittel',quantity:'dry_bulb_temperature_c'}:
   {page:'Temperature',code:'tre200y0',quantity:'dry_bulb_temperature_c'};
 const group=navigationGroup(p,'Climate');
 const page=p.locator('.st-key-_r220_page_'+spec.page.replaceAll(' ','_')+' button').filter({visible:true});
 await wait(p,group);
 if(!await page.isVisible()){
   // Climate is the canonical shared parent. A collapsed group is not
   // evidence that its children are inadmissible.
   assert.equal(await groupExpanded(p,'Climate'),false,'Expected collapsed Climate navigation');
   await group.click();await fileIdle(p);
 }
 await wait(p,page);assert.equal(await page.count(),1);
 await page.click();await fileIdle(p);
 const receipt=p.locator('.st-key-_r235b_science_receipt').filter({visible:true});
 await wait(p,receipt);
 const value=(await receipt.innerText()).trim();
 assert.ok(value.includes(spec.code+' | '+spec.quantity+' | '),'Incorrect normalized source binding: '+value);
 assert.ok(value.includes(' | annual | series'),'Incorrect native annual diagram route: '+value);
 if(process.env.IGE_R237_CANONICAL==='1'){
   const canonical=p.locator('.st-key-_r237_canonical_receipt').filter({visible:true});
   await p.waitForFunction(()=>{const nodes=[...document.querySelectorAll('.st-key-_r237_canonical_receipt')].filter(e=>e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0);return nodes.length===1&&nodes[0].innerText.includes('Time series / Profile | annual | record_statistics')},null,{timeout:120000});
   const scope=country==='DEU'?'precipitation':'temperature';
   const menuKey=country==='DEU'?'precipitation_analysis':'temperature_analysis_type';
   const menuLabel=country==='DEU'?'Precipitation variable explorer':'Temperature variable explorer';
   await assertLockedControl(p,p.locator('.st-key-'+menuKey).filter({visible:true}),menuLabel);
   assert.equal(await p.locator('[class*="st-key-r242a_analysis_"]').filter({visible:true}).count(),0,'Provider-specific analysis dispatcher leaked');
   const control=p.locator('.st-key-explorer_'+scope+'_chart_type__i18n_en').filter({visible:true});
   await wait(p,control);
   const evidence=[await waitExplorerFigure(p,'Time series / Profile','annual')];
   await assertLockedControl(p,p.locator('.st-key-explorer_'+scope+'_aggregation').filter({visible:true}),'Annual');
   await assertLockedControl(p,p.locator('.st-key-explorer_'+scope+'_profile_representation').filter({visible:true}),'Observed values');
   assert.equal(await p.getByRole('button',{name:'Download native CSV',exact:true}).filter({visible:true}).count(),0);
   assert.equal(await p.getByRole('button',{name:'Normalized value',exact:true}).filter({visible:true}).count(),0);
   evidence.push(await selectExplorerOption(p,control,'Histogram',()=>waitExplorerFigure(p,'Histogram','annual')));
   evidence.push(await selectExplorerOption(p,control,'Time series / Profile',()=>waitExplorerFigure(p,'Time series / Profile','annual')));
   const chartFile=await canonicalExport(p,'Chart data · CSV');
   await waitExplorerFigure(p,'Time series / Profile','annual');
   const chartPath=out+'/r243c-chart-'+country+'.csv';await chartFile.saveAs(chartPath);
   assert.ok((await fs.readFile(chartPath,'utf8')).trim().split(/\r?\n/).length>2,'Empty chart data export');
   await fs.writeFile(out+'/r237-annual-'+country+'-figures.json',JSON.stringify(evidence,null,2));
 }
 const plot=p.getByTestId('stPlotlyChart').filter({visible:true});
 await wait(p,plot);
 // Explicit negative admission at the parent level: merely hiding children
 // in a collapsed Design group would not prove they are unavailable.
 const nav=p.locator('.st-key-_r220_navigation_tree');
 assert.equal(await nav.locator('.st-key-_r219_group_Design').count(),0,'Unqualified coarse Design group admitted');
 for(const name of ['HVAC and Passive Design','Natural Ventilation','Shading analysis','Outdoor Thermal Comfort'])
   assert.equal(await nav.locator('.st-key-_r220_page_'+name.replaceAll(' ','_')).count(),0,'Unqualified coarse physical page '+name);
 let comparison=null,overlayExpected=null;
 if(sourceCsv!==null){
   const file=await canonicalExport(p,'Filtered data · CSV');
   await waitExplorerFigure(p,'Time series / Profile','annual');
   const saved=out+'/r235b-normalized-'+country+'.csv';await file.saveAs(saved);
   const normalizedCsv=await fs.readFile(saved,'utf8');
   function annualValues(csv,column){
     const rows=csv.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
     const header=rows.shift().split(',');
     const j=header.indexOf(column);
     assert.ok(j>=1,'Expected numeric field '+column);
     const values=new Map();
     for(const line of rows){
       if(!line)continue;
       const cells=line.split(',');
       const key=cells[0];
       assert.match(key,/^\d{4}-01-01[ T]00:00:00(?:\+00:00|Z)$/,'Native annual reference label changed');
       assert.ok(!values.has(key),'Duplicate reference label');
       const token=cells[j];
       assert.ok(token!==undefined,'Missing CSV field');
       const value=token.trim()===''?null:Number(token);
       assert.ok(value===null||Number.isFinite(value),'Unexpected numeric value');
       values.set(key,value);
     }
     return values;
   }
   const original=annualValues(sourceCsv,spec.code),normalized=annualValues(normalizedCsv,spec.quantity);
   assert.deepEqual([...normalized.keys()],[...original.keys()],'Normalized reference labels differ');
   let valid=0,rejected=0,maxAbs=0;
   for(const [key,raw] of original){
     const v=normalized.get(key);
     if(raw===null){assert.equal(v,null);continue;}
     // These three annual fields have no unit scaling. The existing Swiss
     // inventory/physical validator may mask out-of-inventory values; do
     // not silently treat an unexpected rejection as numerical equivalence.
     if(v===null){rejected++;continue;}
     valid++;
     const diff=Math.abs(raw-v);maxAbs=Math.max(maxAbs,diff);
     assert.ok(diff<=1e-10,'Native-to-normalized numeric mismatch '+key);
   }
   assert.ok(valid>0);
   assert.equal(rejected,0,'Unexpected rejected numeric observations in representative source export');
   comparison={records:original.size,valid,rejected,maxAbs,labelsIdentical:true};
   // The overlay's global observation envelope trims only empty edges.
   const observed=[...original].filter(([,v])=>v!==null);
   const from=Date.parse(observed[0][0]),through=Date.parse(observed.at(-1)[0]);
   overlayExpected=[...original].map(([key,v])=>[Date.parse(key),v])
      .filter(([t])=>t>=from&&t<=through);
   assert.ok(overlayExpected.every(([t])=>Number.isFinite(t)));

 }
 await fs.writeFile(out+'/r235b-'+country+'.json',JSON.stringify({country,value,plot:true,canonicalPage:spec.page,
   coarseHourlyPagesBlocked:true,comparison},null,2));
 await p.screenshot({path:out+'/r235b-'+country+'-physical.png',fullPage:true});
 if(process.env.IGE_R243HF3_BROWSER==='1'){
   const explore=navigationGroup(p,'Explore');
   const overlay=p.locator('.st-key-_r220_page_Time_Series_and_Overlay button').filter({visible:true});
   if(!await overlay.isVisible()){await wait(p,explore);await explore.click();await fileIdle(p);}
   await wait(p,overlay);await overlay.click();await fileIdle(p);
   await assertLockedControl(p,p.locator('.st-key-p4_overlay_analysis__i18n_en').filter({visible:true}),'Time series overlay');
   const resolution=p.locator('.st-key-overlay_resolution_0__i18n_en').filter({visible:true});
   await assertLockedControl(p,resolution,'Annual');
   assert.equal(await p.locator('.st-key-overlay_start_date,.st-key-overlay_start_month,.st-key-overlay_start_time').filter({visible:true}).count(),0,'Duplicate overlay time filter');
   const variable=p.locator('.st-key-overlay_variable_0__i18n_en').filter({visible:true});
   await wait(p,variable);
   // Native React-Aria inputs expose the selected value via the control,
   // not necessarily through the host's innerText. Prove the actual locked
   // control and its source-code suffix using the same DOM contract.
   const selection=await explorerControlSnapshot(variable);
   const selectedLabels=(selection.controls||[]).filter(c=>c.visible&&c.expanded!=='true').flatMap(c=>c.labels);
   const selectedLabel=selectedLabels.find(v=>v.endsWith(' · '+spec.code));
   assert.ok(selectedLabel,'Native source identity missing: '+JSON.stringify(selection));
   await assertLockedControl(p,variable,selectedLabel);
   // Identify the canonical graph by its presentation-independent contract.
   // Preserve the title check, normalizing only canonical bold markup.
   const graphSnapshot=()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')]
     .filter(g=>g.getBoundingClientRect().width>0&&g.getBoundingClientRect().height>0)
     .map(g=>({title:g._fullLayout?.title?.text,meta:g._fullLayout?.meta,
       traces:(g._fullData||[]).map(t=>({type:t.type,meta:t.meta,nx:t.x?.length,ny:t.y?.length})),
       axes:{x:g._fullLayout?.xaxis?.type,y:g._fullLayout?.yaxis?.title?.text}}));
   try{
     await p.waitForFunction(()=>[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')]
       .some(g=>g.getBoundingClientRect().width>0&&g.getBoundingClientRect().height>0&&
         g._fullLayout?.meta?.ige_overlay_contract==='R243C-reference-overlay-v1'&&
         String(g._fullLayout?.title?.text||'').replace(/<\/?b>/gi,'').trim()==='Climate time-series overlay'&&
         g._fullData?.length===1),null,{timeout:120000});
   }catch(e){
     const proof=await p.evaluate(graphSnapshot);
     console.log('HF3B OVERLAY RENDER DIAGNOSTIC '+JSON.stringify(proof));
     throw e;
   }
   assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
   const graph=await p.evaluate(()=>{
     const graphs=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')]
       .filter(g=>g.getBoundingClientRect().width>0&&g.getBoundingClientRect().height>0&&
         g._fullLayout?.meta?.ige_overlay_contract==='R243C-reference-overlay-v1');
     if(graphs.length!==1)return {count:graphs.length};
     const g=graphs[0],t=g._fullData[0];
     return {count:1,meta:t.meta,type:t.type,connectgaps:t.connectgaps,
       x:Array.from(t.x||[]),y:Array.from(t.y||[]),xType:g._fullLayout.xaxis.type,
       unit:g._fullLayout.yaxis.title.text,range:g._fullLayout.xaxis.range};
   });
   assert.equal(graph.count,1,'Expected one committed overlay');
   assert.equal(graph.type,'scatter');
   assert.equal(graph.connectgaps,false);
   assert.equal(graph.xType,'date');
   assert.equal(graph.meta?.source_code,spec.code);
   assert.equal(graph.meta?.variable,spec.quantity);
   assert.equal(graph.meta?.resolution,'annual');
   assert.equal(graph.meta?.ige_time_kind,'reference_label');
   const unit=country==='DEU'?'mm':'°C';
   assert.equal(graph.unit,unit);
   assert.equal(graph.meta.unit,unit);
   assert.equal(graph.x.length,graph.y.length);
   const chartRows=[];
   for(let i=0;i<graph.x.length;i++){
     if(graph.x[i]===null){assert.equal(graph.y[i],null);continue;}
     const stamp=typeof graph.x[i]==='number'?graph.x[i]:Date.parse(graph.x[i]);
     assert.ok(Number.isFinite(stamp),'Invalid plotted timestamp');
     const val=graph.y[i];
     assert.ok(val===null||Number.isFinite(val),'Invalid plotted value');
     chartRows.push([stamp,val]);
   }
   assert.ok(chartRows.length>0&&chartRows.some(([,v])=>v!==null));
   assert.ok(new Set(chartRows.map(([t])=>t)).size===chartRows.length,'Duplicate chart timestamp');
   const exported=await canonicalExport(p,'Filtered data · CSV');
   const path=out+'/r243hf3-overlay-'+country+'.csv';await exported.saveAs(path);
   // RFC-style quoted cells are required because field evidence can contain commas.
   function readRows(csv){
     const rows=[];let row=[],cell='',quoted=false;
     for(let i=0;i<csv.length;i++){
       const c=csv[i];
       if(c==='"'){if(quoted&&csv[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}
       else if(c===','&&!quoted){row.push(cell);cell='';}
       else if(c==='\n'&&!quoted){row.push(cell.replace(/\r$/,''));rows.push(row);row=[];cell='';}
       else cell+=c;
     }
     assert.equal(quoted,false,'Unterminated CSV quote');
     if(row.length||cell){row.push(cell.replace(/\r$/,''));rows.push(row);}
     return rows;
   }
   const rows=readRows((await fs.readFile(path,'utf8')).replace(/^\uFEFF/,'').trimEnd());
   const header=rows.shift();
   const required=['timestamp','source_code','time_kind','source_reference','aggregation','resolution','value','unit','variable'];
   for(const name of required)assert.ok(header.includes(name),'Missing overlay provenance '+name);
   const csvValues=rows.map(row=>{
     assert.equal(row.length,header.length,'Malformed overlay CSV record');
     const v=Object.fromEntries(header.map((k,i)=>[k,row[i]]));
     assert.equal(v.source_code,spec.code);assert.equal(v.variable,spec.quantity);
     assert.equal(v.time_kind,'reference_label');assert.equal(v.resolution,'annual');
     assert.equal(v.unit,unit);assert.equal(v.aggregation,graph.meta.aggregation);
     assert.ok(v.source_reference.trim(),'Missing source reference');
     assert.match(v.timestamp,/^\d{4}-01-01[ T]00:00:00(?:\+00:00|Z)$/,'Native annual label changed');
     const time=Date.parse(v.timestamp),value=v.value.trim()===''?null:Number(v.value);
     assert.ok(Number.isFinite(time)&&(value===null||Number.isFinite(value)));
     return [time,value];
   });
   assert.ok(csvValues.length>2);
   function reconcile(expected,actual,context){
     assert.equal(actual.length,expected.length,context+' record count');
     let maxAbs=0;
     for(let i=0;i<expected.length;i++){
       assert.equal(actual[i][0],expected[i][0],context+' timestamp '+i);
       if(expected[i][1]===null){assert.equal(actual[i][1],null,context+' missing observation '+i);continue;}
       assert.notEqual(actual[i][1],null,context+' unexpected missing observation '+i);
       const diff=Math.abs(actual[i][1]-expected[i][1]);maxAbs=Math.max(maxAbs,diff);
       assert.ok(diff<=1e-10,context+' value mismatch '+i+' '+diff);
     }
     return maxAbs;
   }
   const chartCsvMaxAbs=reconcile(csvValues,chartRows,'Chart vs filtered CSV');
   const sourceCsvMaxAbs=overlayExpected===null?null:reconcile(overlayExpected,csvValues,'Provider vs overlay CSV');
   await p.screenshot({path:out+'/r243hf3-overlay-'+country+'.png',fullPage:true});
   await fs.writeFile(out+'/r243hf3-overlay-'+country+'.json',JSON.stringify({country,source:spec.code,nativeLocked:true,duplicateFilter:false,records:rows.length,export:true,chartCsvMaxAbs,sourceCsvMaxAbs,figureIdentity:graph.meta},null,2));
   await wait(p,page);await page.click();await fileIdle(p);
 }
}

const startupEvidence=[];
const benchmarkOnly=process.env.IGE_R236_BENCHMARK_ONLY==='1';
async function startupReceipt(p,key){
 const loc=p.locator('.st-key-'+key).getByTestId('stText').filter({visible:true});
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await loc.count()===1){try{return JSON.parse((await loc.innerText()).trim());}catch{}}
   await p.waitForTimeout(50);
 }
 throw Error('Unique literal JSON receipt not available: '+key);
}
async function measureStartup(p,country,stage){
 const target=p.getByText(cats.en['source.mode.geosphere'],{exact:true}).filter({visible:true});
 await wait(p,target);
 const begin=performance.now();
 await target.click();
 const map=await liveMap(p,d=>d.count===4208&&d.highlights.length===1,25);
 const interface_ms=Math.round((performance.now()-begin)*1000)/1000;
 const receipt=await startupReceipt(p,'_r236_startup_receipt');
 const phases=await startupReceipt(p,'_r236_startup_phases');
 const resources=await map.f.evaluate(()=>performance.getEntriesByType('resource').map(e=>({
   name:e.name.split('?')[0],duration_ms:Math.round(e.duration),start_ms:Math.round(e.startTime)
 })).filter(e=>/leaflet|markercluster|jquery|bootstrap|folium/i.test(e.name)).slice(0,50));
 const preloadFrame=p.frames().find(f=>f.url().includes('measured_map_preload'));
 const preloaded=preloadFrame?await preloadFrame.locator('body').getAttribute('data-preload').catch(()=>null):null;
 const preloadReceipt=preloadFrame?await preloadFrame.locator('body').getAttribute('data-preload-receipt').catch(()=>null):null;
 const result={...receipt,country,stage,interface_ms,markers:map.count,server_phases_ms:phases,resources,preloaded,preloadReceipt,
   target_ms:stage==='warm'?500:2000};
 result.latency_passed=interface_ms<=result.target_ms;
 result.functional_passed=Number.isFinite(interface_ms)&&interface_ms>=0&&receipt.elapsed_seconds<=2&&
   ['persistent','bundled'].includes(receipt.source)&&!receipt.refresh_running&&
   map.count===4208&&map.highlights.length===1;
 result.passed=result.latency_passed&&result.functional_passed;
 startupEvidence.push(result);
 await fs.writeFile(out+'/r236-startup-'+country+'.json',JSON.stringify(startupEvidence,null,2));
 console.log('R236 STARTUP '+JSON.stringify(result));
 await picker(p,'geosphere','en');
 return map;
}
async function qualifyColdWarmStartup(p,country){
 const cold=await measureStartup(p,country,'cold');
 await fileIdle(p);
 const identity=await cold.f.evaluate(()=>{
   window.__r236Lifetime=crypto.randomUUID();
   window.map.panTo([47.25,15.25],{animate:false});
   return window.__r236Lifetime;
 });
 const saved=await liveMap(p,d=>d.count===4208&&Math.abs(d.center.lat-47.25)<.001,25);
 await mode(p,'upload','en');await fileIdle(p);
 await p.waitForFunction(()=>![...document.querySelectorAll('iframe[title*="streamlit_folium"]')].some(e=>e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0));
 const retainedWhileHidden=!saved.f.isDetached();
 const warm=await measureStartup(p,country,'warm');
 const sameFrame=warm.f===saved.f;
 const sameLifetime=await warm.f.evaluate(id=>window.__r236Lifetime===id,identity);
 const sameCluster=warm.clusterStamp===saved.clusterStamp;
 const sameViewport=Math.abs(warm.center.lat-saved.center.lat)<.001&&Math.abs(warm.center.lng-saved.center.lng)<.001&&warm.zoom===saved.zoom;
 const result=startupEvidence.find(e=>e.country===country&&e.stage==='warm');
 Object.assign(result,{retainedWhileHidden,sameFrame,sameLifetime,sameCluster,sameViewport,
   savedViewport:{center:saved.center,zoom:saved.zoom},restoredViewport:{center:warm.center,zoom:warm.zoom},
   sameHighlight:JSON.stringify(warm.highlights)===JSON.stringify(saved.highlights)});
 result.functional_passed=result.functional_passed&&retainedWhileHidden&&sameFrame&&sameLifetime&&sameCluster&&sameViewport&&result.sameHighlight&&result.preloaded==='true';
 result.passed=result.latency_passed&&result.functional_passed;
 await fs.writeFile(out+'/r236-startup-'+country+'.json',JSON.stringify(startupEvidence,null,2));
 console.log('R236 PERSISTENT MAP '+JSON.stringify(result));
}
function assertStartupQualification(country){
 const results=startupEvidence.filter(e=>e.country===country);
 assert.equal(results.length,2,'Cold/warm startup evidence incomplete');
 assert.ok(results.every(e=>e.functional_passed),'Startup functional qualification failed: '+JSON.stringify(results));
 assert.equal(results.find(e=>e.stage==='warm').preloaded,'true','Registered static bundle prefetch not confirmed: '+JSON.stringify(results.map(e=>e.preloadReceipt)));
 const exceptions=results.filter(e=>!e.latency_passed).map(({stage,interface_ms,target_ms})=>({stage,interface_ms,target_ms}));
 if(process.env.IGE_R236_PERFORMANCE_ACCEPTED==='1'){
   console.log('R236 LATENCY ADMISSION '+JSON.stringify({country,status:exceptions.length?'USER_ACCEPTED_EXCEPTIONS':'TARGET_PASS',exceptions}));
 }else assert.equal(exceptions.length,0,'Startup performance target not met: '+JSON.stringify(exceptions));
}

async function runIndependentStartupBenchmark(country){
 const sample=Number(process.env.IGE_R236_BENCHMARK_SAMPLE);
 assert.ok(Number.isInteger(sample)&&sample>=1&&sample<=5,'Explicit benchmark sample 1..5 required');
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900},acceptDownloads:true});
 const p=await context.newPage();await performanceCensus.attach(p);
 const record={country,sample,server:'fresh-process',browser:'fresh-context',app_entry_ms:null,error:null,measurements:startupEvidence};
 try{
   const begin=performance.now();
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});
   await wait(p,p.getByText(cats.en['source.mode.geosphere'],{exact:true}).filter({visible:true}));
   record.app_entry_ms=Math.round((performance.now()-begin)*1000)/1000;
   // No artificial dwell, no waiting for prefetch, no Find Climate warm-up.
   await qualifyColdWarmStartup(p,country);
 }catch(e){
   record.error=String(e);
   await p.screenshot({path:out+'/r236-benchmark-'+country+'-'+sample+'-failure.png',fullPage:true}).catch(()=>{});
 }finally{
   await fs.writeFile(out+'/r236-benchmark-'+country+'-'+sample+'.json',JSON.stringify(record,null,2));
   console.log('R236 BENCHMARK SAMPLE '+JSON.stringify(record));
   await context.close();
 }
 // Do not stop a series after an over-limit or broken sample. The independent
 // aggregate gate rejects errors, missing evidence and every over-limit run.
}

// Read the actual committed catalogue, not an empty placeholder or outgoing
// route. A positive count is mandatory for every required provider/network.
async function waitCatalogueAdmission(p){
 const keys=['geosphere','dwd','meteoswiss:smn','meteoswiss:nbcn','meteoswiss:nbcn-precip','meteoswiss:smn-precip','meteoswiss:nime','meteoswiss:tot'];
 const census=p.locator('.st-key-_r235_provider_admission').filter({visible:true});
 const deadline=Date.now()+120000;
 let last=[],previous='';
 while(Date.now()<deadline){
   assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
   last=await census.allInnerTexts();
   if(last.length===1){
     const entries=last[0].trim().split(' · ');
     const counts={};
     for(const key of keys){
       const entry=entries.filter(s=>s.trim().startsWith(key+': '));
       const n=entry.length===1?Number(entry[0].trim().slice(key.length+2)):NaN;
       if(Number.isSafeInteger(n)&&n>0)counts[key]=n;
     }
     if(Object.keys(counts).length===keys.length){
       const fingerprint=JSON.stringify(counts);
       if(fingerprint===previous){
         const proof={status:'PASS',counts,total:Object.values(counts).reduce((a,b)=>a+b,0)};
         console.log('R243C CATALOGUE '+JSON.stringify(proof));return proof;
       }
       previous=fingerprint;
     }else previous='';
   }else previous='';
   await p.waitForTimeout(150);
 }
 throw Error('Complete catalogue not committed: '+JSON.stringify(last));
}

async function integratedBrowser(country){
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900},acceptDownloads:true});
 const p=await context.newPage();await performanceCensus.attach(p);const results=[];
 try{
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});
   if(process.env.IGE_R235HF3_BROWSER==='1'&&country==='AUT'){
     await mode(p,'find','en');await picker(p,'onebuilding','en');await fileIdle(p);
     await qualifySearchVisual(p,'onebuilding','en');
     await verifyDraftIsolation(p,'onebuilding',['Gr','Gra','Graz']);
     await setLocale(p,'ru');await fileIdle(p);await qualifySearchVisual(p,'onebuilding','ru');
     await setLocale(p,'en');await fileIdle(p);
   }
   if(process.env.IGE_R236_BROWSER==='1')await qualifyColdWarmStartup(p,country);
   else {await mode(p,'geosphere','en');await picker(p,'geosphere','en');}
   if(process.env.IGE_R235HF3_BROWSER==='1'){
     await fileIdle(p);await qualifySearchVisual(p,'geosphere','en');
     if(country==='AUT')await verifyDraftIsolation(p,'geosphere',['Wi','Wie','Wien']);
   }
   const census=await waitCatalogueAdmission(p);
   await fs.writeFile(out+'/r243c-catalogue-'+country+'.json',JSON.stringify(census,null,2));
   assert.equal(await p.locator('.st-key-geosphere_resource_id').filter({visible:true}).count(),0,'Legacy GeoSphere-only selector leaked');
   const spec=country==='AUT'?{provider:'geosphere',dataset:'GeoSphere Austria',id:'105',prefix:'r235_at_105',collections:['klima-v2-10min','klima-v2-1h','klima-v2-1d','klima-v2-1m','klima-v2-1y'],field:'tl_mittel [°C]',file:'geosphere_klima-v2-1y_105.csv'}:
     {provider:'dwd',dataset:'DWD',id:'00044',prefix:'r234d_00044',collections:['cdc-10min','cdc-hourly','cdc-daily-kl','cdc-monthly-kl','cdc-annual-kl'],field:'JA_RR [mm]',file:'dwd_cdc-annual-kl_00044.csv'};
   await chooseMeasuredFilter(p,'_r233_measured_countries','en',country);
   await chooseMeasuredFilter(p,'_r233_measured_datasets','en',spec.dataset);
   const receipt=p.locator('.st-key-_r235_station_identity').filter({visible:true});
   const expected=spec.provider+':'+spec.id;
   const deadline=Date.now()+120000;let clicked=false;
   while(Date.now()<deadline){
     const f=await picker(p,'geosphere','en');
     if(clicked&&await receipt.count()===1&&(await receipt.innerText()).trim()===expected)break;
     try{
       const input=f.locator('#query');if(await input.inputValue()!==spec.id)await input.fill(spec.id,{timeout:5000});
       await f.locator('main[data-query="'+spec.id+'"]').waitFor({state:'visible',timeout:8000});
       const row=f.locator('#results button[data-kind="station"][data-provider-id="'+spec.id+'"][data-exact="true"]').filter({hasText:spec.dataset});
       await row.waitFor({state:'visible',timeout:8000});assert.equal(await row.count(),1);
       await row.click({timeout:5000});clicked=true;await fileIdle(p);
     }catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
   }
   assert.ok(clicked);assert.equal((await receipt.innerText()).trim(),expected);
   async function selectNative(widget,value){
     const opt=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
     const combo=widget.getByRole('combobox').filter({visible:true});
     const actions=[
       async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:5000});},
       async()=>{await combo.focus();await combo.press('ArrowDown');},
       async()=>{await combo.click({timeout:5000});},
       async()=>{const c=widget.locator('[data-baseweb="select"]').filter({visible:true});if(await c.count()===1)await c.click({timeout:5000});}
     ];
     for(const action of actions){if(await opt.count()===1)break;try{await action();await opt.waitFor({state:'visible',timeout:3500});}catch{}}
     assert.equal(await opt.count(),1,'Native resolution not uniquely available: '+value);await opt.click();await fileIdle(p);
   }
   const key=spec.prefix;
   for(const [i,name] of ['10 min','Hourly','Daily','Monthly','Annual'].entries()){
     const collection=spec.collections[i];
     const fields=p.locator('.st-key-'+key+'_'+collection+'_variables__i18n_en').filter({visible:true});
     if(!await fields.isVisible())await selectNative(p.locator('.st-key-'+key+'_resolution__i18n_en').filter({visible:true}),name);
     await wait(p,fields);
     if(country==='AUT'){
       await wait(p,p.locator('.st-key-_r235_at_resource').getByText(collection,{exact:true}));
       const stationYear=p.locator('.st-key-ige_h1_load_year button').filter({visible:true});
       assert.equal(await stationYear.count(),0,'Station-year belongs only in Service & Diagnostics');
     }
     assert.equal((await receipt.innerText()).trim(),expected);
     await verifyHighlight(p,'geosphere',{providerId:spec.id});
     results.push({country,provider:spec.provider,station:spec.id,collection,status:'PASS'});
     await fs.writeFile(out+'/r235-'+country+'.json',JSON.stringify(results,null,2));
   }
   if(country==='AUT'&&process.env.IGE_R244C_BROWSER==='1'){
     const service=p.locator('.st-key-_r219_service_button button').filter({visible:true});
     await wait(p,service);await service.click();await fileIdle(p);
     await wait(p,p.getByText('Measured climate catalogue',{exact:true}));
     await wait(p,p.getByText(/Catalogue age:/));
     const audit=p.locator('.st-key-_r244c_open_station_audit').filter({visible:true});
     await wait(p,audit);await audit.getByText('Open station-year audit',{exact:true}).click();
     await fileIdle(p);
     await wait(p,p.locator('.st-key-ige_h1_load_year button').filter({visible:true}));
     await p.screenshot({path:out+'/r244c-station-year-service.png',fullPage:true});
     const back=p.locator('.st-key-_r219_service_back button').filter({visible:true});
     await wait(p,back);await back.click();await fileIdle(p);
     assert.equal(await p.locator('.st-key-ige_h1_load_year button').filter({visible:true}).count(),0);
   }
   const annual=spec.collections.at(-1),fieldKey=key+'_'+annual+'_variables';
   await chooseMeasuredFilter(p,fieldKey,'en',spec.field);
   for(const language of ['de','es','ru','en']){
     await setLocale(p,language);await picker(p,'geosphere',language);await fileIdle(p);
     assert.equal((await receipt.innerText()).trim(),expected);
     await assertMeasuredVariable(p,fieldKey,spec.field);
     await verifyHighlight(p,'geosphere',{providerId:spec.id});
   }
   if(process.env.IGE_R235HF1_BROWSER==='1')await qualifyOptionalQC(p,fieldKey,'en',spec.field);
   await performanceCensus.track(p,'download.measured.annual',async()=>{
     await p.locator('.st-key-'+key+'_'+annual+'_load button').click();
     await fileIdle(p);
     await verifyMeasuredProgress(p,country==='AUT'?'geosphere':'dwd');
   },{detail:country,boundary:'click to provider success plus quiet guard'});
   const download=await nativeSourceButton(p);
   const pending=p.waitForEvent('download',{timeout:120000});await download.click();
   const file=await pending;assert.equal(file.suggestedFilename(),spec.file);
   const saved=out+'/r235-'+country+'.csv';await file.saveAs(saved);
   const csv=await fs.readFile(saved,'utf8');
   assert.ok(csv.includes(spec.field.split(' [')[0])&&csv.trim().split(/\r?\n/).length>2);
   if(process.env.IGE_R235HF1_BROWSER==='1')assert.ok(!/quality_flag__|(?:^|,)QN(?:_\d+)?(?:,|$)/.test(csv.split(/\r?\n/)[0]),'Unselected QC exported');
   results.push({country,station:spec.id,annualExport:true,locales:['en','de','es','ru'],status:'PASS'});
   await fs.writeFile(out+'/r235-'+country+'.json',JSON.stringify(results,null,2));
   await p.screenshot({path:out+'/r235-'+country+'-loaded.png',fullPage:true});
   await qualifyPhysicalDomain(p,country,csv);
   if(country==='AUT'&&process.env.IGE_R242A_BROWSER==='1'){
     const source=p.locator('.st-key-_r219_nav_Climate_source_button button').filter({visible:true});
     await wait(p,source);await source.click();await fileIdle(p);await picker(p,'geosphere','en');
     const hourly=key+'_klima-v2-1h';
     await selectNative(p.locator('.st-key-'+key+'_resolution__i18n_en').filter({visible:true}),'Hourly');
     await chooseMeasuredFilter(p,hourly+'_variables','en','pred [hPa]');
     await p.locator('.st-key-'+hourly+'_load button').click();await fileIdle(p);
     const download=await nativeSourceButton(p);
     const pending=p.waitForEvent('download',{timeout:120000});await download.click();
     const raw=await pending;await raw.saveAs(out+'/r242a-hourly-pred.csv');
     assert.ok((await fs.readFile(out+'/r242a-hourly-pred.csv','utf8')).split(/\r?\n/)[0].includes('sea_level_pressure_provider_reduced_pa'));
     const group=navigationGroup(p,'Climate');
     const page=p.locator('.st-key-_r220_page_Humidity_and_Psychrometrics button').filter({visible:true});
     if(!await page.isVisible()){await wait(p,group);await group.click();await fileIdle(p);}
     await wait(p,page);await page.click();await fileIdle(p);
     const proof=p.locator('.st-key-_r235b_science_receipt').filter({visible:true});
     await wait(p,proof);
     assert.ok((await proof.innerText()).includes('pred | sea_level_pressure_provider_reduced_pa | sample | hourly'));
     const control=p.locator('.st-key-explorer_humidity_chart_type__i18n_en').filter({visible:true});
     const figures=[];
     for(const view of ['Time series / Profile','Histogram','Duration curve','Monthly boxplot','Monthly violin plot','Heat map']){
       figures.push(await selectExplorerOption(p,control,view,()=>waitExplorerFigure(p,view,'hourly')));
     }
     await fs.writeFile(out+'/r242a-hourly-pred.json',JSON.stringify({figures,source:'pred'},null,2));
     await p.screenshot({path:out+'/r242a-hourly-pred.png',fullPage:true});
   }
   if(country==='DEU'&&process.env.IGE_R237_CANONICAL==='1'){
     // Use the same live DWD station already qualified for all five resolutions.
     // This is a separate real hourly load, not an annual proxy or an invented EPW.
     const source=p.locator('.st-key-_r219_nav_Climate_source_button button').filter({visible:true});
     await wait(p,source);await source.click();await fileIdle(p);await picker(p,'geosphere','en');
     const hourly=key+'_cdc-hourly';
     await selectNative(p.locator('.st-key-'+key+'_resolution__i18n_en').filter({visible:true}),'Hourly');
     await chooseMeasuredFilter(p,hourly+'_variables','en','air_temperature:TT_TU [°C]');
     await p.locator('.st-key-'+hourly+'_load button').click();await fileIdle(p);
     const download=await nativeSourceButton(p);
     const pending=p.waitForEvent('download',{timeout:120000});await download.click();
     const raw=await pending;await raw.saveAs(out+'/r237-hourly-DEU-source.csv');
     const rawCsv=await fs.readFile(out+'/r237-hourly-DEU-source.csv','utf8');
     assert.ok(rawCsv.split(/\r?\n/)[0].includes('dry_bulb_temperature_c'));
     const group=navigationGroup(p,'Climate');
     const page=p.locator('.st-key-_r220_page_Temperature button').filter({visible:true});
     if(!await page.isVisible()){await wait(p,group);await group.click();await fileIdle(p);}
     await wait(p,page);await page.click();await fileIdle(p);
     const receipt=p.locator('.st-key-_r235b_science_receipt').filter({visible:true});
     const canonical=p.locator('.st-key-_r237_canonical_receipt').filter({visible:true});
     await wait(p,receipt);await wait(p,canonical);
     assert.ok((await receipt.innerText()).includes('air_temperature:TT_TU | dry_bulb_temperature_c | provider_reference_value | hourly'));
     const control=p.locator('.st-key-explorer_temperature_chart_type__i18n_en').filter({visible:true});
     const views=['Time series / Profile','Heat map','Duration curve','Histogram','Monthly boxplot','Monthly violin plot'];
     const proof=[];
     for(const view of views){
       const started=performance.now();
       const evidence=await selectExplorerOption(p,control,view,()=>waitExplorerFigure(p,view,'hourly'));
       const elapsed_ms=performance.now()-started;
       if(view==='Heat map'&&process.env.IGE_R237_FINAL==='1'){
         // Wall clock includes actual widget interaction, rerun,
         // serialization and browser completion, including renderer stalls.
         assert.equal(evidence.axisType,'date','Calendar dates must be on x');
         assert.equal(evidence.yAxisTitle,'Hour of day');
         assert.equal(evidence.yAxisType,'linear');
         assert.deepEqual(evidence.hourRange,[23.5,-0.5]);
         assert.equal(evidence.heatmapRows,24,'Canonical grid must have 24 hour rows');
         assert.ok(evidence.heatmapColumns>=365,'Expected at least one year of daily columns');
         assert.ok(elapsed_ms<=15000,'One-year heatmap activation exceeds 15 s: '+elapsed_ms+' ms');
       }
       proof.push({view,status:'PASS',figure:evidence,elapsed_ms});
       await fs.writeFile(out+'/r237-hourly-DEU-progress.json',JSON.stringify(proof,null,2));
     }
     if(process.env.IGE_R239_BROWSER==='1'){
       await selectExplorerOption(p,control,'Heat map',()=>waitExplorerFigure(p,'Heat map','hourly',{comparison:'Hour of day'}));
       const dimension=p.locator('.st-key-explorer_temperature_compare_across__i18n_en').filter({visible:true});
       const period=p.locator('.st-key-explorer_temperature_heatmap_period__i18n_en').filter({visible:true});
       await selectExplorerOption(p,dimension,'Year',()=>waitExplorerFigure(p,'Heat map','hourly',{comparison:'Year'}));
       const year=await selectExplorerOption(p,period,'Month',()=>waitExplorerFigure(p,'Heat map','hourly',{comparison:'Year',heatmapPeriod:'Month'}));
       assert.ok(year.heatmapRows>=1&&year.heatmapColumns===12);
       proof.push({view:'Month × Year',status:'PASS',figure:year});
       await p.screenshot({path:out+'/r239-hourly-year-DEU.png',fullPage:true});
       await selectExplorerOption(p,dimension,'Hour of day',()=>waitExplorerFigure(p,'Heat map','hourly',{comparison:'Hour of day'}));
       await selectExplorerOption(p,period,'Day',()=>waitExplorerFigure(p,'Heat map','hourly',{comparison:'Hour of day'}));
     }
     await selectExplorerOption(p,control,'Time series / Profile',()=>waitExplorerFigure(p,'Time series / Profile','hourly'));
     const periods=p.locator('.st-key-explorer_temperature_aggregation').filter({visible:true});
     const monthly=await selectExplorerOption(p,periods,'Monthly',()=>waitExplorerFigure(p,'Time series / Profile','hourly',{aggregation:'Monthly'}));
     proof.push({view:'Monthly descriptive profile',status:'PASS',figure:monthly});
     // Native is the internal enum, not the accessible English option.
     // HF2 actually opened the menu and found "Native observations".
     const nativeLabel=cats.en['explorer.native'];
     assert.ok(nativeLabel&&nativeLabel!=='Native','Missing localized native aggregation label');
     const native=await selectExplorerOption(p,periods,nativeLabel,()=>waitExplorerFigure(p,'Time series / Profile','hourly'));
     proof.push({view:'Monthly → Native',status:'PASS',displayLabel:nativeLabel,figure:native});
     await fs.writeFile(out+'/r237-hourly-DEU-progress.json',JSON.stringify(proof,null,2));
     const result=await canonicalExport(p,'Filtered data · CSV');
     await waitExplorerFigure(p,'Time series / Profile','hourly');
     await result.saveAs(out+'/r237-hourly-DEU-normalized.csv');
     const normalizedCsv=await fs.readFile(out+'/r237-hourly-DEU-normalized.csv','utf8');
     function values(csv,normalized){
       const lines=csv.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
       const header=lines.shift().split(',');const i=header.indexOf('dry_bulb_temperature_c');
       assert.ok(i>=1);
       assert.equal(header[0],normalized?'reference_label':'MESS_DATUM');
       if(normalized)assert.deepEqual(header,['reference_label','dry_bulb_temperature_c'],'Internal calendar or provenance columns leaked into normalized CSV');
       const seen=new Set();
       return lines.map(line=>{
         const cells=line.split(',');
         assert.equal(cells.length,header.length,'Malformed source CSV row');
         const label=cells[0];
         assert.match(label,/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\+00:00$/);
         const t=Date.parse(label);assert.ok(Number.isFinite(t)&&!seen.has(t),'Invalid or duplicate native reference label');
         seen.add(t);
         const v=cells[i]===''?null:Number(cells[i]);
         assert.ok(v===null||Number.isFinite(v),'Nonfinite temperature');
         return [label,v];
       });
     }
     const original=values(rawCsv,false),selected=values(normalizedCsv,true);
     assert.ok(original.length>24);assert.deepEqual(selected,original,'Hourly source record labels or values changed');
     const valid=original.filter(([,v])=>v!==null).length;
     const missing=original.length-valid;
     assert.ok(valid>0);
     await fs.writeFile(out+'/r237-hourly-DEU.json',JSON.stringify({station:spec.id,records:original.length,valid,missing,sourceIdentity:'air_temperature:TT_TU',sourceParity:true,exactReferenceLabels:true,first:original[0][0],last:original.at(-1)[0],proof},null,2));
     await p.screenshot({path:out+'/r237-hourly-DEU.png',fullPage:true});
   }
 }catch(e){
   await p.screenshot({path:out+'/r235-'+country+'-failure.png',fullPage:true});
   await fs.writeFile(out+'/r235-'+country+'-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000),popups:await p.getByRole('option').allTextContents()},null,2));
   throw e;
 }finally{await context.close();}
}

async function continuityBrowser(){
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900},acceptDownloads:true});
 const p=await context.newPage();await performanceCensus.attach(p);const results=[];
 const C='_r233_measured_countries',D='_r233_measured_datasets';
 const identity=p.locator('.st-key-_r235_station_identity').filter({visible:true});
 const draft=p.locator('.st-key-_r235a_request_receipt').filter({visible:true});
 const cache=p.locator('.st-key-_r235a_cache_receipt').filter({visible:true});
 const specs=[
   {country:'AUT',dataset:'GeoSphere Austria',id:'105',identity:'geosphere:105',prefix:'r235_at_105',resolution:'Annual',collection:'klima-v2-1y',field:'tl_mittel [°C]',code:'tl_mittel'},
   {country:'DEU',dataset:'DWD',id:'00044',identity:'dwd:00044',prefix:'r234d_00044',resolution:'Monthly',collection:'cdc-monthly-kl',field:'MO_RR [mm]',code:'MO_RR'},
   {country:'CHE',dataset:'MeteoSwiss — SwissMetNet',id:'BER',identity:'meteoswiss:smn:BER',prefix:'r233c3_smn_BER',resolution:'Annual',collection:'y',field:'tre200y0 [°C]',code:'tre200y0'}
 ];
 const receipts={};
 async function read(locator){await wait(p,locator);return JSON.parse((await locator.innerText()).trim());}
 async function clearTag(key,value){
   const host=fileWidget(p,key,'en');
   const tags=host.getByTestId('stMultiSelectTagsContainer').filter({visible:true});
   const label=host.getByText(value,{exact:true}).filter({visible:true});
   if(!await label.isVisible())return;
   // Actual remove-button interaction; never assign internal widget state.
   const named=host.getByRole('button',{name:new RegExp('remove.*'+value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'i')}).filter({visible:true});
   if(await named.count()===1)await named.click();
   else{
     const remove=tags.locator('button').filter({visible:true});
     if(await remove.count()===1)await remove.click();
     else{const combo=host.getByRole('combobox');await combo.focus();await combo.press('Backspace');}
   }
   await label.waitFor({state:'hidden',timeout:15000});await fileIdle(p);
 }
 async function filter(spec,previous){
   if(previous&&previous.country!==spec.country)await clearTag(C,previous.country);
   await chooseMeasuredFilter(p,C,'en',spec.country);
   await chooseMeasuredFilter(p,D,'en',spec.dataset);
 }
 async function selectStation(spec){
   const deadline=Date.now()+120000;let clicked=false;
   while(Date.now()<deadline){
     const f=await picker(p,'geosphere','en');
     if(clicked&&await identity.count()===1&&(await identity.innerText()).trim()===spec.identity)return;
     try{
       const input=f.locator('#query');if(await input.inputValue()!==spec.id)await input.fill(spec.id,{timeout:5000});
       await f.locator('main[data-query="'+spec.id+'"]').waitFor({state:'visible',timeout:8000});
       const row=f.locator('#results button[data-kind="station"][data-provider-id="'+spec.id+'"][data-exact="true"]').filter({hasText:spec.dataset});
       await row.waitFor({state:'visible',timeout:8000});assert.equal(await row.count(),1);
       await row.click({timeout:5000});clicked=true;await fileIdle(p);
     }catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
   }
   throw Error('Station selection did not commit '+spec.identity);
 }
 async function selectResolution(spec){
   const widget=p.locator('.st-key-'+spec.prefix+'_resolution__i18n_en').filter({visible:true});
   const field=p.locator('.st-key-'+spec.prefix+'_'+spec.collection+'_variables__i18n_en').filter({visible:true});
   if(await field.isVisible())return;
   const opt=p.getByRole('option',{name:spec.resolution,exact:true}).filter({visible:true});
   const combo=widget.getByRole('combobox');
   const actions=[
     async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:5000});},
     async()=>{await combo.focus();await combo.press('ArrowDown');},
     async()=>{await combo.click({timeout:5000});}
   ];
   for(const action of actions){if(await opt.count()===1)break;try{await action();await opt.waitFor({state:'visible',timeout:3500});}catch{}}
   assert.equal(await opt.count(),1);await opt.click();await fileIdle(p);await wait(p,field);
 }
 try{
   const cold=Date.now();
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});await mode(p,'geosphere','en');await picker(p,'geosphere','en');
   const first=await read(cache);
   assert.equal(first.errors,0);assert.ok(first.retained,'Public catalogue snapshot not retained within budget');
   assert.ok(first.estimated_bytes>0&&first.estimated_bytes<=first.budget_bytes);
   results.push({stage:'cold',elapsed_ms:Date.now()-cold,...first});
   let previous=null;
   for(const spec of specs){
     const started=Date.now();
     await filter(spec,previous);await selectStation(spec);await selectResolution(spec);
     await chooseMeasuredFilter(p,spec.prefix+'_'+spec.collection+'_variables','en',spec.field);
     await fileIdle(p);const request=await read(draft);
     assert.equal(request.prefix,spec.prefix+'_'+spec.collection);
     assert.deepEqual(request.variables,[spec.code]);receipts[spec.identity]=request;
     await verifyHighlight(p,'geosphere',{providerId:spec.id});
     const warm=await read(cache);assert.equal(warm.snapshot_id,first.snapshot_id);assert.ok(warm.hit);assert.equal(warm.builds,first.builds);
     results.push({stage:'select',country:spec.country,request,elapsed_ms:Date.now()-started,cache:warm});
     previous=spec;
   }
   for(const spec of specs){
     const started=Date.now();
     await filter(spec,previous);
     // No station click or resolution/variable re-selection on revisit.
     await wait(p,identity.getByText(spec.identity,{exact:true}));
     await fileIdle(p);assert.deepEqual(await read(draft),receipts[spec.identity]);
     await verifyHighlight(p,'geosphere',{providerId:spec.id});
     const warm=await read(cache);assert.ok(warm.hit);assert.equal(warm.snapshot_id,first.snapshot_id);assert.equal(warm.builds,first.builds);
     results.push({stage:'restore',country:spec.country,request:receipts[spec.identity],elapsed_ms:Date.now()-started,cache:warm});
     previous=spec;
   }
   for(const language of ['de','es','ru','en']){
     await setLocale(p,language);await picker(p,'geosphere',language);await fileIdle(p);
     assert.equal((await identity.innerText()).trim(),previous.identity);
     assert.deepEqual(await read(draft),receipts[previous.identity]);
   }
   // Explicit live Swiss activation, then return to the same catalogue.
   // Source switching/selection alone must not replace the active dataset.
   await p.locator('.st-key-'+previous.prefix+'_'+previous.collection+'_load button').click();
   await fileIdle(p);await nativeSourceButton(p);
   await qualifyPhysicalDomain(p,'CHE');
   const source=p.locator('.st-key-_r219_nav_Climate_source_button button');
   await wait(p,source);await source.click();await fileIdle(p);
   const active=p.getByTestId('stAlert').filter({hasText:'Current climate:'}).filter({visible:true});
   await wait(p,active);const activeText=(await active.innerText()).trim();
   await filter(specs[0],previous);await wait(p,identity.getByText(specs[0].identity,{exact:true}));
   await fileIdle(p);assert.equal((await active.innerText()).trim(),activeText);
   assert.deepEqual(await read(draft),receipts[specs[0].identity]);
   const warm=await read(cache);assert.equal(warm.snapshot_id,first.snapshot_id);assert.ok(warm.hit);
   results.push({stage:'active-climate-preserved',active:activeText,cache:warm,status:'PASS'});
   await fs.writeFile(out+'/r235a-continuity.json',JSON.stringify(results,null,2));
   await p.screenshot({path:out+'/r235a-final.png',fullPage:true});
 }catch(e){
   await fs.writeFile(out+'/r235a-continuity.json',JSON.stringify(results,null,2));
   await fs.writeFile(out+'/r235a-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000),popups:await p.getByRole('option').allTextContents()},null,2));
   await p.screenshot({path:out+'/r235a-failure.png',fullPage:true});throw e;
 }finally{await context.close();}
}

async function qualifyComparisonAdmission(p){
 const nav=p.locator('.st-key-_r220_page_Compare_Climates button').filter({visible:true});
 assert.equal(await nav.count(),0,'Comparison visible before climate activation');
 await mode(p,'upload','en');
 const uploader=p.getByTestId('stMainBlockContainer').getByTestId('stFileUploader');
 await wait(p,uploader);
 await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
 await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});await waitForEpwOverview(p,fileIdle);
}
async function comparisonMeasuredBrowser(){
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900},acceptDownloads:true});
 const p=await context.newPage();await performanceCensus.attach(p);const results=[];
 const specs=[
   {slot:'A',country:'AUT',dataset:'GeoSphere Austria',id:'105',station:'geosphere:105',prefix:'r235_at_105',collection:'klima-v2-1y',field:'tl_mittel [°C]',code:'tl_mittel'},
   {slot:'B',country:'DEU',dataset:'DWD',id:'00044',station:'dwd:00044',prefix:'r234d_00044',collection:'cdc-annual-kl',field:'JA_TT [°C]',code:'JA_TT'},
   {slot:'C',country:'CHE',dataset:'MeteoSwiss — SwissMetNet',id:'BER',station:'meteoswiss:smn:BER',prefix:'r233c3_smn_BER',collection:'y',field:'tre200y0 [°C]',code:'tre200y0'}
 ];
 const basket=p.locator('.st-key-_r235c_basket_receipt').filter({visible:true});
 async function read(loc){await wait(p,loc);return JSON.parse((await loc.innerText()).trim());}
 async function pickSlot(slot){
   const widget=p.locator('.st-key-r235c_slot__i18n_en').filter({visible:true});
   const radio=widget.getByText(slot,{exact:true}).filter({visible:true});
   await wait(p,radio);await radio.click();await fileIdle(p);
 }
 async function selectNative(widget,name){
   const opt=p.getByRole('option',{name,exact:true}).filter({visible:true});
   const combo=widget.getByRole('combobox').filter({visible:true});
   for(const action of [
     async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:5000});},
     async()=>{await combo.focus();await combo.press('ArrowDown');},
     async()=>{await combo.click({timeout:5000});}
   ]){if(await opt.count()===1)break;try{await action();await opt.waitFor({state:'visible',timeout:3500});}catch{}}
   assert.equal(await opt.count(),1,'Native selection not uniquely available: '+name);await opt.click();await fileIdle(p);
 }
 try{
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});await fileIdle(p);
   await qualifyComparisonAdmission(p);
   const group=navigationGroup(p,'Explore');
   const page=p.locator('.st-key-_r220_page_Compare_Climates button').filter({visible:true});
   await wait(p,group);if(!await page.isVisible()){await group.click();await fileIdle(p);}
   await wait(p,page);await page.click();await fileIdle(p);
   {
     const measured=p.locator('.st-key-r235c_mode__i18n_en').getByText('Measured climate',{exact:true});await wait(p,measured);await measured.click();await fileIdle(p);
   }
   for(const spec of specs){
     await pickSlot(spec.slot);
     const ns='measured_compare_'+spec.slot;
     await picker(p,ns,'en');
     if(process.env.IGE_R235HF3_BROWSER==='1'){await fileIdle(p);await qualifyDelayedSearchStyle(p,ns,'en');}
     await chooseMeasuredFilter(p,ns+'_countries','en',spec.country);
     await chooseMeasuredFilter(p,ns+'_datasets','en',spec.dataset);
     const identity=p.locator('.st-key-_r235c_station_identity').filter({visible:true});
     let clicked=false;const deadline=Date.now()+120000;
     while(Date.now()<deadline){
       const f=await picker(p,ns,'en');
       if(clicked&&await identity.count()===1&&(await identity.innerText()).trim()===spec.station)break;
       try{
         const input=f.locator('#query');if(await input.inputValue()!==spec.id)await input.fill(spec.id,{timeout:5000});
         await f.locator('main[data-query="'+spec.id+'"]').waitFor({state:'visible',timeout:8000});
         const row=f.locator('#results button[data-kind="station"][data-provider-id="'+spec.id+'"][data-exact="true"]').filter({hasText:spec.dataset});
         await row.waitFor({state:'visible',timeout:8000});assert.equal(await row.count(),1);
         await row.click({timeout:5000});clicked=true;await fileIdle(p);
       }catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
     }
     assert.ok(clicked);assert.equal((await identity.innerText()).trim(),spec.station);
     const prefix='r235c_'+spec.slot+'_'+spec.prefix;
     const fields=p.locator('.st-key-'+prefix+'_'+spec.collection+'_variables__i18n_en').filter({visible:true});
     if(!await fields.isVisible())await selectNative(p.locator('.st-key-'+prefix+'_resolution__i18n_en').filter({visible:true}),'Annual');
     await wait(p,fields);
     await chooseMeasuredFilter(p,prefix+'_'+spec.collection+'_variables','en',spec.field);
     await p.locator('.st-key-'+prefix+'_'+spec.collection+'_load button').click();
     await fileIdle(p);await p.waitForFunction(slot=>{
       const el=document.querySelector('.st-key-_r235c_basket_receipt');
       try{return !!JSON.parse(el.innerText)[slot];}catch{return false;}
     },spec.slot,{timeout:120000});
     const committed=await read(basket);
     assert.equal(committed[spec.slot].station,spec.station);
     assert.deepEqual(committed[spec.slot].fields,[spec.code]);
     results.push({stage:'loaded',slot:spec.slot,basket:committed});
     await fs.writeFile(out+'/r235c-comparison.json',JSON.stringify(results,null,2));
   }
   const result=p.locator('.st-key-_r235c_result_receipt').filter({visible:true});
   const receipt=await read(result);
   assert.deepEqual(receipt.quantity,['dry_bulb_temperature_c','°C','annual']);
   assert.deepEqual(receipt.slots,['A','B','C']);assert.ok(receipt.joint_valid>0);assert.equal(receipt.exact,false);
   await wait(p,p.getByTestId('stPlotlyChart').filter({visible:true}));
   const download=p.locator('.st-key-r235c_download button').filter({visible:true});
   const pending=p.waitForEvent('download',{timeout:120000});await download.click();
   const file=await pending;assert.equal(file.suggestedFilename(),'measured_climate_comparison.csv');
   const saved=out+'/r235c-comparison.csv';await file.saveAs(saved);
   const csv=await fs.readFile(saved,'utf8');
   assert.ok(csv.includes('A__tl_mittel__dry_bulb_temperature_c')&&csv.includes('B__JA_TT__dry_bulb_temperature_c')&&csv.includes('C__tre200y0__dry_bulb_temperature_c'));
   const rows=csv.trimEnd().split(/\r?\n/);assert.equal(rows.length-1,receipt.common_labels);
   const initial=await read(basket);
   await pickSlot('A');
   assert.equal((await p.locator('.st-key-_r235c_station_identity').innerText()).trim(),specs[0].station);
   await assertMeasuredVariable(p,'r235c_A_r235_at_105_klima-v2-1y_variables',specs[0].field);
   assert.deepEqual(await read(basket),initial);
   for(const language of ['de','es','ru','en']){
     await setLocale(p,language);await picker(p,'measured_compare_A',language);await fileIdle(p);
     if(process.env.IGE_R235HF3_BROWSER==='1')await qualifySearchVisual(p,'measured_compare_A',language);
     assert.deepEqual(await read(basket),initial);assert.deepEqual(await read(result),receipt);
   }

   if(process.env.IGE_R235Q_CLOUD_BROWSER==='1'){
     const first=await read(p.locator('.st-key-_r235q_memory_plot').filter({visible:true}));
     const cacheFirst=await read(p.locator('.st-key-_r235q_cache').filter({visible:true}));
     assert.equal(first.protected,true);assert.ok(first.basket_bytes>0&&first.basket_bytes<=48*1024*1024);
     assert.equal(first.memory.limit,1536*1024*1024,'Expected enforced test cgroup limit');
     assert.ok(first.memory.used<first.memory.limit&&first.memory.process_rss>0);
     const persistent=['persistent','bundled'].includes(cacheFirst.source);
     if(process.env.IGE_R236_FINAL_CLOUD==='1')assert.ok(persistent,'Default production R2.36 profile was not activated');
     function validateCache(memory,receipt){
       if(!persistent){
         assert.ok(receipt.retained&&receipt.estimated_bytes<=96*1024*1024);
         assert.equal(memory.caches.length,1);
         assert.equal(memory.caches[0].cache,'r235a_public_measured_catalogue');
         assert.equal(memory.caches[0].estimated_bytes,receipt.estimated_bytes);
         assert.equal(memory.caches[0].builds,receipt.builds);
         assert.equal(memory.caches[0].entries,1);
         return receipt;
       }
       assert.ok(['persistent','bundled'].includes(receipt.source));
       const index=receipt.index_cache;
       assert.ok(index?.retained&&index.entries===1&&index.estimated_bytes>0&&index.estimated_bytes<=16*1024*1024);
       const indexes=memory.caches.filter(c=>c.cache==='r236_public_catalogue_index');
       const details=memory.caches.filter(c=>c.cache==='r236_public_catalogue_details');
       assert.equal(indexes.length,1);assert.equal(details.length,1);
       assert.equal(indexes[0].estimated_bytes,index.estimated_bytes);
       assert.equal(indexes[0].builds,index.builds);
       assert.equal(indexes[0].entries,1);
       assert.ok(details[0].entries>=1&&details[0].entries<=3&&details[0].estimated_bytes<=80*1024*1024);
       assert.ok(memory.caches.reduce((s,c)=>s+c.estimated_bytes,0)<=96*1024*1024);
       return index;
     }
     const indexFirst=validateCache(first,cacheFirst);
     const isolated=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900}});
     try{
       const p2=await isolated.newPage();await p2.goto(root);await locale(p2,'en');
       await qualifyComparisonAdmission(p2);
       const group=navigationGroup(p2,'Explore');
       const page=p2.locator('.st-key-_r220_page_Compare_Climates button');
       await wait(p2,group);if(!await page.isVisible()){await group.click();await fileIdle(p2);}
       await wait(p2,page);await page.click();await fileIdle(p2);
       {
         const measured=p2.locator('.st-key-r235c_mode__i18n_en').getByText('Measured climate',{exact:true});await wait(p2,measured);await measured.click();await fileIdle(p2);
       }
       const b2=p2.locator('.st-key-_r235c_basket_receipt');await wait(p2,b2);
       assert.deepEqual(JSON.parse((await b2.innerText()).trim()),{},'Comparison basket leaked across sessions');
       const m2=p2.locator('.st-key-_r235q_memory_basket');await wait(p2,m2);
       const second=JSON.parse((await m2.innerText()).trim());
       const c2=p2.locator('.st-key-_r235q_cache');await wait(p2,c2);
       const cacheSecond=JSON.parse((await c2.innerText()).trim());
       assert.equal(cacheSecond.snapshot_id,cacheFirst.snapshot_id);
       const indexSecond=validateCache(second,cacheSecond);
       assert.ok(indexSecond.hit);assert.equal(indexSecond.builds,indexFirst.builds);
       assert.equal(second.memory.limit,first.memory.limit);
       assert.ok(second.memory.used<second.memory.limit);
       assert.equal(indexSecond.estimated_bytes,indexFirst.estimated_bytes);
       assert.deepEqual(await read(basket),initial);
       await fs.writeFile(out+'/r235q-cloud.json',JSON.stringify({first,second,cacheFirst,cacheSecond,sessionIsolation:true},null,2));
     }finally{await isolated.close();}
   }
   results.push({stage:'comparison',receipt,slotRestored:true,locales:['en','de','es','ru'],exportRows:rows.length-1,status:'PASS'});
   if(process.env.IGE_R244E_BROWSER==='1'){
     // The same workspace already contains three native sources. Add the
     // active EPW without changing the historical entries or active climate.
     const add=p.getByRole('button',{name:cats.en['compare.add_active'],exact:true}).filter({visible:true});
     await wait(p,add);await add.click();await fileIdle(p);
     const mixed=await read(p.locator('.st-key-_r244e_mixed_receipt').filter({visible:true}));
     assert.equal(mixed.source_count,4);
     assert.equal(mixed.alignment,'none');assert.equal(mixed.physical_equivalence,false);
     assert.deepEqual(mixed.quantity,['dry_bulb_temperature_c','°C','annual']);
     assert.equal(Object.keys(mixed.rows).filter(k=>k.startsWith('EPW:')).length,1);
     assert.deepEqual(await read(basket),initial);
     const d=p.locator('.st-key-r244e_download button').filter({visible:true});
     await wait(p,d);const [download]=await Promise.all([p.waitForEvent('download',{timeout:120000}),d.click()]);
     assert.equal(download.suggestedFilename(),'mixed_climate_comparison.csv');
     await download.saveAs(out+'/r244e-mixed-comparison.csv');
     const mixcsv=await fs.readFile(out+'/r244e-mixed-comparison.csv','utf8');
     assert.ok(mixcsv.includes('epw_typical_local_label')&&mixcsv.includes('historical_reference_label'));
     results.push({stage:'mixed-comparison',mixed,export:true,status:'PASS'});
   }
   await fs.writeFile(out+'/r235c-comparison.json',JSON.stringify(results,null,2));
   await p.screenshot({path:out+'/r235c-comparison.png',fullPage:true});
 }catch(e){
   await fs.writeFile(out+'/r235c-comparison.json',JSON.stringify(results,null,2));
   await fs.writeFile(out+'/r235c-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000),popups:await p.getByRole('option').allTextContents()},null,2));
   await p.screenshot({path:out+'/r235c-failure.png',fullPage:true});throw e;
 }finally{await context.close();}
}

async function epwReleaseBrowser(){
 const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900}});
 const p=await context.newPage();await performanceCensus.attach(p);const evidence=[];
 async function checkpoint(stage,extra={}){
   evidence.push({stage,...extra});
   await fs.writeFile(out+'/r235q-epw-hf1.json',JSON.stringify(evidence,null,2));
 }
 try{
   await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});await mode(p,'find','en');
   await choose(p,'onebuilding','en','Wien',2761369);await checkUnified(p,'en','onebuilding',2761369);
   const selected=await chooseFileVariant(p,'onebuilding','station_climate_choice_file','en');
   await rememberFile(p,'onebuilding','station_climate_choice_file',selected);
   await assertFile(p,'station_climate_choice_file','en',selected);
   const download=p.locator('.st-key-onebuilding_download_epw button').filter({visible:true});
   const overview=p.locator('.st-key-_r219_nav_Overview_button button').filter({visible:true});
   const source=p.locator('.st-key-_r219_nav_Climate_source_button button').filter({visible:true});
   assert.equal(await overview.count(),0,'Unexpected active dataset before explicit EPW activation');
   await wait(p,download);await download.scrollIntoViewIfNeeded();
   await fileIdle(p);
   await checkpoint('before-download',{selected});
   // Retry only a positively identified transient connection/read timeout,
   // once, through the same actual UI and exact selected provider archive.
   // Require a fresh acquisition sequence, never a stale success or error.
   let outcome=null,previousSequence=-1;
   for(let attempt=1;attempt<=2;attempt++){
     await wait(p,download);await fileIdle(p);
     await assertFile(p,'station_climate_choice_file','en',selected);
     await download.click({timeout:90000});
     await checkpoint('download-clicked',{attempt});
     const acquisition=await p.waitForFunction(({previousSequence})=>{
       const els=[...document.querySelectorAll('.st-key-_r244f_hf3_epw_acquisition')].filter(e=>e.getClientRects().length);
       for(const el of els){
         try{const r=JSON.parse(el.innerText);
           if(['success','error'].includes(r.status)&&Number.isInteger(r.request_sequence)&&r.request_sequence>previousSequence)return r;
         }catch{}
       }
       return false;
     },{previousSequence},{timeout:300000});
     outcome=await acquisition.jsonValue();await acquisition.dispose();
     await checkpoint('download-outcome',{attempt,outcome});
     assert.equal(outcome.station,selected.id,'Acquisition changed selected station');
     previousSequence=outcome.request_sequence;
     if(outcome.status==='success'||!performanceCensus.retryableEpwAcquisition(outcome)||attempt===2)break;
     console.log('R246B EPW TRANSIENT RETRY '+JSON.stringify({attempt,outcome}));
     await fileIdle(p);
   }
   assert.equal(outcome.status,'success','EPW acquisition failed: '+JSON.stringify(outcome));
   assert.equal(outcome.station,selected.id);
   await returnToSourceAfterEpw(p,fileIdle);
   await checkpoint('active-navigation-committed');
   const expected=cats.en['source.current'].replace('{name}',selected.id+'.epw');
   const active=p.getByText(expected,{exact:true}).filter({visible:true});
   await wait(p,active);
   const name=(await active.innerText()).trim();
   const details=p.getByText(cats.en['source.details'],{exact:true}).filter({visible:true});
   const provenance=p.getByText('station_id='+selected.id,{exact:false}).filter({visible:true}).first();
   if(!await provenance.isVisible()){await wait(p,details);await details.click();}
   await wait(p,provenance);
   const sourceText=(await provenance.innerText()).trim();
   // Source details describe the retrieved archive, not the extracted filename.
   // The exact active EPW filename is independently asserted by the alert above.
   const fields=Object.fromEntries(sourceText.split(' | ').slice(1).map(s=>{
     const i=s.indexOf('=');assert.ok(i>0,'Malformed source provenance: '+s);
     return [s.slice(0,i),s.slice(i+1)];
   }));
   assert.equal(name,expected,'Wrong activated EPW filename');
   assert.equal(fields.station_id,selected.id,'Wrong activated station/dataset identity');
   assert.equal(fields.requested,selected.url,'Activated requested URL mismatch');
   const retrieved=new URL(fields.retrieved);
   assert.equal(retrieved.protocol,'https:');
   assert.equal(retrieved.hostname,'climate.onebuilding.org');
   assert.equal(decodeURIComponent(retrieved.pathname.split('/').at(-1)),selected.id+'.zip','Wrong retrieved archive');
   assert.equal(fields.archive,selected.id+'.zip','Wrong source archive identity');
   await checkpoint('active-epw-provenance',{name,sourceText,fields});
   await p.screenshot({path:out+'/r235q-epw-activated.png',fullPage:true});
   const group=navigationGroup(p,'Explore');
   const page=p.locator('.st-key-_r220_page_Compare_Climates button').filter({visible:true});
   await wait(p,group);if(!await page.isVisible()){await group.click();await fileIdle(p);}
   await wait(p,page);await page.click();await fileIdle(p);
   const modeWidget=p.locator('.st-key-r235c_mode__i18n_en').filter({visible:true});
   await wait(p,modeWidget);
   const manage=p.getByRole('tab',{name:cats.en['compare.manage'],exact:true}).filter({visible:true});
   await wait(p,manage);
   await checkpoint('legacy-comparison-manager');
   const measured=modeWidget.getByText('Measured climate',{exact:true});await wait(p,measured);await measured.click();await fileIdle(p);
   await picker(p,'measured_compare_A','en');
   await wait(p,p.locator('.st-key-_r235c_basket_receipt'));
   await checkpoint('measured-comparison-manager');
   const typical=modeWidget.getByText('EPW / typical year',{exact:true});
   await wait(p,typical);await typical.click();await fileIdle(p);
   await wait(p,manage);
   await checkpoint('legacy-comparison-restored');
   await source.click();await fileIdle(p);await wait(p,active);
   assert.equal((await active.innerText()).trim(),name);
   await assertFile(p,'station_climate_choice_file','en',selected);
   if(!await provenance.isVisible()){await wait(p,details);await details.click();}
   await wait(p,provenance);
   assert.equal((await provenance.innerText()).trim(),sourceText);
   await checkpoint('active-epw-preserved',{name,sourceText,status:'PASS'});
   await fs.writeFile(out+'/r235q-epw.json',JSON.stringify({name,selected,sourceText,epwComparison:true,measuredComparison:true,activePreserved:true},null,2));
   await p.screenshot({path:out+'/r235q-epw.png',fullPage:true});
 }catch(e){
   await fs.writeFile(out+'/r235q-epw-failure.json',JSON.stringify({error:String(e),evidence,
     body:(await p.locator('body').innerText()).slice(0,30000),
     alerts:await p.getByTestId('stAlert').allTextContents(),
     buttons:await p.getByRole('button').allTextContents()},null,2));
   await p.screenshot({path:out+'/r235q-epw-failure.png',fullPage:true});throw e;
 }finally{await context.close();}
}

async function websiteCensusBrowser(){
 const width=Number(process.env.IGE_R246A_WIDTH||1280);
 const ctx=await browser.newContext({locale:'en-US',viewport:{width,height:900},hasTouch:width<600,acceptDownloads:true});
 const p=await ctx.newPage();await performanceCensus.attach(p);
 const completed=[];
 const groups={
   Climate:['Temperature','Humidity and Psychrometrics','Solar and Radiation','Wind and Ventilation','Sky and Daylight','Precipitation and Snow'],
   Explore:['Time Series and Overlay','Climate Anomalies','Compare Climates','Data Quality'],
   Design:['Natural Ventilation','Shading analysis','HVAC and Passive Design','Outdoor Thermal Comfort']
 };
 const pages=[['Overview',null],...Object.entries(groups).flatMap(([g,ps])=>ps.map(page=>[page,g])),['Report',null]];
 let failure=null;
 try{
   await performanceCensus.track(p,'startup.full',async()=>{await p.goto(root);await locale(p,'en');await performanceCensus.ready(p,null);},{boundary:'navigation to completed script and ready shell'});
   await mode(p,'upload','en');
   const uploader=p.getByTestId('stMainBlockContainer').getByTestId('stFileUploader');
   await wait(p,uploader);
   await performanceCensus.track(p,'source.epw.upload',async()=>{
     await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
     await wait(p,p.locator('.st-key-_r223_analyze_epw button'));
   },{boundary:'local file selection to analyze button'});
   let previous=await performanceCensus.receipt(p);
   await performanceCensus.track(p,'source.epw.activate',async()=>{
     await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});
     previous=await performanceCensus.ready(p,previous.run,'Overview',{sourceKind:'epw'});
   },{boundary:'click to committed active EPW Overview'});
   completed.push('Overview');
   // The default Dataset tab contains only tables. Independently qualify
   // the actual chart-bearing Monthly summary tab, without assuming a rerun.
   const monthlyTab=p.getByRole('tab',{name:'Monthly summary',exact:true});
   const datasetTab=p.getByRole('tab',{name:'Dataset',exact:true});
   await wait(p,monthlyTab);
   await performanceCensus.track(p,'navigation.tab',async()=>{
     await monthlyTab.click({timeout:30000});
     await performanceCensus.ready(p,null,'Overview',{sourceKind:'epw',tab:'Monthly summary',expectedRun:previous.run,requireChart:true});
   },{detail:'Overview:Monthly summary',boundary:'client tab click to visible current-run chart'});
   await performanceCensus.track(p,'navigation.tab',async()=>{
     await datasetTab.click({timeout:30000});
     await performanceCensus.ready(p,null,'Overview',{sourceKind:'epw',tab:'Dataset',expectedRun:previous.run});
   },{detail:'Overview:Dataset',boundary:'client tab click to visible active table'});
   const navigationMode=({0:'legacy',1:'fragment',2:'client'})[process.env.IGE_R246B_NAVIGATION_FRAGMENT||'0'];
   const incremental=navigationMode!=='legacy';
   const client=navigationMode==='client';
   // Verify the actual production component JS, not a Playwright-injected
   // substitute. Make a missing installation distinguishable from latency.
   const fastToggleState=()=>p.evaluate(()=>{
     const s=document[Symbol.for('ige.r246b.navHeightFinish.v3')];
     return s?{...s}:null;
   });
   if(client){
     await p.waitForFunction(()=>document[Symbol.for('ige.r246b.navHeightFinish.v3')]?.installed===true,
       {},{timeout:10000}).catch(async e=>{
       const diagnostic=await p.evaluate(()=>{
         const host=document.querySelector('.st-key-_r246b_fast_toggle_script');
         return {carrier:!!host,marker:!!host?.querySelector('[data-ige-nav-fast-toggle]'),
           component:!!host?.querySelector('.stBidiComponent'),
           frontendState:document[Symbol.for('ige.r246b.navHeightFinish.v3')]??null,
           actualGroupKeys:[...document.querySelectorAll('[class*="st-key-_r219_group_"]')].map(e=>e.className)};
       });
       throw Error('Navigation fast-toggle installation failed: '+JSON.stringify(diagnostic),{cause:e});
     });
     console.log('R246B FAST TOGGLE INSTALLED '+JSON.stringify(await fastToggleState()));
   }
   const navReceipt=p.locator('.st-key-_r246b_navigation_receipt').filter({visible:true});
   const navState=async()=>{await wait(p,navReceipt);return JSON.parse((await navReceipt.innerText()).trim());};
   async function navCommit(prior,expectedOpen,page,group=null){
     const result=await p.waitForFunction(({prior,expectedOpen,page,group,incremental})=>{
       const els=[...document.querySelectorAll('.st-key-_r246b_navigation_receipt')].filter(e=>e.getClientRects().length);
       if(els.length!==1)return false;
       let r;try{r=JSON.parse(els[0].innerText);}catch{return false;}
       if(r.revision<=prior.revision||r.page!==page||r.incremental!==incremental)return false;
       if(group!==null&&r.open_groups.includes(group)!==expectedOpen)return false;
       if([...document.querySelectorAll('[data-testid="stStatusWidget"]')].some(e=>e.getClientRects().length))return false;
       return r;
     },{prior,expectedOpen,page,group,incremental},{timeout:30000});
     const receipt=await result.jsonValue();await result.dispose();
     await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
     return receipt;
   }
   async function toggleNav(g,open){
     await ensureSidebarOpen(p);
     const group=navigationGroup(p,g);
     await wait(p,group);
     const prior=await navState(),before=await performanceCensus.receipt(p);
     assert.notEqual(await groupExpanded(p,g),open,'Toggle must change the actual group state');
     const fastBefore=client?await fastToggleState():null;
     await performanceCensus.track(p,'navigation.group',async()=>{
       const transport=performanceCensus.transportSnapshot(p);
       const clicked=performance.now();
       await group.click({timeout:30000});
       let result,fragmentTiming=null;
       if(client){
         const details=p.locator('.st-key-_r219_group_'+g+' details');
         await p.waitForFunction(({g,open})=>{
           const d=document.querySelector('.st-key-_r219_group_'+g+' details');
           return d&&d.open===open;
         },{g,open},{timeout:30000});
         await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
         assert.equal(await groupExpanded(p,g),open);
         result=await navState();
         assert.equal(result.mode,'client');
         assert.equal(result.revision,prior.revision,'Client toggle reexecuted navigation tree');
         assert.equal(result.app_runs,prior.app_runs,'Client toggle reexecuted application');
         assert.equal((await performanceCensus.receipt(p)).run,before.run);
         const end=performanceCensus.transportSnapshot(p);
         assert.equal(end.wsOut,transport.wsOut,'Client toggle sent WebSocket payload');
         assert.equal(end.wsIn,transport.wsIn,'Client toggle received WebSocket payload');
       }else{
         result=await navCommit(prior,open,prior.page,g);
       }
       if(navigationMode==='fragment'){
         const timing=p.locator('.st-key-_r246b_fragment_timing').filter({visible:true});
         await wait(p,timing);
         fragmentTiming=JSON.parse(await timing.innerText()).last;
       }
       if(incremental){
         assert.equal(result.app_runs,prior.app_runs,'Local group toggle reexecuted app.main');
         assert.equal((await performanceCensus.receipt(p)).run,before.run,'Local group toggle replaced scientific receipt');
       }else{
         assert.ok(result.app_runs>prior.app_runs,'Legacy group did not execute app.main');
         await performanceCensus.ready(p,before.run,prior.page,{sourceKind:'epw'});
       }
       const first=groups[g][0];
       const child=p.locator('.st-key-_r220_page_'+first.replaceAll(' ','_')+' button').filter({visible:true});
       assert.equal(await child.isVisible(),open,'Rendered child visibility disagrees with group state');
       console.log('R246B NAVIGATION '+JSON.stringify({kind:'group',group:g,open,incremental,mode:navigationMode,app_runs_delta:result.app_runs-prior.app_runs,revision_delta:result.revision-prior.revision,fragmentTiming,click_to_check_ms:performance.now()-clicked}));
     },{detail:g+':'+(open?'open':'close'),boundary:'native click to committed navigation tree'});
     if(client){
       const after=await fastToggleState();
       console.log('R246B FAST TOGGLE '+JSON.stringify({group:g,open,before:fastBefore,after}));
       assert.ok(after&&after.clicks>fastBefore.clicks,'Production handler did not observe the native click');
       assert.equal(after.errors,fastBefore.errors,'Native height animation finish failed');
       if(!open)assert.ok(after.finished>fastBefore.finished,'Native collapse animation was not accelerated');
     }
   }
   // Matched legacy/incremental experiments, five repetitions per direction.
   for(const g of Object.keys(groups)){
     for(let i=0;i<5;i++){
       const prior=await navState();
       if(await groupExpanded(p,g))await toggleNav(g,false);
       await toggleNav(g,true);await toggleNav(g,false);
     }
   }
   async function clientExpansionSnapshot(){
     return Object.fromEntries(await Promise.all(Object.keys(groups).map(async g=>[g,await groupExpanded(p,g)])));
   }
   async function assertClientExpansion(expected,stage){
     if(!client)return;
     const actual=await clientExpansionSnapshot();
     assert.deepEqual(actual,expected,'Client expansion state lost: '+stage);
     console.log('R246B PERSISTENCE '+JSON.stringify({stage,expected,actual,status:'PASS'}));
   }
   async function nav(page,g){
     await ensureSidebarOpen(p);
     const key=g?'_r220_page_'+page.replaceAll(' ','_'):'_r219_nav_'+page.replaceAll(' ','_')+'_button';
     const button=p.locator('.st-key-'+key+' button').filter({visible:true});
     if(!await button.isVisible()&&g){
       await toggleNav(g,true);
     }
     await wait(p,button);
     const prior=await performanceCensus.receipt(p);
     const navBefore=await navState();
     const expansionBefore=client?await clientExpansionSnapshot():null;
     await performanceCensus.track(p,'navigation.page',async()=>{
       await button.click({timeout:90000});
       previous=await performanceCensus.ready(p,prior.run,page,{sourceKind:'epw'});
       const after=await navState();
       assert.equal(after.page,page);
       assert.equal(after.app_runs-navBefore.app_runs,1,'Page change must execute exactly one app.main');
       const escalations=after.escalations-navBefore.escalations;
       assert.equal(escalations,navigationMode==='fragment'?1:0,'Unexpected fragment escalation');
       console.log('R246B ROUTE '+JSON.stringify({mode:navigationMode,page,app_runs_delta:after.app_runs-navBefore.app_runs,
         escalations,fragment_invocations_delta:after.fragment_invocations-navBefore.fragment_invocations}));
     },{detail:page,boundary:'click to matching script receipt and visible charts'});
     if(client)await assertClientExpansion(expansionBefore,'page:'+page);
     completed.push(page);
   }
   for(let pass=0;pass<2;pass++){
     for(const [page,g] of pages){
       if(previous.page===page)continue;
       await nav(page,g);
     }
   }
   for(let pass=0;pass<4;pass++){await nav('Temperature','Climate');await nav('Overview',null);}
   await nav('Temperature','Climate');
   // Collapsing the active group must retain the actual page/figure and
   // reopening must restore the active native button. Reselect is local.
   await toggleNav('Climate',false);
   await toggleNav('Climate',true);
   if(incremental){
     const selected=p.locator('.st-key-_r220_page_Temperature button').filter({visible:true});
     const prior=await navState(),before=await performanceCensus.receipt(p);
     await performanceCensus.track(p,'navigation.reselect',async()=>{
       let after;
       if(client){
         const row=p.locator('.st-key-_r246b_active_row_receipt').filter({visible:true});
         await wait(p,row);
         const first=JSON.parse(await row.innerText());
         await selected.click({timeout:30000});
         await p.waitForFunction(first=>{
           const nodes=[...document.querySelectorAll('.st-key-_r246b_active_row_receipt')].filter(e=>e.getClientRects().length);
           if(nodes.length!==1)return false;
           try{return JSON.parse(nodes[0].innerText).fragment_invocations>first.fragment_invocations;}catch{return false;}
         },first,{timeout:30000});
         after=JSON.parse(await row.innerText());
       }else{
         await selected.click({timeout:30000});
         after=await navCommit(prior,true,'Temperature','Climate');
       }
       assert.equal(after.app_runs,prior.app_runs,'Same page reselect reexecuted app.main');
       assert.equal((await performanceCensus.receipt(p)).run,before.run);
       console.log('R246B NAVIGATION '+JSON.stringify({kind:'reselect',incremental,mode:navigationMode,app_runs_delta:after.app_runs-prior.app_runs}));
     },{detail:'Temperature',boundary:'same-page click to committed local tree'});
   }
   if(width>=600){
     const expansionBefore=client?await clientExpansionSnapshot():null;
     await canonicalExport(p,'Chart data · CSV');
     if(client)await assertClientExpansion(expansionBefore,'export:chart');
     await canonicalExport(p,'Filtered data · CSV');
     if(client)await assertClientExpansion(expansionBefore,'export:filtered');
   }
   if(width>=600||client){
     const expansionBefore=client?await clientExpansionSnapshot():null;
     await setLocale(p,'de');
     if(client)await assertClientExpansion(expansionBefore,'locale:de');
     await setLocale(p,'en');
     if(client)await assertClientExpansion(expansionBefore,'locale:en');
   }
   assert.ok(pages.every(([page])=>completed.includes(page)),'EPW page coverage incomplete');
 }catch(e){
   failure=String(e).slice(0,2000);
   await p.screenshot({path:out+'/r246a-navigation-failure.png',fullPage:true}).catch(()=>{});
   throw e;
 }finally{
   const expected=pages.map(([page])=>page);
   const missing=expected.filter(page=>!completed.includes(page));
   await fs.mkdir('artifacts/r246a',{recursive:true});
   await fs.writeFile('artifacts/r246a/navigation-coverage.json',JSON.stringify({width,navigation_mode:process.env.IGE_R246B_NAVIGATION_FRAGMENT||'0',completed,expected,missing,status:failure||missing.length?'FAIL':'PASS',failure},null,2));
   await performanceCensus.save();await ctx.close();
 }
}
if(performanceCensus.active){
 const wrap=(fn,name,detail)=>async(p,...args)=>performanceCensus.track(p,name,()=>fn(p,...args),{detail:detail?detail(args):null});
 setLocale=wrap(setLocale,'presentation.locale',a=>a[0]);
 choose=wrap(choose,'catalogue.geographic_commit',a=>a[0]);
 verifyDraftIsolation=wrap(verifyDraftIsolation,'catalogue.search_isolation',a=>a[0]);
 measureStartup=wrap(measureStartup,'catalogue.activation',a=>a.join(':'));
 chooseMeasuredFilter=wrap(chooseMeasuredFilter,'measured.selection',a=>String(a[0]).endsWith('_variables')?'variable':String(a[0]).includes('countries')?'country':String(a[0]).includes('datasets')?'dataset':'other');
 chooseMeasuredVariable=wrap(chooseMeasuredVariable,'measured.variable');
 qualifyOptionalQC=wrap(qualifyOptionalQC,'measured.qc');
 selectExplorerOption=wrap(selectExplorerOption,'analysis.control_commit',a=>a[1]);
 canonicalExport=wrap(canonicalExport,'export.canonical_csv',a=>a[0]);
 qualifyPhysicalDomain=wrap(qualifyPhysicalDomain,'analysis.native_domain',a=>a[0]);
}
try{
 if(navigationCensusOnly){await websiteCensusBrowser();}
 else if(benchmarkOnly){await runIndependentStartupBenchmark(r235Country);}
 else if(epwReleaseOnly){await epwReleaseBrowser();}
 else if(compareOnly){await comparisonMeasuredBrowser();}
 else if(continuityOnly){await continuityBrowser();}
 else if(r235Country==='CHE'||swissOnly){await swissBrowser();if(process.env.IGE_R236_BROWSER==='1')assertStartupQualification('CHE');}
 else if(r235Country){await integratedBrowser(r235Country);if(process.env.IGE_R236_BROWSER==='1')assertStartupQualification(r235Country);}
 else {
 for(const width of [390,1280]){
  const context=await browser.newContext({locale:'de-AT',viewport:{width,height:900},hasTouch:width<600});
  const p=await context.newPage();await performanceCensus.attach(p);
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
     await wait(p,p.getByRole('heading',{name:cats.en['source.measured_heading'],exact:true}));
     const measuredPicker=await picker(p,'geosphere','en');
     await measuredPicker.locator('main[data-ready="true"]').waitFor({state:'visible',timeout:60000});
     await wait(p,p.locator('.st-key-_r233_measured_countries__i18n_en [role="combobox"]'));
     await wait(p,p.locator('.st-key-_r233_measured_datasets__i18n_en [role="combobox"]'));
     const admission=p.locator('.st-key-_r233_measured_admission');
     await wait(p,admission);
     const admitted=(await admission.innerText()).match(/([\d,]+) of ([\d,]+)/);
     assert.ok(admitted&&admitted[1]===admitted[2],'Measured catalogue not initially unrestricted');
     const geosphereBefore=await verifyDraftIsolation(p,'geosphere',['Wi','Wie','Wien']);
     await choose(p,'geosphere','en','Wien',2761369);
     await checkUnified(p,'en','geosphere',2761369);
     await recordCommitCost(p,'geosphere',geosphereBefore);
     await verifyWorldMap(p,'geosphere',48.2085,16.3721);
     await verifyMapReset(p,'geosphere');
     const beforeFilter=await admission.innerText();
     const beforeMap=await liveMap(p,data=>data.count>100&&data.highlights.length===1);
     const expectedStation=beforeMap.highlights[0];
     // Exercise both the unrestricted provider list and the country-dependent
     // singleton after an explicit reset. Popup closure is independent of order.
     const filters=[['_r233_measured_datasets','GeoSphere Austria'],['_r233_measured_countries','AUT']];
     let filteredCount=beforeMap.count,filteredCaption=beforeFilter;
     for(const [key,value] of filters){
       // A multiselect may have exactly one option, unlike an EPW variant
       // dropdown. Open the actual visible native control before selecting.
       await chooseMeasuredFilter(p,key,'en',value);
       await closeNativePopup(p);
       await fileIdle(p);
       const widget=fileWidget(p,key,'en');
       await wait(p,widget.getByText(value,{exact:true}));
       await widgetContract(p,key,'en','selected');
       const counts=(await admission.innerText()).match(/([\d,]+) of ([\d,]+)/);
       assert.ok(counts,'Missing measured catalogue count');
       const n=Number(counts[1].replaceAll(',','')),total=Number(counts[2].replaceAll(',',''));
       assert.equal(total,Number(admitted[2].replaceAll(',','')),'Full catalogue changed during filtering');
       assert.ok(n>0&&n<=filteredCount,'Provider/country filter expanded the admitted set');
       if(key==='_r233_measured_datasets'&&beforeMap.count===total)assert.ok(n<total,'GeoSphere filter did not reduce the multi-provider catalogue');
       if(key==='_r233_measured_countries')assert.equal(n,filteredCount,'AUT filter changed the already admitted GeoSphere subset');
       filteredCount=n;filteredCaption=await admission.innerText();
       const selected=await liveMap(p,data=>data.count===n&&data.highlights.length===1);
       assert.ok(Math.abs(selected.highlights[0].lat-expectedStation.lat)<.0002&&
         Math.abs(selected.highlights[0].lon-expectedStation.lon)<.0002,'Measured filter changed selected station');
       await verifyHighlight(p,'geosphere',expectedStation);
     }
     // Exercise the country-constrained one-option provider widget as well.
     await removeNativeMultiselect(p,'_r233_measured_datasets','en','GeoSphere Austria');
     await fileIdle(p);
     await liveMap(p,data=>data.count===filteredCount&&data.highlights.length===1);
     const singleton=await chooseMeasuredFilter(p,'_r233_measured_datasets','en','GeoSphere Austria');
     assert.ok(singleton.available?.includes('GeoSphere Austria'),'Single provider option not exercised');
     assert.ok(singleton.available.filter(value=>value.trim()!=='Select all').length===1,'Country-dependent provider list is not a singleton');
     assert.equal(await admission.innerText(),filteredCaption);
     await verifyHighlight(p,'geosphere',expectedStation);
     // The canonical filters must survive localized widget recreation.
     for(const language of ['de','en']){
       await setLocale(p,language);
       await picker(p,'geosphere',language);
       await fileIdle(p);
       for(const [key,value] of filters){
         await wait(p,fileWidget(p,key,language).getByText(value,{exact:true}));
         await widgetContract(p,key,language,'locale-persistence');
       }
       await verifyHighlight(p,'geosphere',expectedStation);
     }
     assert.equal(await admission.innerText(),filteredCaption,'Locale change altered admitted station count');
     await liveMap(p,data=>data.count===filteredCount&&data.highlights.length===1);
     console.log('R233A HF1 MEASURED FILTERS',JSON.stringify({filters,stationCount:filteredCount,unfilteredStationCount:beforeMap.count,
       selection:{lat:expectedStation.lat,lon:expectedStation.lon},locales:['en','de','en'],status:'PASS'}));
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
   await p.reload();await locale(p,'de');await picker(p,'onebuilding','de');await fileIdle(p);
   await evidence(p,'reload-auto',width);
   if(width===1280){
     await setLocale(p,'en');
     // Confirm localized source route after the automatic-language reload;
     // don't dispatch a redundant radio event into the changing component.
     await mode(p,'find','en');
     await picker(p,'onebuilding','en');
     await choose(p,'onebuilding','en','Wien',2761369);
     const selected=await chooseFileVariant(p,'onebuilding','station_climate_choice_file','en');
     await rememberFile(p,'onebuilding','station_climate_choice_file',selected);
     // Explicitly verify the actual provider download and activated provenance.
     await fileIdle(p);
     await p.locator('.st-key-onebuilding_download_epw button').click({timeout:90000});
     // Activation owns the initial Overview navigation. Do not send a source
     // navigation event while that transaction is still publishing its state.
     await returnToSourceAfterEpw(p,fileIdle);
     const expected=cats.en['source.current'].replace('{name}',selected.id+'.epw');
     const active=p.getByText(expected,{exact:true}).filter({visible:true});
     await wait(p,active);
     const details=p.getByText(cats.en['source.details'],{exact:true}).filter({visible:true});
     const provenance=p.getByText('station_id='+selected.id,{exact:false}).filter({visible:true}).first();
     if(!await provenance.isVisible()){await wait(p,details);await details.click();}
     await provenance.waitFor({timeout:120000});
     const sourceText=(await provenance.innerText()).trim();
     const fields=Object.fromEntries(sourceText.split(' | ').slice(1).map(s=>{
       const i=s.indexOf('=');assert.ok(i>0,'Malformed source provenance: '+s);
       return [s.slice(0,i),s.slice(i+1)];
     }));
     assert.equal((await active.innerText()).trim(),expected);
     assert.equal(fields.station_id,selected.id);
     assert.equal(fields.requested,selected.url,'Activated requested URL mismatch');
     const retrieved=new URL(fields.retrieved);
     assert.equal(retrieved.protocol,'https:');
     assert.equal(retrieved.hostname,'climate.onebuilding.org');
     assert.equal(decodeURIComponent(retrieved.pathname.split('/').at(-1)),selected.id+'.zip');
     assert.equal(fields.archive,selected.id+'.zip');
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
 const p=await context.newPage();await performanceCensus.attach(p);
 try{
  await performanceCensus.track(p,'startup.entry',async()=>{await p.goto(root);await locale(p,'en');},{boundary:'navigation to language control'});
  await mode(p,'upload','en');
  const uploader=p.getByTestId('stMainBlockContainer').getByTestId('stFileUploader');
  await wait(p,uploader);
  await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
  await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});
  await returnToSourceAfterEpw(p,fileIdle);
  const uploadedName='at_graz2021_point_original_output_20261102.epw';
  await wait(p,p.getByText(cats.en['source.current'].replace('{name}',uploadedName),{exact:true}).filter({visible:true}));
  await mode(p,'find','en');await fileIdle(p);
  await choose(p,'onebuilding','en','Wien',2761369);
  await checkUnified(p,'en','onebuilding',2761369);
  const originalFindFile=(await fileReceipt(p,'station_climate_choice_file').innerText()).trim();
  const originalActive=(await p.getByTestId('stAlert').filter({hasText:'Current climate:'}).innerText()).trim();
  const group=navigationGroup(p,'Explore');
  await wait(p,group);
  if(!await p.locator('.st-key-_r220_page_Compare_Climates button').isVisible())await group.click();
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
  const comparisonBefore=await verifyDraftIsolation(p,'comparison',['Gr','Gra','Graz']);
  await choose(p,'comparison','en','Graz',2778067);
  await checkUnified(p,'en','comparison',2778067);
  await recordCommitCost(p,'comparison',comparisonBefore);
  await verifyWorldMap(p,'comparison',47.0673,15.442);
  await verifyMapReset(p,'comparison');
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
  await p.locator('.st-key-_r219_nav_Climate_source_button button').filter({visible:true}).click({timeout:30000});
  await fileIdle(p);
  await checkUnified(p,'en','onebuilding',2761369);
  assert.equal((await fileReceipt(p,'station_climate_choice_file').innerText()).trim(),originalFindFile,'Comparison changed Find climate file selection');
  assert.equal((await p.getByTestId('stAlert').filter({hasText:'Current climate:'}).innerText()).trim(),originalActive,'Comparison replaced the active climate');
  rowsEvidence.push({namespace:'comparison',phase:'independent-selection-and-active-climate',status:'PASS'});
  await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
 }catch(e){await p.screenshot({path:out+'/comparison-failure.png',fullPage:true});await fs.writeFile(out+'/comparison-failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000)},null,2));throw e;}
 finally{await context.close();}
}
}finally{
 await fs.writeFile(out+'/full-app.json',JSON.stringify(rows,null,2));
 await fs.writeFile(out+'/map-selection.json',JSON.stringify(rowsEvidence,null,2));
 await performanceCensus.save();
 await browser.close();
}
