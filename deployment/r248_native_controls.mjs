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
