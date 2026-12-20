"""Synthetic wiring checks only. No outputs survive the temporary directory."""
import tempfile
import unittest
import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import lab,learning
from backend.store import Projects
from backend.media import MediaAsset


class LabTest(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Projects(Path(tmp))
            store.create("p","Test","9:16")
            app=FastAPI()
            app.include_router(lab.routes(store))
            api=TestClient(app)
            with self.assertRaises(ValueError):
                learning.experiment(store,"prepare")
            for i in range(9):
                key=str(i)
                folder=Path(tmp)/"media"/"p"/key
                folder.mkdir(parents=True)
                (folder/"original").write_bytes(key.encode())
                store.add_media(MediaAsset(id=key,project_id="p",name="fixture",duration=30,size=1,
                    width=320,height=180,fps=24,codec="h264",audio=True))
                events=[dict(kind="Voice activity",start=0,end=10),dict(kind="Silence",start=20,end=30)]
                store.query("INSERT INTO reports VALUES(?,?)",(key,json.dumps(dict(status="done",events=events))))
                url="/api/projects/p/media/"+key+"/lab"
                data=api.get(url).json()
                self.assertIsNone(data["model"])
                for j,s in enumerate(data["items"]):
                    payload=dict(start=s["start"],end=s["end"],report=data["report"],
                                 label=learning.CLASSES[j//2],recording=key,raw=True)
                    self.assertEqual(api.post(url,json=payload).status_code,200)
                self.assertEqual(api.post(url,json=dict(payload,raw=False)).status_code,422)
                self.assertEqual(api.post(url,json=dict(payload,report="old")).status_code,409)
            version=learning.experiment(store,"prepare")
            root=Path(tmp)/"lab"/version
            seen=set()
            for part in ("train","validation","test"):
                groups={r["sha"] for r in json.loads((root/(part+".json")).read_text())}
                self.assertFalse(groups & seen)
                seen.update(groups)
            self.assertEqual(len(seen),9)
            self.assertEqual(learning.experiment(store,"train"),version)
            report=learning.experiment(store,"evaluate")
            for method in ["baseline","classifier"]:
                self.assertIn("false_positives",report[method]["remove"])
            learning.experiment(store,"activate")
            data=api.get(url).json()
            self.assertEqual(data["model"],version)
            self.assertIn(data["items"][0]["prediction"],learning.CLASSES)
            self.assertEqual(store.get("p")["revision"],0)

