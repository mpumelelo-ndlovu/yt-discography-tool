# YouTube to MP3 CLI Tool

I built this because my mother asked me to grab some old albums that only existed on YouTube. The old MP3 sites (Tubidy, MP3Juices, etc.) have turned into ad traps, so I wrote a small CLI that finds releases by artist and downloads them with a YouTube API key.

Python CLI tool to discover an artist's discography on YouTube (albums, EPs, singles), show what was found, then download audio as MP3. Albums/EPs are grouped into folders and zipped when done.

> **Use responsibly, Dont get me or yourself into trouble:**
> Only download/convert content you have rights to. Respect YouTube's Terms of Service and copyright.
> If you have any questions about how this works please email me @ iammpumelelondlovu@gmail.com
## Features
- Search YouTube via Data API (API key or OAuth) with optional unauthenticated scraping fallback.
- Classifies results into albums/EPs/singles using title/duration heuristics.
- Downloads audio with `yt-dlp`, converts to MP3 via ffmpeg, embeds basic metadata.
- Organizes output per release; zips albums/EPs.
- Rich CLI tables/progress; YAML config + CLI overrides.

## How it works (nuts and bolts)
- Search: Queries YouTube Data API (or scraping fallback) with artist-focused prompts to surface albums/EPs/singles.
- Classify: Uses title/duration heuristics to tag each result as album/ep/single and assigns a confidence score.
- Review: Shows a Rich table; you pick which releases to download (or auto-accept everything).
- Download: `yt-dlp` pulls best audio, `ffmpeg` converts to MP3 at the chosen bitrate, and basic ID3 tags are applied.
- Organize: Each release gets its own folder (`album_<title>` / `ep_<title>` / `single_<title>`). Albums/EPs are zipped if enabled.
- Resume-friendly: Skips existing files when `skip_existing` is true, so re-runs don’t redownload.

## Quick Start
```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\\Scripts\\activate on Windows
pip install -e .  # or: pip install -r requirements.txt

# example run with an API key
yt-discography \
  --artist "Artist Name" \
  --api-key YOUR_KEY \
  --output ./downloads \
  --auto-accept

# with OAuth (first run launches browser consent)
yt-discography --artist "Artist" --use-oauth --auto-accept
```

## Config
- Copy `config.example.yaml` to `config.yaml` and edit, or pass a custom path via `--config`.
- CLI flags override config values.

## Requirements
- Python 3.10+
- `ffmpeg` available on `PATH`
- `yt-dlp`, `google-api-python-client`, `rich`, `pyyaml`, `mutagen`

## Notes
- Heuristics are best-effort; review the discovery table before downloading.
- Playlists and single long-form videos are both supported. Track splitting is not automatic—videos download as-is to MP3.
- Auth tokens and cookies are stored locally only; keep them secure.
