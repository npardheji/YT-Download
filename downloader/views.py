import json
import os
from pathlib import Path
from typing import Any

from django.http import FileResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from .utils import (
    build_temp_path,
    cleanup_temp_file,
    download_audio,
    download_format,
    get_video_metadata,
    resolve_format_id,
    sanitize_filename,
)


@require_GET
def home(request: Any) -> Any:
    return render(request, "home.html")


@require_POST
def fetch_metadata(request: Any) -> JsonResponse:
    payload = json.loads(request.body.decode("utf-8") or "{}")
    url = payload.get("url", "").strip()
    if not url:
        return JsonResponse({"error": "Please enter a YouTube URL."}, status=400)

    metadata = get_video_metadata(url)
    if metadata.get("error"):
        return JsonResponse(metadata, status=400)

    quality_options = [
        {"id": "144p", "label": "144p"},
        {"id": "240p", "label": "240p"},
        {"id": "360p", "label": "360p"},
        {"id": "480p", "label": "480p"},
        {"id": "720p", "label": "720p"},
        {"id": "1080p", "label": "1080p"},
    ]

    return JsonResponse(
        {
            "title": metadata["title"],
            "thumbnail": metadata["thumbnail"],
            "duration": metadata["duration"],
            "channel": metadata["channel"],
            "upload_date": metadata["upload_date"],
            "qualities": quality_options,
        }
    )


@require_POST
def download_media(request: Any) -> Any:
    payload = json.loads(request.body.decode("utf-8") or "{}")
    url = payload.get("url", "").strip()
    kind = payload.get("kind", "video")
    quality = payload.get("quality", "")
    title = payload.get("title", "video")

    if not url:
        return JsonResponse({"error": "Missing video URL."}, status=400)

    if kind == "audio":
        output_path = str(build_temp_path("mp3"))
        result = download_audio(url, output_path, int(quality.replace("kbps", "")))
        if result.get("error"):
            return JsonResponse({"error": result["error"]}, status=400)
        file_name = f"{sanitize_filename(title)}.mp3"
    else:
        metadata = get_video_metadata(url)
        if metadata.get("error"):
            return JsonResponse({"error": metadata["error"]}, status=400)
        selected_format = resolve_format_id(metadata.get("formats", []), quality)
        if not selected_format:
            return JsonResponse({"error": "The selected quality is not available for this video."}, status=400)
        output_path = str(build_temp_path("mp4"))
        result = download_format(url, selected_format, output_path)
        if result.get("error"):
            return JsonResponse({"error": result["error"]}, status=400)
        file_name = f"{sanitize_filename(title)}.mp4"

    if not os.path.exists(result["path"]):
        cleanup_temp_file(result.get("path"))
        return JsonResponse({"error": "The file could not be generated."}, status=500)

    response = FileResponse(open(result["path"], "rb"), as_attachment=True, filename=file_name)
    response["Content-Type"] = "application/octet-stream"
    response["X-Accel-Redirect"] = "no"

    def cleanup() -> None:
        cleanup_temp_file(result["path"])

    response.close = cleanup  # type: ignore[assignment]
    return response
