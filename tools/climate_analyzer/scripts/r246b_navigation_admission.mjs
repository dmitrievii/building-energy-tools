// R2.46B HF2: evidence-only admission; never changes production mode.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {distribution} from './r246a_browser_probe.mjs';
const modes=['0','1','2'], widths=[390,1280], groups=['Climate','Explore','Design'];
export function assessNavigation(campaigns){
 const failures=[], rows=[];
 const check=(ok,message)=>{if(!ok)failures.push(message);};
 for(const width of widths)for(const mode of modes){
   const id=width+':'+mode;
   const matches=campaigns.filter(c=>c.coverage.width===width&&String(c.coverage.navigation_mode)===mode);
   check(matches.length===1,id+' missing or duplicate evidence');
   if(matches.length!==1)continue;
   const {coverage,operations}=matches[0];
   check(coverage.status==='PASS'&&coverage.missing?.length===0&&coverage.expected?.length===16,id+' incomplete page coverage');
   const select=(label,detail)=>operations.filter(r=>r.label===label&&(detail===undefined||r.detail===detail));
   const summarize=(samples,minimum,label)=>{
     check(samples.length>=minimum,id+' insufficient '+label+' samples');
     check(samples.every(r=>r.status==='PASS'&&Number.isFinite(r.wall_ms)&&r.wall_ms>=0&&r.viewport?.width===width&&!r.receipt_history_truncated),id+' invalid '+label+' samples');
     return distribution(samples.filter(r=>r.status==='PASS'&&Number.isFinite(r.wall_ms)).map(r=>r.wall_ms));
   };
   const toggles=select('navigation.group');
   const byGroup=Object.fromEntries(groups.flatMap(g=>['open','close'].map(direction=>{
     const detail=g+':'+direction;return [detail,summarize(select('navigation.group',detail),5,detail)];
   })));
   const group=summarize(toggles,30,'group');
   const temperature=summarize(select('navigation.page','Temperature'),5,'Temperature');
   const overview=summarize(select('navigation.page','Overview'),5,'Overview');
   const routeSamples=select('navigation.page');
   check(routeSamples.length>=16&&routeSamples.every(r=>r.status==='PASS'),id+' route samples incomplete');
   if(mode==='2'){
     check(toggles.every(r=>r.full_runs===0&&r.ws_received_payload_bytes===0&&r.ws_sent_payload_bytes===0),id+' client group rerun or nonzero WS payload');
     check(group!==null&&group.median<=150,id+' group median exceeds 150 ms');
     for(const [detail,summary] of Object.entries(byGroup)){
       check(summary!==null&&summary.median<=150,id+' '+detail+' median exceeds 150 ms');
     }
     if(width===1280){
       check(temperature!==null&&temperature.median<=604,id+' Temperature median exceeds 604 ms');
       check(overview!==null&&overview.median<=856,id+' Overview median exceeds 856 ms');
     }
   }
   rows.push({width,mode,group,byGroup,temperature,overview,group_ws_bytes:toggles.reduce((n,r)=>n+r.ws_received_payload_bytes+r.ws_sent_payload_bytes,0)});
 }
 const comparisons=widths.map(width=>{
   const legacy=rows.find(r=>r.width===width&&r.mode==='0'), candidate=rows.find(r=>r.width===width&&r.mode==='2');
   const deltas=Object.fromEntries(['group','temperature','overview'].map(k=>[k,legacy?.[k]&&candidate?.[k]?candidate[k].median-legacy[k].median:null]));
   // Separate runners can vary; report the exact deltas and require mobile
   // parity within a predeclared 10% / 50 ms tolerance, not a waived regression.
   if(width===390&&legacy&&candidate){
     for(const k of ['temperature','overview']){
       if(legacy[k]&&candidate[k]){
         const limit=legacy[k].median+Math.max(50,legacy[k].median*.10);
         check(candidate[k].median<=limit,'390:2 '+k+' exceeds matched legacy tolerance');
       }
     }
   }
   return {width,candidate_minus_legacy_median_ms:deltas};
 });
 return {status:failures.length?'FAIL':'PASS',thresholds:{group_median_ms:150,each_group_direction_median_ms:150,desktop_temperature_median_ms:604,desktop_overview_median_ms:856,mobile_legacy_tolerance:{absolute_ms:50,relative:0.10,combine:"max"}},rows,comparisons,failures};
}
async function main(){
 const root=process.argv[2];if(!root)throw Error('Evidence directory required');
 const files=await fs.readdir(root,{recursive:true}).catch(e=>{if(e.code==='ENOENT')return [];throw e;});
 const campaigns=[];
 for(const file of files.filter(f=>path.basename(f)==='navigation-coverage.json')){
   const filename=path.join(root,file), dir=path.dirname(filename);
   const coverage=JSON.parse(await fs.readFile(filename,'utf8'));
   const operations=JSON.parse(await fs.readFile(path.join(dir,'operations.json'),'utf8').catch(e=>{if(e.code==='ENOENT')return '[]';throw e;}));
   campaigns.push({coverage,operations});
 }
 const result=assessNavigation(campaigns);
 await fs.writeFile('navigation-admission.json',JSON.stringify(result,null,2));
 console.log(JSON.stringify(result,null,2));
 if(result.status!=='PASS')process.exitCode=1;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)await main();
