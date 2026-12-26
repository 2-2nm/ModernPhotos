"""Reads the release notes of one version from updates.txt, marked up like GitHub."""

import re
from pathlib import Path

# Project root when run from source, the bundle folder in a PyInstaller build
UPDATES_FILE = Path(__file__).resolve().parents[1] / "updates.txt"

HEADING, SUBHEADING, BULLET, TEXT = "heading", "subheading", "bullet", "text"
_MARKS = (("### ", SUBHEADING), ("## ", SUBHEADING), ("# ", HEADING), ("- ", BULLET))
_ORNAMENT = re.compile(r"[░▒▓█▀▄▌▐─━═│║┌┐└┘╔╗╚╝].*|[-=_~*]+")  # NFO-style art, never shown
_NEXT_RELEASE = re.compile(r"Date\s*:")


def release_notes(version: str, path: Path = UPDATES_FILE) -> list[tuple[str, str]]:
    """Return the (kind, text) lines of `version`, or [] if there are none."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return []

    blocks: list[tuple[str, str]] = []
    in_version = joinable = False
    for line in lines:
        text = line.strip()
        if text.startswith("Version:"):
            # "Version: 1.0.4.12.26 (Source only)" -> "1.0.4.12.26"
            in_version = not blocks and text.removeprefix("Version:").split()[:1] == [version]
        elif not in_version:
            continue
        elif text.startswith("xxxx") or _NEXT_RELEASE.match(text):
            break
        elif not text or _ORNAMENT.fullmatch(text):
            joinable = False
        else:
            mark, kind = next((pair for pair in _MARKS if text.startswith(pair[0])), ("", TEXT))
            if kind == TEXT and joinable:  # wrapped line of the previous item
                blocks[-1] = (blocks[-1][0], f"{blocks[-1][1]} {text}")
                continue
            blocks.append((kind, text[len(mark):].strip()))
            joinable = kind in (BULLET, TEXT)
    return _without_empty_sections(blocks)


def _without_empty_sections(blocks: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Drop headings that have nothing under them, such as an empty "# Notes"."""
    level = {HEADING: 1, SUBHEADING: 2}
    kept: list[tuple[str, str]] = []
    for kind, text in reversed(blocks):
        if kind in level:
            if not kept or level.get(kept[-1][0], 3) <= level[kind]:
                continue
        kept.append((kind, text))
    return kept[::-1]