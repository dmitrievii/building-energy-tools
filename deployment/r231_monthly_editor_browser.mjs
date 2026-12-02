// R2.31 HF6: identify the actual monthly request DataEditor, never the
// last page-wide dataframe. All selection/load actions remain in callers.
const HEADING='Measured variables to load';
const LOAD='Load measured GeoSphere interval';
const CANVAS='canvas[data-testid="data-grid-canvas"]';
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

function monthlyLocators(frame){
  const form=frame.locator('[data-testid="stForm"]')
    .filter({has:frame.getByText(HEADING,{exact:true})})
    .filter({has:frame.getByRole('button',{name:LOAD,exact:true})})
    .filter({visible:true});
  const editor=form.locator('[data-testid="stDataFrame"]').filter({visible:true});
  return {frame,form,editor,canvas:editor.locator(CANVAS).filter({visible:true})};
}

async function probe(frame){
  const handles=monthlyLocators(frame);
  try{
    const forms=await handles.form.count();
    if(forms!==1)return {handles,state:{ready:false,forms}};
    const editors=await handles.editor.count();
    if(editors!==1)return {handles,state:{ready:false,forms,editors}};
    const state=await handles.editor.evaluate(el=>{
      const canvas=el.querySelector('canvas[data-testid="data-grid-canvas"]');
      const grid=el.querySelector('[role="grid"]');
      const scroller=el.querySelector('.dvn-scroller');
      const rect=canvas?.getBoundingClientRect();
      const raw=grid?.getAttribute('aria-rowcount');
      const rowCount=raw===null||raw===undefined?null:Number(raw);
      const dataRows=Array.from(grid?.querySelectorAll('tr[role="row"]')||[])
        .filter(row=>Number(row.getAttribute('aria-rowindex'))>=2 &&
          row.querySelector('[role="gridcell"]'));
      const ready=!!(canvas&&rect&&rect.width>0&&rect.height>0&&canvas.width>0&&canvas.height>0&&
        grid&&scroller&&scroller.clientWidth>0&&scroller.clientHeight>0&&
        Number.isInteger(rowCount)&&rowCount>=2&&dataRows.length>0);
      return {ready,rowCount,dataRows:dataRows.length,canvas:rect?{width:rect.width,height:rect.height}:null,
        scroller:!!scroller,grid:!!grid};
    },undefined,{timeout:1000});
    if(state.ready&&await handles.canvas.count()!==1)state.ready=false;
    if(state.ready&&!await handles.canvas.isVisible())state.ready=false;
    return {handles,state:{...state,forms,editors}};
  }catch(e){return {handles,state:{ready:false,error:String(e).slice(0,300)}};}
}

// Non-blocking sample for the existing parameter-set rerun predicates.
export async function monthlyEditorRowCount(frame){
  const {state}=await probe(frame);
  return state.ready?state.rowCount:null;
}

// Require two consecutive ready observations of the same visible editor
// before exposing it for real mouse/keyboard interaction. Reacquire frames
// during incremental Streamlit renders; never infer readiness from a title.
export async function waitForMonthlyEditor(page,timeoutMs=45000){
  const deadline=Date.now()+timeoutMs;
  let previous=null,last=[];
  while(Date.now()<deadline){
    const candidates=[];last=[];
    for(const frame of page.frames()){
      if(frame.isDetached())continue;
      try{
        const result=await probe(frame);
        last.push({url:frame.url(),...result.state});
        if(result.state.ready)candidates.push(result);
      }catch(e){last.push({url:frame.url(),error:String(e).slice(0,300)});}
    }
    if(candidates.length===1){
      const current=candidates[0];
      const signature=JSON.stringify(current.state);
      const node=await current.handles.editor.elementHandle({timeout:1000}).catch(()=>null);
      if(node){
        const same=previous&&previous.frame===current.handles.frame&&previous.signature===signature&&
          await node.evaluate((el,old)=>el===old,previous.node).catch(()=>false);
        if(previous)await previous.node.dispose().catch(()=>{});
        previous=null;
        if(same){
          await node.dispose().catch(()=>{});
          return current.handles;
        }
        previous={frame:current.handles.frame,signature,node};
      }else if(previous){await previous.node.dispose().catch(()=>{});previous=null;}
    }else if(previous){await previous.node.dispose().catch(()=>{});previous=null;}
    await sleep(180);
  }
  if(previous)await previous.node.dispose().catch(()=>{});
  throw new Error('Monthly DataEditor did not become uniquely ready: '+JSON.stringify(last));
}
