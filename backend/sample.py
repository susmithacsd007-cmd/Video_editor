"""Original procedural landscape with optional locally synthesized narration."""
import math
import os
import subprocess
import tempfile
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

lock=Lock()


def frame(t):
    night=t>=6
    u=t%6
    colors=["#141637","#925ba9","#ffdeaf","#65418c","#412e72","#211946","#10122b"] if night else [
        "#ff775e","#ffce87","#fff1b7","#cc6560","#983f57","#5b294c","#261735"]
    def ink(i):
        return tuple(bytes.fromhex(colors[i][1:])[::-1])
    ramp=np.linspace(ink(0),ink(1),540).astype(np.uint8)
    img=np.repeat(ramp[:,None,:],960,axis=1)
    if night:
        for x,y in np.random.default_rng(7).integers([0,0],[960,280],(85,2)):
            cv2.circle(img,(int(x),int(y)),int(1+math.sin(x+t*2)),ink(2),-1)
    cx,cy=(335,165-int(9*u)) if night else (640,124+int(10*u))
    cv2.circle(img,(cx,cy),76,ink(2),-1,cv2.LINE_AA)
    for i in range(4):
        x=np.arange(960)
        z=x+u*(6+8*i)
        y=260+66*i+44*np.sin(z/117+i*4)+23*np.cos(z/54+i)+4*np.sin(z/8)
        cv2.fillPoly(img,[np.vstack([np.column_stack([x,y]),[959,540],[0,540]]).astype(np.int32)],ink(3+i))
        if i>=2:
            for j in range(38):
                a=int((j*67-u*(6+8*i))%1100)-55
                b=int(y[max(0,min(959,a))])+6
                h=(20+j*29%72)*(i-1)
                for k in range(3):
                    top=b-h+k*h//5
                    w=h*(k+3)//23
                    cv2.fillConvexPoly(img,np.array([[a,top],[a-w,top+h//2],[a+w,top+h//2]],np.int32),ink(3+i))
    return img


def build(target):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        movie=work/"mountains.mp4"
        writer=cv2.VideoWriter(str(movie),cv2.VideoWriter_fourcc(*"mp4v"),24,(960,540))
        try:
            for i in range(288):
                writer.write(frame(i/24))
        finally:
            writer.release()
        cmd=["ffmpeg","-nostdin","-v","error","-i",str(movie)]
        if os.name=="nt":
            subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-File",
                            str(Path(__file__).with_name("narrate.ps1").resolve())],
                           cwd=work,check=True,timeout=45)
            cmd+=["-i","day.wav","-i","night.wav","-filter_complex",
                  "[1:a]adelay=450:all=1[a];[2:a]adelay=6500:all=1[b];[a][b]amix=inputs=2,apad=whole_dur=12[s]",
                  "-map","0:v","-map","[s]"]
        cmd+=["-t","12","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","sample.mp4"]
        subprocess.run(cmd,cwd=work,check=True,timeout=120)
        target.write_bytes((work/"sample.mp4").read_bytes())


def routes(store):
    api=APIRouter()
    @api.get("/api/sample.mp4")
    def sample():
        target=store.path.parent/"simple-landscape-v1.mp4"
        with lock:
            if not target.exists():
                try:
                    build(target)
                except (OSError,subprocess.SubprocessError):
                    raise HTTPException(503,"Sample generation failed. Check Windows speech and FFmpeg.")
        return FileResponse(target,media_type="video/mp4")
    return api

