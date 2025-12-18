from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from .config import AuthConfig

logger = logging.getLogger(__name__)

YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]


def _load_oauth_credentials(cfg: AuthConfig) -> Credentials:
    creds: Optional[Credentials] = None
    token_path: Path = cfg.oauth_token

    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load stored OAuth token: %s", exc)

    if creds and creds.expired and creds.refresh_token:
        logger.info("Refreshing OAuth token...")
        creds.refresh(Request())
    elif not creds or not creds.valid:
        logger.info("Starting OAuth browser flow...")
        flow = InstalledAppFlow.from_client_secrets_file(str(cfg.oauth_client_secret), YOUTUBE_SCOPES)
        creds = flow.run_local_server(port=0)

    token_path.parent.mkdir(parents=True, exist_ok=True)
    with token_path.open("w", encoding="utf-8") as token_file:
        token_file.write(creds.to_json())
    return creds


def build_youtube_client(cfg: AuthConfig):
    """
    Build a YouTube Data API client using either an API key or OAuth credentials.
    Returns None if neither auth method is configured.
    """
    try:
        if cfg.api_key:
            logger.info("Using API key authentication.")
            return build("youtube", "v3", developerKey=cfg.api_key, cache_discovery=False)
        if cfg.use_oauth:
            if not cfg.oauth_client_secret.exists():
                raise FileNotFoundError(f"OAuth client secret file not found: {cfg.oauth_client_secret}")
            creds = _load_oauth_credentials(cfg)
            return build("youtube", "v3", credentials=creds, cache_discovery=False)
    except HttpError as exc:
        logger.error("YouTube API error: %s", exc)
        raise
    except Exception:
        logger.exception("Failed to build YouTube client.")
        raise
    logger.info("No API auth configured; will rely on scraping.")
    return None
