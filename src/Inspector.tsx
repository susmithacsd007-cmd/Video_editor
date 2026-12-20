import {useState,useEffect,useRef} from 'react'
import type {components} from './schema'
type M=components['schemas']
type Send=(a:M['Command']['action'],fields?:Partial<M['Command']>)=>void
export function Inspector({clip,send}:{clip:M['Clip'],send:Send}){
  const [fx,set]=useState(clip.fx!)
  function number(key:keyof typeof fx,label:string,min=0,max=10,step=.05){
    return <label>{label}<input type="number" min={min} max={max} step={step} value={Number(fx[key])}
      onChange={e=>set({...fx,[key]:Number(e.target.value)})}/></label>
  }
  return <form className="tools panel" onSubmit={e=>{e.preventDefault();send('properties',{fx})}}>
    <strong>{clip.track} properties</strong>
    {clip.track==='video'&&<>
      {number('brightness','Brightness',-1,1,.01)}{number('contrast','Contrast',0,3,.01)}
      {number('saturation','Saturation',0,3,.01)}{number('zoom','Scale',1,4,.01)}
      {number('crop_x','Crop sides %',0,40,1)}{number('crop_y','Crop top/bottom %',0,40,1)}
      <label>Rotate<select value={fx.rotation} onChange={e=>set({...fx,rotation:Number(e.target.value) as typeof fx.rotation})}>
        {[0,90,180,270].map(n=><option key={n}>{n}</option>)}</select></label>
      {number('fade_in','Fade in (s)')}{number('fade_out','Fade out (s)')}
      <label>Join from previous<select value={fx.transition} onChange={e=>set({...fx,transition:e.target.value as typeof fx.transition})}>
        <option value="cut">Hard cut</option><option value="dissolve">Cross dissolve</option><option value="fade">Fade through black</option>
      </select></label>{number('seconds','Join (s)',.1,3,.01)}
    </>}
    {clip.track!=='caption'?<>
      {number('volume','Volume',0,2,.01)}
      <label><input type="checkbox" checked={fx.mute} onChange={e=>set({...fx,mute:e.target.checked})}/>Mute clip</label>
      {number('audio_in','Audio in (s)')}{number('audio_out','Audio out (s)')}
    </>:<>
      {number('size','Font size',12,96,1)}
      <label>Colour<input type="color" value={fx.color} onChange={e=>set({...fx,color:e.target.value})}/></label>
      <label>Position<select value={fx.position} onChange={e=>set({...fx,position:e.target.value as typeof fx.position})}>
        {['top','middle','bottom'].map(v=><option key={v}>{v}</option>)}</select></label>
    </>}
    <button>Save properties</button>
  </form>
}

export function Output({url,revision,stop}:{url:string,revision:number,stop:()=>void}){
  const [file,set]=useState('')
  const [status,show]=useState('')
  const [percent,update]=useState<number|null>(null)
  const abort=useRef<AbortController|null>(null)
  useEffect(()=>()=>abort.current?.abort(),[])
  async function render(){
    const controller=new AbortController()
    abort.current=controller
    const signal=controller.signal
    stop();set('');show('Queued');update(0)
    try{
      const response=await fetch(url+'/jobs?revision='+revision,{method:'POST',signal})
      let data=await response.json()
      if(!response.ok)throw Error(data.detail)
      while(data.status!=='done'){
        if(data.status==='failed')throw Error(data.error)
        update(data.progress);show(data.status+' · '+data.progress+'%')
        await new Promise(r=>setTimeout(r,500))
        const next=await fetch(url+'/jobs/'+data.id,{signal})
        if(!next.ok)throw Error('Export interrupted. Render again.')
        data=await next.json()
      }
      set(data.url);show('')
    }catch(e){show((e as Error).message)}
    finally{update(null)}
  }
  return <div className="panel">
    <div className="tools"><button disabled={percent!==null} onClick={render}>Render preview</button>
      {percent!==null&&<progress aria-label="Export progress" max={100} value={percent}/>}
      {file&&<a className="underline" href={file} download="Simple.mp4">Download MP4</a>}
      <span>{status||'Includes saved effects, transitions, captions and mix'}</span>
    </div>
    {file&&<video controls className="w-full max-h-96 mt-2" src={file}/>}
  </div>
}
