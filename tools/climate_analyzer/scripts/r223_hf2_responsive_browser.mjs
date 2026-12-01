// R2.23 FINAL HF2: actual responsive application shell, all four locales.
import {chromium,firefox,webkit} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out=process.env.FLAG_EVIDENCE_DIR||'artifacts/i18n/hf2-responsive';
await fs.mkdir(out,{recursive:true});
const theme=process.env.HF2_THEME;
assert.ok(['light','dark'].includes(theme));
const langs={en:'English',de:'Deutsch',es:'Español',ru:'Русский'};
const assets={};
for(const loc of Object.keys(langs))assets[loc]=(await fs.readFile('epw_climate_analyzer/i18n/flags/'+loc+'.svg','utf8')).trim();
const notices={};
for(const loc of Object.keys(langs)){
 const c=JSON.parse(await fs.readFile('epw_climate_analyzer/i18n/catalogs/'+loc+'.json','utf8'));
 notices[loc]=c['app.partial_notice'];
}
const engine=process.env.FLAG_BROWSER||'chromium';
const browser=await ({chromium,firefox,webkit})[engine].launch(engine==='chromium'?{executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']}:{headless:true});
async function checkFlag(locator,loc){
  await locator.waitFor({state:'visible',timeout:90000});
  const data=await locator.evaluate(async e=>{
    const p=e.querySelector('p');
    if(!p)throw Error('Missing native label');
    const s=getComputedStyle(p,'::before');
    const match=s.backgroundImage.match(/^url\(["']?(.*?)["']?\)$/);
    if(!match)throw Error('Missing SVG background '+s.backgroundImage);
    const uri=match[1];
    const image=new Image();image.src=uri;await image.decode();
    return {svg:decodeURIComponent(uri.slice(uri.indexOf(',')+1)),width:parseFloat(s.width),height:parseFloat(s.height),naturalWidth:image.naturalWidth,naturalHeight:image.naturalHeight};
  });
  assert.equal(data.svg,assets[loc]);
  assert.ok(data.width>=12&&data.height>=9&&data.naturalWidth>0&&data.naturalHeight>0,JSON.stringify(data));
  return data;
}
const rows=[];
async function settle(p){
 await p.waitForTimeout(500);
 await p.waitForFunction(()=>!Array.from(document.querySelectorAll('[data-testid="stStatusWidget"]')).some(e=>e.getBoundingClientRect().width>0),{},{timeout:90000});
 assert.equal(await p.getByTestId('stException').count(),0);
}
async function inspect(p,width,loc){
 const side=p.getByTestId('stSidebar');
 const header=side.locator('.st-key-_ige_language_header');
 const trigger=header.getByTestId('stPopoverButton');
 await trigger.waitFor({state:'visible',timeout:90000});
 await p.waitForFunction(code=>document.querySelector('.st-key-_ige_language_header [data-testid="stPopoverButton"]')?.textContent.includes(code),loc.toUpperCase(),{timeout:90000});
 const text=await trigger.innerText();
 assert.ok(text.trim().startsWith(loc.toUpperCase()),text);
 await checkFlag(trigger,loc);
 const m=await header.evaluate(h=>{
   const s=h.closest('[data-testid="stSidebar"]');
   const b=h.querySelector('[data-testid="stPopoverButton"]');
   const t=h.querySelector('h3');
   const r=e=>{const x=e.getBoundingClientRect();return {left:x.left,right:x.right,top:x.top,bottom:x.bottom,width:x.width,height:x.height};};
   const range=document.createRange();range.selectNodeContents(b.querySelector('p')||b);
   const label=range.getBoundingClientRect();
   const q=r(b),z=r(h),v=r(s),y=r(t);
   return {sidebar:v,header:z,button:q,title:y,label:{left:label.left,right:label.right,width:label.width},
           scrollWidth:h.scrollWidth,clientWidth:h.clientWidth,buttonScroll:b.scrollWidth,buttonClient:b.clientWidth,
           viewport:window.innerWidth,grid:getComputedStyle(h.querySelector('[data-testid="stHorizontalBlock"]')).gridTemplateColumns};
 });
 assert.ok(m.button.width>0&&m.title.width>0,JSON.stringify(m));
 assert.ok(m.button.left>=Math.max(0,m.sidebar.left,m.header.left)-2&&
           m.button.right<=Math.min(m.sidebar.right,m.header.right,m.viewport)+2,JSON.stringify(m));
 assert.ok(m.label.width>0&&m.label.left>=m.button.left-2&&m.label.right<=m.button.right+2,JSON.stringify(m));
 assert.ok(m.scrollWidth<=m.clientWidth+2&&m.buttonScroll<=m.buttonClient+2,JSON.stringify(m));
 assert.ok(m.title.right<=m.button.left+2||m.title.bottom<=m.button.top+2,JSON.stringify(m));
 const sideText=await side.innerText();
 for(const notice of Object.values(notices))assert.ok(notice&&!sideText.includes(notice),'obsolete sidebar notice');
 await trigger.click({trial:true});
 await p.screenshot({path:out+'/'+theme+'-'+width+'-'+loc+'.png'});
 rows.push({theme,width,locale:loc,geometry:m,flag:true,noticeAbsent:true,clickable:true});
}
async function switchTo(p,loc){
 const trigger=p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton');
 const option=p.locator('.st-key-_ige_i18n_choose_'+loc+' button');
 if(!(await option.isVisible()))await trigger.click();
 const auto=p.locator('.st-key-_ige_i18n_choose_auto button');
 await auto.waitFor({state:'visible',timeout:30000});
 const autoBox=await auto.boundingBox();
 assert.ok(autoBox&&autoBox.x>=-2&&autoBox.x+autoBox.width<=p.viewportSize().width+2);
 for(const [code,name] of Object.entries(langs)){
   const o=p.locator('.st-key-_ige_i18n_choose_'+code+' button');
   await o.waitFor({state:'visible',timeout:30000});
   const label=await o.innerText(),b=await o.boundingBox(),v=p.viewportSize();
   assert.ok(label.trim().startsWith(name),label);
   await checkFlag(o,code);
   assert.ok(b&&b.x>=-2&&b.x+b.width<=v.width+2,JSON.stringify(b));
 }
 await option.click();
 await settle(p);
 if(await option.isVisible())await p.keyboard.press('Escape');
}
try{
 for(const width of [320,360,390,768,1440]){
   const context=await browser.newContext({viewport:{width,height:900},colorScheme:theme,locale:'en-US',hasTouch:width<600&&engine!=='firefox'});
   const p=await context.newPage();
   try{
     await p.goto('http://127.0.0.1:8513',{waitUntil:'domcontentloaded'});
     const side=p.getByTestId('stSidebar');
     await side.waitFor({state:'attached',timeout:90000});
     await settle(p);
     const box=await side.boundingBox();
     if(!box||box.x+box.width<10||await side.getAttribute('aria-expanded')==='false'){
       const expand=p.locator('[data-testid="stSidebarCollapsedControl"] button,[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapsedControl"]').filter({visible:true}).first();
       await expand.click({timeout:30000});
       await settle(p);
     }
     await p.locator('.st-key-_ige_language_header [data-testid="stPopoverButton"]').waitFor({state:'visible',timeout:90000});
     await inspect(p,width,'en');
     for(const loc of ['de','es','ru','en']){
       await switchTo(p,loc);
       if(loc!=='en')await inspect(p,width,loc);
       else {
         assert.ok((await p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton').innerText()).includes('EN'));
         assert.ok(!(await side.innerText()).includes(notices.ru));
       }
     }
   }catch(e){await p.screenshot({path:out+'/'+theme+'-'+width+'-FAIL.png'}).catch(()=>{});throw e;}
   finally{await context.close();}
 }
 assert.equal(rows.length,20);
 console.log('PASS '+theme+' 20 responsive locale/viewport cases, decoded local SVGs, native menu options and EN round trips');
}finally{
 await fs.writeFile(out+'/summary.json',JSON.stringify({engine,theme,rows},null,2));
 await browser.close();
}
