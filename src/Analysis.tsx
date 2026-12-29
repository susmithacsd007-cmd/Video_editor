import {useEffect,useRef,useState} from 'react'
import {ScanLine} from 'lucide-react'
import type {components} from './schema'
import './analysis.css'

type Report=components['schemas']['Report']
const stamp=(t:number)=>Math.floor(t/60)+':'+(t%60).toFixed(2).padStart(5,'0')

export function Analysis({url,seek,reportReady}:{reportReady:(report:Report)=>void,url:string,seek:(t:number)=>void}){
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
      reportReady(report)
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
  const [answer,respond]=useState('')
  function ask(text:string){
    const q=text.toLowerCase()
    if(/style|energetic|cinematic/.test(q)){
      const panel=document.querySelector<HTMLDetailsElement>('.creative')
      if(panel){panel.open=true;panel.scrollIntoView({block:'nearest'})}
      respond('Choose a style, then review its draft before approving.')
      return
    }
    if(result?.status!=='done'){respond('Choose Analyse source first.');return}
    const kind=/pause|quiet|silen/.test(q)?'Silence':/scene|shot|cut/.test(q)?'Scene boundary':
      /caption|transcri/.test(q)?'Transcript':/speak|voice|speech/.test(q)?'Voice activity':
      /repeat|retake/.test(q)?'Possible repeated take':/blur/.test(q)?'Possible blur':''
    if(!kind){respond('Ask about pauses, scenes, speech, captions, repeats, blur or styles.');return}
    const matches=events.filter(e=>e.kind===kind)
    choose(matches.length?kind:'')
    if(matches.length)seek(matches[0].start)
    respond(matches.length?matches.length+' matches. Showing the first at '+stamp(matches[0].start)+'. '+
      (kind==='Silence'?'Review Cuts on the video track. Quiet spans under 1.2s or overlapping speech are skipped.':kind==='Transcript'?'Use Add transcript captions to place cues on the timeline.':'Select another result to seek.'):'No matches for '+kind.toLowerCase()+'.')
  }
  return <div className="intel">
    <div className="flex items-center justify-between gap-2">
      <strong>AI assistant</strong>
      <button disabled={pending} onClick={()=>load(true)}><ScanLine size={16}/>
        {result?.status==='done'?'Analyse again':'Analyse source'}</button>
    </div>
    <form className="ask" onSubmit={e=>{e.preventDefault();ask(String(new FormData(e.currentTarget).get('question')))}}><input name="question" aria-label="Ask Simple" placeholder="Find pauses or scenes…"/><button>Ask</button></form>
    <p role="status">{answer||'Local commands · Ask about speech, cuts or styles.'}</p>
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

