from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class OutputConfig:
    root_dir: Path = Path("./downloads")
    bitrate: str = "192k"
    zip_albums: bool = True
    skip_existing: bool = True


@dataclass
class AuthConfig:
    api_key: Optional[str] = None
    use_oauth: bool = False
    oauth_client_secret: Path = Path("./client_secret.json")
    oauth_token: Path = Path("./oauth_token.json")
    cookies_file: Optional[Path] = None


@dataclass
class SearchConfig:
    artist: str = ""
    channel_id: Optional[str] = None
    release_types: List[str] = field(default_factory=lambda: ["album", "ep", "single"])
    max_results: int = 12
    use_api: bool = True
    use_scrape: bool = True
    min_duration_album: int = 1200  # seconds
    min_duration_ep: int = 600
    max_duration_single: int = 600


@dataclass
class AppConfig:
    search: SearchConfig = field(default_factory=SearchConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merged[key] = _merge_dict(base[key], value)
        elif value is not None:
            merged[key] = value
    return merged


def _normalize_paths(data: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(data)
    if "output" in data:
        out = dict(data["output"])
        if "root_dir" in out and out["root_dir"] is not None:
            out["root_dir"] = Path(out["root_dir"])
        data["output"] = out
    if "auth" in data:
        auth = dict(data["auth"])
        for key in ["oauth_client_secret", "oauth_token", "cookies_file"]:
            if key in auth and auth[key] is not None:
                auth[key] = Path(auth[key])
        data["auth"] = auth
    return data


def build_config(cli: Any, config_path: Optional[Path] = None) -> AppConfig:
    """
    Build the application config from YAML and CLI overrides.
    CLI values take precedence over YAML.
    """
    file_data: Dict[str, Any] = {}
    if config_path:
        file_data = _load_yaml(config_path)
    file_data = _normalize_paths(file_data)

    cli_data: Dict[str, Any] = {
        "artist": cli.artist,
        "channel_id": cli.channel_id,
        "release_types": cli.release_types,
        "max_results": cli.max_results,
        "use_api": cli.use_api,
        "use_scrape": cli.use_scrape,
        "min_duration_album": cli.min_duration_album,
        "min_duration_ep": cli.min_duration_ep,
        "max_duration_single": cli.max_duration_single,
        "output": {
            "root_dir": Path(cli.output) if cli.output else None,
            "bitrate": cli.bitrate,
            "zip_albums": cli.zip_albums,
            "skip_existing": cli.skip_existing,
        },
        "auth": {
            "api_key": cli.api_key,
            "use_oauth": cli.use_oauth,
            "oauth_client_secret": Path(cli.oauth_client_secret) if cli.oauth_client_secret else None,
            "oauth_token": Path(cli.oauth_token) if cli.oauth_token else None,
            "cookies_file": Path(cli.cookies_file) if cli.cookies_file else None,
        },
    }

    merged_top = _merge_dict(file_data, cli_data)

    search_cfg = SearchConfig(
        artist=merged_top.get("artist") or "",
        channel_id=merged_top.get("channel_id"),
        release_types=merged_top.get("release_types", ["album", "ep", "single"]),
        max_results=merged_top.get("max_results", 12),
        use_api=merged_top.get("use_api", True),
        use_scrape=merged_top.get("use_scrape", True),
        min_duration_album=merged_top.get("min_duration_album", 1200),
        min_duration_ep=merged_top.get("min_duration_ep", 600),
        max_duration_single=merged_top.get("max_duration_single", 600),
    )

    output_data = merged_top.get("output", {})
    output_cfg = OutputConfig(
        root_dir=output_data.get("root_dir", Path("./downloads")),
        bitrate=output_data.get("bitrate", "192k"),
        zip_albums=output_data.get("zip_albums", True),
        skip_existing=output_data.get("skip_existing", True),
    )

    auth_data = merged_top.get("auth", {})
    auth_cfg = AuthConfig(
        api_key=auth_data.get("api_key"),
        use_oauth=auth_data.get("use_oauth", False),
        oauth_client_secret=auth_data.get("oauth_client_secret", Path("./client_secret.json")),
        oauth_token=auth_data.get("oauth_token", Path("./oauth_token.json")),
        cookies_file=auth_data.get("cookies_file"),
    )

    if not search_cfg.artist:
        raise ValueError("Artist is required (set in config or via --artist).")

    return AppConfig(search=search_cfg, output=output_cfg, auth=auth_cfg)
