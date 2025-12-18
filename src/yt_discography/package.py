from __future__ import annotations

import logging
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)


def zip_release_folder(folder: Path) -> Path:
    """
    Zip the contents of a release folder.
    """
    zip_path = folder.with_suffix(".zip")
    logger.info("Zipping %s -> %s", folder, zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in folder.rglob("*"):
            if file.is_file():
                zf.write(file, arcname=file.relative_to(folder))
    return zip_path
