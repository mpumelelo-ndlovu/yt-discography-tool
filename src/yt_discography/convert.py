from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional

from mutagen.easyid3 import EasyID3  # type: ignore
from mutagen.id3 import ID3, ID3NoHeaderError, TIT2, TPE1, TALB

logger = logging.getLogger(__name__)


def apply_basic_tags(files: Iterable[Path], artist: str, album: Optional[str] = None) -> None:
    """
    Apply simple ID3 tags (artist/album/title) to a list of MP3 files.
    """
    for file in files:
        if file.suffix.lower() != ".mp3":
            continue
        try:
            try:
                audio = ID3(file)
            except ID3NoHeaderError:
                audio = ID3()
            title = file.stem
            audio.add(TIT2(encoding=3, text=title))
            audio.add(TPE1(encoding=3, text=artist))
            if album:
                audio.add(TALB(encoding=3, text=album))
            audio.save(file)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to tag %s: %s", file, exc)
