import {useState} from 'react'
export type Profile={name:string,kind:string,pace:number,contrast?:number,saturation?:number,zoom?:number,transition?:string,size?:number,position?:string,color?:string,ids?:string[],cuts_per_minute?:number,audio_count?:number}
type Ref={id:string,url:string,rights:string,license_url?:string,creator:string,category:string,duration:number,average_shot:number,cuts_per_minute:number,cuts:number[],audio:object,engagement?:string,verification:string,notes?:string,hook?:string,captions?:string,effects?:string,transitions?:string}
export type LibraryData={profiles:Profile[],references:Ref[]}
export function References({url,data,media,reload}:{url:string,data:LibraryData,media?:string,reload:()=>void}){
  const [id,select]=useState('')
  const [status,show]=useState('')
  const row=data.references.find(r=>r.id===id)||data.references[0]
  async function save(form:HTMLFormElement,edit=false){
    const values=Object.fromEntries(new FormData(form))
    try{
      const response=await fetch(url+(edit?'/'+row.id:''),{method:edit?'PUT':'POST',
        headers:{'Content-Type':'application/json'},body:JSON.stringify(edit?values:{...values,media,permitted:values.permitted==='on'})})
      const result=await response.json()
      if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Check required fields.')
      select(result.id);reload();show('Saved')
    }catch(e){show((e as Error).message)}
  }
  return <details className="panel">
    <summary>Reference library · {data.references.length} videos</summary>
    <p>Catalogue annotations are shared locally. Imported examples belong to this project.</p>
    <div className="tools">
      <select aria-label="Reference video" value={row?.id} onChange={e=>{select(e.target.value);show('')}}>
        {data.references.map(r=><option key={r.id} value={r.id}>{r.category} · {r.creator.slice(0,35)} · {r.id}</option>)}
      </select>
    </div>
    {row&&<>
      <p>{row.creator} · {row.rights} · {row.verification} · {/^https?:/.test(row.url)&&<a className="underline" href={row.url} target="_blank" rel="noreferrer">Source</a>}</p>
      <p>{row.duration.toFixed(2)} s · Average shot {row.average_shot}s · {row.cuts_per_minute} cuts/min · Cuts (s) {row.cuts.join(', ')||'None detected'}</p>
      <p>Audio {JSON.stringify(row.audio)} · Engagement {row.engagement||'Unknown'}</p>
      <form key={row.id} className="tools" onSubmit={e=>{e.preventDefault();save(e.currentTarget,true)}}>
        {(['captions','effects','transitions','hook','notes'] as const).map(k=>
          <label key={k}>{k}<input name={k} defaultValue={row[k]||''}/></label>)}
        <select name="verification" defaultValue={row.verification}><option>Unreviewed</option><option>Reviewed by user</option></select>
        <button>Save annotations</button>
      </form>
    </>}
    {media&&<details><summary>Register selected analysed source</summary>
      <form className="tools" onSubmit={e=>{e.preventDefault();save(e.currentTarget)}}>
        {['category','creator','rights','url','engagement'].map((k,i)=><label key={k}>{k}<input type={k==='url'?'url':'text'} required={i<3} name={k}/></label>)}
        <label><input type="checkbox" name="permitted" required/>I have permission to use this footage</label>
        <button>Add reference</button>
      </form>
    </details>}
    <p role="status">{status}</p>
  </details>
}
