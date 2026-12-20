"""Local speech, amplitude gaps and candidate repeated phrases."""
import os
import re
import subprocess
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np


def repeated(phrases):
    previous = []
    for start, end, text in phrases:
        words = re.findall(r"\w+", text.casefold())
        if len(words) < 4:
            continue
        for t, other in reversed(previous[-30:]):
            if SequenceMatcher(None, words, other).ratio() >= .84:
                yield start, end, f"Similar transcript at {t:.2f}s"
                break
        previous.append((start, words))


def analyze(source, duration, emit, progress, warnings):
    from faster_whisper.vad import get_speech_timestamps, VadOptions
    from faster_whisper import WhisperModel

    progress(60, "Extracting audio")
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp)/"audio.pcm"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
                        "-i", source, "-map", "0:a:0", "-vn", "-ac", "1", "-af",
                        "aresample=16000:async=1:first_pts=0", "-t", str(duration),
                        "-f", "s16le", raw], check=True, timeout=300)
        samples = np.fromfile(raw, dtype="<i2").astype(np.float32)/32768
    if not len(samples):
        warnings.append("No decodable audio samples.")
        return
    progress(68, "Measuring silence and voice activity")
    spans = get_speech_timestamps(samples, VadOptions(min_silence_duration_ms=400,
                                  speech_pad_ms=80, min_speech_duration_ms=200))
    for span in spans:
        emit("Voice activity", span["start"]/16000, span["end"]/16000, "Silero VAD", True)

    # 20 ms RMS windows. Padding only completes the final measurement.
    windows = np.pad(samples, (0, -len(samples)%320)).reshape(-1,320)
    quiet = np.mean(windows**2, axis=1) < 10**(-35/10)
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False])).reshape(-1,2)
    for a,b in edges:
        start, end = float(a)*.02, min(float(b)*.02,len(samples)/16000)
        if end-start >= .59999:
            emit("Silence", start, end, "RMS below −35 dBFS")
    for left,right in zip(spans,spans[1:]):
        start,end = left["end"]/16000,right["start"]/16000
        if end-start >= 1.2:
            emit("Long pause", start, end, "Gap between voice detections", True)
    if not spans:
        warnings.append("No voice detected. Transcription skipped.")
        return
    progress(75, "Loading local Whisper")
    try:
        model = WhisperModel(os.getenv("SIMPLE_WHISPER", "data/models/tiny"),
                             device="cpu", compute_type="int8", local_files_only=True, cpu_threads=4)
        segments, _ = model.transcribe(samples, word_timestamps=True, vad_filter=True,
                                       condition_on_previous_text=False, beam_size=3)
        phrases = []
        for seg in segments:
            text = seg.text.strip()
            if text:
                emit("Transcript",seg.start,seg.end,text,True)
                phrases.append((seg.start,seg.end,text))
            progress(min(98,76+int(22*seg.end/duration)), "Transcribing locally")
        for a,b,detail in repeated(phrases):
            emit("Possible repeated take",a,b,detail,True)
    except Exception as exc:
        warnings.append(f"Transcription unavailable ({type(exc).__name__}). Check SIMPLE_WHISPER and local weights.")

