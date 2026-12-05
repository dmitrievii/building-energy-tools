import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright-core';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const out='artifacts/r237-hf1';await fs.mkdir(out,{recursive:true});
const theme=process.env.TABLE_THEME||'light',evidence=[];
const gridSel='.st-key-fixture_r237_responsive_grid';
const receipt=async p=>JSON.parse((await p.locator('.st-key-fixture_table_receipt').innerText()).trim());
try{
 for(const country of ['AUT','DEU','CHE'])for(const lang of ['en','de','es','ru']){
  const context=await browser.newContext({viewport:{width:1440,height:1000},colorScheme:theme,hasTouch:true});
  const p=await context.newPage();
  try{
   await p.goto('http://127.0.0.1:8517/?country='+country+'&lang='+lang);
   const grid=p.locator(gridSel);
   await grid.waitFor({timeout:60000});
   await p.locator('.st-key-fixture_table_receipt').waitFor();
   await p.locator('.st-key-ordinary_form').waitFor();
   const initial=await receipt(p);
   assert.equal(initial.selected.length,0);assert.equal(initial.flags.length,0);
   const code=initial.rows[0].code,token=Buffer.from(code).toString('hex');
   assert.equal(initial.rows.at(-1).code,'zz_outside');
   assert.equal(initial.rows.at(-1).availability,'outside');
   assert.ok(!initial.eligible.includes('zz_outside')&&!initial.visible.includes('zz_outside'));
   assert.equal(initial.rows[0].unit,'°C');
   for(const width of [1440,1024,768,430,390,360]){
    await p.setViewportSize({width,height:1000});
    const result=await grid.evaluate(el=>{
      const blocks=[...el.querySelectorAll('[data-testid="stHorizontalBlock"]')];
      const rects=blocks.map(b=>[...b.querySelectorAll(':scope > [data-testid="stColumn"]')].map(c=>{const r=c.getBoundingClientRect();return {x:r.x,w:r.width};}));
      return {rects,scroll:el.scrollWidth,width:el.clientWidth,page:document.documentElement.scrollWidth,formDisplay:getComputedStyle(document.querySelector('.st-key-ordinary_form [data-testid="stHorizontalBlock"]')).display};
    });
    assert.equal(result.rects.length,21);
    for(const row of result.rects){
      assert.equal(row.length,6);
      assert.ok(row.every((r,i)=>Math.abs(r.x-result.rects[0][i].x)<2&&Math.abs(r.w-result.rects[0][i].w)<2),JSON.stringify(result));
      assert.ok(row.every((r,i)=>i===0||r.x>row[i-1].x),JSON.stringify(result));
    }
    assert.ok(result.page<=width+2,JSON.stringify(result));
    if(width<=768)assert.ok(result.scroll>result.width,JSON.stringify(result));
    if(width===1440)assert.ok(result.scroll<=result.width+2,JSON.stringify(result));
    assert.notEqual(result.formDisplay,'grid','table CSS leaked');
    evidence.push({country,lang,theme,width,scroll:result.scroll,client:result.width,status:'PASS'});
    if(width===390||width===1440)await grid.screenshot({path:out+'/'+country+'-'+lang+'-'+theme+'-'+width+'.png'});
   }
   const load=grid.locator('.st-key-fixture_v_'+token+' label');
   await load.click();
   await p.waitForFunction(c=>JSON.parse(document.querySelector('.st-key-fixture_table_receipt').innerText).selected.includes(c),code);
   const q=initial.rows[0].quality;
   if(q){
     const flag=grid.locator('.st-key-fixture_q_'+token+' label');
     await flag.click();
     await p.waitForFunction(q=>JSON.parse(document.querySelector('.st-key-fixture_table_receipt').innerText).flags.includes(q),q);
     await flag.click();
     await p.waitForFunction(()=>JSON.parse(document.querySelector('.st-key-fixture_table_receipt').innerText).flags.length===0);
   }else assert.equal(await grid.locator('.st-key-fixture_q_'+token).count(),0);
   const search=p.locator('.st-key-fixture_var_search input');
   await search.fill(code);await search.press('Enter');
   await p.waitForFunction(()=>document.querySelectorAll('.st-key-fixture_r237_responsive_grid [data-testid="stHorizontalBlock"]').length===2);
   assert.deepEqual((await receipt(p)).selected,[code]);
   await search.fill('');await search.press('Enter');
   await p.waitForFunction(()=>document.querySelectorAll('.st-key-fixture_r237_responsive_grid [data-testid="stHorizontalBlock"]').length===21);
   const page=p.locator('.st-key-fixture_var_page input');
   await page.fill('2');await page.press('Enter');
   await p.waitForFunction(()=>document.querySelectorAll('.st-key-fixture_r237_responsive_grid [data-testid="stHorizontalBlock"]').length===6);
   assert.deepEqual((await receipt(p)).selected,[code]);
   const hide=p.locator('.st-key-fixture_hide_outside label');
   await hide.click();
   await p.waitForFunction(()=>JSON.parse(document.querySelector('.st-key-fixture_table_receipt').innerText).visible.includes('zz_outside'));
   const outside=grid.locator('.st-key-fixture_v_'+Buffer.from('zz_outside').toString('hex')+' input');
   await outside.waitFor({state:'attached'});
   assert.ok(await outside.isDisabled(),'Out-of-period observation unexpectedly selectable');
   assert.ok(!(await receipt(p)).eligible.includes('zz_outside'));
   await hide.click();
   await p.waitForFunction(()=>!JSON.parse(document.querySelector('.st-key-fixture_table_receipt').innerText).visible.includes('zz_outside'));
   await p.locator('.st-key-fixture_load button').click();
  }catch(e){await p.screenshot({path:out+'/'+country+'-'+lang+'-'+theme+'-failure.png',fullPage:true}).catch(()=>{});throw e;}
  finally{await context.close();await fs.writeFile(out+'/matrix-'+theme+'.json',JSON.stringify(evidence,null,2));}
 }
}finally{await browser.close();}
