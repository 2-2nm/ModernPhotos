"""Reads the "New feature" list of one version from updates.txt."""

from pathlib import Path

# Project root when run from source, the bundle folder in a PyInstaller build
UPDATES_FILE = Path(__file__).resolve().parents[1] / "updates.txt"


def new_features(version: str, path: Path = UPDATES_FILE) -> list[str]:
    """Return the new features of `version`, or [] if there are none."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return []

    features: list[str] = []
    in_version = in_section = False
    for line in lines:
        text = line.strip()
        if text.startswith("Version:"):
            # "Version: 1.0.4.12.26 (Source only)" -> "1.0.4.12.26"
            words = text.removeprefix("Version:").split()
            in_version = words[:1] == [version]
            in_section = False
        elif not in_version:
            continue
        elif text.startswith("## "):
            in_section = text.lower().startswith("## new feature")
        elif text.startswith("xxxx"):
            break
        elif in_section and text.startswith("- "):
            features.append(text[2:].strip())
        elif in_section and features and line[:1].isspace() and text:
            features[-1] += " " + text  # wrapped line of the same item
    return features
