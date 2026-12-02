import {verifyMonthlyRequestReferences} from './r231_monthly_transaction_browser.mjs';
// Browser regression for the shared readiness contract, including unrelated
// tables, incremental Glide mounting, detached nodes and ambiguous forms.
import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
import {waitForMonthlyEditor,monthlyEditorRowCount} from './r231_monthly_editor_browser.mjs';
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const page=await browser.newPage();
const title='<h4>Measured variables to load</h4>';
const submit='<button>Load measured GeoSphere interval</button>';
const shell='<div data-testid="stDataFrame" id="target" style="width:400px;height:160px"></div>';
const full='<div class="dvn-scroller" style="width:380px;height:140px"><canvas data-testid="data-grid-canvas" width="360" height="120"></canvas><table role="grid" aria-rowcount="4"><tbody><tr role="row" aria-rowindex="2"><td role="gridcell">false</td><td role="gridcell">Mean temperature</td></tr></tbody></table></div>';
const form=content=>'<div data-testid="stForm">'+title+content+submit+'</div>';
try{
 await page.setContent('<div data-testid="stDataFrame">station metadata</div>'+form(shell)+'<div data-testid="stDataFrame" id="unrelated">unrelated final table</div>');
 assert.equal(await monthlyEditorRowCount(page.mainFrame()),null);
 // A heading and a table shell must not satisfy the ready contract.
 await assert.rejects(waitForMonthlyEditor(page,400),/did not become uniquely ready/);
 await page.evaluate(html=>setTimeout(()=>{const old=document.querySelector('#target');const fresh=old.cloneNode(false);fresh.innerHTML=html;old.replaceWith(fresh);},350),full);
 const result=await waitForMonthlyEditor(page,5000);
 assert.equal(await result.editor.getAttribute('id'),'target');
 assert.equal(await monthlyEditorRowCount(page.mainFrame()),4);
 assert.equal(await result.canvas.count(),1);
 // Two simultaneous candidates must fail closed, not choose by DOM order.
 await page.evaluate(()=>{const f=document.querySelector('[data-testid="stForm"]');f.after(f.cloneNode(true));});
 await assert.rejects(waitForMonthlyEditor(page,400),/did not become uniquely ready/);
 console.log('HF6 shared DataEditor browser contract PASS');
 const expected={stationId:'105',parameters:['rf_mittel','p','tl_mittel']};
 const reference='https://dataset.api.hub.geosphere.at/v1/station/historical/klima-v2-1m?station_ids=105&parameters=rf_mittel%2Cp%2Ctl_mittel&start=2020-01-01T00%3A00%3A00Z&end=2025-12-31T23%3A59%3A00Z';
 assert.equal(verifyMonthlyRequestReferences([reference],expected).length,1);
 assert.throws(()=>verifyMonthlyRequestReferences([reference.replace('station_ids=105','station_ids=106')],expected),/station mismatch/);
 assert.throws(()=>verifyMonthlyRequestReferences([reference.replace('%2Cp','')],expected),/parameters mismatch/);
 assert.throws(()=>verifyMonthlyRequestReferences([reference.replace('%2Cp','%2Cp%2Cp_flag')],expected),/parameters mismatch/);
 assert.throws(()=>verifyMonthlyRequestReferences([reference.replace('klima-v2-1m','klima-v2-1h')],expected),/No actual monthly/);
 assert.throws(()=>verifyMonthlyRequestReferences([],expected),/No actual monthly/);
 console.log('HF7 exact monthly transaction provenance contract PASS');
}finally{await browser.close();}
