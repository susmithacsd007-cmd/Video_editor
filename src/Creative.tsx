import {useEffect,useState} from 'react'
import type {components} from './schema'
import {References,type LibraryData,type Profile} from './References'
type M=components['schemas']
type Draft={token:string,notes:string[],shots:{start:number,media:string,source_in:number,source_out:number}[],url?:string}
export function Creative({url,assets,source,state,apply,stop,busy}:{
  url:string,assets:M['MediaAsset'][],source?:M['MediaAsset'],state:M['State'],busy:boolean,
  apply:(fields:Partial<M['Command']>)=>void,stop:()=>void
}){
  const styles=url.replace(/timeline$/,'styles')
  const [data,set]=useState<LibraryData>()
  const [style,select]=useState<Profile>()
  const [draft,show]=useState<Draft>()
  const [error,fail]=useState('')
  const [pending,wait]=useState(false)
  const [cmd,remember]=useState<Partial<M['Command']>>()
  async function load(){
    try{
      const response=await fetch(styles)
      if(!response.ok)throw Error('Library unavailable')
      set(await response.json())
      select(undefined);show(undefined)
    }catch(e){fail((e as Error).message)}
  }
  useEffect(()=>{void load()},[styles])
  async function review(form:HTMLFormElement,preview:boolean){
    if(!style)return
    const values=new FormData(form)
    const payload={action:'creative',revision:state.revision,suggestions:values.getAll('cuts'),
      choice:{style:style.name,pace:Number(values.get('pace')),opening:values.get('opening'),
        intro:values.get('intro'),ending:values.get('ending'),grade:values.has('grade'),captions:values.get('captions'),join:values.get('join'),music:values.get('music')}}
    stop();wait(true);fail('');show(undefined)
    try{
      const r=await fetch(url+'/draft?preview='+preview,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
      const d=await r.json()
      if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Check the selected values.')
      remember({...payload,token:d.token} as Partial<M['Command']>);show(d)
    }catch(e){fail((e as Error).message)}finally{wait(false)}
  }
  return <>
    {data&&<References url={styles} data={data} media={source?.music?undefined:source?.id} reload={load}/>}
    <details className="panel creative">
      <summary>Creative choices</summary>
      <p>Choose a starting point. Only approval changes the timeline.</p>
      <fieldset disabled={busy||pending}>
        <div className="grid gap-2 sm:grid-cols-3 my-3">
          {data?.profiles.map(p=><button key={p.name} aria-pressed={style?.name===p.name}
            onClick={()=>{select(p);show(undefined);fail('')}}>
            <b>{p.name}</b><small>{p.kind} · {p.pace}s</small>
            <div className="flex gap-1 w-full">{Array.from({length:Math.min(12,Math.ceil(12/p.pace))},(_,i)=>
              <div key={i} className="h-2 flex-1 rounded-sm" style={{backgroundColor:p.color||'#8bcdff'}}/>)}</div>
          </button>)}
        </div>
        {style&&<form key={style.name} onChange={()=>show(undefined)} onSubmit={e=>{
          e.preventDefault()
          void review(e.currentTarget,(e.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='preview')
        }}>
          {style.ids&&<p>Median shot duration · {style.cuts_per_minute} mean cuts/min · {style.audio_count} with audio.
            Reference IDs {style.ids.join(', ')}. Only pacing is measured. Other options are manual.</p>}
          <div className="tools my-3">
            <label>Target shot (s)<input name="pace" type="number" min=".5" max="600" step="any" defaultValue={Math.max(.5,style.pace)}/></label>
            <label>Opening<select name="opening"><option value="keep">Original order</option><option value="speech">Later voice start</option><option value="scene">Next scene first</option></select></label>
            <label>Captions<select name="captions"><option value="keep">Keep current</option><option value="style">Styled transcript</option><option value="plain">Plain transcript</option></select></label>
            <label>Intro<select name="intro"><option>keep</option><option>fade</option><option value="push">Zoom in</option><option value="focus">Blur to clear</option></select></label>
            <label>Ending<select name="ending"><option>keep</option><option>fade</option><option value="pull">Zoom out</option></select></label>
            <label>Join<select name="join" defaultValue={style.transition||'keep'}>{['keep','cut','fade','dissolve','slide','flash'].map(v=><option key={v}>{v}</option>)}</select></label>
            <label>Music<select name="music"><option value="">Keep audio lane</option>{assets.filter(a=>a.music).map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
            <label><input type="checkbox" name="grade" defaultChecked={!!style.saturation}/>Grade & alternating zoom</label>
          </div>
          {state.suggestions.map(s=><label className="flex gap-2" key={s.id}>
            <input type="checkbox" name="cuts" value={s.id}/>Cut at {s.timeline_start/1e6}s · {s.reason}
          </label>)}
          <div className="tools mt-3"><button>Review draft</button><button value="preview">Preview full draft</button></div>
        </form>}
        {pending&&<p>Preparing draft…</p>}
        {draft&&<>
          {draft.notes.map(n=><p key={n}>{n}</p>)}
          <details><summary>Proposed sequence</summary>{draft.shots.map((s,i)=>
            <p key={i}>{s.start/1e6}s · {assets.find(a=>a.id===s.media)?.name} · {s.source_in/1e6}–{s.source_out/1e6}s</p>)}</details>
          {draft.url&&<video controls src={draft.url} className="w-full max-h-80"/>}
          <div className="tools mt-3"><button onClick={()=>cmd&&apply(cmd)}>Approve draft</button>
            <button onClick={()=>show(undefined)}>Discard</button></div>
        </>}
      </fieldset>
    </details>
    {error&&<p role="alert">{error}</p>}
  </>
}
