import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import {spawn} from 'node:child_process';
import readline from 'node:readline';
import assert from 'node:assert/strict';
const width=Number(process.env.IGE_R247D_WIDTH||1280);
const out='artifacts/r247d-ui';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width,height:900},locale:'en-US',acceptDownloads:true});
const result=[];
async function ready(ordinals,mode){
 const h=await page.waitForFunction(({ordinals,mode})=>{
  const gs=[...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')].filter(g=>g.getBoundingClientRect().width>0&&g._fullLayout?.meta?.r247d_panel);
  if(gs.length!==ordinals.length)return false;
  const rows=[];
  for(let k=0;k<gs.length;k++){
   const g=gs[k],m=g._fullLayout.meta.r247d_panel,t=g.data?.[0];
   if(m.ordinal!==ordinals[k]||m.mode!==mode||!t)return false;
   let parity=true;const i=m.ordinal-1;
   for(let j=0;j<t.x.length;j++){
    const x=t.x[j],y=t.y[j];
    if(x===null){if(y!==null&&!Number.isNaN(y))parity=false;continue;}
    const r=(Date.parse(x)-Date.UTC(1980,0,1))/3600000;
    if(!Number.isInteger(r)||r<0||r>=411456){parity=false;continue;}
    if(r%157===i){if(y!==null&&!Number.isNaN(y))parity=false;}
    else if(typeof y!=='number'||Math.abs(y-Math.round((10+Math.sin(r*.01+i)*20)*10000)/10000)>1e-8)parity=false;
   }
   rows.push({...m,actual_vertices:t.x.length,connectgaps:t.connectgaps,source_value_parity:parity});
  }
  return rows;
 },{ordinals,mode},{timeout:120000});
 const r=await h.jsonValue();await h.dispose();
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 assert(r.every(x=>x.source_value_parity&&x.actual_vertices===x.vertices&&!x.connectgaps));
 assert.equal(await page.getByTestId('stException').count(),0);
 return r;
}
async function choose(widget,value){
 const opt=page.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const combo=widget.getByRole('combobox').filter({visible:true});
 for(const open of [
  async()=>{const b=widget.locator('button[aria-haspopup="listbox"]').filter({visible:true});if(await b.count()===1&&await b.getAttribute('aria-expanded')!=='true')await b.click({timeout:4000});},
  async()=>{await combo.focus();await combo.press('ArrowDown');},
  async()=>{await combo.click({timeout:4000});},
  async()=>{await widget.locator('[data-baseweb="select"]').click({timeout:4000});}
 ]){
  if(await opt.count()===1)break;
  try{await open();await opt.waitFor({state:'visible',timeout:3000});}catch{}
 }
 assert.equal(await opt.count(),1,'Native page selection unavailable '+value);
 await opt.click({timeout:5000});
}
async function snapshot(name,ordinals,mode,action){
 const t=performance.now();await action();
 const panels=await ready(ordinals,mode);
 result.push({operation:name,wall_seconds:(performance.now()-t)/1000,panels});
 console.log('R247D UI '+JSON.stringify(result.at(-1)));
}
try{
 await snapshot('overview',[1,2],'extrema',()=>page.goto('http://127.0.0.1:8513'));
 await snapshot('last-page',[5,6],'extrema',()=>choose(page.locator('[class*="st-key-_r247d_page_"]').filter({visible:true}).first(),'3'));
 await snapshot('detail',[5,6],'exact',()=>page.getByText('Detail period',{exact:true}).click());
 assert(result.at(-1).panels.every(p=>p.source_rows<=168));
 const trigger=page.getByTestId('stPopoverButton').filter({hasText:'⇩'}).filter({visible:true}).first();
 const prepare=page.getByRole('button',{name:'Prepare download',exact:true}).filter({visible:true});
 const widget=page.locator('.st-key-mem_r2_export_r247d_1_type').filter({visible:true});
 const download=page.getByRole('button',{name:'Download',exact:true}).filter({visible:true});
 await trigger.click();await prepare.waitFor({state:'visible',timeout:30000});
 await widget.waitFor({state:'visible',timeout:30000});
 const text=await widget.evaluate(el=>[el.innerText,...[...el.querySelectorAll('input,[role="combobox"],button')].map(x=>[x.value,x.innerText,x.getAttribute('aria-label')].join(' '))].join(' '));
 assert(/filtered.*zip/i.test(text),'Exact ZIP not selected by default: '+text);
 const start=performance.now();await prepare.click();
 await page.waitForFunction(()=>[...document.querySelectorAll('[data-testid="stDownloadButton"]')].some(e=>e.textContent.includes('Download')),null,{timeout:180000}).catch(()=>{});
 if(!await download.isVisible()&&!await prepare.isVisible())await trigger.click();
 await download.waitFor({state:'visible',timeout:180000});
 const pending=page.waitForEvent('download',{timeout:120000});await download.click();
 const file=await pending,save=out+'/exact.zip';await file.saveAs(save);
 assert(file.suggestedFilename().endsWith('_filtered.zip'));
 const size=(await fs.stat(save)).size;
 const proc=spawn('unzip',['-p',save,'filtered_native.csv'],{stdio:['ignore','pipe','pipe']});
 const exited=new Promise((resolve,reject)=>{proc.on('error',reject);proc.on('close',resolve);});
 let rows=0,missing=0,col=null;
 for await(const line of readline.createInterface({input:proc.stdout,crlfDelay:Infinity})){
  if(col===null){
   col=Object.fromEntries(line.replace(/^\uFEFF/,'').split(',').map((x,i)=>[x,i]));
   for(const k of ['timestamp','value','series','source_code','time_kind','unit','resolution','aggregation'])assert(Number.isInteger(col[k]));
   continue;
  }
  const i=Math.floor(rows/411456),j=rows%411456,cells=line.split(',');
  assert(i<6);assert.equal(cells[col.series],'T'+i);assert.equal(cells[col.source_code],String(i));
  assert.equal(Date.parse(cells[col.timestamp]),Date.UTC(1980,0,1)+j*3600000);
  assert.equal(cells[col.time_kind],'reference_label');assert.equal(cells[col.unit],'°C');
  assert.equal(cells[col.resolution],'hourly');assert.equal(cells[col.aggregation],'mean');
  if(j%157===i){assert.equal(cells[col.value],'');missing++;}
  else assert(cells[col.value]!==''&&Math.abs(Number(cells[col.value])-Math.round((10+Math.sin(j*.01+i)*20)*10000)/10000)<=1e-8);
  rows++;
 }
 assert.equal(await exited,0);assert.equal(rows,6*411456);
 const exact_export={status:'PASS',rows,missing,bytes:size,source_value_parity:'PASS',timestamp_parity:'PASS',series:6,visible:[5,6],viewport:'detail',wall_seconds:(performance.now()-start)/1000};
 await fs.unlink(save);
 await page.keyboard.press('Escape');if(await prepare.isVisible())await trigger.click();
 await snapshot('reset',[5,6],'extrema',()=>page.getByText('Full period',{exact:true}).click());
 await snapshot('single-panel',[1],'extrema',()=>choose(page.locator('[class*="st-key-_r247d_size_"]').filter({visible:true}).first(),'1'));
 await fs.writeFile(out+'/result.json',JSON.stringify({width,result,exact_export},null,2));
 console.log('R247D UI FINAL '+JSON.stringify({width,result,exact_export}));
}catch(e){
 const diagnostics={error:String(e),body:(await page.locator('body').innerText()).slice(0,20000),result};
 await fs.writeFile(out+'/failure.json',JSON.stringify(diagnostics,null,2));console.error('R247D UI FAILURE '+JSON.stringify(diagnostics));
 await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});throw e;
}finally{await browser.close();}
