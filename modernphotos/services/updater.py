import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..config import APP_NAME, cache_directory

REPOSITORY = "2-2nm/ModernPhotos"
LATEST_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{REPOSITORY}/releases/download/"
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases/latest"
ISSUES_PAGE = f"https://github.com/{REPOSITORY}/issues"
ASSET_NAME = "ModernPhotos-Setup.exe"
TIMEOUT = 20
CHUNK = 256 * 1024
# 1.0.4.12.26, optionally followed by a label: "-extended", " EXTENDED", " (Source only)", "-source-only"
VERSION_PATTERN = re.compile(
    r"v?(\d+(?:\.\d+)*\.\d{1,2}\.\d{2})(?:\s*\(([^()]*)\)|[-\s]+([a-z][\w\s-]*))?", re.IGNORECASE,
)


class UpdateError(Exception):
    pass


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    url: str
    sha256: str
    size: int


def parse_version(text: str) -> tuple[str, str] | None:
    """Split "1.0.4.12.26 (Source only)" into the number and the lower-case label."""
    match = VERSION_PATTERN.fullmatch(text.strip())
    if not match:
        return None
    number, bracketed, plain = match.groups()
    label = (bracketed or plain or "").replace("-", " ").strip().lower()
    return number, label


def version_key(text: str) -> tuple | None:
    parsed = parse_version(text)
    if parsed is None:
        return None
    number, label = parsed
    *base, month, year = (int(part) for part in number.split("."))
    # only "extended" ranks above the same number; other labels are just text
    return tuple(base), year, month, "extended" in label.split()


def base_version(text: str) -> str:
    parsed = parse_version(text)
    return parsed[0] if parsed else text.strip()


def display_version(text: str) -> str:
    parsed = parse_version(text)
    if parsed is None:
        return text
    number, label = parsed
    if not label:
        return number
    return f"{number} EXTENDED" if label == "extended" else f"{number} ({label.capitalize()})"


def is_newer(candidate: str, current: str) -> bool:
    new, old = version_key(candidate), version_key(current)
    return new is not None and old is not None and new > old


def can_install() -> bool:
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def _open(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": APP_NAME, "Accept": "application/vnd.github+json, */*"})
    return urllib.request.urlopen(request, timeout=TIMEOUT)


def latest_release(current: str) -> Release | None:
    try:
        with _open(LATEST_URL) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        if error.code in (403, 429):
            raise UpdateError("GitHub is limiting requests right now. Try again later.") from error
        raise UpdateError(f"GitHub answered with error {error.code}.") from error
    except (OSError, ValueError) as error:
        raise UpdateError("Couldn't reach GitHub. Check your internet connection.") from error
    tag = data.get("tag_name", "")
    if version_key(tag) is None:
        raise UpdateError(f"The latest release has an unknown version format: {tag}")
    if not is_newer(tag, current) or "source only" in parse_version(tag)[1]:
        return None  # a source-only release has no installer to offer
    asset = next((item for item in data.get("assets", []) if item.get("name") == ASSET_NAME), None)
    if asset is None:
        raise UpdateError(f"The latest release has no {ASSET_NAME}.")
    url = asset.get("browser_download_url", "")
    algorithm, _, checksum = (asset.get("digest") or "").partition(":")
    if not url.startswith(DOWNLOAD_PREFIX) or algorithm != "sha256" or not checksum:
        raise UpdateError("The installer of the latest release can't be verified.")
    return Release(display_version(tag), (data.get("body") or "").strip(), url, checksum.lower(), int(asset.get("size", 0)))


def download(release: Release, progress: Callable[[int], None], cancelled: Callable[[], bool]) -> Path:
    folder = cache_directory() / "updates"
    target = folder / ASSET_NAME
    partial = folder / f"{ASSET_NAME}.part"
    digest = hashlib.sha256()
    received = 0
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with _open(release.url) as response, partial.open("wb") as stream:
            while chunk := response.read(CHUNK):
                if cancelled():
                    raise Cancelled
                stream.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                if release.size:
                    progress(min(100, received * 100 // release.size))
        if digest.hexdigest() != release.sha256:
            raise UpdateError("The download is damaged. Try again.")
        os.replace(partial, target)
    except OSError as error:
        raise UpdateError("The download failed. Check your internet connection and disk space.") from error
    finally:
        partial.unlink(missing_ok=True)
    return target


def install(installer: Path) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)
    arguments = [
        str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
        "/CLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS", "/update=1",
    ]
    environment = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    try:
        subprocess.Popen(arguments, env=environment, close_fds=True)
    except OSError as error:
        raise UpdateError("Couldn't start the installer.") from error
