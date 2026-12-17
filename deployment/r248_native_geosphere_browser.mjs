// Current production station-first controls. Canonical receipts are generated
// by the real widgets/provider activation, never written by the test.
import assert from 'node:assert/strict';
import {selectUnifiedGeoSphere} from './r231_geosphere_browser.mjs';
import {verifyMonthlyRequestReferences} from './r231_monthly_transaction_browser.mjs';
export const sleep=ms=>new Promise(r=>setTimeout(r,ms));
export async function visibleJson(page,selector,predicate=()=>true,timeout=60000){
 const deadline=Date.now()+timeout;let last=null;
 while(Date.now()<deadline){
  const node=page.locator(selector).filter({visible:true});
  if(await node.count()===1){
   try{last=JSON.parse((await node.innerText()).trim());if(predicate(last))return last;}catch{}
  }
  if(await page.getByTestId('stException').filter({visible:true}).count())throw Error('Application exception while awaiting '+selector);
  await sleep(200);
 }
 throw Error('Missing canonical receipt '+selector+' / '+JSON.stringify(last));
}
export async function openMeasured(page){
 const target=page.getByText('Measured Climate',{exact:true}).filter({visible:true});
 await target.first().waitFor({state:'visible',timeout:90000});
 const radio=page.getByRole('radio',{name:'Measured Climate',exact:true}).filter({visible:true});
 if(await radio.count()===1)await radio.click({force:true});
 else {assert.equal(await target.count(),1);await target.click();}
 await page.getByText('Find measured climate data',{exact:true}).filter({visible:true}).waitFor({timeout:90000});
}
export async function station(page,id){
 await selectUnifiedGeoSphere(page.mainFrame(),id);
 const receipt=page.locator('.st-key-_r235_station_identity').filter({visible:true});
 await receipt.getByText('geosphere:'+id,{exact:true}).waitFor({timeout:90000});
}
export async function resolution(page,id,collection,label){
 const prefix='r235_at_'+id+'_'+collection;
 const widget=page.locator('.st-key-r235_at_'+id+'_resolution__i18n_en').filter({visible:true});
 const table=page.locator('.st-key-'+prefix+'_variables__i18n_en').filter({visible:true});
 await widget.waitFor({timeout:90000});
 if(!await table.isVisible()){
  const opt=page.getByRole('option',{name:label,exact:true}).filter({visible:true});
  const combo=widget.getByRole('combobox').filter({visible:true});
  for(const action of [
   async()=>{const btn=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await btn.count()===1&&await btn.getAttribute('aria-expanded')!=='true')await btn.click({timeout:5000});},
   async()=>{await combo.focus();await combo.press('ArrowDown');},
   async()=>{await combo.click({timeout:5000});},
   async()=>{await widget.locator('[data-baseweb="select"]').click({timeout:5000});}
  ]){if(await opt.count()===1)break;try{await action();await opt.waitFor({timeout:3500});}catch{}}
  assert.equal(await opt.count(),1,'Native resolution not uniquely available: '+label);
  await opt.click();
 }
 await table.waitFor({timeout:90000});
 await page.locator('.st-key-_r235_at_resource').getByText(collection,{exact:true}).waitFor({timeout:90000});
 await visibleJson(page,'.st-key-_r235a_request_receipt',x=>x.prefix===prefix);
 return prefix;
}
export async function draft(page,prefix,predicate=()=>true){
 return visibleJson(page,'.st-key-'+prefix+'_table_receipt',predicate);
}
export async function selectCode(page,prefix,code){
 const table=page.locator('.st-key-'+prefix+'_variables__i18n_en').filter({visible:true});
 const search=table.locator('.st-key-'+prefix+'_var_search input');
 await search.waitFor({timeout:60000});
 await search.fill(code);await search.press('Enter');
 const token=Buffer.from(code,'utf8').toString('hex');
 const row=table.locator('.st-key-'+prefix+'_row_'+token);
 await row.waitFor({timeout:60000});
 const control=row.locator('.st-key-'+prefix+'_v_'+token);
 const check=control.locator('input[type=checkbox]');
 if(!await check.isChecked())await control.locator('label').click();
 const state=await draft(page,prefix,x=>x.selected.includes(code));
 const meta=state.rows.find(r=>r.code===code);
 assert.ok(meta&&meta.name&&meta.name!==code&&meta.unit&&meta.statistic);
 assert.deepEqual(state.flags,[],'QC selected without user request');
 return state;
}
export async function clear(page,prefix){
 await page.locator('.st-key-'+prefix+'_clear_vars button').click();
 return draft(page,prefix,x=>x.selected.length===0);
}
export async function rejectEmpty(page,prefix){
 assert.deepEqual((await draft(page,prefix)).selected,[]);
 await page.locator('.st-key-'+prefix+'_load button').click();
 await page.getByText('Select at least one variable.',{exact:true}).filter({visible:true}).waitFor({timeout:60000});
 assert.equal(await page.locator('.st-key-_r244c_download_receipt').filter({visible:true}).count(),0,'Empty request reached provider');
}
export async function selection(page,prefix,codes){
 const wanted=[...codes].sort();
 const r=await draft(page,prefix,x=>JSON.stringify([...x.selected].sort())===JSON.stringify(wanted));
 assert.deepEqual(r.flags,[]);
 return r;
}
// The canonical request receipt, not the optimistic DOM value, is
// the authoritative acknowledgement for every native date change.
export async function dateInput(page,prefix,suffix,iso){
 const host=page.locator('.st-key-'+prefix+'_'+suffix+'__i18n_en, .st-key-'+prefix+'_'+suffix).filter({visible:true});
 const field=suffix==='from'?'from':'through';
 const selector='.st-key-_r235a_request_receipt';
 const wanted=x=>x.prefix===prefix&&x[field]===iso;
 let lastError='';
 const deadline=Date.now()+90000;
 const [year,month,day]=iso.split('-');
 for(const format of [year+'/'+month+'/'+day,iso,month+'/'+day+'/'+year]){
  if(Date.now()>deadline)break;
  try{
   await host.waitFor({state:'visible',timeout:10000});
   const spins=host.getByRole('spinbutton').filter({visible:true});
   const input=host.locator('input:not([type=hidden])').filter({visible:true});
   if(await spins.count()>=3){
    for(const [part,val] of [['year',year],['month',month],['day',day]]){
     const segment=host.getByRole('spinbutton',{name:new RegExp(part,'i')}).filter({visible:true});
     await segment.click({timeout:5000});
     if(await segment.getAttribute('contenteditable')==='true')await segment.fill(String(Number(val)));
     else{await segment.press('Control+A');await segment.press('Backspace').catch(()=>{});await page.keyboard.type(String(Number(val)),{delay:50});}
     await sleep(160);
    }
    await page.keyboard.press('Tab');
   }else{
    assert.equal(await input.count(),1,'Date input not unique');
    await input.click({timeout:5000});
    await input.fill(format,{timeout:5000});
    // Streamlit's year-first text input commits valid dates on blur.
    await input.press('Tab');
    await page.keyboard.press('Escape');
   }
   return await visibleJson(page,selector,wanted,12000);
  }catch(e){lastError=String(e);await page.keyboard.press('Escape').catch(()=>{});}
 }
 throw Error('Date '+field+' did not commit '+iso+' / '+lastError);
}
export async function activateRequest(page,prefix,id,codes,start,end,collection,nativeResolution){
 await dateInput(page,prefix,'from',start);
 await dateInput(page,prefix,'through',end);
 const request=await visibleJson(page,'.st-key-_r235a_request_receipt',x=>x.prefix===prefix&&x.from===start&&x.through===end&&JSON.stringify([...x.variables].sort())===JSON.stringify([...codes].sort()));
 assert.equal(await page.locator('.st-key-_r244c_download_receipt').filter({visible:true}).count(),0);
 await page.locator('.st-key-'+prefix+'_load button').click();
 const progress=await visibleJson(page,'.st-key-_r244c_download_receipt',x=>x.phase==='success',180000);
 assert.equal(progress.provider,'geosphere');assert.ok(progress.total>0);assert.equal(progress.completed,progress.total);
 const activation=await visibleJson(page,'.st-key-_r248_activation_receipt',x=>x.binding?.station_id===String(id),180000);
 assert.equal(activation.binding.collection,collection);assert.equal(activation.binding.resolution,nativeResolution);
 assert.deepEqual(activation.binding.fields.map(f=>f.native_id).sort(),[...codes].sort());
 assert.equal(activation.binding.request_start_utc.slice(0,10),start);
 const expectedEnd=new Date(Date.parse(end+'T00:00:00Z')+86400000).toISOString().slice(0,10);
 assert.equal(activation.binding.request_end_exclusive_utc.slice(0,10),expectedEnd);
 assert.ok(activation.rows>0&&activation.source_reference.includes(collection));
 const requests=verifyMonthlyRequestReferences(activation.source_reference.split(/\s+/),{stationId:id,parameters:codes,startDate:start,endDate:end,resource:collection});
 return {request,progress,activation,requests};
}

// All local browser qualification scenarios use the same provider transaction.
export async function activateMonthly(page,prefix,id,codes,start,end){
 return activateRequest(page,prefix,id,codes,start,end,'klima-v2-1m','monthly');
}
export async function openRequest(page,id,collection,label){
 await openMeasured(page);
 await station(page,String(id));
 return resolution(page,String(id),collection,label);
}
export async function prepareSelection(page,prefix,codes){
 await clear(page,prefix);
 for(const code of codes)await selectCode(page,prefix,code);
 return selection(page,prefix,codes);
}
