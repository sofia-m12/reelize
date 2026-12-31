from functools import cache
from pathlib import Path

import av
from faster_whisper import WhisperModel

import storage

MODEL = "distil-small.en"


@cache
def load_model() -> WhisperModel:
    return WhisperModel(
        MODEL, device="cpu", compute_type="int8", download_root=str(storage.models_dir())
    )


def has_audio(path: Path) -> bool:
    with av.open(str(path)) as container:
        return bool(container.streams.audio)


def transcribe(path: Path) -> str:
    if not has_audio(path):
        return ""
    segments, _ = load_model().transcribe(str(path), language="en")
    return " ".join(segment.text.strip() for segment in segments)
