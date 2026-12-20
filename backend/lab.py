import hashlib
import json
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from .learning import SCHEMA,FEATURES,segments,baseline,predict


class Label(BaseModel):
    recording:str=Field(min_length=1,max_length=100)
    raw:Literal[True]
    label:Literal["retain","review","remove","clear"]
    start:float
    end:float
    report:str


def routes(store):
    api=APIRouter(prefix="/api/projects/{key}/media/{asset}/lab")
    store.query("""CREATE TABLE IF NOT EXISTS labels(
        asset TEXT,sha TEXT,recording TEXT,start REAL,end REAL,features TEXT,
        label TEXT,schema INTEGER,PRIMARY KEY(asset,start,end))""")

    def source(key,asset):
        media=store.asset(key,asset)
        if not media or media.get("music"):
            raise HTTPException(404,"Video not found")
        rows=store.query("SELECT result FROM reports WHERE asset=?",(asset,))
        if not rows or json.loads(rows[0]["result"])["status"]!="done":
            raise HTTPException(422,"Analyse this video first.")
        raw=rows[0]["result"]
        return hashlib.sha256(raw.encode()).hexdigest(),list(segments(json.loads(raw),media["duration"]))

    @api.get("")
    def inspect(key:str,asset:str):
        version,items=source(key,asset)
        labels=store.query("SELECT * FROM labels WHERE asset=?",(asset,))
        known={(r["start"],r["end"]):r["label"] for r in labels}
        path=store.path.parent/"lab"/"active.json"
        model=json.loads(path.read_text()) if path.exists() else None
        if model and (model["schema"]!=SCHEMA or model["features"]!=FEATURES):
            model=None
        for row in items:
            row["label"]=known.get((row["start"],row["end"]))
            row["baseline"]=baseline(row["features"])
            row["prediction"]=predict(model,row["features"]) if model else None
        return dict(items=items,report=version,model=model["version"] if model else None,
                    recording=labels[0]["recording"] if labels else "",
                    total=store.query("SELECT count(*) AS n FROM labels")[0]["n"])

    @api.post("")
    def annotate(key:str,asset:str,body:Label):
        version,items=source(key,asset)
        match=next((r for r in items if (r["start"],r["end"])==(body.start,body.end)),None)
        if not match or body.report!=version:
            raise HTTPException(409,"Analysis changed. Reopen Learning Lab.")
        if body.label=="clear":
            store.query("DELETE FROM labels WHERE asset=? AND start=? AND end=?",(asset,body.start,body.end))
            return {"saved":False}
        tag=body.recording.strip().casefold()
        if not tag:
            raise HTTPException(422,"Name the source recording.")
        previous=store.query("SELECT sha, recording FROM labels WHERE asset=? LIMIT 1",(asset,))
        if previous:
            sha=previous[0]["sha"]
        else:
            with (store.path.parent/"media"/key/asset/"original").open("rb") as file:
                sha=hashlib.file_digest(file,"sha256").hexdigest()
        if store.query("SELECT 1 FROM labels WHERE sha=? AND recording!=?",(sha,tag)):
            raise HTTPException(409,"Use the existing recording tag for this footage.")
        store.query("INSERT OR REPLACE INTO labels VALUES(?,?,?,?,?,?,?,?)",
            (asset,sha,tag,body.start,body.end,json.dumps(match["features"]),body.label,SCHEMA))
        return {"saved":True}
    return api

