import os
import shutil
import subprocess
from pathlib import Path
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, StringConstraints
from typing_extensions import Annotated

from .store import Projects
from .media import routes
from .lab import routes as lab_routes
from .sample import routes as sample_routes
from .render import routes as render_routes
from .styles import routes as style_routes
from .analysis import routes as analysis_routes
from .timeline import routes as timeline_routes

import sys
import static_ffmpeg

load_dotenv()
bundled = Path(static_ffmpeg.__file__).parent / "bin" / sys.platform
if bundled.is_dir():
    os.environ["PATH"] += os.pathsep + str(bundled)
app = FastAPI(title="Simple local editor")
projects = Projects(Path(os.getenv("SIMPLE_DATA") or os.getenv("FRAMECUT_DATA", "data")))
app.include_router(routes(projects))
app.include_router(lab_routes(projects))
app.include_router(sample_routes(projects))
app.include_router(timeline_routes(projects))
app.include_router(analysis_routes(projects))
app.include_router(render_routes(projects))
app.include_router(style_routes(projects))


class NewProject(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    aspect: Literal["16:9", "9:16", "1:1"] = "16:9"


class Project(NewProject):
    id: str
    created_at: str
    revision: int


def available(tool):
    path = shutil.which(tool)
    if not path:
        return False
    try:
        return subprocess.run([path, "-version"], capture_output=True, timeout=6).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@app.get("/api/health")
def health():
    projects.query("SELECT id FROM projects LIMIT 1")
    return {"status": "ok", "database": "ok", "tools": {
        name: available(name) for name in ("ffmpeg", "ffprobe")}}


@app.get("/api/projects")
def recent() -> list[Project]:
    return projects.recent()


@app.post("/api/projects", status_code=201)
def create(body: NewProject) -> Project:
    return projects.create(uuid4().hex, body.name, body.aspect)


@app.get("/api/projects/{key}")
def detail(key: str) -> Project:
    return projects.get(key) or missing()


def missing():
    raise HTTPException(404, "Project not found")

