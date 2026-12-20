import os
import subprocess
import tempfile
import unittest

from fastapi.testclient import TestClient


class Import(unittest.TestCase):
    def test_video(self):
        from backend import main
        with tempfile.TemporaryDirectory() as root:
            from pathlib import Path
            old = main.projects.path
            store = main.Projects(Path(root))
            main.projects.path = store.path
            self.addCleanup(setattr, main.projects, "path", old)
            video = Path(root) / "test.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=320x180:rate=24:duration=3", "-c:v", "libx264", video], check=True)
            raw = video.read_bytes()
            with TestClient(main.app) as client:
                key = client.post("/api/projects", json={"name":"Demo"}).json()["id"]
                url = f"/api/projects/{key}/media"
                self.assertEqual(client.post(url+"?name=test.txt", content=raw).status_code, 415)
                self.assertEqual(client.post(url+"?name=test.mp4", content=b"broken").status_code, 422)
                response = client.post(url+"?name=test.mp4", content=raw)
                self.assertEqual(response.status_code, 201, response.text)
                asset = response.json()
                self.assertEqual((asset["duration"], asset["width"], asset["fps"], asset["audio"]),
                                 (3, 320, 24, False))
                path = url+"/"+asset["id"]
                self.assertEqual(client.get(path).json(), asset)
                self.assertEqual(client.get(path+"/thumb.jpg").content[:2], bytes([255,216]))
                self.assertEqual(client.get(path+"/preview.mp4", headers={"range":"bytes=0-99"}).status_code, 206)
                self.assertEqual(client.get(path.replace(key,"other")).status_code, 404)
                self.assertEqual(main.Projects(Path(root)).library(key), [asset])
                self.assertEqual((Path(root)/"media"/key/asset["id"]/"original").read_bytes(), raw)

