import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


class TimelineTest(unittest.TestCase):
    def test_edits(self):
        from backend import main, timeline, media
        with tempfile.TemporaryDirectory() as tmp:
            store = main.Projects(Path(tmp))
            store.create("p", "demo", "16:9")
            def reopen():
                app = FastAPI()
                app.include_router(timeline.routes(store))
                app.include_router(media.routes(store))
                return TestClient(app)

            client = reopen()
            url = "/api/projects/p/timeline"
            raw = Path(tmp)/"input.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=320x180:rate=30:duration=4","-itsoffset","0.25",
                            "-f","lavfi","-i","sine=duration=3","-vf",
                            "select='lt(t,2)+not(mod(n,2))'","-vsync","vfr",raw], check=True)
            asset = client.post("/api/projects/p/media?name=input.mp4", content=raw.read_bytes()).json()
            folder = Path(tmp)/"media"/"p"/asset["id"]
            def timestamps(path):
                result = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_packets",
                    "-show_entries","packet=stream_index,pts_time","-of","json",path]))
                return [sorted(float(p["pts_time"]) for p in result["packets"] if p["stream_index"]==i)
                        for i in range(2)]
            source, audio = timestamps(raw)
            preview, sound = timestamps(folder/"preview.mp4")
            self.assertGreater(len(set(round(b-a,3) for a,b in zip(source,source[1:]))),1)
            self.assertEqual(source, preview)
            self.assertLess(abs(audio[0]-sound[0]),.05)
            state = client.get(url).json()
            def apply(action, expected=200, **fields):
                nonlocal state
                r = client.post(url,json=dict(action=action,revision=state["revision"],**fields))
                self.assertEqual(r.status_code,expected,r.text)
                if expected==200:
                    state=r.json()
                return state["timeline"]
            def check(action, **fields):
                before=state["timeline"]
                after=apply(action,**fields)
                self.assertEqual(apply("undo"),before)
                self.assertEqual(apply("redo"),after)
                return after["clips"]

            media_id=asset["id"]
            first=check("add",target=media_id)[0]["id"]
            a,b=check("split",target=first,position=1234567)
            self.assertEqual(a["source_out"],1234567)
            self.assertEqual(b["source_in"],b["start"])
            self.assertEqual(b["media"],a["media"])
            apply("move",422,target=b["id"],position=500000)
            check("trim",target=a["id"],source_in=100000,source_out=999999)
            check("move",target=b["id"],position=5000000)
            self.assertEqual(check("earlier",target=b["id"])[0]["id"],b["id"])
            check("later",target=b["id"])
            copy=check("duplicate",target=b["id"])[-1]
            check("delete",target=copy["id"])
            check("add",track="audio",target=media_id)
            cue=check("add",track="caption",target=media_id,text="Hello")[-1]
            check("caption",target=cue["id"],text="World")
            other = Path(tmp)/"other.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "color=red:size=320x180:rate=24000/1001:duration=1",other],check=True)
            second = client.post("/api/projects/p/media?name=second.mp4",
                                 content=other.read_bytes()).json()
            self.assertNotEqual(second["fps"],asset["fps"])
            mixed = check("add",target=second["id"])
            joined = [c for c in mixed if c["track"]=="video"]
            previous, last = joined[-2:]
            self.assertEqual(last["start"],previous["start"]+previous["source_out"]-previous["source_in"])
            self.assertEqual(last["media"],second["id"])
            apply("add",422,track="audio",target=second["id"])
            client=reopen()
            self.assertEqual(client.get(url).json(),state)
            apply("undo")
            apply("delete",target=cue["id"])
            apply("redo",422)
            self.assertEqual(client.post(url,json={"action":"undo","revision":0}).status_code,409)
            self.assertEqual(raw.read_bytes(),(folder/"original").read_bytes())

