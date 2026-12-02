// R2.31: shared real-browser exact provider station selection.
// Reacquire the live frame via FrameLocator after Streamlit rerenders.
// The exact suggestion is clicked even if the same station was already selected.
export async function selectUnifiedGeoSphere(frame,stationId,stationName=null){
 const id=String(stationId);
 const picker=frame.frameLocator('iframe[title*="geographic_autocomplete"]');
 const host=picker.locator('main[data-namespace="geosphere"][data-ready="true"]');
 const input=host.locator('#query');
 const option=host.locator('#results button[data-kind="station"][data-provider-id="'+id+'"][data-exact="true"]');
 const deadline=Date.now()+120000;
 let clicked=false,lastError='',selectedLabel='';
 while(Date.now()<deadline&&!clicked){
   try{
     await input.waitFor({state:'visible',timeout:5000});
     if(await input.inputValue()!==id)await input.fill(id,{timeout:5000});
     else if(!await option.isVisible())await input.click({timeout:5000});
     await picker.locator('main[data-namespace="geosphere"][data-query="'+id+'"]').waitFor({state:'visible',timeout:5000});
     await option.waitFor({state:'visible',timeout:5000});
     selectedLabel=(await option.innerText()).trim();
     await option.click({timeout:5000});clicked=true;
   }catch(e){lastError=String(e);if(!/detached|timeout|strict mode violation/i.test(lastError))throw e;}
 }
 if(!clicked)throw Error('Exact GeoSphere suggestion not selected: '+id+' / '+lastError);
 await host.locator('#results').waitFor({state:'hidden',timeout:60000});
 await frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+id,{exact:true}).waitFor({state:'visible',timeout:60000});
 if(stationName!==null)await frame.locator('.st-key-_r231_geosphere_station_name').getByText(String(stationName),{exact:true}).waitFor({state:'visible',timeout:60000});
 return selectedLabel;
}
