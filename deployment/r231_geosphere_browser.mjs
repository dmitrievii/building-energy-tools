// R2.31 HF1: use the actual provider ID result and require its committed receipt.
export async function selectUnifiedGeoSphere(frame,stationId){
 const id=String(stationId);
 const picker=frame.frameLocator('iframe[title*="geographic_autocomplete"]');
 const host=picker.locator('main[data-namespace="geosphere"][data-ready="true"]');
 const input=host.locator('#query');
 await input.waitFor({state:'visible',timeout:60000});
 await input.fill(id,{timeout:15000});
 // Server query receipt is distinct from the draft input.
 await picker.locator('main[data-namespace="geosphere"][data-query="'+id+'"]').waitFor({state:'visible',timeout:60000});
 const option=host.locator('#results button[data-kind="station"][data-provider-id="'+id+'"][data-exact="true"]');
 await option.waitFor({state:'visible',timeout:60000});
 await option.click();
 await host.locator('#results').waitFor({state:'hidden',timeout:60000});
 await frame.locator('.st-key-_r231_geosphere_station_receipt').getByText('ID: '+id,{exact:true}).waitFor({state:'visible',timeout:60000});
}
