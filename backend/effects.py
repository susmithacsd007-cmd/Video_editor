from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from uuid import uuid4
import json


class Properties(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    brightness: float = Field(0,ge=-1,le=1)
    contrast: float = Field(1,ge=0,le=3)
    saturation: float = Field(1,ge=0,le=3)
    zoom: float = Field(1,ge=1,le=4)
    crop_x: float = Field(0,ge=0,le=40)
    crop_y: float = Field(0,ge=0,le=40)
    rotation: Literal[0,90,180,270] = 0
    fade_in: float = Field(0,ge=0,le=10)
    fade_out: float = Field(0,ge=0,le=10)
    transition: Literal["cut","dissolve","fade"] = "cut"
    seconds: float = Field(.4,ge=.1,le=3)
    volume: float = Field(1,ge=0,le=2)
    mute: bool = False
    audio_in: float = Field(0,ge=0,le=10)
    audio_out: float = Field(0,ge=0,le=10)
    size: int = Field(36,ge=12,le=96)
    color: str = Field("#ffffff",pattern="^#[0-9a-fA-F]{6}$")
    position: Literal["top","middle","bottom"] = "bottom"


def transcript(db, clips, style):
    from .timeline import Clip
    cues=[]
    for c in clips:
        if c.track!="video":
            continue
        row=db.execute("SELECT result FROM reports WHERE asset=?",(c.media,)).fetchone()
        if not row:
            continue
        for event in json.loads(row[0])["events"]:
            if event["kind"]!="Transcript":
                continue
            a=max(c.source_in,round(event["start"]*1e6))
            b=min(c.source_out,round(event["end"]*1e6))
            if cues:
                a=max(a,c.source_in+cues[-1].end-c.start)
            if b>a:
                cues.append(Clip(id=uuid4().hex,media=c.media,track="caption",start=c.start+a-c.source_in,
                                 source_in=a,source_out=b,text=event["detail"],fx=style))
    return cues

