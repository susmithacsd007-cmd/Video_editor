import {useEffect,useState,useRef,type ReactNode} from 'react'
import {Undo2,Redo2,Scissors,Copy,Trash2,ChevronLeft,ChevronRight} from 'lucide-react'
import type {components} from './schema'
import './timeline.css'
import {createPortal} from 'react-dom'
import {Suggestions} from './Suggestions'
import {Inspector,Output} from './Inspector'
import {Creative} from './Creative'
import {Lab} from './Lab'
import {Analysis} from './Analysis'
import {SlidersHorizontal,Download,Sparkles,ScissorsLineDashed} from 'lucide-react'

type Model=components['schemas']
type Clip=Model['Clip']
type Asset=Model['MediaAsset']
type Action=Model['Command']['action']
const unit=1000000
const speed=(c:Clip)=>c.fx?.speed??1
const at=(c:Clip,t:number)=>c.start+Math.floor(t/speed(c))-Math.floor(c.source_in/speed(c))
const end=(c:Clip)=>at(c,c.source_out)
const seconds=(n:number)=>n/unit

function Player({clips,time,base,playing,muted}:{clips:Clip[],time:number,base:string,playing:boolean,muted:boolean}){
  const active=(lane:string)=>clips.find(c=>c.track===lane&&c.start<=time&&time<end(c))
  const video=active('video'),audio=active('audio'),cue=active('caption')
  const screen=useRef<HTMLVideoElement>(null), sound=useRef<HTMLAudioElement>(null)
  useEffect(()=>{
    for(const [el,c] of [[screen.current,video],[sound.current,audio]] as const){
      if(!el||!c)continue
      const t=seconds((time-c.start)*speed(c)+c.source_in)
      el.playbackRate=speed(c)
      el.volume=Math.min(1,c.fx?.volume??1)
      el.muted=!!c.fx?.mute||(el===screen.current&&muted)
      if(Math.abs(el.currentTime-t)>(playing?.08:.00001))el.currentTime=t
      if(playing&&el.paused&&!el.ended)void el.play().catch(()=>{})
      if(!playing&&!el.paused)el.pause()
    }
  },[time,playing,video,audio,muted])
  return <div className="relative aspect-video bg-black rounded-xl overflow-hidden">
    {video&&<video className="size-full" muted={muted} ref={screen} key={video.media} src={base+'/'+video.media+'/preview.mp4'}/>}
    {audio&&<audio ref={sound} key={audio.media} src={base+'/'+audio.media+'/preview.mp4'}/>}
    {cue&&<b className="absolute bottom-6 inset-x-6 text-center bg-black/60 break-words">{cue.text}</b>}
  </div>
}

export function Editor({base,assets,source,children,player}:{base:string,assets:Asset[],source?:Asset,children:ReactNode,player:React.RefObject<HTMLVideoElement|null>}){
  const url=base.replace(/media$/,'timeline')
  const [state,set]=useState<Model['State']>()
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  const [id,pick]=useState('')
  const [time,seek]=useState(0)
  const [draft,setDraft]=useState<string|null>(null)
  const [zoom,scale]=useState(60)
  const [program,view]=useState(false)
  const [playing,play]=useState(false)
  const [muted,mute]=useState(false)
  const [reports,saveReports]=useState<Record<string,Model['Report']>>({})
  const [output,watch]=useState('')
  const scroll=useRef<HTMLDivElement>(null)
  const running=useRef(false)
  const refresh=useRef(false)
  const [caption,write]=useState('')
  const clips=state?.timeline.clips||[]
  const selected=clips.find(c=>c.id===id)
  const duration=Math.max(0,...clips.map(end))
  const name=(c:Clip)=>c.text||assets.find(a=>a.id===c.media)?.name||'Media'
  function jump(t:number){
    watch("");view(true);play(false);seek(Math.max(0,Math.min(duration,Math.round(t))))
  }
  useEffect(()=>{
    if(!playing)return
    const start=performance.now()-time/1000
    let frame=0
    function tick(){
      const now=Math.round((performance.now()-start)*1000)
      seek(Math.min(duration,now))
      if(now>=duration)play(false)
      else frame=requestAnimationFrame(tick)
    }
    frame=requestAnimationFrame(tick)
    return ()=>cancelAnimationFrame(frame)
  },[playing,duration])
  useEffect(()=>{watch('');view(false);play(false)},[source?.id])
  useEffect(()=>{
    const el=scroll.current,x=seconds(time)*zoom
    if(el&&(x<el.scrollLeft||x>el.scrollLeft+el.clientWidth-8))el.scrollLeft=Math.max(0,x-el.clientWidth*.25)
  },[time,zoom])
  async function send(action?:Action,fields:Partial<Model['Command']>={}){
    if(running.current){if(!action)refresh.current=true;return}
    running.current=true
    wait(true);fail('')
    if(action){play(false);watch('')}
    try{
      const response=await fetch(url,action?{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({action,revision:state?.revision,target:id,...fields})}:undefined)
      const data=await response.json()
      if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your edit values.')
      const next:Model['State']=data
      set(next)
      if(action&&action!=='reject'){
        const rows=next.timeline.clips
        const fresh=rows.filter(c=>!clips.some(v=>v.id===c.id))
        const focus=(action==='approve'?fresh[0]:fresh.at(-1))||rows.find(c=>c.id===id)
        pick(focus?.id||'')
        seek(focus?.start??Math.min(time,Math.max(0,...rows.map(end))))
        view(true)
      }
    }catch(e){fail((e as Error).message)}finally{
      running.current=false;wait(false)
      if(refresh.current){refresh.current=false;void send()}
    }
  }
  useEffect(()=>{void send()},[url])
  const header=document.getElementById('commands')
  const spacing=zoom>=55?1:zoom>=15?5:15
  const width=Math.max(800,seconds(duration)*zoom+180)
  const index=clips.filter(c=>c.track===selected?.track).findIndex(c=>c.id===id)
  function reveal(selector:string){
    const node=document.querySelector<HTMLElement>(selector)
    if(node instanceof HTMLDetailsElement)node.open=true
    node?.scrollIntoView({block:'center'})
    if(node?.classList.contains('proposal'))node.querySelector('input')?.focus({preventScroll:true})
  }
  return <>
    <div className="monitor min-w-0">
      <div className="tools mb-3">
        <button aria-pressed={!program} onClick={()=>{watch('');view(false);play(false)}}>Source</button>
        <button aria-pressed={program&&!output} onClick={()=>{watch("");view(true)}}>Timeline</button>
        {header&&createPortal(<><span aria-live="polite">{busy?'Saving…':state?'Saved locally':''}</span>
        <button disabled={busy||!state?.history.some(h=>h.applied)} onClick={()=>send('undo')}><Undo2/>Undo</button>
        <button disabled={busy||!state?.history.some(h=>!h.applied)} onClick={()=>send('redo')}><Redo2/>Redo</button>
        <button disabled={!clips.some(c=>c.track==='video')} onClick={()=>reveal('.exportBox')}><Download/>Export</button>
        </>,header)}
      </div>
      {output?<video className="rendered" controls src={output} onTimeUpdate={e=>seek(Math.min(duration,Math.round(e.currentTarget.currentTime*unit)))}/>:!program?children:<>
        <Player {...{clips,time,base,playing,muted}}/>
        <div className="tools mt-3">
          <button disabled={!duration} onClick={()=>{if(time>=duration)seek(0);play(!playing)}}>{playing?'Pause':'Play timeline'}</button>
          <button onClick={()=>mute(!muted)}>{muted?'Unmute video':'Mute video'}</button>
          <span>Timing only · Render preview for effects and mix</span>
        </div>
      </>}
      <fieldset className="tools mt-4" disabled={!source||!state||busy}>
        <button disabled={source?.music} onClick={()=>send('add',{target:source?.id,track:'video'})}>+ Video</button>
        <button disabled={!source?.audio} onClick={()=>send('add',{target:source?.id,track:'audio'})}>{source?.music?'+ Background music':'+ Source audio'}</button>
        <button onClick={()=>send('transcribe')}>Add transcript captions</button>
        <input aria-label="New caption" placeholder="Caption text" value={caption} onChange={e=>write(e.target.value)} maxLength={500}/>
        <button disabled={!caption.trim()} onClick={()=>send('add',{target:source?.id,track:'caption',text:caption})}>+ Caption</button>
      </fieldset>
    </div>
    <aside className="studio">
      <nav className="tools">
        <button onClick={()=>reveal('.intel')} disabled={!source||source.music}><Sparkles/>Assistant</button>
        <button onClick={()=>reveal('.review')}><ScissorsLineDashed/>Cuts {state?.suggestions.length}</button>
        <button onClick={()=>reveal('.studio form.panel')} disabled={!selected}><SlidersHorizontal/>Effects</button>
        <button onClick={()=>reveal('.creative')}>Styles</button>
      </nav>
      {source&&!source.music?<Analysis key={source.id} url={base+'/'+source.id+'/analysis'} reportReady={report=>{
        saveReports(prev=>({...prev,[source.id]:report}))
        if(report.status==='done')void send()
      }} seek={t=>{
        watch('');play(false);view(false)
        requestAnimationFrame(()=>{if(player.current){player.current.pause();player.current.currentTime=t}})
      }}/>:<p>Choose a video to analyse its scenes and speech.</p>}
      {source&&reports[source.id]?.status==='done'&&!clips.some(c=>c.track==='video'&&c.media===source.id)&&
        <button className="primary" disabled={busy} onClick={()=>send('add',{target:source.id,track:'video'})}>Add analysed video to review cuts</button>}
      {state&&<Creative key={'choices'+state.revision} {...{url,assets,source,state,busy}}
        stop={()=>{play(false);watch("");view(true)}} apply={fields=>send('creative',fields)}/>}
      {state&&<Suggestions key={state.revision+':'+state.suggestions.map(s=>s.id).join(',')}
        items={state.suggestions} assets={assets} busy={busy}
        refresh={()=>send()} stop={()=>{play(false);watch("");view(true)}}
        decide={(action,suggestions,source_in,source_out)=>send(action,{suggestions,source_in,source_out})}/>}
      {selected&&<fieldset disabled={busy}><Inspector key={id+state?.revision} clip={selected} send={send}/></fieldset>}
      {source&&!source.music&&<Lab key={source.id+'lab'} url={base+'/'+source.id}/>}
      {state&&clips.some(c=>c.track==='video')&&<div className="exportBox"><h2>Export</h2><Output ready={file=>{play(false);view(true);watch(file);document.querySelector(".monitor")?.scrollIntoView({block:"nearest"})}} key={'output'+state.revision} revision={state.revision} url={base.replace(/media$/,'renders')} stop={()=>{play(false);watch("");view(true)}}/></div>}
    </aside>
    <div className="timeline min-w-0">
      <div className="tools">
        <strong>Timeline</strong>
        <fieldset className="tools" disabled={!selected||busy}>
          <button onClick={()=>send('split',{position:time})}><Scissors/>Split</button>
          <button onClick={()=>send('duplicate')}><Copy/>Duplicate</button>
          <button onClick={()=>send('delete')}><Trash2/>Delete</button>
          <button title="Move earlier" disabled={index<=0} onClick={()=>send('earlier')}><ChevronLeft/></button>
          <button title="Move later" disabled={index>=clips.filter(c=>c.track===selected?.track).length-1} onClick={()=>send('later')}><ChevronRight/></button>
        </fieldset>
        <label className="ml-auto">Zoom<input type="range" min="3" max="180" value={zoom} onChange={e=>scale(+e.target.value)}/></label>
      </div>
      {error&&<p role="alert">{error}</p>}
      <div className="keyline">Coral bands · Review cuts　 /　 Aqua pins · Select a shot boundary, adjust the playhead, then Split</div>
      <div className="flex my-3">
        <div className="lanes">{state?.timeline.tracks.map(t=><div key={t}>{t}</div>)}</div>
        <div ref={scroll} className="overflow-x-auto grow">
          <div className="relative" style={{width}} onClick={e=>jump((e.clientX-e.currentTarget.getBoundingClientRect().left)*unit/zoom)}>
            <div className="ruler">{Array.from({length:Math.ceil(width/zoom/spacing)},(_,i)=>
              <span key={i} style={{left:i*zoom*spacing}}>{i*spacing}s</span>)}</div>
            {state?.timeline.tracks.map(t=><div key={t} className={'row '+t}>
              {clips.filter(c=>c.track===t).map(c=><button key={c.id} className="piece" title={name(c)}
                aria-pressed={id===c.id} style={{left:seconds(c.start)*zoom,width:seconds(end(c)-c.start)*zoom}}
                onClick={()=>pick(c.id)}>{name(c)}</button>)}
              {t==='video'&&state.suggestions.map(s=><button key={s.id} className="cutMark"
                title={s.reason+' · Review cut'} style={{left:seconds(s.timeline_start)*zoom,width:Math.max(5,seconds(s.timeline_end-s.timeline_start)*zoom)}}
                onClick={e=>{e.stopPropagation();pick(s.clip);jump(s.timeline_start);reveal('#cut-'+s.id)}}/>)}
              {t==='video'&&clips.filter(c=>c.track==='video').flatMap(c=>(reports[c.media]?.events||[])
                .filter(e=>['Scene boundary','Possible shot change'].includes(e.kind))
                .map(e=>at(c,Math.round(e.start*unit))).filter((x,i,xs)=>xs.indexOf(x)===i&&x>c.start&&x<end(c))
                .map((x,i)=><button key={c.id+i} className="shotMark" title={'Possible split at '+seconds(x)+'s · Select then Split'}
                  style={{left:seconds(x)*zoom}} onClick={e=>{e.stopPropagation();pick(c.id);jump(x)}}/>))}
            </div>)}
            <div className="needle" style={{left:seconds(time)*zoom}}/>
          </div>
        </div>
      </div>
      <div className="tools">
        <label>Playhead (s)<input type="number" min="0" step="0.000001" value={draft??seconds(time)}
          onFocus={()=>play(false)} onChange={e=>setDraft(e.target.value)}
          onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}
          onBlur={e=>{setDraft(null);if(e.target.value!=='')jump(+e.target.value*unit)}}/></label>
        <span>/ {seconds(duration)} s</span>
        {selected&&<form key={state?.revision+id} className="tools" onSubmit={e=>{
          e.preventDefault()
          const values=new FormData(e.currentTarget)
          const us=(key:string)=>Math.round(Number(values.get(key))*unit)
          const action=(e.nativeEvent as SubmitEvent).submitter?.getAttribute('value') as Action
          if(action)send(action,{position:us('start'),source_in:us('in'),source_out:us('out'),text:String(values.get('text')||'')})
        }}>
          <label>Start<input name="start" type="number" min="0" step="any" defaultValue={seconds(selected.start)}/></label>
          <button disabled={busy} value="move">Move</button>
          <label>In<input name="in" type="number" step="any" defaultValue={seconds(selected.source_in)}/></label>
          <label>Out<input name="out" type="number" step="any" defaultValue={seconds(selected.source_out)}/></label>
          <button disabled={busy} value="trim">Trim</button>
          {selected.track==='caption'&&<><input name="text" aria-label="Caption text" defaultValue={selected.text}/><button value="caption">Update caption</button></>}
        </form>}
      </div>
      <details><summary>Edit history · {state?.history.length||0}</summary>
        {state?.history.map((h,i)=><p key={i}>{i+1}. {h.action} · {h.created} UTC {h.applied?'':' · undone'}</p>)}
      </details>
    </div>
  </>
}

