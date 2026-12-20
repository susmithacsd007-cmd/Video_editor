import tempfile
from pathlib import Path
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import styles
from backend.store import Projects
from backend.media import MediaAsset


class Library(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Projects(Path(tmp))
            store.create("p","Shorts","9:16")
            store.add_media(MediaAsset(id="demo",project_id="p",name="own.mp4",duration=8,
                size=20,width=640,height=360,fps=25,codec="h264",audio=True))
            store.query("INSERT INTO reports VALUES('demo',?)",('{"status":"done","events":[{"kind":"Scene boundary","start":3.1}]}',))
            app=FastAPI()
            app.include_router(styles.routes(store))
            api=TestClient(app)
            url="/api/projects/p/styles"
            data=api.get(url).json()
            self.assertEqual(len([p for p in data["profiles"] if p["kind"]=="Manual preset"]),6)
            item=dict(creator="Test",media="demo",rights="Test fixture",category="Fixture")
            self.assertEqual(api.post(url,json=item).status_code,422)
            ref=api.post(url,json=dict(**item,permitted=True)).json()
            self.assertEqual(ref["average_shot"],4)
            result=api.put(url+"/"+ref["id"],json={"hook":"Opening","verification":"Reviewed by user"})
            self.assertEqual(result.json()["hook"],"Opening")
            data=api.get(url).json()
            group=next(p for p in data["profiles"] if p["name"]=="Reference · Fixture")
            self.assertEqual(group["pace"],4)

