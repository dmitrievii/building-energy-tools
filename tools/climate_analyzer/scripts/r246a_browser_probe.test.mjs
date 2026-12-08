import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {requiresCatalogueFixture,distribution} from './r246a_browser_probe.mjs';
test('local EPW census and measured routes do not need legacy geographical fixture',()=>{
 for(const route of [{navigationCensusOnly:true},{swissOnly:true},{r235Country:'AUT'},{r235Country:'DEU'},{r235Country:'CHE'},{continuityOnly:true},{compareOnly:true}]){
   assert.equal(requiresCatalogueFixture(route),false);
 }
 assert.equal(requiresCatalogueFixture({}),true);
 assert.equal(requiresCatalogueFixture({epwReleaseOnly:true}),true);
});
test('probe namespace is distinct from legacy catalogue receipts',async()=>{
 const source=await fs.readFile(new URL('./r229_browser.mjs',import.meta.url),'utf8');
 assert.match(source,/import \* as performanceCensus from '.\/r246a_browser_probe\.mjs'/);
 assert.doesNotMatch(source,/\b(?:const|let|var|function|class)\s+performanceCensus\b/);
 assert.doesNotMatch(source,/\bcensus\.(?:attach|track|ready|receipt|save|active)\b/);
 assert.match(source,/const census=await waitCatalogueAdmission\(p\)/);
 assert.match(source,/const realRows=performanceCensus\.requiresCatalogueFixture\(\{navigationCensusOnly,/);
});
test('sparse measurements do not pretend to establish a percentile',()=>{
 assert.equal(distribution([2,4]).p95,null);
 assert.equal(distribution([5,4,3,2,1]).p95,5);
 assert.equal(distribution([2,4]).median,3);
});
