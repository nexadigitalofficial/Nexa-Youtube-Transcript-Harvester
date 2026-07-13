"""
writer.py
=========
Tüm dosya çıktı işlemleri: tekil video TXT'leri, master.txt, videos.csv,
metadata.json. Ayrıca resume desteği için "hangi videolar zaten işlendi"
kontrolünü sağlar.
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from modules.utils import sanitize_filename

logger = logging.getLogger("yt_transcript_exporter")


@dataclass
class VideoResult:
    index: int
    video_id: str
    title: str
    url: str
    upload_date: str
    duration: str
    view_count: Optional[int]
    language: Optional[str]
    subtitle_type: Optional[str]  # "manual" | "auto" | "whisper" | None
    has_transcript: bool
    folder: str
    error: Optional[str] = None


def video_folder(output_root: Path, channel_name: str, index: int) -> Path:
    channel_dir = output_root / sanitize_filename(channel_name)
    return channel_dir / f"{index:03d}"


def already_processed(output_root: Path, channel_name: str, index: int) -> bool:
    """Resume desteği: video.txt zaten varsa tekrar işlenmez."""
    folder = video_folder(output_root, channel_name, index)
    return (folder / "video.txt").exists()


def write_video_txt(
    output_root: Path,
    channel_name: str,
    index: int,
    title: str,
    url: str,
    video_id: str,
    upload_date: str,
    transcript_text: str,
) -> Path:
    folder = video_folder(output_root, channel_name, index)
    folder.mkdir(parents=True, exist_ok=True)
    txt_path = folder / "video.txt"

    content = (
        f"Başlık\n{title}\n\n"
        f"URL\n{url}\n\n"
        f"Video ID\n{video_id}\n\n"
        f"Yayın Tarihi\n{upload_date}\n\n"
        f"Transkript\n{transcript_text}\n"
    )
    txt_path.write_text(content, encoding="utf-8")
    return txt_path


def write_master_txt(output_root: Path, channel_name: str, results: List[VideoResult]) -> Path:
    channel_dir = output_root / sanitize_filename(channel_name)
    master_path = channel_dir / "master.txt"

    parts = []
    for r in results:
        if not r.has_transcript:
            continue
        video_txt = video_folder(output_root, channel_name, r.index) / "video.txt"
        if not video_txt.exists():
            continue
        parts.append("=" * 32)
        parts.append(f"Video {r.index}: {r.title}")
        parts.append("=" * 32)
        parts.append(video_txt.read_text(encoding="utf-8"))
        parts.append("")

    master_path.write_text("\n".join(parts), encoding="utf-8")
    return master_path


def write_videos_csv(output_root: Path, channel_name: str, results: List[VideoResult]) -> Path:
    channel_dir = output_root / sanitize_filename(channel_name)
    csv_path = channel_dir / "videos.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["Başlık", "URL", "Tarih", "Süre", "İzlenme", "Dil", "Altyazı Tipi", "Transcript Var", "Hata"]
        )
        for r in results:
            writer.writerow(
                [
                    r.title,
                    r.url,
                    r.upload_date,
                    r.duration,
                    r.view_count or "",
                    r.language or "",
                    r.subtitle_type or "",
                    "Evet" if r.has_transcript else "Hayır",
                    r.error or "",
                ]
            )
    return csv_path


def write_metadata_json(output_root: Path, channel_name: str, results: List[VideoResult], language_hint: str) -> Path:
    channel_dir = output_root / sanitize_filename(channel_name)
    meta_path = channel_dir / "metadata.json"

    success_count = sum(1 for r in results if r.has_transcript)
    payload = {
        "channel": channel_name,
        "videos_total": len(results),
        "videos_with_transcript": success_count,
        "videos_failed": len(results) - success_count,
        "language": language_hint,
        "export_date": datetime.now(timezone.utc).isoformat(),
    }
    meta_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta_path
