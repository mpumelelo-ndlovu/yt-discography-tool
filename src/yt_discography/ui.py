from __future__ import annotations

import logging
from typing import Iterable, List, Sequence

from rich.console import Console
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.theme import Theme

from .discography import ReleaseCandidate

logger = logging.getLogger(__name__)

THEME = Theme(
    {
        "primary": "bold #ff8c00",  # solid orange
        "title": "bold #ff8c00",
        "border": "grey50",
        "muted": "grey70",
    }
)

console = Console(theme=THEME)


def humanize_duration(seconds: int) -> str:
    if not seconds:
        return "-"
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours:d}:{mins:02d}:{secs:02d}"
    return f"{mins:d}:{secs:02d}"


def print_candidates(candidates: Sequence[ReleaseCandidate]) -> None:
    table = Table(
        title="Discovered Releases",
        title_style="title",
        border_style="border",
        header_style="primary",
        show_lines=False,
    )
    table.add_column("#", justify="right", width=3)
    table.add_column("Type", width=8)
    table.add_column("Conf", width=5)
    table.add_column("Duration", width=8)
    table.add_column("Title")
    table.add_column("Channel", width=20)
    for idx, c in enumerate(candidates, 1):
        table.add_row(
            str(idx),
            c.release_type,
            f"{c.confidence:.2f}",
            humanize_duration(c.duration_seconds),
            c.short_title(),
            c.channel_title or "-",
        )
    console.print(table)


def prompt_selection(candidates: Sequence[ReleaseCandidate], auto_accept: bool = False) -> List[ReleaseCandidate]:
    if auto_accept or not candidates:
        return list(candidates)

    console.print("[primary]Review the discovery table and choose what to download.[/primary]")
    choices = Prompt.ask(
        "[primary]Enter release numbers to download (comma-separated) or 'all' to take everything[/primary]",
        default="all",
    )
    choices = choices.strip().lower()
    if choices == "all":
        return list(candidates)

    selected: List[ReleaseCandidate] = []
    for part in choices.split(","):
        part = part.strip()
        if not part.isdigit():
            continue
        idx = int(part)
        if 1 <= idx <= len(candidates):
            selected.append(candidates[idx - 1])
    return selected


def confirm_download(auto_accept: bool) -> bool:
    if auto_accept:
        return True
    return Confirm.ask(
        "[primary]Proceed with download/convert? (Ensure you have rights to this content.)[/primary]",
        default=False,
    )


def print_summary(results: Iterable) -> None:
    table = Table(
        title="Download Summary",
        title_style="title",
        border_style="border",
        header_style="primary",
    )
    table.add_column("Title")
    table.add_column("Type", width=8)
    table.add_column("Status", width=10)
    table.add_column("Files")
    for res in results:
        status = "ok" if res.success else "failed"
        files = ", ".join(str(f.name) for f in res.files) if res.files else "-"
        table.add_row(res.release.short_title(), res.release.release_type, status, files)
    console.print(table)
