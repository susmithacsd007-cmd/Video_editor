"""Build source-bound proposals and apply approved ranges in one forward pass."""
import hashlib
import json
from collections import defaultdict
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel


class Suggestion(BaseModel):
    id: str
    media: str
    clip: str
    start: int
    end: int
    timeline_start: int
    timeline_end: int
    operation: Literal["ripple_cut"] = "ripple_cut"
    reason: str
    confidence: Literal["low", "medium", "high"]
    preview: str


def digest(*values):
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def candidates(events):
    voices = [(e["start"], e["end"]) for e in events if e["kind"] in ("Voice activity","Transcript")]
    pauses = [(e["start"], e["end"]) for e in events if e["kind"] == "Long pause"]
    for event in events:
        a,b,kind = event["start"],event["end"],event["kind"]
        if kind in ("Long pause","Silence"):
            if b-a < 1.2:
                continue
            if kind=="Long pause" and any(e["kind"]=="Silence" and e["end"]-e["start"]>=1.2
                                          and e["start"]<b and e["end"]>a for e in events):
                continue
            # Prefer the intersection when amplitude and VAD disagree at word edges.
            gaps = [(max(a,x),min(b,y)) for x,y in pauses if min(b,y)-max(a,x)>=1.2]
            if kind=="Silence" and gaps:
                a,b=max(gaps,key=lambda pair:pair[1]-pair[0])
            a,b = a+.15,b-.15
            if any(x<b and y>a for x,y in voices):
                continue
            if kind=="Silence":
                backed = bool(gaps)
                reason = "Quiet interval between voice detections" if backed else "Extended low audio level"
                confidence = "high" if backed else "medium"
            else:
                reason,confidence = "Long gap between voice detections. Background sound may remain", "low"
            yield a,b,reason+". Preserves 150 ms at each edge.",confidence
        elif kind in ("Possible repeated take","Possible blur","Possible shake"):
            yield a,b,kind+": "+event["detail"]+". Check for intentional content or speech.", "low"


def proposals(db,key,timeline,revision):
    rejected=set()
    for row in db.execute("SELECT target FROM edits WHERE project=? AND applied=1 AND action='reject'",(key,)):
        rejected.update(json.loads(row[0]))
    reports={}
    result={}
    for clip in timeline.clips:
        if clip.track!="video":
            continue
        if clip.media not in reports:
            row=db.execute("SELECT result FROM reports WHERE asset=?", (clip.media,)).fetchone()
            if not row:
                continue
            report=json.loads(row[0])
            if report["status"]!="done":
                continue
            reports[clip.media]=(digest(row[0]),list(candidates(report["events"])))
        version,rows=reports[clip.media]
        for a,b,reason,confidence in rows:
            start,end=round(a*1e6),round(b*1e6)
            if not clip.source_in<=start<end<=clip.source_out:
                continue
            if (start,end)==(clip.source_in,clip.source_out):
                continue
            identity=digest(clip.origin or clip.id,clip.media,version,start,end,reason)
            if identity in rejected:
                continue
            token=digest(identity,clip.id,revision)
            preview=f"/api/projects/{key}/media/{clip.media}/preview.mp4#t={a:.6f},{b:.6f}"
            result[token]=(Suggestion(id=token,media=clip.media,clip=clip.id,start=start,end=end,
                timeline_start=clip.at(start),timeline_end=clip.at(end),reason=reason,
                confidence=confidence,preview=preview),identity)
    return result


def decide(db,key,timeline,cmd):
    current=proposals(db,key,timeline,cmd.revision)
    ids=cmd.suggestions
    if not ids or len(set(ids))!=len(ids):
        raise HTTPException(422,"Choose distinct suggestions.")
    if any(token not in current for token in ids):
        raise HTTPException(409,"Suggestions changed. Refresh and review them again.")
    targets=json.dumps([current[token][1] for token in ids])
    if cmd.action=="reject":
        return targets
    ranges=defaultdict(list)
    for token in ids:
        item=current[token][0]
        a,b=item.start,item.end
        if cmd.source_in is not None or cmd.source_out is not None:
            clip=next(c for c in timeline.clips if c.id==item.clip)
            a,b=cmd.source_in,cmd.source_out
            if (len(ids)!=1 or cmd.action!="approve" or a is None or b is None or
                not clip.source_in<=a<b<=clip.source_out or a>=item.end or b<=item.start):
                raise HTTPException(422,"Choose one overlapping range within the suggested clip.")
        ranges[item.clip].append((a,b))
    output=[]
    shift=0
    for clip in timeline.clips:
        if clip.track!="video":
            output.append(clip)
            continue
        cursor=clip.source_in
        cuts=sorted(ranges[clip.id])
        if sum(b-a for a,b in cuts)>=clip.source_out-clip.source_in:
            raise HTTPException(422,"Keep some footage in each clip.")
        for a,b in cuts+[(clip.source_out,clip.source_out)]:
            if a<cursor:
                raise HTTPException(422,"Overlapping cuts. Select only one of the alternatives.")
            if cursor<a:
                output.append(clip.model_copy(update={
                    "id":uuid4().hex if cuts else clip.id,
                    "origin":(clip.origin or clip.id) if cuts else clip.origin,
                    "source_in":cursor,"source_out":a,
                    "start":clip.at(cursor)-shift}))
            shift+=clip.at(b)-clip.at(a)
            cursor=b
    timeline.clips=output
    return targets

