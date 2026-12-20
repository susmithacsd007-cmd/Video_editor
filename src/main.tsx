import {createRoot} from 'react-dom/client'
import {useEffect,useState} from 'react'
import {Clapperboard, Plus, ArrowUpRight, HardDrive, X, Film} from 'lucide-react'
import './style.css'

type Project = {name:string,id:string,aspect:string,created_at:string}

async function request<T>(path:string, body?:object):Promise<T>{
  const r=await fetch('/api/projects'+path,body && {
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
  })
  if(!r.ok) throw Error('Could not reach your projects. Check the local server and try again.')
  return r.json()
}

function Dashboard(){
  const [items,setItems]=useState<Project[]>([])
  const [selected,select]=useState<Project|null>(null)
  const [creating,create]=useState(false)
  const [error,fail]=useState('')
  const [busy,setBusy]=useState(false)
  const [ready,setReady]=useState(false)
  function load(){
    fail('')
    request<Project[]>('').then(rows=>{setItems(rows);setReady(true)}).catch(e=>fail(e.message))
  }
  useEffect(load,[])
  async function save(form:HTMLFormElement){
    setBusy(true)
    fail('')
    try{
      const p=await request<Project>('',Object.fromEntries(new FormData(form)))
      setItems(rows=>[p,...rows])
      create(false)
      select(p)
    }catch(e){fail((e as Error).message)}finally{setBusy(false)}
  }
  return <>
    <header><div className="flex items-center gap-3"><Clapperboard color="#ccfc70"/>Framecut
      <span className="ml-auto flex items-center gap-2"><HardDrive size={16}/>Local workspace</span>
    </div></header>
    <main>
      <section>
        <div className="art" aria-hidden="true">{Array.from({length:16},(_,i)=>
          <i key={i} style={{transform:'rotate('+(i*5-30)+'deg) translateX('+(i*6)+'px)'}}/>)}</div>
        <div className="relative">
          <small>AI VIDEO CO-PILOT</small>
          <h1>Your projects</h1>
          <p>Create a project and choose your video format.</p>
          <button className="primary" disabled={!ready} onClick={()=>create(true)}><Plus size={19}/>New project</button>
        </div>
      </section>
      <h2>Recent projects <span>{items.length}</span></h2>
      {error&&!creating?<button onClick={load}>{error} Retry</button>:!ready?<p>Loading projects…</p>:
      !items.length?<article className="text-center"><Film className="mx-auto mb-4"/>No projects yet
        <p>Your projects will appear here, saved on this computer.</p></article>:
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{items.map(p=>
        <button key={p.id} className="card" onClick={()=>select(p)}>
          <Film/><div className="min-w-0 text-left"><div className="truncate">{p.name}</div>
          <span>{p.aspect} · {p.created_at.slice(0,10)}</span></div><ArrowUpRight className="ml-auto"/>
        </button>)}</div>}
    </main>
    {(creating||selected)&&<dialog ref={d=>{if(d&&!d.open)d.showModal()}} onCancel={()=>{create(false);select(null)}}>
      <button aria-label="Close" className="float-right" disabled={busy} onClick={()=>{create(false);select(null)}}><X/></button>
      {selected?<><h2>{selected.name}</h2><p>{selected.aspect} · Saved locally</p>
        <p>Media import will be available in Phase 3.</p></>:
      <form onSubmit={e=>{e.preventDefault();save(e.currentTarget)}}>
        <h2>New project</h2>
        <label>Project name<input autoFocus name="name" required pattern=".*\S.*" maxLength={80} placeholder="Untitled project"/></label>
        <label>Video format<select name="aspect"><option value="16:9">16:9 · Landscape</option><option value="9:16">9:16 · Portrait</option><option value="1:1">1:1 · Square</option></select></label>
        {error&&<p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy?'Saving…':'Create project'}</button>
      </form>}
    </dialog>}
  </>
}
createRoot(document.getElementById('root')!).render(<Dashboard/>)

