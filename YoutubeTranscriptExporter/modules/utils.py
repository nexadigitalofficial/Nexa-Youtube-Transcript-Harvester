"""
utils.py
========
Ortak yardımcı fonksiyonlar: dosya adı temizleme, retry decorator,
logging kurulumu ve küçük tip yardımcıları.
"""

from __future__ import annotations

import functools
import logging
import re
import time
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")

_ILLEGAL_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MULTI_SPACE = re.compile(r"\s+")


def sanitize_filename(name: str, max_length: int = 120) -> str:
    """Windows/Linux/macOS'te güvenli bir dosya/klasör adı üretir."""
    if not name:
        return "untitled"
    cleaned = _ILLEGAL_FS_CHARS.sub(" ", name)
    cleaned = _MULTI_SPACE.sub(" ", cleaned).strip()
    cleaned = cleaned.rstrip(". ")
    if not cleaned:
        cleaned = "untitled"
    return cleaned[:max_length]


def setup_logger(log_path: Path, level: str = "INFO") -> logging.Logger:
    """Hem dosyaya hem konsola yazan bir logger döner."""
    logger = logging.getLogger("yt_transcript_exporter")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()

    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", "%Y-%m-%d %H:%M:%S")
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter("%(message)s"))

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


def retry(max_retries: int = 3, backoff_seconds: float = 2.0, exceptions: tuple = (Exception,)):
    """
    Başarısız çağrıları üstel geri çekilme (exponential backoff) ile
    yeniden deneyen decorator.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            last_exc: Exception | None = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # noqa: BLE001
                    last_exc = exc
                    if attempt == max_retries:
                        break
                    time.sleep(backoff_seconds * attempt)
            assert last_exc is not None
            raise last_exc

        return wrapper

    return decorator


def format_duration(seconds: int | None) -> str:
    if not seconds:
        return "00:00:00"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def normalize_channel_input(raw: str) -> str:
    """
    Kullanıcının girdiği kanal adı / @kullaniciadi / URL / playlist URL'sini
    yt-dlp'nin anlayacağı bir URL'ye dönüştürür.
    """
    raw = raw.strip()
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    if raw.startswith("@"):
        return f"https://www.youtube.com/{raw}"
    # Düz kanal adı girilmişse arama üzerinden en iyi eşleşmeyi bulmaya çalış
    return f"https://www.youtube.com/@{raw}"
