import tempfile
import time
import subprocess
import unittest
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import main, media, render, timeline


class Render(unittest.TestCase):
    def test_composition(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=main.Projects(Path(tmp))
            store.create("demo","Demo","16:9")
            app=FastAPI()
            for mod in (media,timeline,render):
                app.include_router(mod.routes(store))
            client=TestClient(app)
            url="/api/projects/demo"
            rev=0
            def edit(action,**fields):
                nonlocal rev
                r=client.post(url+"/timeline",json=dict(revision=rev,action=action,**fields))
                self.assertEqual(r.status_code,200,r.text)
                rev+=1
                return r.json()["timeline"]["clips"]
            def upload(name,inputs):
                path=Path(tmp)/name
                subprocess.run(["ffmpeg","-v","error",*inputs,str(path)],check=True)
                return client.post(url+"/media?name="+name,content=path.read_bytes()).json()["id"]
            for color in ("red","blue"):
                key=upload(color+".mp4",["-f","lavfi","-i",f"color={color}:s=320x180:r=30:d=2",
                            "-f","lavfi","-i","sine=frequency=440:duration=2","-c:v","libx264"])
                clip=edit("add",target=key)[-1]
            before=edit("properties",target=clip["id"],fx={"transition":"dissolve","seconds":.6,
                       "brightness":.05,"saturation":.9,"contrast":1.1,"rotation":180,"zoom":1.1,
                       "crop_x":4,"crop_y":5,"fade_out":.4,"mute":True})
            edit("undo")
            self.assertEqual(edit("redo"),before)
            music=upload("tone.wav",["-f","lavfi","-i","sine=frequency=880:duration=4"])
            sound=edit("add",track="audio",target=music)[-1]
            edit("properties",target=sound["id"],fx={"volume":.6,"audio_in":.3,"audio_out":.3})
            store.query("INSERT INTO reports VALUES(?,?)",(key,'{"status":"done","events":[{"kind":"Transcript","start":0.8,"end":1.5,"detail":"Sample"}]}'))
            cue=edit("transcribe")[-1]
            self.assertEqual(cue["start"],2800000)
            edit("properties",target=cue["id"],fx={"size":60,"color":"#00ff00","position":"top"})
            def export():
                response=client.post(url+"/renders?revision="+str(rev))
                self.assertEqual(response.status_code,200,response.text)
                path=Path(tmp)/"render.mp4"
                path.write_bytes(client.get(response.json()["url"]).content)
                return path
            path=export()
            def pixel(t):
                cap=cv2.VideoCapture(str(path))
                cap.set(cv2.CAP_PROP_POS_MSEC,t*1000)
                ok,img=cap.read()
                cap.release()
                self.assertTrue(ok)
                return img
            self.assertGreater(pixel(1)[300,300,2],200)
            self.assertTrue((pixel(2.3)[300,300,[0,2]]>60).all())
            self.assertGreater(pixel(3)[:220,:,1].max(),180)
            self.assertLess(pixel(3.97).mean(),40)
            samples=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),
                "-ac","1","-ar","48000","-f","f32le","-"]),np.float32)
            self.assertAlmostEqual(len(samples)/48000,4,delta=.05)
            def gain(offset,hz):
                return abs(np.fft.rfft(samples[offset:offset+48000])[hz])
            self.assertGreater(gain(24000,440),500)
            self.assertGreater(gain(24000,880),500)
            self.assertLess(gain(120000,440),50)
            edit("properties",target=clip["id"],fx={"transition":"fade"})
            export()
            self.assertLess(pixel(2).mean(),15)
            edit("trim",target=sound["id"],source_out=1500000)
            loops=edit("fit",target=sound["id"])
            self.assertEqual([(c["start"],c["source_out"]) for c in loops if c["track"]=="audio"],
                             [(0,1500000),(1500000,1500000),(3000000,1000000)])
            edit("undo")
            edit("undo")
            edit("properties",target=cue["id"],fx={"title":"rise","position":"middle"})
            edit("properties",target=sound["id"],fx={"duck":True})
            edit("properties",target=clip["id"],fx={"motion":"focus","transition":"slide"})
            export()
            mix=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),
                "-ac","1","-ar","48000","-f","f32le","-"]),np.float32)
            def tone(t):
                i=round(t*48000)
                return abs(np.fft.rfft(mix[i:i+9600])[176])
            self.assertAlmostEqual(tone(3)/tone(2.4),.25,delta=.05)
            self.assertGreater(pixel(2.05)[300,100,2],180)
            self.assertGreater(pixel(2.6)[300,300,0],180)
            edit("properties",target=clip["id"],fx={"motion":"push","transition":"flash","speed":2})
            export()
            self.assertGreater(pixel(2.03).mean(),175)
            edit("properties",target=clip["id"],fx={"motion":"pull","fade_out":.4})
            export()
            self.assertLess(pixel(3.97).mean(),40)
            for _ in range(5):
                edit("undo")
            store.query("UPDATE projects SET aspect='9:16' WHERE id='demo'")
            edit("trim",target=clip["id"],source_in=200000,source_out=1900000)
            job=client.post(url+"/renders/jobs?revision="+str(rev)).json()
            self.assertEqual(job["revision"],rev)
            edit("undo")
            self.assertEqual(client.post(url+"/renders/jobs?revision="+str(rev-1)).status_code,409)
            for _ in range(600):
                status=client.get(url+"/renders/jobs/"+job["id"]).json()
                if status["status"] in ("done","failed"):
                    break
                time.sleep(.2)
            self.assertEqual(status["status"],"done",status)
            self.assertEqual(status["progress"],100)
            content=client.get(status["url"]).content
            self.assertEqual(content,client.get(status["url"]).content)
            path.write_bytes(content)
            self.assertEqual(pixel(1).shape[:2],(1280,720))
            self.assertGreater(pixel(1)[640,360,2],200)
            self.assertGreater(pixel(3)[640,360,0],180)
            self.assertGreater(pixel(3)[:300,:,1].max(),180)
            self.assertLess(pixel(3.85).mean(),5)
            self.assertGreater(len(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),
                "-map","0:a","-f","s16le","-"])),100000)

