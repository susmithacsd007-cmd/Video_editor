from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Literal
import logging


from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

pool = ThreadPoolExecutor(max_workers=1)
lock = Lock()


class Event(BaseModel):
    kind: str
    start: float
    end: float
    detail: str
    uncertain: bool = False
    thumbnail: int | None = None


class Report(BaseModel):
    status: Literal["idle","running","done","failed"] = "idle"
    stage: str = ""
    progress: int = 0
    events: list[Event] = []
    warnings: list[str] = []
    frames: int = 0
    samples: int = 0


def analyze(folder, asset, update):
    from . import vision, speech
    report = Report(status="done", progress=100, stage="Complete")
    duration = asset["duration"]

    def emit(kind, start, end, detail, uncertain=False, thumbnail=None):
        start = min(duration,max(0,start))
        report.events.append(Event(kind=kind,start=round(start,6),
                                   end=round(max(start,min(end,duration)),6),
                                   detail=detail,uncertain=uncertain,thumbnail=thumbnail))
    out = folder/"analysis"
    out.mkdir(exist_ok=True)
    report.frames,report.samples = vision.analyze(folder/"preview.mp4",out,duration,emit,update)
    if asset["audio"]:
        speech.analyze(folder/"original",duration,emit,update,report.warnings)
    else:
        report.warnings.append("No audio stream. Voice and pause analysis skipped.")
    report.events.sort(key=lambda event:event.start)
    return report


def routes(store):
    api = APIRouter(prefix="/api/projects/{key}/media/{asset_id}/analysis")
    store.query("""CREATE TABLE IF NOT EXISTS reports(
        asset TEXT PRIMARY KEY, result TEXT NOT NULL)""")
    running = {}

    def read(asset_id):
        if asset_id in running:
            return running[asset_id]
        rows = store.query("SELECT result FROM reports WHERE asset=?", (asset_id,))
        return Report.model_validate_json(rows[0]["result"]) if rows else Report()

    def folder(key,asset_id):
        if not store.asset(key,asset_id):
            raise HTTPException(404,"Video not found")
        return store.path.parent/"media"/key/asset_id

    def work(path,asset):
        aid=asset["id"]
        def progress(n,stage):
            with lock:
                running[aid]=Report(status="running",progress=n,stage=stage)
        try:
            progress(1,"Loading analysis tools")
            report=analyze(path,asset,progress)
        except Exception as exc:
            logging.exception("Analysis failed")
            report=Report(status="failed",stage=f"Analysis failed ({type(exc).__name__}). Check local dependencies and media.")
        with lock:
            try:
                store.query("INSERT OR REPLACE INTO reports VALUES(?,?)",(aid,report.model_dump_json()))
            finally:
                running.pop(aid,None)

    @api.post("",status_code=202)
    def start(key:str,asset_id:str)->Report:
        path=folder(key,asset_id)
        with lock:
            if asset_id not in running:
                running[asset_id]=Report(status="running",stage="Queued")
                pool.submit(work,path,store.asset(key,asset_id))
            return running[asset_id]

    @api.get("")
    def get(key:str,asset_id:str)->Report:
        folder(key,asset_id)
        with lock:
            return read(asset_id)

    @api.get("/{image}")
    def image(key:str,asset_id:str,image:str):
        root=folder(key,asset_id)
        if image!="sheet" and not image.isdecimal():
            raise HTTPException(404)
        path=root/"analysis"/(image+".jpg")
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path,headers={"Cache-Control":"no-store"})
    return api

