import {useEffect,useRef,useState} from 'react'
import {ArrowLeft,Film,UploadCloud} from 'lucide-react'
import type {components} from './schema'
import {Editor} from './Editor'
import {Analysis} from './Analysis'
import {Lab} from './Lab'

type Asset=components['schemas']['MediaAsset']
type Project=components['schemas']['Project']

function upload(url:string,file:File,progress:(value:string)=>void){
  return new Promise<Asset>((resolve,reject)=>{
    const xhr=new XMLHttpRequest()
    xhr.open('POST',url+'?name='+encodeURIComponent(file.name))
    xhr.responseType='json'
    xhr.upload.onprogress=e=>progress(e.loaded===file.size?'Preparing preview…':
      'Uploading '+Math.round(100*e.loaded/file.size)+'%')
    xhr.onerror=()=>reject(Error('Connection lost. Reopen the project to check the import.'))
    xhr.onload=()=>xhr.status===201?resolve(xhr.response):
      reject(Error(xhr.response?.detail||'Import failed. Check storage and try again.'))
    xhr.send(file)
  })
}

export function Library({project,close}:{project:Project,close:()=>void}){
  const base='/api/projects/'+project.id+'/media'
  const [assets,set]=useState<Asset[]>([])
  const [clip,select]=useState<Asset>()
  const [status,show]=useState('Loading library…')
  const [errors,report]=useState<string[]>([])
  const input=useRef<HTMLInputElement>(null)
  const player=useRef<HTMLVideoElement>(null)
  useEffect(()=>{
    fetch(base).then(r=>{if(!r.ok)throw Error();return r.json()})
      .then(list=>{set(list);select(list[0])})
      .catch(()=>report(['Unable to load media. Reopen the project.'])).finally(()=>show(''))
  },[base])
  async function add(files:File[]){
    if(status)return
    report([])
    for(const file of files){
      show('Uploading…')
      try{
        if(file.size>500*1024**2)throw Error('Maximum size is 500 MiB.')
        const item=await upload(base,file,show)
        set(list=>[item,...list])
        select(item)
      }catch(e){report(list=>[...list,file.name+' · '+(e as Error).message])}
    }
    show('')
  }
  return <>
    <header><div className="flex items-center gap-5">
      <button disabled={!!status} onClick={close} aria-label="Back to projects"><ArrowLeft/>Simple</button>
      <span className="truncate">/　{project.name}</span><span className="ml-auto">{project.aspect}</span>
    </div></header>
    <main className="grid gap-6 py-9 md:grid-cols-[300px_minmax(0,1fr)]">
      <aside className="min-w-0">
        <h2>Media <span>{assets.length}</span></h2>
        <input hidden ref={input} type="file" multiple accept=".mp4,.mov,.webm,.mkv,.m4v,.mp3,.m4a,.wav,.flac"
          onChange={e=>{add(Array.from(e.target.files||[]));e.target.value=''}}/>
        <button disabled={!!status} className="drop" onClick={()=>input.current?.click()}
          onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();add(Array.from(e.dataTransfer.files))}}>
          <UploadCloud/><strong aria-live="polite">{status||'Import videos'}</strong>
          <span>Video or music · 500 MiB each</span>
        </button>
        {errors.map((s,i)=><p key={i} role="alert">{s}</p>)}
        {assets.map(a=><button key={a.id} className="asset" aria-pressed={clip?.id===a.id} onClick={()=>select(a)}>
          {a.music?'♫':<img alt="" src={base+'/'+a.id+'/thumb.jpg'}/>}
          <div className="min-w-0 text-left"><div className="truncate" title={a.name}>{a.name}</div>
          <span>{a.duration.toFixed(2)} s · {a.width} × {a.height}</span></div>
        </button>)}
      </aside>
      <Editor key={project.id} base={base} assets={assets} source={clip}>
        <h2>Source preview</h2>
        {clip?.music?<><h3>{clip.name}</h3><audio controls src={base+'/'+clip.id+'/preview.mp4'}/></>:clip?<><video ref={player} className="w-full aspect-video rounded-xl bg-black" key={clip.id} controls playsInline
          onError={()=>report(['Playback failed. Reimport this video or try Chrome.'])}
          poster={base+'/'+clip.id+'/thumb.jpg'} src={base+'/'+clip.id+'/preview.mp4'}/>
          <h3 className="mt-5 break-all">{clip.name}</h3>
          <Lab key={clip.id+'lab'} url={base+'/'+clip.id}/>
          <Analysis key={clip.id} url={base+'/'+clip.id+'/analysis'} seek={t=>{
            if(player.current){player.current.pause();player.current.currentTime=t}
          }}/>
          <p>{clip.width} × {clip.height}　·　{clip.fps.toFixed(2)} fps　·　{clip.duration.toFixed(2)} s　·　{clip.codec}　·　{clip.audio?'Audio':'No audio'}　·　{(clip.size/1048576).toFixed(2)} MiB</p>
        </>:<article className="aspect-video grid place-content-center text-center">
          <Film className="mx-auto mb-4"/>Import a video to preview it here
          <p>MP4, MOV, M4V, MKV or WebM · Up to 10 minutes</p>
        </article>}
      </Editor>
    </main>
  </>
}

