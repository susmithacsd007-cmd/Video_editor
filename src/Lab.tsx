import {useState} from 'react'
type Sample={start:number,end:number,label:string|null,features:Record<string,number>,baseline:string,prediction:string|null}
type Data={items:Sample[],report:string,recording:string,model:string|null,total:number}

export function Lab({url}:{url:string}){
  const [data,set]=useState<Data>()
  const [index,select]=useState(0)
  const [recording,tag]=useState('')
  const [raw,confirm]=useState(false)
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const row=data?.items[index]
  async function load(label?:string){
    wait(true);fail('')
    try{
      if(label&&row){
        const r=await fetch(url+'/lab',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({start:row.start,end:row.end,raw,recording,label,report:data?.report})})
        if(!r.ok)throw Error((await r.json()).detail)
      }
      const response=await fetch(url+'/lab')
      if(!response.ok)throw Error((await response.json()).detail)
      const next:Data=await response.json()
      set(next);tag(next.recording||recording)
      select(Math.min(index,next.items.length-1))
    }catch(e){fail((e as Error).message)}finally{wait(false)}
  }
  return <details className="panel lab" onToggle={e=>{
    if(e.currentTarget.open)void load()
    else e.currentTarget.querySelector('video')?.pause()
  }}>
    <summary>Learning Lab · experimental</summary>
    <p>Label only raw footage you can use for training. Use one recording ID for all excerpts and re-encodes. Labels do not edit the timeline.</p>
    {error&&<p role="alert">{error}</p>}
    <button className="p-2 my-2" disabled={busy} onClick={()=>load()}>Refresh segments</button>
    {data&&row&&<fieldset disabled={busy}>
      <p>{data.total} labels across this workspace · {data.model?'Model '+data.model:'Rules only · no active model'}</p>
      <label>Recording ID<input value={recording} disabled={!!data.recording} onChange={e=>tag(e.target.value)}/></label>
      <label className="flex gap-2"><input type="checkbox" checked={raw} onChange={e=>confirm(e.target.checked)}/>Authorised raw footage</label>
      <select aria-label="Training segment" value={index} onChange={e=>select(+e.target.value)}>
        {data.items.map((s,i)=><option key={i} value={i}>{s.start}s – {s.end}s · {s.label||'Unlabelled'}</option>)}
      </select>
      <video key={index} className="w-full max-h-56" controls src={url+'/preview.mp4#t='+row.start+','+row.end}
        onPlay={e=>{const v=e.currentTarget;if(v.currentTime>=row.end||v.currentTime<row.start)v.currentTime=row.start}}
        onTimeUpdate={e=>{if(e.currentTarget.currentTime>=row.end)e.currentTarget.pause()}}/>
      <div className="tools my-3">
        {['retain','review','remove','clear'].map(label=><button key={label} disabled={!raw||!recording.trim()}
          onClick={()=>load(label)}>{label==='remove'?'Suggest removal':label}</button>)}
        <button disabled={index+1>=data.items.length} onClick={()=>select(index+1)}>Next segment</button>
      </div>
      <p>Human label · {row.label||'Unlabelled'}</p>
      <details><summary>Compare recommendations and features</summary>
        <p>Rules · {row.baseline}　Classifier · {row.prediction||'Unavailable'}</p>
        {Object.entries(row.features).map(([k,v])=><p key={k}>{k.replaceAll('_',' ')} · {v}</p>)}
      </details>
    </fieldset>}
  </details>
}
