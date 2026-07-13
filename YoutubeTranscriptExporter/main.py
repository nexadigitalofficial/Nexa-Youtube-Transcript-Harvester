#!/usr/bin/env python3
"""
main.py
=======
YouTube Transcript Exporter — production-grade CLI.

Kullanım:
    python main.py
    (İstenirse) python main.py --channel "@YigitNarin"

Kullanıcıdan yalnızca kanal adı / @kullaniciadi / kanal URL'si / playlist
URL'si istenir. Gerisi otomatiktir: video keşfi -> transkript ->
(yoksa) whisper -> TXT/CSV/JSON/log çıktısı.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table

from config import CONFIG
from modules.channel import VideoRef, discover_channel_name, list_all_videos
from modules.transcript import fetch_transcript
from modules.utils import format_duration, retry, sanitize_filename, setup_logger
from modules.videos import format_upload_date
from modules.whisper import transcribe_with_whisper
from modules.writer import (
    VideoResult,
    already_processed,
    write_master_txt,
    write_metadata_json,
    write_video_txt,
    write_videos_csv,
)

console = Console()


def process_single_video(index: int, video: VideoRef, channel_name: str) -> VideoResult:
    """Tek bir videoyu uçtan uca işler: transkript -> (yoksa) whisper -> TXT."""
    upload_date_fmt = format_upload_date(video.upload_date)
    duration_fmt = format_duration(video.duration)

    if CONFIG.resume_support and already_processed(CONFIG.output_dir, channel_name, index):
        return VideoResult(
            index=index,
            video_id=video.video_id,
            title=video.title,
            url=video.url,
            upload_date=upload_date_fmt,
            duration=duration_fmt,
            view_count=video.view_count,
            language=None,
            subtitle_type="skipped-resume",
            has_transcript=True,
            folder=str(index),
        )

    text: str | None = None
    language: str | None = None
    subtitle_type: str | None = None
    error: str | None = None

    try:
        result = fetch_transcript(
            video.video_id, CONFIG.preferred_languages, CONFIG.allow_auto_generated
        )
        if result:
            text, language, subtitle_type = result
    except Exception as exc:  # noqa: BLE001
        error = f"transcript_error: {exc}"

    if not text and CONFIG.use_whisper_fallback:
        try:
            whisper_result = transcribe_with_whisper(
                video.url,
                model_name=CONFIG.whisper_model,
                device=CONFIG.whisper_device,
                compute_type=CONFIG.whisper_compute_type,
                audio_format=CONFIG.audio_format,
            )
            if whisper_result:
                text, language = whisper_result
                subtitle_type = "whisper"
        except Exception as exc:  # noqa: BLE001
            error = f"{error + ' | ' if error else ''}whisper_error: {exc}"

    if not text:
        return VideoResult(
            index=index,
            video_id=video.video_id,
            title=video.title,
            url=video.url,
            upload_date=upload_date_fmt,
            duration=duration_fmt,
            view_count=video.view_count,
            language=None,
            subtitle_type=None,
            has_transcript=False,
            folder=str(index),
            error=error or "transkript bulunamadı",
        )

    write_video_txt(
        CONFIG.output_dir,
        channel_name,
        index,
        video.title,
        video.url,
        video.video_id,
        upload_date_fmt,
        text,
    )

    return VideoResult(
        index=index,
        video_id=video.video_id,
        title=video.title,
        url=video.url,
        upload_date=upload_date_fmt,
        duration=duration_fmt,
        view_count=video.view_count,
        language=language,
        subtitle_type=subtitle_type,
        has_transcript=True,
        folder=str(index),
    )


def run(channel_input: str) -> None:
    CONFIG.ensure_dirs()
    logger = setup_logger(CONFIG.output_dir / "logs.txt", CONFIG.log_level)

    console.print(f"[bold cyan]›[/] Kanal aranıyor: [bold]{channel_input}[/]")
    channel_name = discover_channel_name(channel_input)
    console.print(f"[bold green]✓[/] Kanal bulundu: [bold]{channel_name}[/]")

    videos: List[VideoRef] = list_all_videos(channel_input)
    if not videos:
        console.print("[bold red]✗ Hiç video bulunamadı. Girdiyi kontrol edin.[/]")
        logger.error("Video bulunamadı: %s", channel_input)
        sys.exit(1)

    console.print(f"[bold green]✓[/] {len(videos)} video keşfedildi. İşleme başlanıyor "
                  f"({CONFIG.max_workers} paralel iş parçacığı)...")

    results: List[VideoResult] = []
    start_time = time.time()

    progress_columns = [
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
    ]

    with Progress(*progress_columns, console=console) as progress:
        task_id = progress.add_task("Transkriptler indiriliyor", total=len(videos))

        with ThreadPoolExecutor(max_workers=CONFIG.max_workers) as executor:
            future_to_video = {
                executor.submit(process_single_video, idx, video, channel_name): video
                for idx, video in enumerate(videos, start=1)
            }
            for future in as_completed(future_to_video):
                video = future_to_video[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    logger.error("Beklenmeyen hata (%s): %s", video.video_id, exc)
                    result = VideoResult(
                        index=0,
                        video_id=video.video_id,
                        title=video.title,
                        url=video.url,
                        upload_date="bilinmiyor",
                        duration="00:00:00",
                        view_count=video.view_count,
                        language=None,
                        subtitle_type=None,
                        has_transcript=False,
                        folder="",
                        error=str(exc),
                    )
                results.append(result)
                status = "✓" if result.has_transcript else "✗"
                logger.info("[%s] %s — %s", status, result.title, result.subtitle_type or result.error)
                progress.update(task_id, advance=1)

    results.sort(key=lambda r: r.index)

    # --- Çıktı dosyalarını üret ---
    if CONFIG.write_master_txt:
        write_master_txt(CONFIG.output_dir, channel_name, results)
    if CONFIG.write_csv:
        write_videos_csv(CONFIG.output_dir, channel_name, results)
    if CONFIG.write_json:
        write_metadata_json(
            CONFIG.output_dir, channel_name, results, CONFIG.preferred_languages[0]
        )

    elapsed = time.time() - start_time
    success = sum(1 for r in results if r.has_transcript)
    failed = len(results) - success

    table = Table(title="Özet")
    table.add_column("Metrik", style="bold cyan")
    table.add_column("Değer", style="bold white")
    table.add_row("Toplam video", str(len(results)))
    table.add_row("Başarılı transkript", f"[green]{success}[/]")
    table.add_row("Başarısız", f"[red]{failed}[/]" if failed else "0")
    table.add_row("Geçen süre", f"{elapsed:.1f} sn")
    table.add_row("Çıktı klasörü", str(CONFIG.output_dir / sanitize_filename(channel_name)))
    console.print(table)

    logger.info(
        "Tamamlandı. Toplam=%d Başarılı=%d Başarısız=%d Süre=%.1fsn",
        len(results), success, failed, elapsed,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="YouTube Transcript Exporter — bir kanalın tüm transkriptlerini arşivler."
    )
    parser.add_argument(
        "--channel", "-c", type=str, default=None,
        help="Kanal adı, @kullaniciadi, kanal URL'si veya playlist URL'si",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    channel_input = args.channel
    if not channel_input:
        console.print("[bold]YouTube Transcript Exporter[/]")
        channel_input = console.input(
            "Kanal adı / @kullaniciadi / kanal URL'si / playlist URL'si girin: "
        ).strip()
    if not channel_input:
        console.print("[bold red]Girdi boş olamaz.[/]")
        sys.exit(1)

    try:
        run(channel_input)
    except KeyboardInterrupt:
        console.print("\n[bold yellow]İşlem kullanıcı tarafından durduruldu.[/]")
        sys.exit(130)


if __name__ == "__main__":
    main()
