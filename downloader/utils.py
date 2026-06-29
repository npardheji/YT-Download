import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

import yt_dlp


YOUTUBE_URL_RE = re.compile(r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+", re.IGNORECASE)
TEMP_ROOT = Path(tempfile.gettempdir()) / "video_downloader"
TEMP_ROOT.mkdir(exist_ok=True)


def is_valid_youtube_url(url: str) -> bool:
    return bool(url and YOUTUBE_URL_RE.match(url.strip()))


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned or "video"


def build_temp_path(extension: str) -> Path:
    return TEMP_ROOT / f"{uuid.uuid4().hex}.{extension}"


def cleanup_temp_file(path: str | None) -> None:
    if not path:
        return
    try:
        os.remove(path)
    except FileNotFoundError:
        return


def get_video_metadata(url: str) -> dict[str, Any]:
    if not is_valid_youtube_url(url):
        return {"error": "Please enter a valid YouTube URL."}

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
        "socket_timeout": 30,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        },
        "youtube_include_dash_manifest": True,
        "youtube_include_hls_manifest": True,
        "format": "best",
        "extractor_args": {
            "youtube": {
                "lang": ["en"],
                "player_client": ["web"],
            }
        },
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as exc:
            message = str(exc).lower()
            if "private" in message or "sign in" in message:
                return {"error": "This video is private or requires sign-in."}
            if "age" in message or "restricted" in message:
                return {"error": "This video is age-restricted and cannot be accessed."}
            if "unavailable" in message or "not found" in message:
                return {"error": "This video is unavailable."}
            return {"error": "Unable to fetch video information. Please check the URL and try again."}
        except Exception as exc:  # pragma: no cover - defensive only
            return {"error": f"Network error: {exc}"}

    if not info:
        return {"error": "No video information was returned."}

    if info.get("is_live"):
        return {"error": "Live streams are not supported in this demo."}

    thumbnail = None
    if info.get("thumbnail"):
        thumbnail = info["thumbnail"]
    elif info.get("thumbnails"):
        thumbnail = info["thumbnails"][-1]["url"]

    duration = info.get("duration")
    duration_label = "Unknown"
    if isinstance(duration, int):
        minutes, seconds = divmod(duration, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            duration_label = f"{hours}h {minutes}m {seconds}s"
        elif minutes:
            duration_label = f"{minutes}m {seconds}s"
        else:
            duration_label = f"{seconds}s"

    title = info.get("title") or "Untitled Video"
    channel = info.get("uploader") or "Unknown Channel"
    upload_date = info.get("upload_date") or "Unknown"
    if upload_date and len(upload_date) == 8:
        upload_date = f"{upload_date[0:4]}-{upload_date[4:6]}-{upload_date[6:8]}"

    return {
        "title": title,
        "thumbnail": thumbnail,
        "duration": duration_label,
        "channel": channel,
        "upload_date": upload_date,
        "id": info.get("id"),
        "formats": info.get("formats", []),
    }


def resolve_format_id(formats: list[dict[str, Any]], quality: str) -> str | None:
    target = quality.lower().replace("p", "")
    for fmt in formats:
        if fmt.get("vcodec") == "none":
            continue
        note = (fmt.get("format_note") or "").lower()
        if target in note:
            return fmt.get("format_id")
        if fmt.get("resolution") and target in fmt.get("resolution", "").lower().replace("p", ""):
            return fmt.get("format_id")
    return None


def download_format(url: str, format_id: str, output_path: str) -> dict[str, Any]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "outtmpl": output_path,
        "socket_timeout": 30,
        "format": format_id,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        },
        "extractor_args": {
            "youtube": {
                "lang": ["en"],
                "player_client": ["web"],
            }
        },
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            ydl.download([url])
            return {"success": True, "path": output_path}
        except yt_dlp.utils.DownloadError as exc:
            message = str(exc).lower()
            if "private" in message or "sign in" in message:
                return {"error": "This video is private or requires sign-in."}
            if "age" in message or "restricted" in message:
                return {"error": "This video is age-restricted and cannot be accessed."}
            if "unavailable" in message or "not found" in message:
                return {"error": "This video is unavailable."}
            return {"error": f"Download failed: {exc}"}
        except Exception as exc:  # pragma: no cover - defensive only
            return {"error": f"Network error: {exc}"}


def download_audio(url: str, output_path: str, bitrate: int) -> dict[str, Any]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "outtmpl": output_path,
        "socket_timeout": 30,
        "format": "bestaudio/best",
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        },
        "extractor_args": {
            "youtube": {
                "lang": ["en"],
                "player_client": ["web"],
            }
        },
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(bitrate),
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            ydl.download([url])
            return {"success": True, "path": output_path}
        except yt_dlp.utils.DownloadError as exc:
            message = str(exc).lower()
            if "private" in message or "sign in" in message:
                return {"error": "This video is private or requires sign-in."}
            if "age" in message or "restricted" in message:
                return {"error": "This video is age-restricted and cannot be accessed."}
            if "unavailable" in message or "not found" in message:
                return {"error": "This video is unavailable."}
            return {"error": f"Download failed: {exc}"}
        except Exception as exc:  # pragma: no cover - defensive only
            return {"error": f"Network error: {exc}"}
