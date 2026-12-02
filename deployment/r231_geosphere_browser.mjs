// R2.31 HF1: use the actual provider ID result and require its committed receipt.
export async function selectUnifiedGeoSphere(frame,stationId){
 const id=String(stationId);
 const picker=frame.frameLocator('iframe[title*="geographic_autocomplete"]');
 const host=picker.locator('main[data-namespace="geosphere"][data-ready="true"]');
 const input=host.locator('#query');
 await input.waitFor({state:'visible',timeout:60000});
 // A repeated exact ID (e.g. after changing resources) must open the
 // dropdown even if the existing draft already equals the requested ID.
 if(await input.inputValue()===id)await input.click({timeout:15000});
 else await input.fill(id,{timeout:15000});
 // Server query receipt is distinct from the draft input.
 await picker.locator('main[data-namespace="geosphere"][data-query="'+id+'"]').waitFor({state:'visible',timeout:60000});
 const option=host.locator('#results button[data-kind="station"][data-provider-id="'+id+'"][data-exact="true"]');
 await option.waitFor({state:'visible',timeout:60000});
 await option.click();
 await host.locator('#results').waitFor({state:'hidden',timeout:60000});
 await frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+id,{exact:true}).waitFor({state:'visible',timeout:60000});
}
