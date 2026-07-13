"""
config.py
=========
Merkezi konfigürasyon modülü.

Tüm ayarlar burada tanımlanır ve isteğe bağlı olarak `.env` dosyasından
veya ortam değişkenlerinden override edilebilir. Böylece kullanıcı
kod dokunmadan davranışı değiştirebilir (thread sayısı, whisper modeli,
dil önceliği vb.).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

# ---------------------------------------------------------------------------
# .env dosyası varsa yükle (opsiyonel bağımlılık - yoksa sessizce geç)
# ---------------------------------------------------------------------------
try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except ImportError:
    pass


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def _env_bool(key: str, default: bool) -> bool:
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "evet"}


def _env_list(key: str, default: List[str]) -> List[str]:
    val = os.environ.get(key)
    if not val:
        return default
    return [x.strip() for x in val.split(",") if x.strip()]


@dataclass
class Config:
    # --- Genel ---
    output_dir: Path = field(default_factory=lambda: Path(os.environ.get("OUTPUT_DIR", "output")))
    max_workers: int = field(default_factory=lambda: _env_int("MAX_WORKERS", 10))
    log_level: str = field(default_factory=lambda: os.environ.get("LOG_LEVEL", "INFO"))

    # --- Transkript ---
    preferred_languages: List[str] = field(
        default_factory=lambda: _env_list("PREFERRED_LANGUAGES", ["tr", "en"])
    )
    allow_auto_generated: bool = field(default_factory=lambda: _env_bool("ALLOW_AUTO_GENERATED", True))

    # --- Whisper (transkript yoksa fallback) ---
    use_whisper_fallback: bool = field(default_factory=lambda: _env_bool("USE_WHISPER_FALLBACK", True))
    whisper_model: str = field(default_factory=lambda: os.environ.get("WHISPER_MODEL", "small"))
    whisper_device: str = field(default_factory=lambda: os.environ.get("WHISPER_DEVICE", "cpu"))
    whisper_compute_type: str = field(default_factory=lambda: os.environ.get("WHISPER_COMPUTE_TYPE", "int8"))

    # --- yt-dlp ---
    yt_dlp_quiet: bool = field(default_factory=lambda: _env_bool("YT_DLP_QUIET", True))
    audio_format: str = field(default_factory=lambda: os.environ.get("AUDIO_FORMAT", "mp3"))

    # --- Retry / Hata Yönetimi ---
    max_retries: int = field(default_factory=lambda: _env_int("MAX_RETRIES", 3))
    retry_backoff_seconds: float = field(default_factory=lambda: float(os.environ.get("RETRY_BACKOFF_SECONDS", 2.0)))

    # --- Çıktı Kontrolü ---
    write_master_txt: bool = field(default_factory=lambda: _env_bool("WRITE_MASTER_TXT", True))
    write_csv: bool = field(default_factory=lambda: _env_bool("WRITE_CSV", True))
    write_json: bool = field(default_factory=lambda: _env_bool("WRITE_JSON", True))
    resume_support: bool = field(default_factory=lambda: _env_bool("RESUME_SUPPORT", True))

    def ensure_dirs(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)


CONFIG = Config()
