import json
import statistics
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

# These are creative starting points, independent of measured reference statistics.
PRESETS={
    "Energetic":(1.6,1.25,1.14,1.09,"cut","#fff06b",50,"middle"),
    "Cinematic":(5.5,.75,1.18,1.03,"dissolve","#fff8e4",30,"bottom"),
    "Aesthetic":(4,.85,.93,1.06,"fade","#ffddf5",38,"bottom"),
    "Vlog":(3,1.08,1.03,1,"cut","#ffffff",36,"bottom"),
    "Educational":(6,1,1,1,"cut","#a8ffff",44,"top"),
    "Product Showcase":(2.5,1.18,1.1,1.15,"dissolve","#ffffff",42,"middle")
}


class Annotation(BaseModel):
    captions: str=""
    effects: str=""
    transitions: str=""
    hook: str=""
    notes: str=""
    verification: Literal["Unreviewed","Reviewed by user"]="Unreviewed"


class Reference(BaseModel):
    media:str
    category:str=Field(min_length=1,max_length=80)
    creator:str=Field(min_length=1,max_length=150)
    rights:str=Field(min_length=1,max_length=500)
    url:str=""
    engagement:str=""
    permitted:Literal[True]


def library(db,key):
    rows=db.execute("SELECT body FROM style_refs WHERE project IN ('*',?) ORDER BY id",(key,))
    return [json.loads(r[0]) for r in rows]


def profiles(rows):
    result=[]
    for name,(pace,sat,contrast,zoom,transition,color,size,pos) in PRESETS.items():
        result.append(dict(name=name,kind="Manual preset",pace=pace,saturation=sat,
            contrast=contrast,zoom=zoom,transition=transition,color=color,size=size,position=pos))
    for category in sorted(set(r["category"] for r in rows)):
        group=[r for r in rows if r["category"]==category]
        result.append(dict(name="Reference · "+category,kind="Measured",count=len(group),
            pace=round(statistics.median(r["average_shot"] for r in group),3),
            cuts_per_minute=round(statistics.mean(r["cuts_per_minute"] for r in group),3),
            ids=[r["id"] for r in group],audio_count=sum(r["audio"]["present"] for r in group)))
    return result


def routes(store):
    api=APIRouter(prefix="/api/projects/{key}/styles")
    store.query("CREATE TABLE IF NOT EXISTS style_refs(project TEXT,id TEXT,body TEXT,PRIMARY KEY(project,id))")
    catalog=Path(__file__).with_name("references.json")
    for item in json.loads(catalog.read_text(encoding="utf8")):
        store.query("INSERT OR IGNORE INTO style_refs VALUES('*',?,?)",(item["id"],json.dumps(item)))

    def check(key):
        if not store.get(key):
            raise HTTPException(404,"Unknown project")

    @api.get("")
    def inspect(key:str):
        check(key)
        rows=[json.loads(r["body"]) for r in store.query(
            "SELECT body FROM style_refs WHERE project IN ('*',?) ORDER BY id",(key,))]
        return {"references":rows,"profiles":profiles(rows)}

    @api.post("")
    def add(key:str,ref:Reference):
        check(key)
        asset=store.asset(key,ref.media)
        rows=store.query("SELECT result FROM reports WHERE asset=?",(ref.media,))
        report=json.loads(rows[0]["result"]) if rows else {}
        if not asset or asset.get("music") or report.get("status")!="done":
            raise HTTPException(422,"Analyse the selected video first.")
        events=report["events"]
        cuts=[e["start"] for e in events if e["kind"]=="Scene boundary"]
        duration=asset["duration"]
        item=dict(**ref.model_dump(),id=uuid4().hex,duration=duration,cuts=cuts,
                  average_shot=round(duration/(1+len(cuts)),3),cuts_per_minute=round(60*len(cuts)/duration,2),
                  audio=dict(present=asset["audio"],voice_segments=sum(e["kind"]=="Voice activity" for e in events)),
                  **Annotation().model_dump())
        store.query("INSERT INTO style_refs VALUES(?,?,?)",(key,item["id"],json.dumps(item)))
        return item

    @api.put("/{rid}")
    def annotate(key:str,rid:str,body:Annotation):
        check(key)
        rows=store.query("SELECT * FROM style_refs WHERE project IN ('*',?) AND id=?",(key,rid))
        if not rows:
            raise HTTPException(404,"Unknown reference")
        row=rows[0]
        item={**json.loads(row["body"]),**body.model_dump()}
        store.query("UPDATE style_refs SET body=? WHERE project=? AND id=?",(json.dumps(item),row["project"],rid))
        return item
    return api

