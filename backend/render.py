"""One composition for the review player and the exported file."""
import logging
import json
import time
import re
from concurrent.futures import ThreadPoolExecutor
import subprocess
import tempfile
import textwrap
from pathlib import Path
from threading import Semaphore
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .timeline import Timeline, require

slot = Semaphore(1)


def speech_ranges(store,videos):
    spans=[]
    reports={}
    for c in videos:
        if c.fx.mute or not c.fx.volume:
            continue
        if c.media not in reports:
            rows=store.query("SELECT result FROM reports WHERE asset=?",(c.media,))
            reports[c.media]=json.loads(rows[0]["result"])["events"] if rows else []
        for event in reports[c.media]:
            if event["kind"] not in ("Voice activity","Transcript"):
                continue
            a=max(c.source_in,round(event["start"]*1e6))
            b=min(c.source_out,round(event["end"]*1e6))
            if a<b:
                spans.append((c.at(a)/1e6,c.at(b)/1e6))
    return spans


def encode(store, project, timeline, output, limit=None, progress=None):
    assets={a["id"]:a for a in store.library(project["id"])}
    clips=timeline.clips
    require(any(c.track=="video" for c in clips),"Add video before rendering.")
    length=max(c.end for c in clips)/1e6
    duration=min(length,limit or length)
    require(duration<=600,"Render up to ten minutes at a time.")
    w,h={"16:9":(1280,720),"9:16":(720,1280),"1:1":(720,720)}[project["aspect"]]
    args=["ffmpeg","-nostdin","-v","error","-filter_complex_threads","2"]
    filters=[f"color=black:s={w}x{h}:r=30:d={duration}[base]",
             f"anullsrc=r=48000:cl=stereo:d={duration}[bed]"]
    layer="base"
    audio=["bed"]
    videos=[c for c in clips if c.track=="video"]
    voices=speech_ranges(store,videos) if any(c.fx.duck for c in clips) else []
    index=0
    with tempfile.TemporaryDirectory() as tmp:
        for i,c in enumerate(clips):
            if c.start>=duration*1e6 or c.track=="caption":
                continue
            require(index<64,"Limit this demo to 64 video and audio clips.")
            path=(store.path.parent/"media"/project["id"]/c.media/"original").resolve()
            args+=["-threads","1","-protocol_whitelist","file","-i",str(path)]
            start=c.start/1e6
            a,b=c.source_in/1e6,c.source_out/1e6
            d=(c.end-c.start)/1e6
            f=c.fx
            if c.track=="video":
                j=videos.index(c)
                prev=videos[j-1] if j else None
                nxt=videos[j+1] if j+1<len(videos) else None
                incoming=prev is not None and prev.end==c.start
                outgoing=nxt is not None and nxt.start==c.end
                fade=min(f.fade_in,d)
                tail=min(f.fade_out,d)
                if incoming and f.transition=="fade":
                    fade=max(fade,min(f.seconds/2,d))
                if outgoing and nxt.fx.transition=="fade":
                    tail=max(tail,min(nxt.fx.seconds/2,d))
                hold=min(nxt.fx.seconds,(nxt.end-nxt.start)/1e6) if outgoing and nxt.fx.transition in ("dissolve","slide") else 0
                rotation={0:"null",90:"transpose=clock",180:"hflip,vflip",270:"transpose=cclock"}[f.rotation]
                x,y=(1-f.crop_x/50)/f.zoom,(1-f.crop_y/50)/f.zoom
                chain=[f"[{index}:V:0]trim=start={a}:end={b}",f"setpts=(PTS-STARTPTS)/{f.speed}","fps=30",
                       rotation,f"crop=max(2\\,trunc(iw*{x}/2)*2):max(2\\,trunc(ih*{y}/2)*2)",
                       f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2",
                       f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2","setsar=1",
                       f"eq=brightness={f.brightness}:contrast={f.contrast}:saturation={f.saturation}"]
                if f.motion in ("push","pull"):
                    progress_expr=f"min(1,on/{max(1,round(d*30)-1)})"
                    z="1+.16*"+progress_expr if f.motion=="push" else "1.16-.16*"+progress_expr
                    chain.append(f"zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps=30")
                elif f.motion=="focus":
                    chain.append(f"split[clean{i}][soft{i}];[soft{i}]gblur=sigma=14[blur{i}];"
                                 f"[blur{i}][clean{i}]blend=all_expr='A+(B-A)*min(1,T/{min(d,.8)})'")
                if incoming and f.transition=="flash":
                    chain.append(f"fade=in:d={min(d,f.seconds)}:color=white")
                if fade:
                    chain.append(f"fade=in:d={fade}")
                if tail:
                    chain.append(f"fade=out:st={max(0,d-tail):.6f}:d={tail}")
                chain.extend(["format=yuva420p",f"tpad=stop_mode=clone:stop_duration={hold+.1}"])
                if incoming and f.transition=="dissolve":
                    chain.append(f"fade=in:d={min(f.seconds,d)}:alpha=1")
                chain.append(f"setpts=PTS+{start}/TB[v{i}]")
                filters.append(",".join(chain))
                slide=""
                if incoming and f.transition=="slide":
                    slide=f"x='W*pow(max(0,1-(t-{start})/{min(d,f.seconds)}),2)':"
                filters.append(f"[{layer}][v{i}]overlay={slide}eof_action=pass:enable='gte(t,{start})*lt(t,{start+d+hold})'[m{i}]")
                layer=f"m{i}"
            if assets[c.media]["audio"] and not f.mute:
                chain=[f"[{index}:a:0]aresample=48000:async=1:first_pts=0",
                       "aformat=channel_layouts=stereo",f"atrim=start={a}:end={b}",
                       "asetpts=PTS-STARTPTS",f"volume={f.volume}"]
                if f.speed!=1:
                    chain.append(f"atempo={f.speed}")
                if c.track=="audio" and f.duck:
                    intervals=[f"between(t,{x-start:.6f},{y-start:.6f})" for x,y in voices if x<start+d and y>start]
                    if intervals:
                        chain.append("volume=0.25:enable='"+"+".join(intervals)+"'")
                if f.audio_in:
                    chain.append(f"afade=in:d={min(d,f.audio_in)}")
                if f.audio_out:
                    chain.append(f"afade=out:st={max(0,d-f.audio_out):.6f}:d={min(d,f.audio_out)}")
                chain.append(f"adelay={round(start*48000)}S:all=1[a{i}]")
                filters.append(",".join(chain))
                audio.append(f"a{i}")
            index+=1
        for i,c in enumerate(clips):
            if c.track!="caption" or c.start>=duration*1e6:
                continue
            f=c.fx
            y={"top":"h*0.08","middle":"(h-text_h)/2","bottom":"h*0.92-text_h"}[f.position]
            if f.title!="static":
                phase=f"min(1,(t-{c.start/1e6})/{min(.45,(c.end-c.start)/2e6)})"
                if f.title=="rise":
                    y=f"'{y}+48*(1-{phase})'"
                y+=f":alpha='{phase}'"
            filename=f"caption{i}.txt"
            lines=textwrap.wrap(c.text,max(8,int(w/(f.size*.62))))
            Path(tmp,filename).write_text("\n".join(lines),encoding="utf8")
            filters.append(f"[{layer}]drawtext=textfile={filename}:expansion=none:font=Arial:fontsize={f.size}:"
                           f"fontcolor=0x{f.color[1:]}:borderw=2:x=(w-text_w)/2:y={y}:"
                           f"enable='gte(t,{c.start/1e6})*lt(t,{c.end/1e6})'[s{i}]")
            layer=f"s{i}"
        filters.append("".join(f"[{s}]" for s in audio)+
                       f"amix=inputs={len(audio)}:duration=first:normalize=0,alimiter=limit=0.95:level=0[mix]")
        Path(tmp,"plan.txt").write_text(";\n".join(filters))
        args+=["-filter_complex_script","plan.txt","-map",f"[{layer}]","-map","[mix]","-t",str(duration),
               "-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","19",
               "-c:a","aac","-movflags","+faststart",str(output.resolve())]
        try:
            with slot:
                with tempfile.TemporaryFile() as errors:
                    with subprocess.Popen(args[:1]+["-progress","progress.txt"]+args[1:],
                                          cwd=tmp,stderr=errors) as process:
                        deadline=time.monotonic()+600
                        while process.poll() is None:
                            if time.monotonic()>deadline:
                                process.kill()
                                raise subprocess.TimeoutExpired(args,600)
                            if progress:
                                try:
                                    values=re.findall(r"out_time_us=(\d+)",Path(tmp,"progress.txt").read_text())
                                    if values:
                                        progress(min(99,int(int(values[-1])/10000/duration)))
                                except OSError:
                                    pass
                            time.sleep(.2)
                        if process.returncode:
                            errors.seek(0)
                            raise subprocess.CalledProcessError(process.returncode,args,stderr=errors.read())
        except (subprocess.SubprocessError,OSError) as exc:
            logging.error("Encoder failed %s",getattr(exc,"stderr",exc))
            output.unlink(missing_ok=True)
            raise HTTPException(422,"Render failed. Check FFmpeg filters, fonts and input media.")


def routes(store):
    api=APIRouter(prefix="/api/projects/{key}/renders")
    workers=ThreadPoolExecutor(max_workers=1)
    jobs={}

    @api.post("/jobs",status_code=202)
    def submit(key:str,revision:int):
        project=store.get(key)
        if not project or project["revision"]!=revision:
            raise HTTPException(409,"Reload before exporting.")
        timeline=Timeline.model_validate_json(project["state_json"])
        token=uuid4().hex
        directory=store.path.parent/"renders"/key
        directory.mkdir(parents=True,exist_ok=True)
        jobs[key,token]=dict(id=token,revision=revision,status="queued",progress=0)

        def work():
            job=jobs[key,token]
            job["status"]="encoding"
            try:
                encode(store,project,timeline,directory/(token+".mp4"),
                       progress=lambda pct:job.update(progress=pct))
                job.update(status="done",progress=100,url=f"/api/projects/{key}/renders/{token}")
            except Exception as exc:
                logging.exception("Export failed")
                job.update(status="failed",error=getattr(exc,"detail","Could not export this project."))
        workers.submit(work)
        return jobs[key,token].copy()

    @api.get("/jobs/{token}")
    def progress(key:str,token:str):
        if (key,token) not in jobs:
            raise HTTPException(404,"Export job no longer available.")
        return jobs[key,token].copy()

    @api.post("")
    def render(key:str,revision:int):
        project=store.get(key)
        if not project or project["revision"]!=revision:
            raise HTTPException(409,"Reload the project before rendering.")
        token=uuid4().hex
        out=store.path.parent/"renders"/key
        out.mkdir(parents=True,exist_ok=True)
        encode(store,project,Timeline.model_validate_json(project["state_json"]),out/(token+".mp4"))
        return {"url":f"/api/projects/{key}/renders/{token}"}

    @api.get("/{token}")
    def file(key:str,token:str):
        if not store.get(key) or not token.isalnum():
            raise HTTPException(404)
        path=store.path.parent/"renders"/key/(token+".mp4")
        if not path.is_file() or jobs.get((key,token),{}).get("status","done")!="done":
            raise HTTPException(404)
        return FileResponse(path,media_type="video/mp4")
    return api

