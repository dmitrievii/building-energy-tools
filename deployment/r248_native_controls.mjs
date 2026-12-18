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
