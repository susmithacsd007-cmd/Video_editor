"""All intervals are half-open integer microseconds on the asset presentation clock."""
import json
import sqlite3
from contextlib import closing
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from .suggestions import Suggestion, proposals, decide
from .effects import Properties, transcript
from .creative import Choice, propose

Lane = Literal["video", "audio", "caption"]
LANES = ["video", "audio", "caption"]


class Clip(BaseModel):
    fx: Properties = Field(default_factory=Properties)
    id: str
    origin: str = ""
    media: str
    track: Lane
    start: int
    source_in: int
    source_out: int
    text: str = ""

    @property
    def end(self):
        return self.at(self.source_out)

    def at(self, source):
        return self.start + int(source/self.fx.speed) - int(self.source_in/self.fx.speed)


class Timeline(BaseModel):
    tracks: list[Lane]
    clips: list[Clip] = []


class Command(BaseModel):
    revision: int
    action: Literal["add", "split", "fit", "trim", "move", "earlier", "later", "duplicate",
                    "delete", "caption", "undo", "redo", "approve", "reject","properties","transcribe","creative"]
    choice: Choice | None = None
    token: str = ""
    fx: Properties = Field(default_factory=Properties)
    suggestions: list[str] = Field(default_factory=list, max_length=500)
    target: str = ""
    track: Lane = "video"
    position: int = Field(default=0, ge=0, le=86400000000, strict=True)
    source_in: int | None = Field(None, strict=True)
    source_out: int | None = Field(None, strict=True)
    text: str = Field("", max_length=500)


class History(BaseModel):
    action: str
    target: str
    created: str
    applied: bool


class State(BaseModel):
    suggestions: list[Suggestion]
    timeline: Timeline
    revision: int
    history: list[History]


def require(condition, message):
    if not condition:
        raise HTTPException(422, message)


def edit(timeline, cmd, assets):
    clips = timeline.clips
    action = cmd.action
    if action == "add":
        asset = assets.get(cmd.target)
        require(asset, "Choose a project video.")
        require(not asset.get("music") or cmd.track=="audio","Use music on the audio lane.")
        require(cmd.track != "audio" or asset["audio"], "This video has no audio.")
        start = max((c.end for c in clips if c.track == cmd.track), default=0)
        clips.append(Clip(id=uuid4().hex, media=cmd.target, track=cmd.track, start=start,
                          source_in=0, source_out=round(asset["duration"] * 1000000),
                          text=cmd.text.strip() if cmd.track == "caption" else ""))
    else:
        c = next((item for item in clips if item.id == cmd.target), None)
        require(c, "Select a clip.")
        lane = [v for v in clips if v.track == c.track]
        if action=="properties":
            old_end=c.end
            require(c.track=="video" or cmd.fx.speed==c.fx.speed,"Change speed on the video lane.")
            c.fx=cmd.fx
            for item in lane:
                if item.start>=old_end:
                    item.start+=c.end-old_end
        elif action=="fit":
            require(c.track=="audio" and len(lane)==1,"Fit one audio clip at a time.")
            stop=max((v.end for v in clips if v.track=="video"),default=0)
            require(stop,"Add video first.")
            from .effects import fit_audio
            clips.remove(c)
            clips.extend(fit_audio(c,stop))
        elif action == "split":
            require(c.start < cmd.position < c.end, "Split inside the selected clip.")
            cut = c.source_in + round((cmd.position - c.start)*c.fx.speed)
            require(c.at(cut)==cmd.position,"Choose an even microsecond at half speed.")
            c.origin = c.origin or c.id
            right = c.model_copy(update=dict(id=uuid4().hex, source_in=cut, start=cmd.position))
            c.source_out = cut
            clips.remove(c)
            clips.extend([c.model_copy(update=dict(id=uuid4().hex)), right])
        elif action == "trim":
            if cmd.source_in is not None:
                c.source_in = cmd.source_in
            if cmd.source_out is not None:
                c.source_out = cmd.source_out
        elif action == "move":
            c.start = cmd.position
        elif action in ("earlier", "later"):
            index = lane.index(c) + (-1 if action == "earlier" else 1)
            require(0 <= index < len(lane), "No adjacent clip.")
            left, right = sorted([c, lane[index]], key=lambda v: v.start)
            gap = right.start - left.end
            right.start = left.start
            left.start = right.end + gap
        elif action == "duplicate":
            clips.append(c.model_copy(update=dict(id=uuid4().hex, origin="", start=lane[-1].end)))
        elif action == "delete":
            clips.remove(c)
        elif action == "caption":
            require(c.track == "caption", "Choose a caption.")
            c.text = cmd.text.strip()

    validate(clips, assets)


def validate(clips, assets):
    clips.sort(key=lambda v: (LANES.index(v.track), v.start))
    ends = {}
    for item in clips:
        limit = round(assets[item.media]["duration"] * 1000000)
        require(item.end>item.start and 0 <= item.source_in < item.source_out <= limit, "Invalid source interval.")
        require(item.start >= ends.get(item.track, 0), "Clips on this track cannot overlap.")
        require(item.track != "caption" or item.text, "Enter caption text.")
        ends[item.track] = item.end


def routes(store):
    api = APIRouter(prefix="/api/projects/{key}/timeline")
    store.query("""CREATE TABLE IF NOT EXISTS edits(
        id INTEGER PRIMARY KEY, project TEXT, action TEXT, target TEXT,
        previous TEXT, following TEXT, applied INTEGER DEFAULT 1,
        created TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def state(key, cmd=None):
        with closing(sqlite3.connect(store.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE" if cmd else "BEGIN")
            row = db.execute("SELECT * FROM projects WHERE id=?", (key,)).fetchone()
            if not row:
                raise HTTPException(404, "Project not found")
            rev = row["revision"]
            timeline = Timeline.model_validate_json(row["state_json"])
            timeline.tracks = LANES.copy()
            if cmd:
                if cmd.revision != rev:
                    raise HTTPException(409, "Project changed. Reload before editing.")
                if cmd.action in ("undo", "redo"):
                    undo = cmd.action == "undo"
                    order = "DESC" if undo else "ASC"
                    entry = db.execute("SELECT * FROM edits WHERE project=? AND applied=? "
                                       "ORDER BY id " + order + " LIMIT 1", (key, undo)).fetchone()
                    require(entry, "No more history.")
                    timeline = Timeline.model_validate_json(entry["previous" if undo else "following"])
                    db.execute("UPDATE edits SET applied=? WHERE id=?", (not undo, entry["id"]))
                else:
                    before = timeline.model_dump_json()
                    assets = {a["id"]: a for a in store.library(key)}
                    target = cmd.target
                    if cmd.action=="creative":
                        propose(db,key,timeline,cmd,assets,approving=True)
                        target=cmd.choice.style
                    elif cmd.action=="transcribe":
                        cues=transcript(db,timeline.clips,cmd.fx)
                        require(cues,"Analyse videos with speech on the timeline first.")
                        timeline.clips.extend(cues)
                        validate(timeline.clips,assets)
                    elif cmd.action in ("approve","reject"):
                        target = decide(db,key,timeline,cmd)
                        validate(timeline.clips,assets)
                    else:
                        edit(timeline, cmd, assets)
                    require(cmd.action=="reject" or before != timeline.model_dump_json(), "No change.")
                    db.execute("DELETE FROM edits WHERE project=? AND applied=0", (key,))
                    db.execute("INSERT INTO edits(project,action,target,previous,following) VALUES(?,?,?,?,?)",
                               (key, cmd.action, target, before, timeline.model_dump_json()))
                rev += 1
                db.execute("UPDATE projects SET revision=?,state_json=? WHERE id=?",
                           (rev, timeline.model_dump_json(), key))
            history = db.execute("SELECT action,target,created,applied FROM edits WHERE project=? ORDER BY id",
                                 (key,)).fetchall()
            suggestions=[s for s,_ in proposals(db,key,timeline,rev).values()]
            return State(timeline=timeline, revision=rev, history=[dict(h) for h in history],
                         suggestions=suggestions)

    @api.get("")
    def read(key: str) -> State:
        return state(key)

    @api.post("")
    def execute(key: str, command: Command) -> State:
        return state(key, command)

    @api.post("/draft")
    def draft(key:str,command:Command,preview:bool=False):
        from .render import encode
        require(command.action=="creative","Select creative choices.")
        with closing(sqlite3.connect(store.path)) as db:
            db.row_factory=sqlite3.Row
            db.execute("BEGIN")
            project=db.execute("SELECT * FROM projects WHERE id=?",(key,)).fetchone()
            if not project or project["revision"]!=command.revision:
                raise HTTPException(409,"Project changed. Refresh the timeline.")
            tl=Timeline.model_validate_json(project["state_json"])
            assets={a["id"]:a for a in store.library(key)}
            result=propose(db,key,tl,command,assets)
        if preview:
            token=uuid4().hex
            folder=store.path.parent/"renders"/key
            folder.mkdir(parents=True,exist_ok=True)
            encode(store,project,tl,folder/(token+".mp4"),limit=None)
            result["url"]=f"/api/projects/{key}/renders/{token}"
        return result

    return api

