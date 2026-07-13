"""
videos.py
=========
Tekil video metadata zenginleştirme.

`channel.py` sadece hızlı/flat bir liste döner (başlık, id). Bu modül
gerektiğinde tek bir videonun tam metadatasını (yayın tarihi, süre,
izlenme) yt-dlp ile ayrıntılı çeker. Varsayılan akışta flat liste
genellikle yeterlidir; bu fonksiyon eksik alanları tamamlamak için
opsiyonel bir katman sağlar.
"""

from __future__ import annotations

import logging
from typing import Optional

import yt_dlp

from modules.channel import VideoRef
from modules.utils import retry

logger = logging.getLogger("yt_transcript_exporter")


@retry(max_retries=2, backoff_seconds=1.5)
def enrich_video_metadata(video: VideoRef) -> VideoRef:
    """Eksik alanları (süre, tarih, izlenme) doldurmak için detaylı sorgu atar."""
    if video.duration and video.upload_date:
        return video  # zaten yeterli veri var, ekstra network çağrısı gerekmiyor

    ydl_opts = {"quiet": True, "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video.url, download=False)
        video.duration = video.duration or info.get("duration")
        video.upload_date = video.upload_date or info.get("upload_date")
        video.view_count = video.view_count or info.get("view_count")
        video.title = video.title or info.get("title")
    except Exception as exc:  # noqa: BLE001
        logger.debug("Metadata zenginleştirme başarısız (%s): %s", video.video_id, exc)
    return video


def format_upload_date(raw: Optional[str]) -> str:
    """YYYYMMDD -> YYYY-MM-DD"""
    if not raw or len(raw) != 8:
        return raw or "bilinmiyor"
    return f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}"
