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

// Execute the actual census entry path, not just node --check. A lexical
// shadow of the source-selection helper fails before the sentinel is reached.
test('all three navigation modes reach the actual source-selection helper',async()=>{
 const source=await fs.readFile(new URL('./r229_browser.mjs',import.meta.url),'utf8');
 const begin=source.indexOf('async function websiteCensusBrowser(){');
 const end=source.indexOf('\nif(performanceCensus.active){',begin);
 assert.ok(begin>=0&&end>begin);
 const body=source.slice(begin,end);
 for(const selected of ['0','1','2']){
   const sentinel=new Error('source helper reached');
   let calls=0;
   const page={screenshot:async()=>{}};
   const context={newPage:async()=>page,close:async()=>{}};
   const probe={attach:async()=>{},track:async()=>{},save:async()=>{}};
   const storage={mkdir:async()=>{},writeFile:async()=>{}};
   const load=(p,key,locale)=>{assert.equal(p,page);assert.equal(key,'upload');assert.equal(locale,'en');calls++;throw sentinel;};
   const invoke=new Function('browser','performanceCensus','mode','root','fs','out','process',body+'\nreturn websiteCensusBrowser();');
   await assert.rejects(invoke({newContext:async()=>context},probe,load,'',storage,'',{env:{IGE_R246B_NAVIGATION_FRAGMENT:selected}}),e=>e===sentinel);
   assert.equal(calls,1);
 }
});

import {assessNavigation} from './r246b_navigation_admission.mjs';
test('navigation admission rejects missing evidence, latency and nonzero client traffic',()=>{
 const campaigns=[];
 for(const width of [390,1280])for(const mode of ['0','1','2']){
   const operations=[];
   const sample=(label,detail,wall_ms)=>({label,detail,wall_ms,status:'PASS',viewport:{width},receipt_history_truncated:false,full_runs:mode==='2'?0:1,ws_received_payload_bytes:0,ws_sent_payload_bytes:0});
   for(const g of ['Climate','Explore','Design'])for(const direction of ['open','close'])for(let i=0;i<5;i++)operations.push(sample('navigation.group',g+':'+direction,100));
   for(let i=0;i<8;i++){operations.push(sample('navigation.page','Temperature',500),sample('navigation.page','Overview',700));}
   campaigns.push({coverage:{width,navigation_mode:mode,status:'PASS',missing:[],expected:Array(16).fill('page')},operations});
 }
 assert.equal(assessNavigation(campaigns).status,'PASS');
 assert.equal(assessNavigation(campaigns.slice(1)).status,'FAIL');
 const mobile=campaigns.find(c=>c.coverage.width===390&&c.coverage.navigation_mode==='2');
 for(const r of mobile.operations.filter(r=>r.detail==='Overview'))r.wall_ms=800;
 assert.match(assessNavigation(campaigns).failures.join(';'),/matched legacy tolerance/);
 for(const r of mobile.operations.filter(r=>r.detail==='Overview'))r.wall_ms=700;
 const candidate=campaigns.find(c=>c.coverage.width===1280&&c.coverage.navigation_mode==='2');
 for(const r of candidate.operations.filter(r=>r.detail==='Climate:close'))r.wall_ms=600;
 assert.match(assessNavigation(campaigns).failures.join(';'),/Climate:close median/);
 for(const r of candidate.operations.filter(r=>r.detail==='Climate:close'))r.wall_ms=100;
 candidate.operations[0].ws_sent_payload_bytes=1;
 assert.match(assessNavigation(campaigns).failures.join(';'),/nonzero WS/);
 for(const r of candidate.operations.filter(r=>r.label==='navigation.group'))r.wall_ms=151;
 assert.match(assessNavigation(campaigns).failures.join(';'),/150 ms/);
});

import {retryableEpwAcquisition} from './r246a_browser_probe.mjs';
test('only transient EPW connection/read timeouts allow a second live acquisition',()=>{
 for(const type of ['ConnectTimeout','ReadTimeout'])assert.equal(retryableEpwAcquisition({status:'error',type}),true);
 for(const type of ['HTTPError','ValueError','BadZipFile','ConnectionError'])assert.equal(retryableEpwAcquisition({status:'error',type}),false);
 assert.equal(retryableEpwAcquisition({status:'success',type:'ConnectTimeout'}),false);
});
test('native component height finisher is scoped, cleanup-safe and preserves other animations',async()=>{
 const source=await fs.readFile(new URL('../epw_climate_analyzer/sidebar_layout.py',import.meta.url),'utf8');
 const match=source.match(/NAV_FAST_TOGGLE_JS = """([\s\S]*?)"""/);
 assert.ok(match);
 assert.match(source,/js=NAV_FAST_TOGGLE_JS,isolate_styles=False/);
 assert.doesNotMatch(source,/unsafe_allow_javascript/);
 let listener=null,installed=0,finished=0,otherFinished=0,observerCallback=null,removed=0,disconnected=0;
 const frames=[];
 const sidebar={};
 const document={querySelector:()=>sidebar,addEventListener:(name,fn,capture)=>{assert.equal(name,'click');assert.equal(capture,true);listener=fn;installed++;},removeEventListener:(name,fn,capture)=>{assert.equal(name,'click');assert.equal(fn,listener);assert.equal(capture,true);removed++;}};
 const animation={playState:'running',finish(){finished++;this.playState='finished';}};
 const other={playState:'running',finish(){otherFinished++;}};
 const details={isConnected:true,matches:()=>true,closest:()=>sidebar,style:{height:'100px',overflow:'hidden'},getAnimations:()=>[animation,other]};
 animation.effect={target:details,getKeyframes:()=>[{height:'20px'}]};
 other.effect={target:details,getKeyframes:()=>[{opacity:1}]};
 class Observer{constructor(cb){observerCallback=cb;}observe(node,options){assert.equal(node,sidebar);assert.deepEqual(options.attributeFilter,['style']);}disconnect(){disconnected++;}}
 const run=new Function('document','requestAnimationFrame','MutationObserver',match[1].replace('export default function(component)','return function(component)'));
 const mount=run(document,cb=>frames.push(cb),Observer);
 const cleanup=mount({});mount({});
 assert.equal(installed,1);
 listener({target:{closest:()=>({closest:()=>({matches:()=>false})})}});
 assert.equal(frames.length,0);
 listener({target:{closest:()=>({closest:()=>details})}});
 observerCallback([{target:details}]);
 while(frames.length)frames.shift()();
 assert.equal(finished,1);assert.equal(otherFinished,0);
 assert.equal(document[Symbol.for('ige.r246b.navHeightFinish.v3')].finished,1);
 animation.playState='running';
 observerCallback([{target:details}]);
 while(frames.length)frames.shift()();
 assert.equal(finished,2);assert.equal(otherFinished,0);
 cleanup();assert.equal(removed,1);assert.equal(disconnected,1);
 assert.equal(document[Symbol.for('ige.r246b.navHeightFinish.v3')].installed,false);
 const cleanup2=mount({});
 assert.equal(installed,2);
 assert.equal(document[Symbol.for('ige.r246b.navHeightFinish.v3')].mounts,2);
 cleanup2();
});
test('EPW retry uses the actual assertFile helper signature',async()=>{
 const source=await fs.readFile(new URL('./r229_browser.mjs',import.meta.url),'utf8');
 const begin=source.indexOf('async function epwReleaseBrowser(){');
 const end=source.indexOf('async function websiteCensusBrowser(){',begin);
 assert.ok(begin>=0&&end>begin);
 const route=source.slice(begin,end);
 assert.match(route,/for\(let attempt=1;attempt<=2;attempt\+\+\)\{[\s\S]*?await assertFile\(p,'station_climate_choice_file','en',selected\)/);
 assert.doesNotMatch(route,/assertFile\(p,'onebuilding',/);
});
