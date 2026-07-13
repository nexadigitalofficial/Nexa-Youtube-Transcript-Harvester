"""
channel.py
==========
Kanal / playlist keşif modülü.

Kullanıcının girdiği kanal adı, @kullaniciadi, kanal URL'si veya playlist
URL'sini alıp yt-dlp'nin `extract_flat` modu ile hızlıca tüm video ID ve
temel metadata listesini çıkarır (video indirmeden, sadece liste).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

import yt_dlp

from modules.utils import normalize_channel_input

logger = logging.getLogger("yt_transcript_exporter")


@dataclass
class VideoRef:
    video_id: str
    title: str
    url: str
    duration: Optional[int] = None
    upload_date: Optional[str] = None
    view_count: Optional[int] = None


def discover_channel_name(url: str) -> str:
    """Kanalın görünen adını (klasör adı için) tespit eder."""
    ydl_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "playlistend": 1,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return (
                info.get("channel")
                or info.get("uploader")
                or info.get("title")
                or "UnknownChannel"
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Kanal adı tespit edilemedi (%s): %s", url, exc)
        return "UnknownChannel"


def list_all_videos(raw_input: str) -> List[VideoRef]:
    """
    Verilen kanal/playlist girdisinden tüm public video referanslarını
    (indirmeden) listeler. /videos sekmesini hedefleyerek shorts/live
    karışıklığını azaltır.
    """
    url = normalize_channel_input(raw_input)

    # Kanal URL'siyse /videos sekmesine yönlendir (tüm normal videoları kapsar)
    candidate_urls = [url]
    if "/videos" not in url and "playlist" not in url and "list=" not in url:
        candidate_urls.insert(0, url.rstrip("/") + "/videos")

    ydl_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "ignoreerrors": True,
    }

    videos: List[VideoRef] = []
    seen_ids = set()

    for candidate in candidate_urls:
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(candidate, download=False)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Liste alınamadı (%s): %s", candidate, exc)
            continue

        if not info:
            continue

        entries = info.get("entries") or []
        for entry in entries:
            if not entry:
                continue
            vid = entry.get("id")
            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)
            videos.append(
                VideoRef(
                    video_id=vid,
                    title=entry.get("title") or vid,
                    url=f"https://www.youtube.com/watch?v={vid}",
                    duration=entry.get("duration"),
                    upload_date=entry.get("upload_date"),
                    view_count=entry.get("view_count"),
                )
            )

        if videos:
            break  # ilk başarılı kaynaktan liste alındıysa yeter

    logger.info("Toplam %d video bulundu.", len(videos))
    return videos
