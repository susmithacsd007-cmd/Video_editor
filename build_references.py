"""Reanalyse locally supplied, rights-cleared files from a JSON manifest."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import av
import cv2
import numpy as np
from scenedetect.detectors import ContentDetector
from backend import main  # Configure the local FFmpeg path.


def measure(path):
    detector=ContentDetector(threshold=22,min_scene_len=3)
    cuts=[]
    times=[]
    with av.open(str(path)) as container:
        duration=container.duration/1e6
        audio=bool(container.streams.audio)
        for f in container.decode(video=0):
            if f.time is None or times and f.time-times[-1]<.095:
                continue
            times.append(f.time)
            image=f.reformat(width=256,height=144,format="bgr24").to_ndarray()
            for idx in detector.process_frame(len(times)-1,image):
                cuts.append(round(times[idx],3))
    assert times and duration>0
    sound={"present":audio}
    if audio:
        pcm=subprocess.check_output(["ffmpeg","-v","error","-protocol_whitelist","file","-i",path,
                                    "-vn","-ac","1","-ar","8000","-f","s16le","-"])
        x=np.frombuffer(pcm,np.int16).astype(float)/32768
        if x.size:
            sound["rms_dbfs"]=round(float(10*np.log10(max(1e-12,np.mean(x*x)))),2)
    return dict(duration=round(duration,3),cuts=cuts,average_shot=round(duration/(1+len(cuts)),3),
                cuts_per_minute=round(len(cuts)*60/duration,2),audio=sound,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    rows=[]
    for item in json.loads(args.manifest.read_text(encoding="utf8")):
        assert item["rights"] and item["creator"] and item["id"].isdecimal()
        path=args.manifest.parent/(item["id"]+".webm")
        try:
            values=measure(path)
            rows.append({**item,**values,"verification":"Licence recorded from Commons; annotations unreviewed",
                         "engagement":None,"captions":None,"effects":None,"transitions":None,"hook":None,"notes":None})
            args.output.write_text(json.dumps(rows,indent=2),encoding="utf8")
        except Exception as exc:
            print(item["id"],type(exc).__name__)
    print(len(rows),"analysed")

