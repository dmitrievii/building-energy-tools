// R2.46A bounded browser-side operation census; no query text or URLs saved.
import fs from 'node:fs/promises';
import {performance} from 'node:perf_hooks';
export const active=process.env.IGE_R246A_CENSUS==='1';
const dir='artifacts/r246a',records=[],pages=new WeakMap(),allPages=[];
const selector='.st-key-_r246a_pipeline_receipt';
export async function attach(p){
 if(!active||pages.has(p))return;
 const state={viewport:p.viewportSize(),http:0,wsIn:0,wsOut:0,runs:[],last:null};
 pages.set(p,state);allPages.push(state);
 const cdp=await p.context().newCDPSession(p);
 await cdp.send('Network.enable');
 cdp.on('Network.loadingFinished',e=>state.http+=e.encodedDataLength||0);
 const bytes=e=>e.response.opcode===2?Buffer.from(e.response.payloadData,'base64').length:Buffer.byteLength(e.response.payloadData||'');
 cdp.on('Network.webSocketFrameReceived',e=>state.wsIn+=bytes(e));
 cdp.on('Network.webSocketFrameSent',e=>state.wsOut+=bytes(e));
 await p.exposeBinding('__r246aReceive',(_,r)=>accept(state,r));
 await p.addInitScript(({selector})=>{
   if(window!==window.top)return;
   let last=null;
   function sample(){
     const elements=[...document.querySelectorAll(selector)].filter(e=>e.getClientRects().length);
     if(elements.length!==1)return;
     try{
       const r=JSON.parse(elements[0].innerText);
       if(r.run&&r.run!==last){last=r.run;window.__r246aReceive(r).catch(()=>{});}
     }catch{}
   }
   new MutationObserver(sample).observe(document,{subtree:true,childList:true,characterData:true});
 },{selector});
}
function accept(state,r){
 if(!r?.run||state.runs.some(v=>v.run===r.run))return;
 state.last=r.run;state.runs.push(r);
 if(state.runs.length>512)state.runs.shift();
}
export async function receipt(p){
 const h=await p.waitForFunction(selector=>{
   const els=[...document.querySelectorAll(selector)].filter(e=>e.getClientRects().length);
   if(els.length!==1)return false;
   try{return JSON.parse(els[0].innerText);}catch{return false;}
 },selector,{timeout:180000});
 try{const r=await h.jsonValue();accept(pages.get(p),r);return r;}finally{await h.dispose();}
}
// Independently identify script completion, active view, chart readiness and
// activity. Only charts in the active view are required to be painted.
export function readiness(snapshot,previous,page=null,options={}){
 const r=snapshot.receipt;
 const fresh=!!r?.run&&(options.expectedRun?r.run===options.expectedRun:r.run!==previous);
 const currentPage=fresh&&(!page||r.page===page);
 const source=currentPage&&(!options.sourceKind||r.source_kind===options.sourceKind);
 const selectedTab=!options.tab||snapshot.selectedTabs.includes(options.tab);
 const visible=snapshot.charts.filter(c=>c.visible);
 const chartMatching=visible.every(c=>c.rendered&&c.run===r?.run);
 const tableView=!!snapshot.visibleContent&&
   (snapshot.hiddenCharts>0||snapshot.selectedTabs.length>0||snapshot.closedExpanders>0);
 const chartScope=visible.length>0||(!options.requireChart&&
   (r?.charts===0||(r?.charts>0&&tableView)));
 const gates={fresh,currentPage,source,selectedTab,chartMatching,chartScope,
   quiet:snapshot.busy===0,noException:snapshot.exceptions===0};
 return {ready:Object.values(gates).every(Boolean),gates,
   scope:visible.length?'visible-charts':r?.charts>0?'active-nonchart-view':'no-charts-published',
   visibleCharts:visible.length,hiddenCharts:snapshot.hiddenCharts};
}
async function inspectReady(p){
 return p.evaluate(selector=>{
   const visible=e=>{
     const b=e.getBoundingClientRect(),s=getComputedStyle(e);
     return b.width>0&&b.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&!e.closest('[hidden],[aria-hidden="true"]');
   };
   const els=[...document.querySelectorAll(selector)].filter(visible);
   let receipt=null;
   if(els.length===1){try{receipt=JSON.parse(els[0].innerText);}catch{}}
   const root=document.querySelector('[data-testid="stMainBlockContainer"]')||document;
   const charts=[...root.querySelectorAll('[data-testid="stPlotlyChart"]')].map(e=>{
     const g=e.querySelector('.js-plotly-plot');
     return {visible:visible(e),rendered:!!(g?._fullLayout&&g?.calcdata&&g.getBoundingClientRect().width>0&&g.getBoundingClientRect().height>0),
       run:g?._fullLayout?.meta?.r246a_run_id??null};
   });
   const tabs=[...root.querySelectorAll('[role="tab"][aria-selected="true"]')].filter(visible);
   const activePanels=[...root.querySelectorAll('[role="tabpanel"]')].filter(visible);
   const contentSelector='[data-testid="stDataFrame"],[data-testid="stTable"],[data-testid="stMetric"],[data-testid="stAlert"],[data-testid="stMarkdownContainer"]';
   // An active table, text or metric is a legitimate result, even if other
   // tabs contain already-published charts. Never infer rendered hidden charts.
   const visibleContent=(activePanels.length?activePanels:[root]).some(panel=>
     [...panel.querySelectorAll(contentSelector)].some(visible));
   return {receipt,receiptCount:els.length,charts,hiddenCharts:charts.filter(c=>!c.visible).length,
     selectedTabs:tabs.map(e=>e.innerText.trim()),visibleContent,
     closedExpanders:[...root.querySelectorAll('details:not([open])')].filter(visible).length,
     busy:[...document.querySelectorAll('[data-testid="stStatusWidget"]')].filter(visible).length,
     exceptions:[...document.querySelectorAll('[data-testid="stException"]')].filter(visible).length};
 },selector);
}
export async function ready(p,previous,page=null,options={}){
 const started=performance.now(),deadline=started+180000,milestones={};
 let last=null;
 try{
   while(performance.now()<deadline){
     const snapshot=await inspectReady(p);
     const state=readiness(snapshot,previous,page,options);
     for(const [key,value] of Object.entries(state.gates)){
       if(value&&!(key in milestones))milestones[key]=performance.now()-started;
     }
     last={expectedPage:page,expectedSource:options.sourceKind??null,expectedTab:options.tab??null,
       expectedRun:options.expectedRun??null,receiptCount:snapshot.receiptCount,
       receipt:snapshot.receipt?{run:snapshot.receipt.run,page:snapshot.receipt.page,source_kind:snapshot.receipt.source_kind,charts:snapshot.receipt.charts}:null,
       selectedTabs:snapshot.selectedTabs,charts:snapshot.charts,visibleContent:snapshot.visibleContent,
       busy:snapshot.busy,exceptions:snapshot.exceptions,...state,milestones};
     if(snapshot.receipt)accept(pages.get(p),snapshot.receipt);
     if(snapshot.exceptions)throw Error('Visible application exception');
     if(state.ready){
       await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
       const confirmed=await inspectReady(p);
       const final=readiness(confirmed,previous,page,options);
       if(final.ready&&confirmed.receipt.run===snapshot.receipt.run){
         const proof={...last,ready_ms:performance.now()-started};
         pages.get(p).lastReadiness=proof;
         console.log('R246A READINESS '+JSON.stringify(proof));
         return confirmed.receipt;
       }
     }
     await p.waitForTimeout(50);
   }
   throw Error('Readiness timeout: '+JSON.stringify(last));
 }catch(e){
   pages.get(p).lastReadiness={...last,failed:true};
   console.log('R246A READINESS FAILURE '+JSON.stringify(last));
   throw e;
 }
}
export function transportSnapshot(p){
 const s=pages.get(p);
 if(!s)throw Error('Missing census page attachment');
 return {http:s.http,wsIn:s.wsIn,wsOut:s.wsOut};
}
export async function track(p,label,fn,{boundary='existing qualified helper',detail=null}={}){
 if(!active)return fn();
 await attach(p);
 const st=pages.get(p),prior=st.last,net=[st.http,st.wsIn,st.wsOut],start=performance.now();
 const readinessBefore=st.lastReadiness;
 let error=false;
 try{return await fn();}
 catch(e){error=true;throw e;}
 finally{
   const ms=performance.now()-start;
   const i=st.runs.findIndex(r=>r.run===prior);
   const runs=prior===null?st.runs.slice():i>=0?st.runs.slice(i+1):[];
   const record={label,detail,boundary,viewport:st.viewport,wall_ms:ms,status:error?'FAIL':'PASS',
     full_runs:runs.length,server_ms:runs.reduce((a,r)=>a+1000*r.server_seconds,0),
     http_encoded_bytes:st.http-net[0],ws_received_payload_bytes:st.wsIn-net[1],ws_sent_payload_bytes:st.wsOut-net[2],
     run_ids:runs.map(r=>r.run),receipt_history_truncated:prior!==null&&i<0,
     readiness:st.lastReadiness!==readinessBefore?st.lastReadiness:null};
   records.push(record);
   console.log('R246A OPERATION '+JSON.stringify(record));
 }
}
export function distribution(values){
 if(!values.length)return null;
 const a=[...values].sort((a,b)=>a-b),n=a.length;
 return {n,min:a[0],median:n%2?a[(n-1)/2]:(a[n/2-1]+a[n/2])/2,p95:n>=5?a[Math.ceil(.95*n)-1]:null,max:a[n-1]};
}
export async function save(){
 if(!active)return;
 await fs.mkdir(dir,{recursive:true});
 const groups=new Map();
 for(const r of records){
   if(r.status!=='PASS')continue;
   const key=JSON.stringify([r.label,r.detail,r.boundary,r.viewport]);
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key).push(r.wall_ms);
 }
 const summary=[...groups].map(([key,v])=>({identity:JSON.parse(key),...distribution(v)}));
 await fs.writeFile(dir+'/operations.json',JSON.stringify(records,null,2));
 await fs.writeFile(dir+'/runs.json',JSON.stringify(allPages.map(p=>({viewport:p.viewport,runs:p.runs})),null,2));
 await fs.writeFile(dir+'/distributions.json',JSON.stringify(summary,null,2));
}

// Qualification route admission: only the legacy geographic and live EPW
// release paths require the generated file catalogue. Do not mask a missing
// fixture for those routes; local EPW navigation does not consume it.
export function requiresCatalogueFixture({navigationCensusOnly=false,swissOnly=false,r235Country='',continuityOnly=false,compareOnly=false}={}){
 return !(navigationCensusOnly||swissOnly||r235Country||continuityOnly||compareOnly);
}

// Qualification-only classification; exact station identity and a new receipt
// are independently required. No retry for HTTP status, corrupt data or parsing.
export function retryableEpwAcquisition(outcome){
 return outcome?.status==='error'&&['ConnectTimeout','ReadTimeout'].includes(outcome.type);
}
