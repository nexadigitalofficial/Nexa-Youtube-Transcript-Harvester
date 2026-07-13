"""
whisper.py
==========
Transkript/altyazı bulunamayan videolar için fallback: ses indirilir
(yt-dlp) ve `faster-whisper` ile yerel olarak transkribe edilir.

Whisper modeli, thread-pool içindeki her worker'ın ayrı model yüklememesi
için process ömrü boyunca tek sefer (lazy singleton) yüklenir.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import yt_dlp

logger = logging.getLogger("yt_transcript_exporter")

_model_cache = {}


def _get_model(model_name: str, device: str, compute_type: str):
    key = (model_name, device, compute_type)
    if key not in _model_cache:
        from faster_whisper import WhisperModel  # lazy import, ağır bağımlılık

        logger.info("Whisper modeli yükleniyor: %s (%s/%s)", model_name, device, compute_type)
        _model_cache[key] = WhisperModel(model_name, device=device, compute_type=compute_type)
    return _model_cache[key]


def _download_audio(video_url: str, dest_dir: Path, audio_format: str = "mp3") -> Optional[Path]:
    out_template = str(dest_dir / "%(id)s.%(ext)s")
    ydl_opts = {
        "quiet": True,
        "format": "bestaudio/best",
        "outtmpl": out_template,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": "128",
            }
        ],
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            video_id = info.get("id")
        candidate = dest_dir / f"{video_id}.{audio_format}"
        return candidate if candidate.exists() else None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Ses indirilemedi (%s): %s", video_url, exc)
        return None


def transcribe_with_whisper(
    video_url: str,
    model_name: str = "small",
    device: str = "cpu",
    compute_type: str = "int8",
    audio_format: str = "mp3",
) -> Optional[Tuple[str, str]]:
    """
    Videonun sesini indirip Whisper ile transkribe eder.
    Döner: (text, detected_language) ya da başarısızsa None.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        audio_path = _download_audio(video_url, tmp_path, audio_format)
        if audio_path is None:
            return None

        try:
            model = _get_model(model_name, device, compute_type)
            segments, info = model.transcribe(str(audio_path), beam_size=5)
            text = "\n".join(seg.text.strip() for seg in segments if seg.text.strip())
            language = getattr(info, "language", "unknown") or "unknown"
            if not text.strip():
                return None
            return text, language
        except Exception as exc:  # noqa: BLE001
            logger.error("Whisper transkripsiyonu başarısız (%s): %s", video_url, exc)
            return None
