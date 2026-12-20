import tempfile
import time
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient


class Intelligence(unittest.TestCase):
    def test_report(self):
        from backend import main, media, analysis
        with tempfile.TemporaryDirectory() as directory:
            store = main.Projects(Path(directory))
            store.create("demo","Demo","16:9")
            app = FastAPI()
            app.include_router(media.routes(store))
            app.include_router(analysis.routes(store))
            with TestClient(app) as client:
                url="/api/projects/demo/media"
                raw=Path("data/intelligence.mp4").read_bytes()
                asset=client.post(url+"?name=spoken.mp4",content=raw).json()
                url+="/"+asset["id"]+"/analysis"
                self.assertEqual(client.post(url).status_code,202)
                for _ in range(600):
                    report=client.get(url).json()
                    if report["status"]!="running":
                        break
                    time.sleep(.2)
                print(ascii([(e['kind'],e['start'],e['detail']) for e in report['events']]), report['warnings'])
                self.assertEqual(report["status"],"done")
                events=report["events"]
                self.assertTrue(any(e["kind"]=="Scene boundary" and abs(e["start"]-5)<.1 for e in events))
                self.assertTrue(any("welcome" in e["detail"].lower() for e in events))
                for kind in ["Possible shot change","Voice activity","Transcript","Silence","Long pause","Possible repeated take"]:
                    self.assertTrue(any(e["kind"]==kind for e in events),kind)
                for image in ["sheet","0","1"]:
                    self.assertEqual(client.get(url+"/"+image).content[:2],bytes([255,216]))
                self.assertEqual(client.get(url.replace("demo","other")).status_code,404)
                self.assertEqual(client.get(url).json(),report)
                self.assertEqual(store.get("demo")["revision"],0)

