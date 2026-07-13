"""
transcript.py
=============
YouTube'un resmi/otomatik altyazılarını `youtube-transcript-api` ile çeker.

Döner: (transcript_text, language_code, subtitle_type) ya da bulunamazsa None.
subtitle_type: "manual" | "auto" | None
"""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

logger = logging.getLogger("yt_transcript_exporter")

TranscriptResult = Tuple[str, str, str]  # (text, language, type)


def _flatten(fetched) -> str:
    """
    `fetched`, youtube-transcript-api 1.x'te bir FetchedTranscript nesnesidir
    (iterable, her eleman .text içerir). to_raw_data() ile dict listesine
    çevirip eski/yeni sürüm farklarından bağımsız şekilde metni birleştirir.
    """
    try:
        raw = fetched.to_raw_data()
    except AttributeError:
        raw = fetched  # zaten dict listesi (eski sürüm uyumluluğu)
    lines = [seg.get("text", "").strip() for seg in raw if seg.get("text", "").strip()]
    return "\n".join(lines)


# Tek bir API istemcisi yeterli, thread'ler arası paylaşılabilir (stateless HTTP çağrıları yapar)
_api = YouTubeTranscriptApi()


def fetch_transcript(video_id: str, preferred_languages: List[str], allow_auto: bool = True) -> Optional[TranscriptResult]:
    """
    Belirtilen dil önceliğine göre transkript arar. Önce manuel (insan yapımı)
    altyazıyı dener, ardından (izin verilmişse) otomatik oluşturulan altyazıya
    düşer. Hiçbiri yoksa None döner (whisper fallback devreye girsin diye).

    Not: youtube-transcript-api >=1.0 ile API instance tabanlıdır
    (`YouTubeTranscriptApi().list(video_id)`), eski statik `list_transcripts`
    metodu kaldırılmıştır.
    """
    try:
        transcript_list = _api.list(video_id)
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable) as exc:
        logger.info("Altyazı yok/kapalı (%s): %s", video_id, type(exc).__name__)
        return None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Transkript listesi alınamadı (%s): %s", video_id, exc)
        return None

    # 1) Manuel altyazı, tercih edilen dillerde
    try:
        t = transcript_list.find_manually_created_transcript(preferred_languages)
        data = t.fetch()
        return _flatten(data), t.language_code, "manual"
    except Exception:  # noqa: BLE001
        pass

    # 2) Otomatik altyazı, tercih edilen dillerde
    if allow_auto:
        try:
            t = transcript_list.find_generated_transcript(preferred_languages)
            data = t.fetch()
            return _flatten(data), t.language_code, "auto"
        except Exception:  # noqa: BLE001
            pass

    # 3) Herhangi bir dilde manuel/otomatik (çeviri olmadan) — son çare
    try:
        for t in transcript_list:
            if not allow_auto and t.is_generated:
                continue
            data = t.fetch()
            kind = "auto" if t.is_generated else "manual"
            return _flatten(data), t.language_code, kind
    except Exception as exc:  # noqa: BLE001
        logger.info("Uygun transkript bulunamadı (%s): %s", video_id, exc)

    return None
