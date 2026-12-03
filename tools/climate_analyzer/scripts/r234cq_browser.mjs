// R2.34C-Q: actual app calendar resource transitions, shared map and locale.
// Map, idle, picker and locale helpers copied verbatim from r229_browser.mjs.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/r234cq-browser';
await fs.mkdir(out,{recursive:true});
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
           highlights,clusterStamp:L.stamp(cluster),animating:!!map._animatingZoom||!!map._panAnim?._inProgress};
       });
       if(data&&data.count>7&&!data.animating&&(!expected||expected(data)))return {f,...data};
     }catch{}
   }
   await p.waitForTimeout(300);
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


const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const context=await browser.newContext({locale:'en-US',viewport:{width:1280,height:900}});
const p=await context.newPage();
const evidence=[];
const selector=()=>p.locator('.st-key-geosphere_resource_id,[class*="st-key-geosphere_resource_id__i18n_"]').filter({has:p.locator('[role="combobox"]')}).filter({visible:true});
const receipt=()=>p.locator('.st-key-_r231_geosphere_station_receipt').filter({visible:true});
async function chooseResource(name){
 await fileIdle(p);
 const host=selector();
 await host.waitFor({timeout:90000});
 const control=host.locator('[data-baseweb="select"]').filter({visible:true});
 if(await control.count()===1)await control.click({timeout:30000});
 else await host.getByRole('combobox').click({timeout:30000});
 const opt=p.getByRole('option',{name,exact:true}).filter({visible:true});
 await opt.waitFor({timeout:30000});
 await opt.click();
 await fileIdle(p);
}
async function check(resource,language){
 const expected=resource==='klima-v2-1d'?'1d':'1y';
 await picker(p,'geosphere',language);
 await wait(p,receipt());
 const id=(await receipt().innerText()).trim().replace(/^ID:\s*/,'');
 assert.ok(id);
 const prefix='r234c_'+resource+'_'+id;
 const form=p.locator('.st-key-'+prefix+'_fields').filter({visible:true});
 await wait(p,form);
 const from=p.locator('.st-key-'+prefix+'_first').filter({visible:true});
 const through=p.locator('.st-key-'+prefix+'_last').filter({visible:true});
 await wait(p,from);await wait(p,through);
 assert.equal(await p.locator('.st-key-geosphere_start_date').filter({visible:true}).count(),0,'Legacy date control leaked into calendar route');
 const admission=p.locator('.st-key-_r233_measured_admission').filter({visible:true});
 await wait(p,admission);
 const m=await verifyHighlight(p,'geosphere',{providerId:id});
 const options={resource,language,station:id,markerCount:m.count,highlight:m.highlight,
                admission:await admission.innerText(),status:'PASS'};
 evidence.push(options);
 await p.screenshot({path:out+'/'+expected+'-'+language+'-'+evidence.length+'.png',fullPage:true});
 return options;
}
try{
 await p.goto(root);
 await locale(p,'en');
 await mode(p,'geosphere','en');
 await chooseResource('GeoSphere — Daily');
 const daily=await check('klima-v2-1d','en');
 await setLocale(p,'de');
 const dailyDE=await check('klima-v2-1d','de');
 assert.equal(daily.station,dailyDE.station,'Locale change replaced station identity');
 assert.equal(daily.markerCount,dailyDE.markerCount,'Locale change changed catalogue admission');
 await setLocale(p,'en');
 await check('klima-v2-1d','en');
 await chooseResource('GeoSphere — Annual');
 await check('klima-v2-1y','en');
 await chooseResource('GeoSphere — Daily');
 await check('klima-v2-1d','en');
}catch(e){
 await p.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});
 await fs.writeFile(out+'/failure.json',JSON.stringify({error:String(e),body:(await p.locator('body').innerText()).slice(0,20000)},null,2));
 throw e;
}finally{
 await fs.writeFile(out+'/receipt.json',JSON.stringify(evidence,null,2));
 await context.close();await browser.close();
}
