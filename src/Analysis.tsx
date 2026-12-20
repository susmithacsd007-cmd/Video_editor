import {useEffect,useRef,useState} from 'react'
import {ScanLine} from 'lucide-react'
import type {components} from './schema'
import './analysis.css'

type Report=components['schemas']['Report']
const stamp=(t:number)=>Math.floor(t/60)+':'+(t%60).toFixed(2).padStart(5,'0')

export function Analysis({url,seek}:{url:string,seek:(t:number)=>void}){
  const [result,set]=useState<Report>()
  const [filter,choose]=useState('')
  const [error,fail]=useState('')
  const [pending,wait]=useState(true)
  const controller=useRef<AbortController|null>(null)
  const timer=useRef<number>(0)
  async function load(start=false){
    clearTimeout(timer.current)
    controller.current?.abort()
    const ctrl=new AbortController()
    controller.current=ctrl
    wait(true);fail('')
    if(start)choose('')
    try{
      const response=await fetch(url,{method:start?'POST':'GET',signal:ctrl.signal})
      if(!response.ok)throw Error()
      const report:Report=await response.json()
      if(ctrl.signal.aborted)return
      set(report)
      if(report.status==='running')timer.current=window.setTimeout(()=>load(),800)
      else wait(false)
    }catch{
      if(!ctrl.signal.aborted){fail('Could not retrieve analysis. Check the local server.');wait(false)}
    }
  }
  useEffect(()=>{
    void load()
    return ()=>{controller.current?.abort();clearTimeout(timer.current)}
  },[url])
  const events=result?.events||[]
  return <div className="intel">
    <div className="flex items-center justify-between gap-2">
      <strong>Simple Intelligence</strong>
      <button disabled={pending} onClick={()=>load(true)}><ScanLine size={16}/>
        {result?.status==='done'?'Analyse again':'Analyse source'}</button>
    </div>
    {error&&<button role="alert" onClick={()=>load()}>{error} Retry</button>}
    {result?.status==='running'&&<div role="status"><p>{result.stage} · {result.progress}%</p>
      <progress max={100} value={result.progress}/></div>}
    {result?.status==='failed'&&<p role="alert">{result.stage}</p>}
    {result?.status==='done'&&<>
      <p>{result.frames} frames decoded · {result.samples} motion samples</p>
      {result.warnings.map(w=><p key={w}>{w}</p>)}
      <details><summary>Contact sheet</summary><img src={url+'/sheet'} alt="Representative scenes with start times"/></details>
      <div className="flex items-center gap-2">
        <select aria-label="Analysis filter" value={filter} onChange={e=>choose(e.target.value)}>
          <option value="">All results ({events.length})</option>
          {[...new Set(events.map(e=>e.kind))].map(k=><option key={k}>{k}</option>)}
        </select>
        <span>Click to seek</span>
      </div>
      <div className="findings">
        {events.filter(e=>!filter||filter===e.kind).map((e,i)=>
          <button key={i} onClick={()=>seek(e.start)}>
            <time>{stamp(e.start)}{e.end>e.start?' – '+stamp(e.end):''}</time>
            {e.thumbnail!=null&&<img loading="lazy" src={url+'/'+e.thumbnail} alt="Scene thumbnail"/>}
            <div><strong>{e.kind}</strong> <em>{e.uncertain?'Estimate':'Detected'}</em>
              <p>{e.detail}</p></div>
          </button>)}
      </div>
      <p>Angle changes are hypotheses. No camera or speaker identities are inferred.</p>
    </>}
  </div>
}

