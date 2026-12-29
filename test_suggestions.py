import tempfile
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import timeline
from backend.store import Projects
from backend.analysis import Report, Event
from backend.media import MediaAsset


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Projects(Path(tmp.name))
        self.store.create("p","test","16:9")
        self.store.add_media(MediaAsset(id="v",project_id="p",name="video.mp4",
            size=100,duration=10,width=320,height=180,fps=25,codec="h264",audio=True))
        self.events = [Event(kind="Silence",start=t,end=t+2,detail="quiet") for t in (1,6)]
        self.report()
        app=FastAPI()
        app.include_router(timeline.routes(self.store))
        self.client=TestClient(app)
        self.url="/api/projects/p/timeline"
        self.state=self.client.get(self.url).json()
        for lane in ["video","audio","caption"]:
            self.apply("add",target="v",track=lane,text="Hello")

    def report(self):
        result=Report(status="done",events=self.events)
        self.store.query("INSERT OR REPLACE INTO reports VALUES(?,?)",("v",result.model_dump_json()))

    def ids(self):
        return [s["id"] for s in self.state["suggestions"]]

    def apply(self,action,expected=200,**fields):
        response=self.client.post(self.url,json={"revision":self.state["revision"],"action":action,**fields})
        self.assertEqual(response.status_code,expected,response.text)
        if expected==200:
            self.state=response.json()
        return self.state["timeline"]

    def test_adjust_and_retime(self):
        clip=self.state["timeline"]["clips"][0]
        before=self.apply("properties",target=clip["id"],fx={"speed":2})
        self.assertEqual(self.state["suggestions"][0]["timeline_start"],575000)
        self.apply("approve",422,suggestions=self.ids()[:1],source_in=3000000,source_out=4000000)
        after=self.apply("approve",suggestions=self.ids()[:1],source_in=1200000,source_out=2400000)
        self.assertEqual(after["clips"][1]["start"],600000)
        self.assertEqual(after["clips"][1]["source_in"],2400000)
        self.assertEqual(self.apply("undo"),before)
        self.assertEqual(self.apply("redo"),after)

    def test_batch(self):
        self.apply("duplicate",target=self.state["timeline"]["clips"][0]["id"])
        before=self.state["timeline"]
        self.assertEqual(len(self.ids()),4)
        after=self.apply("approve",suggestions=self.ids()[:2])
        self.assertEqual([(c["start"],c["source_in"],c["source_out"]) for c in after["clips"][:4]],
            [(0,0,1150000),(1150000,2850000,6150000),(4450000,7850000,10000000),
             (6600000,0,10000000)])
        self.assertEqual(after["clips"][-2:],before["clips"][-2:])
        self.assertEqual(len(self.ids()),2)
        self.assertEqual(self.apply("undo"),before)
        self.assertEqual(self.apply("redo"),after)

    def test_stale(self):
        old=self.ids()
        before=self.apply("move",target=self.state["timeline"]["clips"][0]["id"],position=200000)
        self.apply("approve",409,suggestions=[old[0],self.ids()[1]])
        self.assertEqual(self.client.get(self.url).json()["timeline"],before)
        self.events.append(Event(kind="Possible blur",start=2,end=4,detail="blur"))
        self.report()
        self.apply("approve",409,suggestions=self.ids())
        self.state=self.client.get(self.url).json()
        self.apply("approve",422,suggestions=self.ids())
        self.assertEqual(self.client.get(self.url).json(),self.state)

    def test_reject(self):
        before=self.state["timeline"]
        self.assertEqual(self.apply("reject",suggestions=self.ids()[:1]),before)
        self.assertEqual(len(self.ids()),1)
        self.apply("approve",suggestions=self.ids())
        self.assertEqual(self.ids(),[])
        self.assertEqual(self.apply("undo"),before)
        self.assertEqual(len(self.ids()),1)
        self.assertEqual(self.apply("undo"),before)
        self.assertEqual(len(self.ids()),2)

    def test_protect_voice_edges(self):
        self.events.extend([Event(kind="Voice activity",start=0,end=1.24,detail="voice"),
                            Event(kind="Long pause",start=1.24,end=2.95,detail="gap")])
        self.report()
        item=self.client.get(self.url).json()["suggestions"][0]
        self.assertEqual((item["start"],item["end"]),(1390000,2800000))
        self.assertEqual(item["confidence"],"high")

