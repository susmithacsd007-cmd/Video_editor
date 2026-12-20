from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
from fastapi.testclient import TestClient
from backend.store import Projects


class Foundation(unittest.TestCase):
    def test_project_lifecycle(self):
        with tempfile.TemporaryDirectory() as directory:
            from backend.main import app, projects
            with patch.object(projects,"path",Projects(Path(directory)).path), TestClient(app) as client:
                health = client.get("/api/health").json()
                print(health)
                self.assertEqual(health["database"], "ok")
                self.assertEqual(client.get("/docs").status_code, 200)
                url = "/api/projects"
                self.assertEqual(client.get(url).json(), [])
                for body in [{"name":" "}, {"name":"test","aspect":"bad"}]:
                    self.assertEqual(client.post(url, json=body).status_code, 422)
                response = client.post(url, json={"name":" Demo ", "aspect":"9:16"})
                self.assertEqual(response.status_code, 201)
                project = response.json()
                self.assertEqual(project["name"], "Demo")
                self.assertEqual(client.get(url).json(), [project])
                self.assertEqual(client.get(url+"/"+project["id"]).json(), project)
                self.assertEqual(client.get(url+"/unknown").status_code, 404)
                self.assertEqual(Projects(projects.path.parent).get(project["id"])["aspect"], "9:16")
