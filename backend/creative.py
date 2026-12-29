"""Construct a disposable draft. Recompute it inside the approval transaction."""
import json
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel, Field
from fastapi import HTTPException
from .styles import profiles,library
from .effects import Properties,transcript,fit_audio
from .suggestions import digest,decide


class Choice(BaseModel):
    style:str
    pace:float=Field(ge=.5,le=600,allow_inf_nan=False)
    opening:Literal["keep","speech","scene"]="keep"
    captions:Literal["keep","style","plain"]="keep"
    grade:bool=True
    join:Literal["keep","cut","fade","dissolve","slide","flash"]="keep"
    intro:Literal["keep","fade","push","focus"]="keep"
    ending:Literal["keep","fade","pull"]="keep"
    music:str=""


def propose(db,key,tl,cmd,assets,approving=False):
    from .timeline import Clip,require,validate
    choice=cmd.choice
    require(choice,"Select a style.")
    profile=next((p for p in profiles(library(db,key)) if p["name"]==choice.style),None)
    require(profile,"Style unavailable.")
    if cmd.suggestions:
        decide(db,key,tl,cmd)
    videos=[c for c in tl.clips if c.track=="video"]
    require(videos,"Add video to the timeline first.")
    reports={}
    for media in {c.media for c in videos}:
        row=db.execute("SELECT result FROM reports WHERE asset=?",(media,)).fetchone()
        if row and json.loads(row[0])["status"]=="done":
            reports[media]=json.loads(row[0])["events"]
    require(reports,"Analyse a video on the timeline first.")
    notes=[f"{choice.style} · {len(cmd.suggestions)} approved cut candidates",
           f"Target shot spacing {choice.pace:g}s. Use nearby detected boundaries and voice starts."]
    def marks(c,kinds):
        return sorted({round(e["start"]*1e6) for e in reports.get(c.media,[])
                       if e["kind"] in kinds and c.source_in<=round(e["start"]*1e6)<c.source_out})

    if choice.opening!="keep":
        first=videos[0]
        kinds=["Voice activity"] if choice.opening=="speech" else ["Scene boundary"]
        starts=[n for n in marks(first,kinds) if first.source_in+100000<n<first.source_out-150000]
        require(starts,"No suitable opening in the first clip. Choose original order.")
        point=starts[0]
        lead=first.model_copy(update=dict(source_in=point,id=uuid4().hex,origin=first.origin or first.id))
        tail=first.model_copy(update=dict(source_out=point,start=lead.end,id=uuid4().hex,origin=first.origin or first.id))
        videos[:1]=[lead,tail]
        notes.append(f"Open at source {point/1e6:g}s. Move the earlier part after the rest of clip one.")
    result=[]
    spacing=round(choice.pace*1e6)
    for c in videos:
        points=[c.source_in]
        for t in marks(c,["Scene boundary","Voice activity","Possible shot change"]):
            if c.at(t)-c.at(points[-1])>=spacing*.8 and c.source_out-t>=400000:
                points.append(t)
        points.append(c.source_out)
        for a,b in zip(points,points[1:]):
            fx=c.fx.model_copy()
            if choice.grade:
                fx.saturation=profile.get("saturation",1)
                fx.contrast=profile.get("contrast",1)
                fx.zoom=round(profile.get("zoom",1)*(1.04 if len(result)%2 else 1),3)
            if choice.join!="keep":
                fx.transition=choice.join if result else "cut"
            piece=c.model_copy(update=dict(start=c.at(a),source_in=a,source_out=b,fx=fx))
            if len(points)>2:
                piece.id=uuid4().hex
                piece.origin=c.origin or c.id
            result.append(piece)
    notes.append(f"{len(result)} video clips · {choice.join} joins. "+(
        f"Contrast {result[0].fx.contrast}, saturation {result[0].fx.saturation}, zoom {result[0].fx.zoom}× with 4% alternating punch-ins."
        if choice.grade else "Keep current visual settings."))
    for clip,mode,edge in [(result[0],choice.intro,"fade_in"),(result[-1],choice.ending,"fade_out")]:
        if mode=="fade":
            setattr(clip.fx,edge,.65)
        elif mode!="keep":
            require(clip.fx.motion=="still" or clip!=result[0] or choice.intro in ("fade","keep") or edge=="fade_in",
                    "Choose only one camera motion for a single shot.")
            clip.fx.motion=mode
    notes.append(f"Intro {choice.intro} · Ending {choice.ending}")
    audio=[c for c in tl.clips if c.track=="audio"]
    if choice.music:
        track=assets.get(choice.music)
        require(track and track.get("music"),"Choose an imported music track.")
        audio=list(fit_audio(Clip(id=uuid4().hex,track="audio",media=choice.music,start=0,source_in=0,
                    source_out=min(result[-1].end,round(track["duration"]*1e6)),fx=Properties(volume=.22,audio_out=.4,duck=True)),result[-1].end))
        notes.append(f"Replace the audio lane with {track['name']} at 22% volume. Repeat to fit and lower during detected speech.")
    else:
        notes.append("Keep separate audio at its existing positions.")
    cues=[c for c in tl.clips if c.track=="caption"]
    if choice.captions!="keep":
        style=Properties()
        if choice.captions=="style":
            style=Properties(size=profile.get("size",40),position=profile.get("position","bottom"),
                             color=profile.get("color","#ffffff"))
        cues=transcript(db,result,style)
        require(cues,"No transcript available. Keep existing captions.")
        notes.append(f"Replace captions with {len(cues)} transcript cues · {style.size}px {style.color} {style.position}.")
    else:
        notes.append("Keep existing captions at their current positions.")
    tl.clips=result+audio+cues
    validate(tl.clips,assets)
    # Random new instance IDs are assigned only to the actual saved edit.
    signature=digest(key,cmd.revision,choice.model_dump(),profile,cmd.suggestions,reports,
                     [c.model_dump(exclude={"id","origin"}) for c in tl.clips])
    if approving and cmd.token!=signature:
        raise HTTPException(409,"The proposal changed. Review a new draft.")
    return {"token":signature,"notes":notes,
            "shots":[dict(start=c.start,media=c.media,source_in=c.source_in,source_out=c.source_out) for c in result]}

