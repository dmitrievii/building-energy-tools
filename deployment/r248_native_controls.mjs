// React Aria multiselects can leave a popup open after selection, hiding all
// other controls from the accessibility tree. Always complete the transaction.
import assert from 'node:assert/strict';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const keyboard=scope=>scope.keyboard||scope.page().keyboard;
const host=(scope,key,locale)=>scope.locator('.st-key-'+key+'__i18n_'+locale).filter({visible:true});
export async function closeNativePopup(scope){
 const lists=scope.locator('[role="listbox"]').filter({visible:true});
 const deadline=Date.now()+15000;
 while(Date.now()<deadline){
  if(await lists.count()===0)return;
  const combo=scope.locator('[role="combobox"][aria-expanded="true"]').filter({visible:true});
  if(await combo.count()===1)await combo.press('Escape',{timeout:1500}).catch(()=>{});
  if(await lists.count())await keyboard(scope).press('Escape');
  await sleep(150);
  // A Streamlit rerun may have detached the focused input. Close the
  // actual owning toggle if Escape was delivered to the old generation.
  if(await lists.count()){
   const owner=scope.locator('button[aria-haspopup="listbox"][aria-expanded="true"]').filter({visible:true});
   if(await owner.count()===1)await owner.click({timeout:1500}).catch(()=>{});
  }
  await sleep(200);
 }
 throw Error('Native listbox remained open after Escape');
}
export async function selectNativeMultiselect(scope,key,locale,value){
 await closeNativePopup(scope);
 const widget=host(scope,key,locale);
 await widget.waitFor({state:'visible',timeout:60000});
 const selected=()=>widget.getByText(value,{exact:true}).filter({visible:true});
 if(await selected().count()===1)return {value,alreadySelected:true};
 const option=scope.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const combo=widget.getByRole('combobox').filter({visible:true});
 const button=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});
 for(const action of [
  async()=>{if(await button.count()===1)await button.click({timeout:5000});},
  async()=>{await combo.focus();await combo.press('ArrowDown');},
  async()=>{await combo.click({timeout:5000});},
  async()=>{await combo.fill(value,{timeout:5000});},
  async()=>{await widget.locator('[data-baseweb="select"]').click({timeout:5000});}
 ]){
  if(await option.count()===1)break;
  try{await action();await option.waitFor({state:'visible',timeout:3000});}catch{}
 }
 assert.equal(await option.count(),1,'Option must be uniquely selectable, even in a one-option list: '+value);
 const available=await scope.getByRole('option').filter({visible:true}).allTextContents();
 await option.click({timeout:10000});
 await selected().waitFor({state:'visible',timeout:15000});
 await closeNativePopup(scope);
 await selected().waitFor({state:'visible',timeout:60000});
 return {value,available,alreadySelected:false};
}
export async function removeNativeMultiselect(scope,key,locale,value){
 await closeNativePopup(scope);
 const widget=host(scope,key,locale);
 const selected=widget.getByText(value,{exact:true}).filter({visible:true});
 if(!await selected.count())return;
 const remove=widget.getByRole('button',{name:'Remove '+value,exact:true}).filter({visible:true});
 assert.equal(await remove.count(),1,'Selected tag must have a unique remove control: '+value);
 await remove.click();
 await selected.waitFor({state:'hidden',timeout:60000});
 await closeNativePopup(scope);
}

// Native single-select interaction for React Aria and legacy Streamlit.
 // No forced clicks or synthetic state changes: callers must verify the
 // server-owned receipt after this genuine native interaction.
export async function nativeSelected(widget,label){
 return widget.evaluate((el,value)=>{
  const norm=s=>String(s??'').replace(/\s+/g,' ').trim();
  const controls=[...el.querySelectorAll('button[aria-haspopup="listbox"],[role="combobox"],select,[data-baseweb="select"]')];
  if(controls.some(c=>c.getAttribute('aria-expanded')==='true'))return false;
  return controls.some(c=>{
   const linked=(c.getAttribute('aria-labelledby')||'').split(/\s+/).map(id=>document.getElementById(id)?.textContent);
   const labels=[c.value,c.getAttribute('aria-valuetext'),c.getAttribute('aria-label'),c.textContent,...linked,
    ...Array.from(c.selectedOptions||[],o=>o.textContent),
    ...[...c.querySelectorAll('*')].filter(n=>n.childElementCount===0).map(n=>n.textContent)];
   return labels.some(x=>norm(x)===value);
  });
 },label).catch(()=>false);
}
export async function selectNativeSingle(page,widget,label){
 await closeNativePopup(page);
 const opt=page.getByRole('option',{name:label,exact:true}).filter({visible:true});
 const combo=widget.getByRole('combobox').filter({visible:true});
 const button=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});
 const base=widget.locator('[data-baseweb="select"]').filter({visible:true});
 await widget.waitFor({state:'visible',timeout:30000});
 await widget.evaluate(el=>el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'}));
 const openers=[
  async()=>{if(await button.count()===1&&await button.getAttribute('aria-expanded')!=='true')await button.click({timeout:5000});},
  async()=>{if(await combo.count()===1){await combo.focus();await combo.press('ArrowDown');}},
  async()=>{if(await combo.count()===1)await combo.click({timeout:5000});},
  async()=>{if(await base.count()===1)await base.click({timeout:5000});}
 ];
 for(const action of openers){
  if(await opt.count()===1)break;
  try{await action();await opt.waitFor({state:'visible',timeout:3000});}
  catch(e){if(!/Timeout|detached/i.test(String(e)))throw e;}
 }
 if(await opt.count()!==1)throw Error('Missing unique native option '+label+'; available='+JSON.stringify(await page.getByRole('option').allTextContents()));
 try{
  await opt.scrollIntoViewIfNeeded({timeout:4000});
  await opt.click({timeout:5000});
 }catch(e){
  if(!/Timeout|detached|viewport/i.test(String(e)))throw e;
  // A virtualized portal may be clipped even after scrolling. Use the
  // option's native focus and keyboard activation, never a JS click.
  if(await opt.count()!==1){if(await nativeSelected(widget,label))return;throw e;}
  await opt.focus({timeout:3000});
  const focused=await opt.evaluate(el=>document.activeElement===el||el.contains(document.activeElement)||
   (!!el.id&&document.activeElement?.getAttribute('aria-activedescendant')===el.id));
  if(!focused)throw Error('Could not focus native option '+label+' after viewport failure: '+e);
  await page.keyboard.press('Enter');
 }
 await opt.waitFor({state:'hidden',timeout:15000});
}
