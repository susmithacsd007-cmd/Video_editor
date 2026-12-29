import {useState} from 'react'
import type {components} from './schema'

type Models=components['schemas']
type Item=Models['Suggestion']
const seconds=(value:number)=>Number((value/1e6).toFixed(6))+'s'

export function Suggestions({items,assets,decide,refresh,busy,stop}:{
  items:Item[],assets:Models['MediaAsset'][],busy:boolean,
  decide:(action:'approve'|'reject',ids:string[],source_in?:number,source_out?:number)=>void,refresh:()=>void,stop:()=>void
}){
  const [checked,check]=useState<string[]>([])
  const [preview,show]=useState('')
  const chosen=items.filter(i=>checked.includes(i.id))
  const total=chosen.reduce((sum,s)=>sum+s.timeline_end-s.timeline_start,0)
  function submit(action:'approve'|'reject',ids:string[]){
    show('')
    decide(action,ids)
  }
  return <fieldset className="review" disabled={busy}>
    <div className="tools">
      <strong>Suggested cuts · {items.length}</strong>
      <button onClick={refresh}>Refresh suggestions</button>
      {!!items.length&&<>
        <button onClick={()=>check(checked.length===items.length?[]:items.map(i=>i.id))}>
          {checked.length===items.length?'Clear selection':'Select all'}
        </button>
        <button disabled={!chosen.length} onClick={()=>submit('approve',checked)}>Approve selected ({chosen.length})</button>
        <button disabled={!chosen.length} onClick={()=>submit('reject',checked)}>Reject selected</button>
      </>}
    </div>
    {items.length?<p>Each cut moves later video earlier. Separate audio and captions stay fixed.
      {chosen.length>0&&' Selected duration: '+seconds(total)+'. Overlapping cuts cannot be combined.'}</p>:
      <p>No pending cuts. Analyse a source, add it to the video track, then review the highlighted ranges.</p>}
    <div className="max-h-96 overflow-auto">
      {items.map(s=>{
        const label=assets.find(a=>a.id===s.media)?.name||s.media
        return <div id={"cut-"+s.id} className="proposal" key={s.id}>
          <label className="flex gap-3 items-center">
            <input type="checkbox" checked={checked.includes(s.id)}
              onChange={e=>check(e.target.checked?[...checked,s.id]:checked.filter(id=>id!==s.id))}/>
            <strong className="break-all">Cut {seconds(s.start)} – {seconds(s.end)} · {label}</strong>
            <span className="ml-auto">{s.confidence} confidence</span>
          </label>
          <p>{s.reason}</p>
          <details><summary>Adjust source range</summary>
            <form className="tools" onSubmit={e=>{
              e.preventDefault()
              const data=new FormData(e.currentTarget)
              decide('approve',[s.id],Math.round(Number(data.get('from'))*1e6),Math.round(Number(data.get('to'))*1e6))
            }}>
              <label>From (s)<input required name="from" type="number" min="0" step="0.000001" defaultValue={s.start/1e6}/></label>
              <label>To (s)<input required name="to" type="number" min="0" step="0.000001" defaultValue={s.end/1e6}/></label>
              <button>Approve adjusted cut</button>
            </form>
          </details>
          <p>Timeline {seconds(s.timeline_start)} · Remove {seconds(s.timeline_end-s.timeline_start)}</p>
          <div className="tools mt-2">
            <button onClick={()=>{stop();show(preview===s.id?'':s.id)}}>{preview===s.id?'Close preview':'Preview cut'}</button>
            <button onClick={()=>submit('approve',[s.id])}>Approve</button>
            <button onClick={()=>submit('reject',[s.id])}>Reject</button>
          </div>
          {preview===s.id&&<video className="mt-2 w-full max-h-48 bg-black" controls autoPlay playsInline
            src={s.preview} onPlay={e=>{
              const v=e.currentTarget
              if(v.currentTime>=s.end/1e6||v.currentTime<s.start/1e6)v.currentTime=s.start/1e6
            }} onTimeUpdate={e=>{if(e.currentTarget.currentTime>=s.end/1e6)e.currentTarget.pause()}}/>}
        </div>
      })}
    </div>
  </fieldset>
}

