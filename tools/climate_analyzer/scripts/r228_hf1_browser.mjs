// R2.28 HF1: real managed application with actual EPW uploads, not a harness.
import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const out='artifacts/r228-hf1';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const rows=[];
const url='http://127.0.0.1:8513';
const cases=[['graz','../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw'],
             ['singapore',process.env.IGE_R228_SINGAPORE_EPW]];
async function setLocale(p,l){
 const b=p.locator('.st-key-_ige_i18n_choose_'+l+' button');
 const t=p.locator('.st-key-_ige_language_header').getByTestId('stPopoverButton');
 if(!(await b.isVisible()))await t.click();
 await b.click();
 await p.waitForFunction(c=>localStorage.getItem('ige.climate-analyzer.language.v1')===c,l,{timeout:90000});
 if(await b.isVisible())await p.keyboard.press('Escape');
}
async function inspect(p,mode,locale){
 const selector='.js-plotly-plot';
 await p.waitForFunction(({mode,locale})=>{
   const g=[...document.querySelectorAll('.js-plotly-plot')].find(e=>e._fullData?.some(t=>t.type==='heatmap'&&t.meta?.heatmap_quantity==='dry_bulb_temperature_c'));
   if(!g)return false;
   const source=g._fullData.find(t=>t.type==='heatmap'&&t.meta?.heatmap_quantity==='dry_bulb_temperature_c');
   const contours=g._fullData.some(t=>t.type==='contour');
   const meta=g._fullLayout?.meta||{};
   return meta.r219_heatmap_presentation?.mode===mode&&
      (locale==='en'||meta.ige_i18n_capture_locale===locale)&&
      (mode==='Tiles'?!contours:contours)&&
      (mode!=='Contours'||source.opacity===0)&&
      (mode!=='Tiles + contour lines'||source.opacity!==0)&&
      g.querySelectorAll('g.colorbar').length>0;
 },{mode,locale},{timeout:120000});
 const fig=p.locator(selector).filter({visible:true}).first();
 const observed=await fig.evaluate(g=>{
   const source=g._fullData.find(t=>t.type==='heatmap'&&t.meta?.heatmap_quantity==='dry_bulb_temperature_c');
   const markers=g._fullData.filter(t=>t.meta?.ige_dynamic_heatmap_legend);
   function flat(raw){
      if(Array.isArray(raw))return raw.flatMap(flat);
      if(ArrayBuffer.isView(raw))return Array.from(raw).flatMap(flat);
      if(raw&&typeof raw==='object'&&raw.bdata){
        const bytes=Uint8Array.from(atob(raw.bdata),c=>c.charCodeAt(0));
        const type={f8:Float64Array,f4:Float32Array,i4:Int32Array,i2:Int16Array,i1:Int8Array,u4:Uint32Array,u2:Uint16Array,u1:Uint8Array}[raw.dtype];
        if(!type)throw Error('Unsupported typed array '+raw.dtype);
        return Array.from(new type(bytes.buffer));
      }
      return typeof raw==='number'&&Number.isFinite(raw)?[raw]:[];
   }
   const v=flat(source.z).filter(Number.isFinite);
   const bars=[...g.querySelectorAll('g.colorbar')].filter(e=>e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0);
   const ticks=bars.flatMap(e=>[...e.querySelectorAll('g.cbaxis text')].map(t=>Number(t.textContent.trim().replace('−','-').replace(',','.'))));
   return {title:g._fullLayout.title.text,extrema:[Math.min(...v),Math.max(...v)],cells:v.length,
     bounds:markers.length?[markers[0].marker.cmin,markers[0].marker.cmax]:null,
     markers:markers.length,bars:bars.length,ticks,sourceScale:g.layout.coloraxis.showscale,
     domain:[g.layout.coloraxis.cmin,g.layout.coloraxis.cmax],palette:g.layout.coloraxis.colorscale};
 });
 assert.ok(observed.cells>0,JSON.stringify(observed));
 const expected=[5*Math.floor(observed.extrema[0]/5),5*Math.ceil(observed.extrema[1]/5)];
 if(expected[0]===expected[1])expected[1]+=5;
 assert.deepEqual(observed.bounds,expected,JSON.stringify(observed));
 assert.equal(observed.markers,1);assert.equal(observed.bars,1);assert.equal(observed.sourceScale,false);
 assert.ok(observed.ticks.includes(expected[0])&&observed.ticks.includes(expected[1]),JSON.stringify(observed));
 return {fig,observed};
}
try{
 for(const [name,file] of cases){
  assert.ok(file,'Missing real EPW fixture '+name);
  const c=await browser.newContext({locale:'en-US',viewport:{width:1440,height:1000}});
  const p=await c.newPage();
  try{
   await p.goto(url);
   const uploader=p.getByTestId('stMainBlockContainer').getByTestId('stFileUploader');
   await uploader.waitFor({state:'visible',timeout:120000});
   await uploader.locator('input[type=file]').setInputFiles(file);
   await p.locator('.st-key-_r223_analyze_epw button').click({timeout:90000});
   const temp=p.locator('.st-key-_r220_page_Temperature button');
   const shell=p.locator('.st-key-_r219_group_Climate');
   await shell.waitFor({state:'visible',timeout:120000});
   if(!await temp.isVisible()){
    const group=shell.locator('summary').filter({visible:true});
    const legacy=shell.getByRole('button',{name:/^Climate(?:\s|$)/}).filter({visible:true});
    if(await group.count()===1)await group.click();
    else{await legacy.waitFor({state:'visible',timeout:30000});await legacy.click();}
   }
   await temp.click({timeout:90000});
   const chart=p.locator('.st-key-explorer_temperature_chart_type__i18n_en [role="combobox"]');
   await chart.click({timeout:120000});
   await p.getByRole('option',{name:'Heat map',exact:true}).click();
   let reference=null;
   for(const l of ['en','de','es','ru']){
    if(l!=='en')await setLocale(p,l);
    const radio=p.locator('[class*="st-key-_r219_hm_"][class*="_mode__i18n_'+l+'"]').filter({visible:true});
    await radio.waitFor({state:'visible',timeout:120000});
    // Require the previous locale's final committed geometry before changing
    // the mode. Do not send clicks to a newly mounted but uncommitted radio.
    if(l!=='en')await inspect(p,'Tiles + contour lines',l);
    for(const [i,mode] of ['Tiles','Contours','Tiles + contour lines'].entries()){
      const option=radio.locator('label').filter({has:p.locator('input[type=radio]')}).nth(i);
      await option.click({timeout:90000});
      await p.waitForFunction(el=>el.querySelector('input[type=radio]')?.checked,
        await option.elementHandle(),{timeout:30000});
      const {fig,observed}=await inspect(p,mode,l);
      assert.equal(await p.getByTestId('stException').filter({visible:true}).count(),0);
      if(!reference)reference={domain:observed.domain,palette:observed.palette,extrema:observed.extrema};
      else assert.deepEqual({domain:observed.domain,palette:observed.palette,extrema:observed.extrema},reference);
      if(name==='singapore')assert.ok(observed.bounds[0]>=15&&observed.domain[0]<observed.bounds[0]);
      rows.push({name,locale:l,mode,...observed,status:'PASS'});
      await fig.screenshot({path:out+'/'+name+'-'+l+'-'+i+'.png'});
      await fs.writeFile(out+'/browser.json',JSON.stringify(rows,null,2));
    }
   }
  }catch(e){await p.screenshot({path:out+'/'+name+'-failure.png',fullPage:true});
   const state=await p.evaluate(()=>({radios:[...document.querySelectorAll('input[type=radio]')].map(e=>({label:e.closest('label')?.innerText,checked:e.checked})),
      plots:[...document.querySelectorAll('.js-plotly-plot')].map(g=>({title:g.layout?.title?.text,meta:g.layout?.meta,
        traces:g.data?.map(t=>({type:t.type,meta:t.meta,opacity:t.opacity,visible:t.visible})),
        ticks:[...g.querySelectorAll('g.colorbar g.cbaxis text')].map(t=>t.textContent)}))}));
   const message=String(e)+'\n'+JSON.stringify(state,null,2)+'\n'+(await p.locator('body').innerText()).slice(0,20000);
   console.error(message.slice(0,24000));
   await fs.writeFile(out+'/'+name+'-failure.txt',message);throw e;}
  finally{await c.close();}
 }
 assert.equal(rows.length,24);
}finally{await fs.writeFile(out+'/browser.json',JSON.stringify(rows,null,2));await browser.close();}
