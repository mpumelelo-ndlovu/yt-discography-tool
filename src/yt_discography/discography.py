from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

import yt_dlp

from .config import SearchConfig

logger = logging.getLogger(__name__)

ISO_DURATION_RE = re.compile(
    r"P(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)",
    re.IGNORECASE,
)


def parse_duration_seconds(iso_duration: str) -> int:
    match = ISO_DURATION_RE.match(iso_duration or "")
    if not match:
        return 0
    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    seconds = int(match.group("seconds") or 0)
    return hours * 3600 + minutes * 60 + seconds


@dataclass
class ReleaseCandidate:
    video_id: str
    title: str
    channel_title: str
    duration_seconds: int
    url: str
    release_type: str
    confidence: float
    description: str = ""
    published_at: Optional[str] = None
    view_count: Optional[int] = None
    is_playlist: bool = False
    playlist_id: Optional[str] = None
    labels: List[str] = field(default_factory=list)

    def short_title(self, max_len: int = 70) -> str:
        if len(self.title) <= max_len:
            return self.title
        return self.title[: max_len - 1] + "…"


def classify_release(title: str, duration_seconds: int, cfg: SearchConfig, is_playlist: bool = False) -> (str, float, List[str]):
    title_lower = (title or "").lower()
    labels: List[str] = []
    confidence = 0.4
    release_type = "single"

    if "ep" in title_lower:
        release_type = "ep"
        confidence += 0.2
        labels.append("title:ep")
    if "album" in title_lower or "full album" in title_lower:
        release_type = "album"
        confidence += 0.2
        labels.append("title:album")
    if "single" in title_lower:
        release_type = "single"
        labels.append("title:single")

    if is_playlist:
        confidence += 0.1
        labels.append("playlist")
        return release_type, min(confidence, 0.95), labels

    # Duration heuristics
    if duration_seconds >= cfg.min_duration_album:
        release_type = "album"
        labels.append("duration:album")
        confidence += 0.25
    elif duration_seconds >= cfg.min_duration_ep:
        if release_type != "album":
            release_type = "ep"
        labels.append("duration:ep")
        confidence += 0.2
    elif duration_seconds <= cfg.max_duration_single:
        release_type = "single"
        labels.append("duration:single")
        confidence += 0.15

    confidence = min(confidence, 0.98)
    return release_type, confidence, labels


def _chunk(seq: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


class DiscographyFinder:
    def __init__(self, cfg: SearchConfig, yt_client=None):
        self.cfg = cfg
        self.yt_client = yt_client

    def discover(self) -> List[ReleaseCandidate]:
        candidates: List[ReleaseCandidate] = []
        if self.cfg.use_api and self.yt_client:
            candidates.extend(self._search_with_api())
        if self.cfg.use_scrape:
            candidates.extend(self._search_with_scraping())
        deduped = self._dedupe_by_id(candidates)
        deduped.sort(key=lambda c: c.confidence, reverse=True)
        return deduped

    def _search_with_api(self) -> List[ReleaseCandidate]:
        search_queries = [
            f"{self.cfg.artist} album",
            f"{self.cfg.artist} full album",
            f"{self.cfg.artist} ep",
            f"{self.cfg.artist} single",
            f"{self.cfg.artist} discography",
        ]
        video_ids: List[str] = []
        playlist_items: List[Dict[str, Any]] = []

        for query in search_queries:
            logger.info("API search: %s", query)
            resp = (
                self.yt_client.search()
                .list(q=query, part="snippet", type="video", maxResults=self.cfg.max_results)
                .execute()
            )
            for item in resp.get("items", []):
                video_ids.append(item["id"]["videoId"])

            # Also check playlists for album uploads
            plist_resp = (
                self.yt_client.search()
                .list(q=query, part="snippet", type="playlist", maxResults=math.ceil(self.cfg.max_results / 2))
                .execute()
            )
            for item in plist_resp.get("items", []):
                playlist_items.append(item)

        if self.cfg.channel_id:
            logger.info("API search: channel uploads for %s", self.cfg.channel_id)
            resp = (
                self.yt_client.search()
                .list(
                    channelId=self.cfg.channel_id,
                    part="snippet",
                    type="video",
                    order="date",
                    maxResults=self.cfg.max_results,
                )
                .execute()
            )
            for item in resp.get("items", []):
                video_ids.append(item["id"]["videoId"])

        video_ids = list(dict.fromkeys(video_ids))  # dedupe preserve order
        candidates: List[ReleaseCandidate] = []

        for batch in _chunk(video_ids, 40):
            video_resp = (
                self.yt_client.videos()
                .list(id=",".join(batch), part="snippet,contentDetails,statistics")
                .execute()
            )
            for item in video_resp.get("items", []):
                duration = parse_duration_seconds(item["contentDetails"].get("duration"))
                title = item["snippet"].get("title", "")
                release_type, confidence, labels = classify_release(title, duration, self.cfg)
                candidates.append(
                    ReleaseCandidate(
                        video_id=item["id"],
                        title=title,
                        channel_title=item["snippet"].get("channelTitle", ""),
                        duration_seconds=duration,
                        url=f"https://www.youtube.com/watch?v={item['id']}",
                        release_type=release_type,
                        confidence=confidence,
                        description=item["snippet"].get("description", ""),
                        published_at=item["snippet"].get("publishedAt"),
                        view_count=int(item["statistics"].get("viewCount", 0)),
                        labels=labels,
                    )
                )

        # Handle playlist-based releases
        for item in playlist_items:
            title = item["snippet"].get("title", "")
            release_type, confidence, labels = classify_release(title, 0, self.cfg, is_playlist=True)
            candidates.append(
                ReleaseCandidate(
                    video_id=item["id"]["playlistId"],
                    title=title,
                    channel_title=item["snippet"].get("channelTitle", ""),
                    duration_seconds=0,
                    url=f"https://www.youtube.com/playlist?list={item['id']['playlistId']}",
                    release_type=release_type,
                    confidence=confidence,
                    description=item["snippet"].get("description", ""),
                    published_at=item["snippet"].get("publishedAt"),
                    view_count=None,
                    is_playlist=True,
                    playlist_id=item["id"]["playlistId"],
                    labels=labels,
                )
            )
        return candidates

    def _search_with_scraping(self) -> List[ReleaseCandidate]:
        queries = [
            f"{self.cfg.artist} album",
            f"{self.cfg.artist} full album",
            f"{self.cfg.artist} ep",
            f"{self.cfg.artist} single",
        ]
        results: List[ReleaseCandidate] = []
        ydl_opts = {
            "quiet": True,
            "skip_download": True,
            "extract_flat": True,
        }
        for q in queries:
            search_term = f"ytsearch{self.cfg.max_results}:{q}"
            logger.info("Scrape search: %s", search_term)
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_term, download=False)
            for entry in info.get("entries", []):
                if not entry or "id" not in entry:
                    continue
                duration = int(entry.get("duration") or 0)
                release_type, confidence, labels = classify_release(entry.get("title", ""), duration, self.cfg)
                results.append(
                    ReleaseCandidate(
                        video_id=entry["id"],
                        title=entry.get("title", ""),
                        channel_title=entry.get("uploader") or entry.get("channel") or "",
                        duration_seconds=duration,
                        url=entry.get("url") or f"https://www.youtube.com/watch?v={entry['id']}",
                        release_type=release_type,
                        confidence=confidence - 0.05,  # small penalty for scrape uncertainty
                        description=entry.get("description") or "",
                        published_at=None,
                        view_count=entry.get("view_count"),
                        labels=labels + ["scrape"],
                    )
                )
        return results

    @staticmethod
    def _dedupe_by_id(candidates: List[ReleaseCandidate]) -> List[ReleaseCandidate]:
        seen = {}
        for c in candidates:
            key = (c.video_id, c.is_playlist)
            if key not in seen or seen[key].confidence < c.confidence:
                seen[key] = c
        return list(seen.values())
