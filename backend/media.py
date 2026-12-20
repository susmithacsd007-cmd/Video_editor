import json
import math
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

LIMIT = 500 * 1024**2


class MediaAsset(BaseModel):
    id: str
    project_id: str
    name: str
    size: int
    duration: float
    width: int
    height: int
    fps: float
    codec: str
    audio: bool
    music: bool = False


def run(*args):
    try:
        return subprocess.run(args, capture_output=True, check=True, timeout=300).stdout
    except FileNotFoundError:
        raise HTTPException(503, "Install FFmpeg and FFprobe before importing.")
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Processing timed out. Try a shorter video.")
    except subprocess.CalledProcessError:
        raise HTTPException(422, "Cannot decode this video. Try exporting it as MP4.")


def process(folder, name, key, size):
    source = folder / "original"
    options = ["-v", "error", "-protocol_whitelist", "file",
               "-format_whitelist", "mov,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,wav,mp3,flac"]
    # Restrict demuxers to media containers so playlists cannot reference other inputs.
    info = json.loads(run("ffprobe", *options, "-show_streams", "-show_format",
                          "-of", "json", source))
    try:
        if Path(name).suffix.lower() in {".mp3",".m4a",".wav",".flac"}:
            audio=next(s for s in info["streams"] if s["codec_type"]=="audio")
            duration=float(info["format"]["duration"])
            if not 0<duration<=600:
                raise ValueError
            run("ffmpeg",*options,"-i",source,"-vn","-c:a","aac",folder/"preview.mp4")
            return MediaAsset(id=folder.name,project_id=key,name=name,size=size,duration=duration,
                              width=0,height=0,fps=0,codec=audio["codec_name"],audio=True,music=True)
        video = next(s for s in info["streams"] if s["codec_type"] == "video"
                     and not s.get("disposition", {}).get("attached_pic"))
        duration = float(info["format"]["duration"])
        fps = float(Fraction(video["avg_frame_rate"] if video["avg_frame_rate"] != "0/0"
                             else video["r_frame_rate"]))
        if not (0 < duration <= 600 and math.isfinite(fps) and fps > 0
                and 0 < video["width"] * video["height"] <= 4096 * 2160):
            raise ValueError
        asset = MediaAsset(id=folder.name, project_id=key, name=name, size=size,
                           duration=duration, width=video["width"], height=video["height"],
                           fps=fps, codec=video["codec_name"],
                           audio=any(s["codec_type"] == "audio" for s in info["streams"]))
    except (StopIteration, KeyError, ValueError, ZeroDivisionError):
        raise HTTPException(422, "Choose a readable video up to 10 minutes and 4K.")

    run("ffmpeg", *options, "-nostdin", "-xerror", "-i", source, "-map",
        f"0:{video['index']}", "-map", "0:a:0?", "-vf",
        "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
        "-vsync", "0", "-enc_time_base", "-1", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ac", "2", "-movflags", "+faststart", folder / "preview.mp4")
    run("ffmpeg", "-v", "error", "-nostdin", "-i", folder / "preview.mp4",
        "-frames:v", "1", "-vf", "scale=320:-2", folder / "thumb.jpg")
    if not (folder / "thumb.jpg").is_file():
        raise HTTPException(422, "No playable frame found.")
    return asset


def routes(store):
    router = APIRouter(prefix="/api/projects/{key}/media")

    def check(key):
        if not store.get(key):
            raise HTTPException(404, "Project not found")

    @router.get("")
    def library(key: str) -> list[MediaAsset]:
        check(key)
        return store.library(key)

    @router.post("", status_code=201, openapi_extra={"requestBody": {"required": True,
                 "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}})
    async def upload(key: str, request: Request, name: str = Query(min_length=1, max_length=255)) -> MediaAsset:
        check(key)
        if Path(name).suffix.lower() not in {".mov", ".mp4", ".webm", ".mkv", ".m4v",".wav",".mp3",".m4a",".flac"}:
            raise HTTPException(415, "Choose MP4, MOV, M4V, MKV, WebM, MP3, WAV, M4A or FLAC.")
        folder = store.path.parent / "media" / key / uuid4().hex
        folder.mkdir(parents=True)
        size = 0
        try:
            with (folder / "original").open("xb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > LIMIT:
                        raise HTTPException(413, "Video exceeds 500 MiB.")
                    await run_in_threadpool(out.write, chunk)
            asset = await run_in_threadpool(process, folder, name, key, size)
            store.add_media(asset)
            return asset
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    @router.get("/{asset_id}")
    def metadata(key: str, asset_id: str) -> MediaAsset:
        row = store.asset(key, asset_id)
        if not row:
            raise HTTPException(404, "Video not found")
        return row

    @router.get("/{asset_id}/preview.mp4")
    def preview(key: str, asset_id: str):
        return stream(key, asset_id, "preview.mp4")

    @router.get("/{asset_id}/thumb.jpg")
    def thumbnail(key: str, asset_id: str):
        return stream(key, asset_id, "thumb.jpg")

    def stream(key: str, asset_id: str, kind: str):
        metadata(key, asset_id)
        if kind not in ("preview.mp4", "thumb.jpg"):
            raise HTTPException(404)
        path = store.path.parent / "media" / key / asset_id / kind
        if not path.is_file():
            raise HTTPException(404, "Preview missing. Import the video again.")
        return FileResponse(path)

    return router

