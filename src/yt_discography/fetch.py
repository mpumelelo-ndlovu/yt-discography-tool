from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yt_dlp

from .config import AuthConfig, OutputConfig
from .discography import ReleaseCandidate

logger = logging.getLogger(__name__)

SAFE_NAME_RE = re.compile(r"[\\/:*?\"<>|]")


def sanitize_name(name: str) -> str:
    cleaned = SAFE_NAME_RE.sub("", name or "").strip()
    return cleaned or "untitled"


@dataclass
class DownloadResult:
    release: ReleaseCandidate
    output_dir: Path
    files: List[Path] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None


def _bitrate_to_quality(bitrate: str) -> str:
    digits = "".join(ch for ch in bitrate if ch.isdigit())
    return digits or "192"


def _build_ydl_opts(
    release: ReleaseCandidate, output_dir: Path, out_cfg: OutputConfig, auth_cfg: AuthConfig
) -> dict:
    template = "%(title)s [%(id)s].%(ext)s"
    if release.is_playlist:
        template = "%(playlist_index)02d - %(title)s [%(id)s].%(ext)s"

    opts = {
        "format": "bestaudio/best",
        "outtmpl": {"default": str(output_dir / template)},
        "quiet": True,
        "noprogress": True,
        "restrictfilenames": False,
        "writethumbnail": False,
        "ignoreerrors": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": _bitrate_to_quality(out_cfg.bitrate),
            },
            {"key": "FFmpegMetadata"},
        ],
        "overwrites": not out_cfg.skip_existing,
    }
    if auth_cfg.cookies_file:
        opts["cookiefile"] = str(auth_cfg.cookies_file)
    if not release.is_playlist:
        opts["noplaylist"] = True
    return opts


def download_release(
    release: ReleaseCandidate, out_cfg: OutputConfig, auth_cfg: AuthConfig, base_output: Optional[Path] = None
) -> DownloadResult:
    base_dir = base_output or out_cfg.root_dir
    release_folder = sanitize_name(f"{release.release_type}_{release.title}")
    output_dir = (base_dir / release_folder).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = _build_ydl_opts(release, output_dir, out_cfg, auth_cfg)
    url = release.url

    logger.info("Downloading %s -> %s", release.short_title(), output_dir)
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
        files = _extract_filepaths(info, output_dir)
        return DownloadResult(release=release, output_dir=output_dir, files=files, success=True)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to download %s", release.title)
        return DownloadResult(release=release, output_dir=output_dir, files=[], success=False, error=str(exc))


def _extract_filepaths(info: dict, output_dir: Path) -> List[Path]:
    paths: List[Path] = []
    if not info:
        return paths
    requested = info.get("requested_downloads") or []
    for entry in requested:
        fp = entry.get("filepath")
        if fp:
            paths.append(Path(fp))
    if info.get("_filename"):
        paths.append(Path(info["_filename"]))
    # As a fallback, glob output dir for mp3 files
    if not paths:
        paths.extend(output_dir.glob("*.mp3"))
    return paths
