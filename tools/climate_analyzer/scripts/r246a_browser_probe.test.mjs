import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {requiresCatalogueFixture,distribution,readiness} from './r246a_browser_probe.mjs';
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

const base={receipt:{run:'new',page:'Overview',source_kind:'epw',charts:2},
 charts:[{visible:false,rendered:false,run:null},{visible:false,rendered:false,run:null}],
 hiddenCharts:2,selectedTabs:['Dataset'],visibleContent:true,closedExpanders:0,busy:0,exceptions:0};
test('active table view admits hidden published charts without claiming they rendered',()=>{
 const result=readiness(base,'old','Overview',{sourceKind:'epw'});
 assert.equal(result.ready,true);
 assert.equal(result.scope,'active-nonchart-view');
 assert.equal(result.visibleCharts,0);
 assert.equal(readiness(base,'old','Overview',{requireChart:true}).ready,false);
});
test('chart tab requires current-run rendered chart and matching selected tab',()=>{
 const view={...base,selectedTabs:['Monthly summary'],charts:[{visible:true,rendered:true,run:'new'},{visible:false,rendered:false,run:null}],hiddenCharts:1};
 const options={expectedRun:'new',tab:'Monthly summary',sourceKind:'epw',requireChart:true};
 assert.equal(readiness(view,null,'Overview',options).ready,true);
 assert.equal(readiness({...view,charts:[{visible:true,rendered:true,run:'old'}]},null,'Overview',options).ready,false);
 assert.equal(readiness({...view,charts:[{visible:true,rendered:false,run:'new'}]},null,'Overview',options).ready,false);
 assert.equal(readiness({...view,selectedTabs:['Dataset']},null,'Overview',options).ready,false);
});
test('stale runs, wrong source/page, exceptions, busy state and missing chart scope are rejected',()=>{
 assert.equal(readiness(base,'new','Overview').ready,false);
 assert.equal(readiness(base,'old','Temperature').ready,false);
 assert.equal(readiness(base,'old','Overview',{sourceKind:'measured'}).ready,false);
 assert.equal(readiness({...base,busy:1},'old','Overview').ready,false);
 assert.equal(readiness({...base,exceptions:1},'old','Overview').ready,false);
 assert.equal(readiness({...base,charts:[],hiddenCharts:0,selectedTabs:[],visibleContent:false},'old','Overview').ready,false);
 assert.equal(readiness({...base,receipt:{...base.receipt,charts:0},charts:[],hiddenCharts:0,selectedTabs:[]},'old','Overview').ready,true);
});
