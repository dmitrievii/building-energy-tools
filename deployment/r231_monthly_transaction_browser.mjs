// R2.31 HF7: a real one-click monthly transaction must activate the
// canonical dataset and expose exact provider request provenance. A heading
// or Glide accessibility checkbox text alone is never activation evidence.
import {waitForMonthlyEditor} from './r231_monthly_editor_browser.mjs';
import {clickGroupedNavigation} from './r219_navigation.mjs';
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const LOAD='Load measured GeoSphere interval';
const OVERVIEW='.st-key-_r219_nav_Overview_button button';
const EMPTY='Select at least one measured GeoSphere variable to load.';

export function verifyMonthlyRequestReferences(references,{stationId,parameters}){
  const wanted=[...new Set(parameters.map(String))].sort();
  if(!wanted.length)throw Error('No expected provider parameters');
  const records=[];
  for(const reference of [...new Set(references)]){
    let url;
    try{url=new URL(reference);}catch{continue;}
    if(!url.pathname.split('/').includes('klima-v2-1m'))continue;
    if(!url.searchParams.has('station_ids')||!url.searchParams.has('parameters'))continue;
    if(url.protocol!=='https:'||url.hostname!=='dataset.api.hub.geosphere.at')
      throw Error('Unexpected monthly provider request endpoint: '+reference);
    const station=url.searchParams.get('station_ids');
    const actual=[...new Set(url.searchParams.get('parameters').split(',').filter(Boolean))].sort();
    if(station!==String(stationId))throw Error('Activated provider station mismatch: '+station);
    if(JSON.stringify(actual)!==JSON.stringify(wanted))throw Error('Activated provider parameters mismatch: expected '+wanted+'; actual '+actual);
    const start=url.searchParams.get('start'),end=url.searchParams.get('end');
    if(!start||!end||!Number.isFinite(Date.parse(start))||!Number.isFinite(Date.parse(end))||Date.parse(start)>Date.parse(end))
      throw Error('Invalid activated provider request interval: '+reference);
    records.push({station,parameters:actual,start,end,url:url.href});
  }
  if(!records.length)throw Error('No actual monthly measurement request references in active source details');
  return records;
}

async function transactionSnapshot(frame){
  const body=await frame.locator('body').innerText({timeout:2000}).catch(()=>'');
  const alerts=await frame.locator('[data-testid="stAlert"]').filter({visible:true}).allTextContents().catch(()=>[]);
  const progress=await frame.locator('[data-testid="stProgress"]').filter({visible:true}).allTextContents().catch(()=>[]);
  return {body:body.slice(0,18000),alerts,progress,overview:await frame.locator(OVERVIEW).isVisible().catch(()=>false)};
}

export async function submitAndVerifyMonthlyActivation(page,expected,timeoutMs=180000){
  const ready=await waitForMonthlyEditor(page);
  const frame=ready.frame;
  const submit=ready.form.getByRole('button',{name:LOAD,exact:true});
  if(await submit.count()!==1)throw Error('Monthly transaction submit is ambiguous');
  if(await frame.locator(OVERVIEW).isVisible().catch(()=>false))throw Error('A dataset was already active before monthly submit');
  const before=await transactionSnapshot(frame);
  await submit.scrollIntoViewIfNeeded({timeout:10000});
  if(!await submit.isEnabled())throw Error('Monthly Load submit is disabled');
  // Exactly one explicit non-empty submit. Never repeat a possibly running
  // request, or accept a stale active dataset after a failed transaction.
  await submit.click({timeout:15000});
  const deadline=Date.now()+timeoutMs;
  let last=before,stable=0;
  while(Date.now()<deadline){
    last=await transactionSnapshot(frame);
    const freshErrors=last.alerts.filter(x=>!before.alerts.includes(x)&&/failed|incomplete|cannot be loaded|earlier than|select at least one/i.test(x));
    if(freshErrors.length)throw Error('Monthly request rejected: '+JSON.stringify(freshErrors));
    const active=await frame.locator(OVERVIEW).getAttribute('data-testid',{timeout:1000}).catch(()=>null);
    const heading=await frame.getByText('Climate overview',{exact:true}).filter({visible:true}).count().catch(()=>0);
    if(active==='stBaseButton-primary'&&heading===1){
      if(++stable>=2)break;
    }else stable=0;
    await sleep(300);
  }
  if(stable<2)throw Error('Monthly activation not observed; '+JSON.stringify(last));
  // Existing real source details, not a test-only marker: verify actual
  // provider resource, active station name and query parameters.
  await clickGroupedNavigation(frame,'Start — Climate source');
  const current=frame.getByText('Current climate: '+expected.stationName+' — GeoSphere monthly',{exact:true});
  await current.waitFor({state:'visible',timeout:60000});
  const details=frame.locator('[data-testid="stExpander"]').filter({has:frame.getByText('Data source details',{exact:true})});
  await details.waitFor({state:'visible',timeout:30000});
  const title=details.getByText('Data source details',{exact:true});
  const official=details.getByText('GeoSphere Austria | klima-v2-1m — quality-checked monthly station data for Austria',{exact:true});
  if(!await official.isVisible())await title.click({timeout:10000});
  await official.waitFor({state:'visible',timeout:30000});
  const references=await details.evaluate(el=>{
    const urls=Array.from(el.querySelectorAll('a[href]')).map(a=>a.href);
    const text=el.innerText.match(/https?:\/\/[^\s]+/g)||[];
    return [...new Set([...urls,...text])];
  });
  const requests=verifyMonthlyRequestReferences(references,expected);
  await clickGroupedNavigation(frame,'Summary — Overview');
  await frame.getByText('Climate overview',{exact:true}).filter({visible:true}).waitFor({state:'visible',timeout:60000});
  return {submitCount:1,stationId:String(expected.stationId),stationName:expected.stationName,
    resource:'klima-v2-1m',requests,overviewActivated:true};
}
