import unittest
import tempfile
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import main,styles,timeline,media,render
from backend.store import Projects


class Choices(unittest.TestCase):
    def test_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Projects(Path(tmp))
            store.create("p","Shorts","9:16")
            app=FastAPI()
            for mod in (timeline,media,render,styles):
                app.include_router(mod.routes(store))
            client=TestClient(app)
            url="/api/projects/p/timeline"
            vid=client.post("/api/projects/p/media?name=a.mp4",content=Path("data/intelligence.mp4").read_bytes()).json()["id"]
            music=client.post("/api/projects/p/media?name=m.wav",content=Path("data/voice.wav").read_bytes()).json()["id"]
            store.query("INSERT INTO reports VALUES(?,?)",(vid,'{"status":"done","events":[{"kind":"Transcript","start":0.5,"end":2.5,"detail":"Welcome"},{"kind":"Voice activity","start":0.5,"end":2.5},{"kind":"Scene boundary","start":5,"end":5},{"kind":"Silence","start":7,"end":9}]}'))
            state=client.post(url,json=dict(action="add",revision=0,target=vid)).json()
            proposal=dict(action="creative",revision=1,choice=dict(style="Energetic",pace=1.6,
                opening="scene",captions="style",join="fade",music=music),suggestions=[state["suggestions"][0]["id"]])
            response=client.post(url+"/draft?preview=true",json=proposal)
            self.assertEqual(response.status_code,200,response.text)
            plan=response.json()
            self.assertEqual(client.get(plan["url"]).status_code,200)
            self.assertEqual(client.get(url).json(),state)
            alternate=dict(proposal,choice=dict(style="Cinematic",pace=5.5))
            alt=client.post(url+"/draft",json=alternate).json()
            self.assertNotEqual(alt["notes"],plan["notes"])
            self.assertEqual(client.post(url,json=dict(alternate,token=plan["token"])).status_code,409)
            edited=client.post(url,json=dict(proposal,token=plan["token"]))
            self.assertEqual(edited.status_code,200,edited.text)
            clips=edited.json()["timeline"]["clips"]
            self.assertEqual(clips[0]["source_in"],5000000)
            self.assertEqual(clips[0]["fx"]["saturation"],1.25)
            self.assertEqual(clips[-1]["text"],"Welcome")
            self.assertEqual(clips[-2]["media"],music)
            self.assertEqual(client.post(url,json=dict(action="undo",revision=2)).json()["timeline"],state["timeline"])

