from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import List

from . import auth as auth_module
from .config import AppConfig, build_config
from .convert import apply_basic_tags
from .discography import DiscographyFinder, ReleaseCandidate
from .fetch import download_release
from .package import zip_release_folder
from .ui import confirm_download, print_candidates, print_summary, prompt_selection


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="YouTube discography discovery and downloader.")
    parser.add_argument("--config", type=str, help="Path to YAML config.")
    parser.add_argument("--artist", type=str, help="Artist name.")
    parser.add_argument("--channel-id", type=str, help="Specific YouTube channel ID.")
    parser.add_argument("--release-types", nargs="+", default=None, help="Release types to include (album ep single).")
    parser.add_argument("--max-results", type=int, default=None, help="Max results per query.")
    parser.add_argument("--use-api", action=argparse.BooleanOptionalAction, default=None, help="Use YouTube Data API.")
    parser.add_argument(
        "--use-scrape",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Use unauthenticated scraping fallback.",
    )
    parser.add_argument("--min-duration-album", type=int, default=None, help="Album duration threshold (seconds).")
    parser.add_argument("--min-duration-ep", type=int, default=None, help="EP duration threshold (seconds).")
    parser.add_argument("--max-duration-single", type=int, default=None, help="Single max duration (seconds).")

    parser.add_argument("--output", type=str, default=None, help="Output root directory.")
    parser.add_argument("--bitrate", type=str, default=None, help="MP3 bitrate (e.g., 192k).")
    parser.add_argument("--zip-albums", action=argparse.BooleanOptionalAction, default=None, help="Zip album/EP folders.")
    parser.add_argument("--skip-existing", action=argparse.BooleanOptionalAction, default=None, help="Skip existing files.")

    parser.add_argument("--api-key", type=str, default=None, help="YouTube Data API key.")
    parser.add_argument("--use-oauth", action=argparse.BooleanOptionalAction, default=None, help="Use OAuth instead of API key.")
    parser.add_argument("--oauth-client-secret", type=str, default=None, help="Path to OAuth client secret JSON.")
    parser.add_argument("--oauth-token", type=str, default=None, help="Path to store OAuth token.")
    parser.add_argument("--cookies-file", type=str, default=None, help="Path to cookies.txt for yt-dlp.")

    parser.add_argument("--auto-accept", action="store_true", help="Skip interactive confirmations.")
    parser.add_argument("--list-only", action="store_true", help="Only list discovered releases without downloading.")
    parser.add_argument("--log-level", default="INFO", help="Logging level (INFO, DEBUG).")
    return parser.parse_args()


def merge_args_defaults(args: argparse.Namespace) -> argparse.Namespace:
    # argparse BooleanOptionalAction with default None ensures config defaults are respected
    return args


def main() -> None:
    args = merge_args_defaults(parse_args())
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="%(levelname)s:%(name)s:%(message)s")
    logger = logging.getLogger("yt_discography")

    config_path = Path(args.config).expanduser() if args.config else None
    app_cfg: AppConfig = build_config(args, config_path)

    # Prepare auth
    yt_client = None
    try:
        yt_client = auth_module.build_youtube_client(app_cfg.auth)
    except Exception as exc:  # noqa: BLE001
        logger.warning("API client not available: %s. Will rely on scraping.", exc)

    # Discover
    finder = DiscographyFinder(cfg=app_cfg.search, yt_client=yt_client)
    candidates: List[ReleaseCandidate] = finder.discover()

    if not candidates:
        logger.error("No releases found. Try adjusting queries or enabling API.")
        return

    print_candidates(candidates)

    if args.list_only:
        return

    selected = prompt_selection(candidates, auto_accept=args.auto_accept)
    if not selected:
        logger.info("Nothing selected.")
        return

    if not confirm_download(auto_accept=args.auto_accept):
        logger.info("Aborted by user.")
        return

    app_cfg.output.root_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for rel in selected:
        res = download_release(rel, out_cfg=app_cfg.output, auth_cfg=app_cfg.auth)
        if res.files:
            apply_basic_tags(res.files, artist=app_cfg.search.artist, album=rel.title)
        if res.success and app_cfg.output.zip_albums and rel.release_type in {"album", "ep"}:
            try:
                zip_release_folder(res.output_dir)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to zip %s: %s", res.output_dir, exc)
        results.append(res)

    print_summary(results)


if __name__ == "__main__":
    main()
