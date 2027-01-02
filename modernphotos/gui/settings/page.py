"""The Settings page: Windows 11 Photos-style cards, switches and dropdowns."""

import platform
import sqlite3
import os
import sys
import uuid
from importlib import metadata
from pathlib import Path

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QProcess, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal, qVersion
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QScrollArea,
    QGridLayout,
    QAbstractButton,
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ... import __version__
from ...config import APP_TITLE
from ...formatting import human_size
from ...whats_new import BULLET, HEADING, SUBHEADING, release_notes
from ...services import shell_registration, updater
from ..theme import accent, theme
from .accent_picker import ColorDot, open_accent_dialog
from .nav import NavList
from .slider import SmoothSlider
from .tabbed import TabbedSettings
from ..common.branding import logo_pixmap
from ..common import gpuinfo, hwdecode
from ..common.updates import update_controller
from ..common.dialogs import FloatDialog, button_row, dialog_label, make_button, warn
from ..common.icons import draw_icon, icon
from ..common.motion import (
    DROPDOWN_DURATION,
    DROPDOWN_SLIDE,
    AnimatedMenu,
    FrameAnimation,
    SmoothScrollArea,
    decelerate,
    make_animation,
)
from .. import skins
from ..skins import SKIN_OPTIONS
from ..theme.preferences import prefs
from ..sidebar.background import DEFAULT_CROP, IMAGE_FILTER, MAX_BLUR, format_crop, parse_crop, source_pixmap
from ..sidebar.crop import SidebarCropDialog
from ..backdrop import backdrop
from ..backdrop.sheet import paint_sheet
from ..backdrop.crop_dialog import BackdropCropDialog
from ..backdrop.mica_render import MAX_MICA_BLUR

COLUMN_MAX_WIDTH = 956
SECTION_GAP = 72  # px between two categories in the one long column
NAV_WIDTH = 240
NAV_COMPACT_WIDTH = 64
NAV_COMPACT_BELOW = 1000
# (key, label, icon) in the order they appear in the list on the left
CATEGORIES = [
    ("personalization", "Personalization", "palette"),
    ("general", "General", "settings"),
    ("photos", "Photos", "photo"),
    ("video", "Videos", "video"),
    ("files", "Files", "folder"),
    ("storage", "Storage", "storage"),
    ("about", "About", "info"),
    ("faq", "FAQ", "help"),
]
CARD_RADIUS = 4
DUPLICATES_TEXT = "Find photos that are exact copies of each other, so the extra copies can be removed to free up space"
IGNORED_TEXT = "Groups and photos you mark as not a duplicate are remembered here"
SIMILAR_TEXT = "Find photos that look alike, such as resized, edited or re-saved versions of the same picture"
SIMILAR_IGNORED_TEXT = "Groups and photos you mark as not similar are remembered here"
SIMILAR_LEVELS = ("Strict", "Balanced", "Loose")
FADE_HEIGHT = 500  # px of dimming at the top and bottom edge of a page; the content scrolls through it
DETAIL_INDENT = 58
FAQ_DURATION = 220  # ms to unfold / fold an answer

THEME_OPTIONS = [("Light", "light"), ("Dark", "dark"), ("Windows default", "system")]
ACCENT_OPTIONS = [("Windows accent", accent.MODE_SYSTEM), ("Automatic", accent.MODE_AUTOMATIC), ("Manual", accent.MODE_MANUAL)]
WHEEL_OPTIONS = [("Zoom in or out", "zoom"), ("View next or previous items", "navigate")]
ZOOM_OPTIONS = [("Zoom to fit in window", "fit"), ("View at actual size", "actual")]
QUALITY_OPTIONS = [("Optimized", "smart"), ("Full resolution", "standard")]
SEEK_OPTIONS = [("5 seconds", "5"), ("10 seconds", "10")]
GIF_OPTIONS = [("Never", "never"), ("When pointing at it", "hover"), ("Always", "always")]


def hwaccel_options() -> list[tuple[str, str]]:
    """None / Automatic, then every GPU found (both, with their kind, on a hybrid system)."""
    gpus = gpuinfo.detect()
    several = len(gpus) > 1
    options = [("None (CPU)", hwdecode.NONE), ("Automatic", hwdecode.AUTO)]
    options += [(gpuinfo.display_name(gpu, several), gpu.key) for gpu in gpus]
    return options


# What the app is, one card each: (icon, title, text)
ABOUT_APP = [
    (
        "gallery", "A gallery for your own photos and videos",
        "Modern Photos shows the pictures and clips that are already in your folders, grouped by day with a "
        "year timeline. It opens JPEG, PNG, WebP, GIF, BMP, TIFF, HEIC and AVIF photos and MP4, MOV, MKV, WebM "
        "and other videos. It is a desktop program written in Python on top of Qt.",
    ),
    (
        "folder", "Your library is your folders",
        "Use Add a folder in the sidebar; subfolders are always included. Nothing is copied into the app: files "
        "stay where they are. Albums only group them inside the app and never move or delete a file.",
    ),
    (
        "eye", "Photo and video viewer",
        "Floating controls that fade out when the mouse is idle, a filmstrip, zoom, an info card with EXIF data, "
        "a slideshow, printing and Resize image. Videos play in the same window, with "
        "optional hardware acceleration.",
    ),
    (
        "adjust", "Built-in editor",
        "Crop and rotate, adjustments, filters and markup with pens, a highlighter, lines and arrows.",
    ),
    (
        "search", "Duplicate and similar photos",
        "Settings > Storage finds exact copies, and photos that look alike such as resized or re-saved versions.",
    ),
    (
        "box", "The .npi format",
        "Pack folder converts the images of a folder to .npi files and Unpack folder turns them back into regular "
        "images. New files use NPI2, which scrambles the contents so they can't be read in a text editor. This is "
        "not encryption. Old NPI1 files still open. Command line: python -m modernphotos dump / restore / verify / info.",
    ),
    (
        "storage", "What is stored on this computer",
        "Your preferences, folders, favorites, albums and window layout are kept by Qt in the user settings. "
        "Thumbnails and the media index are two SQLite databases in the cache folder (%LOCALAPPDATA%\\ModernPhotos "
        "on Windows); Settings > Storage deletes the thumbnails, and they are made again when needed.",
    ),
    (
        "info", "Privacy",
        "Your photos and videos stay on this computer. The app itself only connects to GitHub, to check for and "
        "download updates (automatic checks can be turned off above). The links below open in your web browser. "
        "Location data in photos is only shown in the info panel when you turn that on in Settings > General.",
    ),
]

# Frequently asked questions: (question, answer)
FAQ = [
    (
        "What is NPI?",
        "The app's own file format. It wraps one photo, with its original name, details and thumbnail, "
        "in a .npi file. The photo inside is not compressed or changed.",
    ),
    (
        "Is it safe?",
        "Your photos stay on this computer, and the internet is only used for updates. Unpacking gives back the "
        "exact original photo. NPI only hides the contents, it is not encryption, so don't use it to protect secrets.",
    ),
    (
        "Which photo quality should I use?",
        "Optimized is recommended if you have many photos larger than 4K, because it uses much less RAM. "
        "For photos at 4K or smaller it makes little difference.",
    ),
    (
        "I can't open an AV1 video",
        "Set Settings > Videos > Hardware acceleration to Automatic, then restart the app. Your graphics "
        "processor must be able to decode AV1: Intel 11th gen or newer (2020), most AMD Ryzen with built-in graphics from the 6000 series on (2022; not the 7030 series), "
        "NVIDIA RTX 30 or newer (2020), or AMD Radeon RX 6600 or newer (2021).",
    ),
    (
        "I can't restore my NPI files",
        "You can, unless the file is damaged. Use Settings > Files > Unpack folder. "
        "If it still fails, update Modern Photos and try again.",
    ),
    (
        "What's the difference between similar and duplicate photo finder?",
        "Duplicate finds exact copies: the files are identical byte for byte, even if their names differ. "
        "Similar finds photos that look alike, such as resized, re-saved or lightly edited versions. It can "
        "sometimes match different photos, so check them before deleting. Both are in Settings > Storage.",
    ),
]


def _dist_version(*names: str) -> str:
    for name in names:
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return ""


# Software that ships with, or runs under, the app: (name, version, license, what it is used for, website)
def third_party() -> list[tuple[str, str, str, str, str]]:
    return [
        (
            "Python", platform.python_version(), "PSF License",
            "The language and runtime. Its standard library provides hashing, threads, update downloads and "
            "the Windows registry and ctypes bridges.",
            "python.org",
        ),
        (
            "SQLite", sqlite3.sqlite_version, "Public domain",
            "The databases for thumbnails and the media index.",
            "sqlite.org",
        ),
        (
            "Qt for Python (PySide6)", _dist_version("PySide6") or PYSIDE_VERSION, "LGPL v3",
            f"The Qt {qVersion()} toolkit: every window, control and animation, painting, settings storage, "
            "SVG icons (Qt SVG) and video playback (Qt Multimedia).",
            "doc.qt.io/qtforpython",
        ),
        (
            "FFmpeg (inside Qt Multimedia)", "", "LGPL v2.1 or later",
            "Decodes the video and audio that the viewer plays, on the graphics processor when hardware acceleration is on.",
            "ffmpeg.org",
        ),
        (
            "Pillow", _dist_version("Pillow", "pillow"), "MIT-CMU License",
            "Opens and converts images, makes thumbnails and rotates photos.",
            "python-pillow.org",
        ),
        (
            "pillow-heif", _dist_version("pillow-heif", "pillow_heif"), "BSD 3-Clause",
            "HEIC / HEIF photo support for Pillow. It carries libheif (LGPL v3) and its codec libraries, "
            "each under its own license.",
            "github.com/bigcat88/pillow_heif",
        ),
        (
            "Send2Trash", _dist_version("Send2Trash", "send2trash"), "BSD License",
            "Moves deleted photos to the Recycle Bin instead of removing them for good.",
            "github.com/arsenetar/send2trash",
        ),
        (
            "Inter typeface", "", "SIL Open Font License 1.1",
            "The font of the whole interface (Regular, Medium, SemiBold and Bold). \u00a9 The Inter Project Authors.",
            "github.com/rsms/inter",
        ),
        (
            "PyInstaller", "", "GPL v2 or later, with bootloader exception",
            "Builds the Windows app. Its small startup program (the bootloader) is part of the .exe.",
            "pyinstaller.org",
        ),
        (
            "Windows system interfaces", "", "Part of Windows",
            "Called through ctypes and winreg, not installed with the app: the window frame and title-bar color (DWM), "
            "the desktop wallpaper, the graphics adapter list (DXGI) and the per-app graphics preference.",
            "learn.microsoft.com",
        ),
    ]


def _tone(role: str) -> QColor:
    return QColor(getattr(theme.palette(), role))


class Glyph(QWidget):
    """An icon drawn with the active theme's color at paint time."""

    def __init__(self, name: str, size: int = 20, role: str = "icon", parent=None):
        super().__init__(parent)
        self._name, self._size, self._role = name, size, role
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(painter, self._name, QRectF(0, 0, self._size, self._size), _tone(self._role), stroke=1.6)


class ToggleSwitch(QAbstractButton):
    """Windows-style On/Off switch."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(40, 20)
        self._position = 1.0 if checked else 0.0
        self._animation = make_animation(self, 160, decelerate())
        self._animation.valueChanged.connect(self._on_step)
        self.toggled.connect(self._on_toggled)

    def sizeHint(self) -> QSize:
        return QSize(40, 20)

    def _on_toggled(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._position)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def _on_step(self, value) -> None:
        self._position = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        radius = rect.height() / 2
        t = self._position
        if skins.current().paint_switch(painter, rect, t, _tone("switch_off_border")):
            return
        painter.setPen(Qt.PenStyle.NoPen)
        if t > 0.0:
            fill = _tone("accent")
            fill.setAlphaF(min(1.0, t))
            painter.setBrush(fill)
            painter.drawRoundedRect(rect, radius, radius)
        if t < 1.0:
            outline = _tone("switch_off_border")
            outline.setAlphaF(1.0 - t)
            painter.setPen(outline)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        knob = 12.0
        left, right = 5.0 + knob / 2, self.width() - 5.0 - knob / 2
        centre = left + (right - left) * t
        base = _tone("on_accent") if t > 0.5 else _tone("switch_off_border")
        painter.setBrush(base)
        painter.drawEllipse(QRectF(centre - knob / 2, (self.height() - knob) / 2, knob, knob))


def _blank_icon(size: int = 16) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    return QIcon(pixmap)


class Dropdown(QPushButton):
    """A select box whose list unfolds from its edge over DROPDOWN_DURATION."""

    value_changed = Signal(str)
    refreshed = Signal()  # the choices or the selected one changed (a skin may show them another way)

    def __init__(self, options: list[tuple[str, str]], value: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Dropdown")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._options = options
        self._value = value
        self._disabled: set[str] = set()
        self._menu: AnimatedMenu | None = None
        self.setMinimumWidth(150)
        self._refresh_text()
        self.clicked.connect(self._open)

    def value(self) -> str:
        return self._value

    def set_value(self, value: str) -> None:
        if value == self._value:
            return
        self._value = value
        self._refresh_text()

    def set_options(self, options: list[tuple[str, str]], value: str, disabled=()) -> None:
        """Replace the choices (and the selected one) without announcing a change; `disabled` keys are listed but grey."""
        self._options = options
        self._value = value
        self._disabled = set(disabled)
        self._refresh_text()

    def _refresh_text(self) -> None:
        self.setText(next((label for label, key in self._options if key == self._value), ""))
        longest = max((self.fontMetrics().horizontalAdvance(label) for label, _ in self._options), default=0)
        self.setMinimumWidth(max(150, longest + 12 + 30 + 4))
        self.refreshed.emit()

    def choices(self) -> tuple[list[tuple[str, str]], str, set[str]]:
        return self._options, self._value, self._disabled

    def choose(self, key: str) -> None:
        """The user picked `key`."""
        self._choose(key)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(
            painter, "chevron-down",
            QRectF(self.width() - 22, (self.height() - 10) / 2, 10, 10),
            _tone("text"), stroke=2.2,
        )

    def _set_open(self, is_open: bool) -> None:
        self.setProperty("open", is_open)
        self.style().unpolish(self)
        self.style().polish(self)

    def _open(self) -> None:
        if self._menu is not None and self._menu.isVisible():
            self._menu.close()
            return
        menu = AnimatedMenu(self, duration=DROPDOWN_DURATION, slide=DROPDOWN_SLIDE)
        menu.setMinimumWidth(self.width())
        for label, key in self._options:
            action = menu.addAction(icon("dot", None, 8) if key == self._value else _blank_icon(), label)
            action.setEnabled(key not in self._disabled)
            action.triggered.connect(lambda _checked=False, key=key: self._choose(key))
        menu.aboutToHide.connect(lambda: self._set_open(False))
        self._menu = menu
        self._set_open(True)
        menu.drop_from(self)  # centred on the select box, downward
        menu.popup(self.mapToGlobal(QPoint(0, self.height() + 4)))

    def _choose(self, key: str) -> None:
        if key != self._value:
            self._value = key
            self._refresh_text()
            self.value_changed.emit(key)


class _EdgeFade(QWidget):
    """A band in the window color, opaque at the screen edge and clear towards the middle."""

    def __init__(self, top: bool, parent: QWidget):
        super().__init__(parent)
        self._top = top
        self._band: QPixmap | None = None  # the picture behind this band, faded; rebuilt only when it changes
        self._band_key: tuple | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:
        if backdrop().translucent():
            return  # Acrylic is a see-through tint: there is nothing opaque to fade the page into
        tone = QColor(getattr(theme.palette(), skins.current().page_tone))
        gradient = QLinearGradient(0, 0, 0, self.height())
        near, far = (1.0, 0.0) if self._top else (0.0, 1.0)
        for position, alpha in ((0.0, near), (1.0, far)):
            color = QColor(tone)
            color.setAlphaF(alpha)
            gradient.setColorAt(position, color)
        painter = QPainter(self)
        if backdrop().active():
            painter.drawPixmap(0, 0, self._faded_picture())
            return
        painter.fillRect(self.rect(), gradient)

    def _faded_picture(self) -> QPixmap:
        """The window background picture behind this band, opaque at the screen edge and clear towards the middle."""
        ratio = self.devicePixelRatioF()
        key = (self.size(), ratio, backdrop().revision(), self.mapTo(self.window(), QPoint(0, 0)), self._top)
        if self._band is not None and key == self._band_key:
            return self._band
        band = QPixmap(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)))
        band.setDevicePixelRatio(ratio)
        band.fill(Qt.GlobalColor.transparent)
        painter = QPainter(band)
        if not paint_sheet(painter, self, self.rect()):
            painter.fillRect(self.rect(), QColor(theme.palette().chrome))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        mask = QLinearGradient(0, 0, 0, self.height())
        near, far = (1.0, 0.0) if self._top else (0.0, 1.0)
        mask.setColorAt(0.0, QColor(0, 0, 0, round(255 * near)))
        mask.setColorAt(1.0, QColor(0, 0, 0, round(255 * far)))
        painter.fillRect(self.rect(), mask)
        painter.end()
        self._band, self._band_key = band, key
        return band


class FadingScrollArea(SmoothScrollArea):
    """Scroll area whose top and bottom edge fade out, so the content seems to float in the middle."""

    resized = Signal()
    user_scrolled = Signal()  # wheel, scroll bar or keyboard: the page stops following the category list

    def __init__(self, parent=None):
        super().__init__(parent)
        self.verticalScrollBar().actionTriggered.connect(lambda *_: self.user_scrolled.emit())
        self._fade_top = _EdgeFade(True, self)
        self._fade_bottom = _EdgeFade(False, self)
        theme.signals().changed.connect(lambda *_: (self._fade_top.update(), self._fade_bottom.update()))

    def wheelEvent(self, event) -> None:
        self.user_scrolled.emit()
        super().wheelEvent(event)

    def fade_height(self) -> int:
        return min(FADE_HEIGHT, self.height() // 2)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = self.viewport().width()
        height = self.fade_height()
        self._fade_top.setGeometry(0, 0, width, height)
        self._fade_bottom.setGeometry(0, self.height() - height, width, height)
        self._fade_top.raise_()
        self._fade_bottom.raise_()
        self.resized.emit()


CLEAR_CACHE_TEXT = "Delete saved thumbnails. They are generated again the next time they are needed."


class LinkLabel(QLabel):
    """A website shown as a link; a click (or Enter) opens it in the default browser."""

    def __init__(self, site: str, parent=None):
        super().__init__(parent)
        self.site = site
        self.url = f"https://{site}"
        self.setObjectName("CardDesc")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        )
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)  # only the text is clickable
        self.setToolTip(self.url)
        self.linkActivated.connect(self._open)
        theme.signals().changed.connect(self._recolor)
        self._recolor()

    def _recolor(self, *_args) -> None:
        color = _tone("accent").name()  # rich-text links ignore the style sheet, so the color goes in the markup
        self.setText(f'<a href="{self.url}" style="color: {color};">{self.site}</a>')

    def _open(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))


class SettingCard(QFrame):
    """One row: glyph, title + description, and a control on the right."""

    def __init__(self, glyph: str | None, title: str, description: str = "", control: QWidget | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(60 if description else 52)
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 10, 16, 10)
        row.setSpacing(16)
        if glyph is not None:
            row.addWidget(Glyph(glyph, 20), 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.texts = texts
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        texts.addWidget(self.title_label)
        if description:
            self.description_label = QLabel(description)
            self.description_label.setObjectName("CardDesc")
            self.description_label.setWordWrap(True)
            texts.addWidget(self.description_label)
        row.addLayout(texts, 1)
        self.control = control
        if control is not None:
            row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class SwitchRow(QWidget):
    """'On'/'Off' text followed by the switch."""

    def __init__(self, checked: bool, parent=None):
        super().__init__(parent)
        self.switch = ToggleSwitch(checked)
        self.state = QLabel("On" if checked else "Off")
        self.state.setObjectName("CardState")
        self.state.setMinimumWidth(24)
        self.state.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.state)
        layout.addWidget(self.switch)
        self.switch.toggled.connect(lambda on: self.state.setText("On" if on else "Off"))


class AboutCard(QFrame):
    """App name + version, with the session id always shown."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._session = str(uuid.uuid4())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QWidget()
        head_row = QHBoxLayout(head)
        head_row.setContentsMargins(18, 10, 16, 10)
        head_row.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(22))
        logo.setFixedSize(22, 22)
        head_row.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        name = QLabel(APP_TITLE)
        name.setObjectName("CardTitle")
        notice = QLabel("© 2026-2027 Modern Photos. All rights reserved.")
        notice.setObjectName("CardDesc")
        texts.addWidget(name)
        texts.addWidget(notice)
        head_row.addLayout(texts, 1)
        controller = update_controller()
        self.update_button = QPushButton()
        self.update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_button.clicked.connect(lambda: controller.check(manual=True))
        controller.busy_changed.connect(lambda busy: self.update_button.setEnabled(not busy))
        controller.available_changed.connect(self._show_update_state)
        self._show_update_state(controller.available_version())
        head_row.addWidget(self.update_button, 0, Qt.AlignmentFlag.AlignVCenter)
        version = QLabel(updater.display_version(__version__))
        version.setObjectName("CardValue")
        head_row.addWidget(version, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(head)

        self._details = QWidget()
        details = QVBoxLayout(self._details)
        details.setContentsMargins(0, 0, 0, 8)
        details.setSpacing(0)
        divider = QFrame()
        divider.setObjectName("SettingDivider")
        divider.setFixedHeight(1)
        details.addWidget(divider)
        session = QLabel(f"Session identifier: {self._session}")
        session.setObjectName("CardTitle")
        session.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        session.setIndent(DETAIL_INDENT)
        session.setMinimumHeight(44)
        details.addWidget(session)
        outer.addWidget(self._details)


    def _show_update_state(self, version: str) -> None:
        self.update_button.setText("Update" if version else "Check for updates")
        self.update_button.setObjectName("DialogPrimary" if version else "")
        self.update_button.style().unpolish(self.update_button)
        self.update_button.style().polish(self.update_button)


class NotesBody(QWidget):
    """Release notes at their full height; a shorter widget clips them, so folding never squeezes the lines."""

    STYLES = {HEADING: "font-size: 17px; font-weight: 700;", SUBHEADING: "font-size: 14px; font-weight: 700;"}

    def __init__(self, blocks: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._content = QWidget(self)
        grid = QGridLayout(self._content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(3)
        grid.setColumnStretch(1, 1)
        for row, (kind, value) in enumerate(blocks):
            label = QLabel(value[:1].upper() + value[1:])
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setObjectName("CardTitle" if kind in self.STYLES else "CardDesc")
            if kind in self.STYLES:
                label.setStyleSheet(self.STYLES[kind])
                label.setContentsMargins(0, 10 if row else 0, 0, 2)
            if kind == BULLET:  # own column, so wrapped lines start under the text
                bullet = QLabel("\u2022")
                bullet.setObjectName("CardDesc")
                grid.addWidget(bullet, row, 0, Qt.AlignmentFlag.AlignTop)
                grid.addWidget(label, row, 1)
            else:
                grid.addWidget(label, row, 0, 1, 2)

    def content_height(self, width: int) -> int:
        return self._content.layout().totalHeightForWidth(width)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._content.setGeometry(0, 0, self.width(), self.content_height(self.width()))


class FaqCard(QFrame):
    """A question that unfolds its answer when clicked."""

    resizing = Signal()  # the card changed height during the animation: the page must follow in the same frame

    def __init__(self, question: str, answer: str | NotesBody, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._open = False
        self._moving = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 0, 16, 0)
        outer.setSpacing(0)
        head = QWidget()
        head.setMinimumHeight(56)
        row = QHBoxLayout(head)
        row.setContentsMargins(0, 0, 0, 0)
        title = QLabel(question)
        title.setObjectName("CardTitle")
        row.addWidget(title, 1)
        self._chevron = Glyph("chevron-down", 12, "text")
        row.addWidget(self._chevron, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(head)

        if isinstance(answer, NotesBody):
            self._answer = answer
        else:
            self._answer = QLabel(answer)
            self._answer.setObjectName("CardDesc")
            self._answer.setWordWrap(True)
            self._answer.setIndent(0)
            self._answer.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._answer.setMaximumHeight(0)
        self._answer.hide()
        outer.addWidget(self._answer)

        # an even ease-out: the sharper "decelerate" curve covers most of the way in the first frame or two
        self._animation = make_animation(self, FAQ_DURATION, QEasingCurve(QEasingCurve.Type.OutCubic))
        self._animation.valueChanged.connect(self._on_step)
        self._animation.finished.connect(self._settle)

    def is_open(self) -> bool:
        return self._open

    def toggle(self) -> None:
        self._open = not self._open
        self._moving = True
        start = self._answer.height() if self._answer.isVisible() else 0
        self._animation.stop()
        self._answer.setFixedHeight(start)  # hold it: freeing the minimum would snap to the text's own height
        self._answer.show()
        self._chevron._name = "chevron-up" if self._open else "chevron-down"
        self._chevron.update()
        self._animation.setStartValue(float(start))
        self._animation.setEndValue(float(self._answer_height() if self._open else 0))
        self._animation.start()

    def _on_step(self, value: float) -> None:
        self._answer.setFixedHeight(round(value))
        self.resizing.emit()

    def _settle(self) -> None:
        self._moving = False
        if self._open:
            self._fit_answer()
        else:
            self._answer.hide()
        self.resizing.emit()

    def _answer_height(self) -> int:
        if isinstance(self._answer, NotesBody):
            return self._answer.content_height(self.width() - 36) + 18
        box = QRect(0, 0, self.width() - 36, 100000)
        text = self._answer.fontMetrics().boundingRect(box, Qt.TextFlag.TextWordWrap, self._answer.text())
        return text.height() + 18  # room under the text

    def _fit_answer(self) -> None:
        self._answer.setFixedHeight(self._answer_height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._open and not self._moving:
            self._fit_answer()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.toggle()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.toggle()
        else:
            super().keyPressEvent(event)


class NotesCard(FaqCard):
    """A FAQ card for a place high in a long page.

    While it unfolds, the layouts above it are switched off and what lies below is only moved, so a frame does
    not lay out the whole page again."""

    def __init__(self, title: str, notes: NotesBody, parent=None):
        super().__init__(title, notes, parent)
        self._held = None

    def toggle(self) -> None:
        self._open = not self._open
        self._animation.stop()
        if skins.current().tabbed_settings:  # the tabs' scroll area sizes its column: fold like any FAQ card
            self._open = not self._open  # FaqCard.toggle flips it again
            super().toggle()
            return
        self._chevron._name = "chevron-up" if self._open else "chevron-down"
        self._chevron.update()
        if self._held is None:
            self._hold()
        self._moving = True
        self._animation.setStartValue(float(self._answer.height()))
        self._animation.setEndValue(float(self._answer_height() if self._open else 0))
        self._animation.start()

    def _hold(self) -> None:
        start = self._answer.height() if self._answer.isVisible() else 0
        levels, layouts, widget = [], [self.layout()], self
        while widget.parentWidget() is not None and not isinstance(widget.parentWidget().parentWidget(), QScrollArea):
            parent = widget.parentWidget()
            below = [
                (child, child.y()) for child in parent.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                if child is not widget and child.y() >= widget.y() + widget.height()
            ]
            levels.append((widget, widget.height(), below))
            if parent.layout() is not None:
                layouts.append(parent.layout())
            widget = parent
        levels.append((widget, widget.height(), []))  # the scrolling column itself
        for layout in layouts:
            layout.setEnabled(False)
        head = self.layout().itemAt(0).widget()
        self._answer.setMinimumHeight(0)
        self._answer.setMaximumHeight(16777215)  # no limit: resize() sets the height per frame
        self._answer.setGeometry(head.x(), head.y() + head.height(), head.width(), start)
        self._answer.show()
        self._held = (start, levels, layouts)

    def _on_step(self, value: float) -> None:
        if self._held is None:
            if skins.current().tabbed_settings:
                super()._on_step(value)
            return
        start, levels, _layouts = self._held
        height = round(value)
        delta = height - start
        self._answer.resize(self._answer.width(), height)
        for widget, base, below in levels:
            widget.resize(widget.width(), base + delta)
            for child, y in below:
                child.move(child.x(), y + delta)

    def _settle(self) -> None:
        if self._held is None:
            if skins.current().tabbed_settings:
                super()._settle()
            return
        layouts = self._held[2]
        self._held = None
        self._answer.setFixedHeight(self._answer_height() if self._open else 0)
        for layout in layouts:
            layout.setEnabled(True)
            layout.invalidate()
        super()._settle()


class AccentCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        store = prefs()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QWidget()
        head.setMinimumHeight(60)
        row = QHBoxLayout(head)
        row.setContentsMargins(18, 10, 16, 10)
        row.setSpacing(16)
        row.addWidget(Glyph("palette", 20), 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        title = QLabel("Accent color")
        title.setObjectName("CardTitle")
        self._description_text = (
            "Choose the color used for selections, buttons and highlights across the app. Automatic takes it "
            "from the sidebar picture (gray while there is none)"
        )
        description = QLabel(self._description_text)
        self._description = description
        description.setObjectName("CardDesc")
        description.setWordWrap(True)
        texts.addWidget(title)
        texts.addWidget(description)
        row.addLayout(texts, 1)
        self.dropdown = Dropdown(ACCENT_OPTIONS, accent.current_mode())
        self.dropdown.value_changed.connect(self._on_choice)
        row.addWidget(self.dropdown, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(head)
        self._grey = QGraphicsOpacityEffect(head)
        self._grey.setOpacity(0.4)
        head.setGraphicsEffect(self._grey)

        self._details = QWidget()
        details = QVBoxLayout(self._details)
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(0)
        divider = QFrame()
        divider.setObjectName("SettingDivider")
        divider.setFixedHeight(1)
        details.addWidget(divider)
        custom = QWidget()
        custom.setMinimumHeight(52)
        custom_row = QHBoxLayout(custom)
        custom_row.setContentsMargins(18, 8, 16, 8)
        custom_row.setSpacing(16)
        self.dot = ColorDot(20)
        custom_row.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)
        custom_title = QLabel("Custom colors")
        custom_title.setObjectName("CardTitle")
        custom_row.addWidget(custom_title, 1)
        self.view_button = QPushButton("View colors")
        self.view_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.view_button.clicked.connect(self.open_dialog)
        custom_row.addWidget(self.view_button, 0, Qt.AlignmentFlag.AlignVCenter)
        details.addWidget(custom)
        outer.addWidget(self._details)
        self.sync()

    def _on_choice(self, value: str) -> None:
        prefs().set("cyber_accent" if skins.current().accent_choices else "accent_mode", value)

    def open_dialog(self) -> None:
        open_accent_dialog(self.window())

    def sync(self) -> None:
        store = prefs()
        skin = skins.current()
        if skin.accent_choices:
            chosen = next((key for _label, key in skin.accent_choices if key == store.get("cyber_accent")), "lime")
            self.dropdown.set_options([*skin.accent_choices, ("Manual", accent.MODE_MANUAL)], chosen, {accent.MODE_MANUAL})
            self.setEnabled(True)
            self._grey.setEnabled(False)
            self._description.setText("Signal color for highlights")
            self._details.setVisible(False)
            return
        mode = accent.current_mode()
        self.dropdown.set_options(ACCENT_OPTIONS, mode)
        self.dot.set_color(store.get("accent_color"))
        locked = skins.current().fixed_accent is not None
        self.setEnabled(not locked)
        self._grey.setEnabled(locked)
        self._description.setText(
            f"The {skins.current().label} skin uses its own accent color" if locked else self._description_text
        )
        self._details.setVisible(mode == accent.MODE_MANUAL and not locked)


BACKGROUND_OPTIONS = [("None", "none"), ("Picture", "picture")]


class _SliderRow(QWidget):
    """Indented label + slider + live value, used inside an expanded card."""

    def __init__(self, title: str, minimum: int, maximum: int, value: int, suffix: str, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(48)
        row = QHBoxLayout(self)
        row.setContentsMargins(DETAIL_INDENT, 6, 16, 6)
        row.setSpacing(16)
        label = QLabel(title)
        label.setObjectName("CardTitle")
        self.title_label = label
        row.addWidget(label, 1)
        self.slider = SmoothSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("SettingSlider")
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.setFixedWidth(200)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignVCenter)
        self._suffix = suffix
        self.value_label = QLabel()
        self.value_label.setObjectName("CardState")
        self.value_label.setMinimumWidth(40)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.value_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self.slider.valueChanged.connect(self._show_value)
        self._show_value(value)

    def _show_value(self, value: int) -> None:
        self.value_label.setText(f"{value}{self._suffix}")

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)

    def set_value(self, value: int) -> None:
        if self.slider.value() != value:
            self.slider.blockSignals(True)
            self.slider.setValue(value)
            self.slider.blockSignals(False)
            self._show_value(value)


class _OpacityControl(QWidget):
    """Compact slider + live percentage, the right-hand control of a setting card."""

    def __init__(self, value: int, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        self.slider = SmoothSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("SettingSlider")
        self.slider.setRange(theme.MIN_FLOAT_OPACITY, 100)
        self.slider.setValue(value)
        self.slider.setFixedWidth(200)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignVCenter)
        self.value_label = QLabel()
        self.value_label.setObjectName("CardState")
        self.value_label.setMinimumWidth(40)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.value_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self.slider.valueChanged.connect(self._show_value)
        self._show_value(self.slider.value())

    def _show_value(self, value: int) -> None:
        self.value_label.setText(f"{value}%")


class PictureBackgroundCard(QFrame):
    """A picture behind part of the window: choose it, frame it, and set how strongly it is dimmed and blurred.

    Subclasses say which preferences (`PREFIX`_mode / _path / _crop / _dim / _blur) and which crop dialog they use.
    """

    PREFIX = ""
    ICON = "gallery"
    TITLE = ""
    DESCRIPTION = ""
    CHOOSER_TITLE = "Choose a picture"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        store = prefs()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QWidget()
        head.setMinimumHeight(60)
        row = QHBoxLayout(head)
        row.setContentsMargins(18, 10, 16, 10)
        row.setSpacing(16)
        row.addWidget(Glyph(self.ICON, 20), 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        title = QLabel(self.TITLE)
        title.setObjectName("CardTitle")
        description = QLabel(self.DESCRIPTION)
        description.setObjectName("CardDesc")
        description.setWordWrap(True)
        self.description_label = description
        texts.addWidget(title)
        texts.addWidget(description)
        row.addLayout(texts, 1)
        self.dropdown = Dropdown(self._mode_options(), self._shown_mode(store.get(self._key("mode"))))
        self.dropdown.value_changed.connect(self._on_mode)
        row.addWidget(self.dropdown, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(head)

        self._details = QWidget()
        details = QVBoxLayout(self._details)
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(0)
        divider = QFrame()
        divider.setObjectName("SettingDivider")
        divider.setFixedHeight(1)
        details.addWidget(divider)

        picture_row = QWidget()
        self.picture_row = picture_row
        picture_row.setMinimumHeight(52)
        picture_layout = QHBoxLayout(picture_row)
        picture_layout.setContentsMargins(DETAIL_INDENT, 8, 16, 8)
        picture_layout.setSpacing(16)
        picture_title = QLabel("Picture")
        picture_title.setObjectName("CardTitle")
        picture_layout.addWidget(picture_title, 0)
        self.path_label = QLabel()
        self.path_label.setObjectName("CardDesc")
        # a long file name is cut off instead of widening the whole Settings column
        self.path_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        picture_layout.addWidget(self.path_label, 1)
        self.choose_button = QPushButton("Choose picture")
        self.choose_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.choose_button.clicked.connect(self.choose_and_crop)  # frame a new picture right away
        picture_layout.addWidget(self.choose_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.crop_button = QPushButton("Adjust")
        self.crop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.crop_button.clicked.connect(lambda _checked=False: self.crop())  # `clicked` must not pass its bool as the path
        picture_layout.insertWidget(picture_layout.count() - 1, self.crop_button, 0, Qt.AlignmentFlag.AlignVCenter)
        details.addWidget(picture_row)

        self.dim_row = _SliderRow("Dimming", 0, 100, store.get(self._key("dim")), "%")
        self.dim_row.slider.valueChanged.connect(lambda value: store.set(self._key("dim"), value))
        details.addWidget(self.dim_row)

        self.blur_row = _SliderRow("Blur", 0, MAX_BLUR, store.get(self._key("blur")), "")
        self.blur_row.slider.valueChanged.connect(lambda value: store.set(self._key("blur"), value))
        details.addWidget(self.blur_row)

        outer.addWidget(self._details)
        self.sync()

    def choose(self) -> str | None:
        """Ask for a picture; returns its path, or None if the dialog was cancelled.

        Nothing is saved here: the picture only changes once the crop dialog is confirmed with Done.
        """
        store = prefs()
        current = store.get(self._key("path"))
        start = str(Path(current).parent) if current else str(Path.home() / "Pictures")
        chosen, _filter = QFileDialog.getOpenFileName(self.window(), self.CHOOSER_TITLE, start, IMAGE_FILTER)
        return chosen or None

    def choose_and_crop(self) -> bool:
        """Pick a new picture and frame it; cancelling either step leaves things untouched."""
        path = self.choose()
        return bool(path) and self.crop(path)

    def crop(self, path: str | None = None) -> bool:
        """Frame `path` (a freshly chosen picture, starting uncropped) or, by default, the current one.

        The picture and the framing are saved together and only when Done is pressed; Cancel / Esc
        change nothing. Returns True when the choice was applied.
        """
        store = prefs()
        is_new = path is not None
        path = path or store.get(self._key("path"))
        picture = self._source_pixmap(path)
        if picture is None:
            return False
        start_crop = DEFAULT_CROP if is_new else parse_crop(store.get(self._key("crop")))
        framed = self._frame(picture, path, start_crop)
        if framed is None:
            return False
        store.set(self._key("crop"), format_crop(framed))
        store.set(self._key("path"), path)
        return True

    def _key(self, name: str) -> str:
        return f"{self.PREFIX}_{name}"

    def _mode_options(self) -> list[tuple[str, str]]:
        return BACKGROUND_OPTIONS

    def _shown_mode(self, mode: str) -> str:
        """The mode the dropdown shows for the stored `mode`."""
        return mode

    def _source_pixmap(self, path: str):
        raise NotImplementedError

    def _frame(self, picture, path: str, start_crop: tuple[float, float, float]) -> tuple[float, float, float] | None:
        """Open the crop dialog; the chosen framing, or None when it was cancelled."""
        raise NotImplementedError

    def apply_picture(self, path: str) -> bool:
        """Use `path` as the picture (from a photo's menu): frame it in the crop dialog and,
        once Done is pressed, switch the background on. Cancelling changes nothing."""
        if self._source_pixmap(path) is None:
            warn(self.window(), self.TITLE, "That picture can't be opened.")
            return False
        if not self.crop(path):
            return False
        prefs().set(self._key("mode"), "picture")
        return True

    def _on_mode(self, value: str) -> None:
        store = prefs()
        if value == "picture" and not store.get(self._key("path")):
            # a photo rarely has the shape of the area it fills: frame it right away, and stay off if they back out
            path = self.choose()
            if not path or not self.crop(path):
                self.dropdown.set_value("none")
                return
        store.set(self._key("mode"), value)

    def sync(self) -> None:
        store = prefs()
        mode = store.get(self._key("mode"))
        self.dropdown.set_value(mode)
        path = store.get(self._key("path"))
        self.path_label.setText(Path(path).name if path else "No picture chosen")
        self.dim_row.set_value(store.get(self._key("dim")))
        self.blur_row.set_value(store.get(self._key("blur")))
        self._details.setVisible(mode == "picture")


class SidebarBackgroundCard(PictureBackgroundCard):
    """Picture behind the sidebar."""

    PREFIX = "sidebar_bg"
    ICON = "sidebar-picture"
    TITLE = "Sidebar background"
    DESCRIPTION = "Show a picture behind the sidebar"
    CHOOSER_TITLE = "Choose a sidebar picture"

    def _source_pixmap(self, path: str):
        return source_pixmap(path)

    def _frame(self, picture, path, start_crop):
        sidebar = getattr(self.window(), "_sidebar", None)
        panel = sidebar.background_size() if sidebar is not None else QSize(298, 700)
        dialog = SidebarCropDialog(self.window(), picture, panel, start_crop, path)
        return dialog.crop() if dialog.exec() == dialog.DialogCode.Accepted else None


class WindowBackgroundCard(PictureBackgroundCard):
    """What is behind the whole window: the margins around the sidebar, the top bar and the photos.

    A picture, the blurred desktop wallpaper (Mica, drawn by the app), the look of Windows' Acrylic drawn
    by the app, or the system Acrylic. The system Acrylic falls back to the manual one when Windows cannot give it.
    """

    PREFIX = "window_bg"
    TITLE = "Window background"
    DESCRIPTION = "Show a picture behind the whole window, around the sidebar and behind the photos"
    CHOOSER_TITLE = "Choose a background picture"
    MODE_LABELS = {
        "none": "None",
        "picture": "Picture",
        "skin": "Skin",
        "mica": "Mica (wallpaper)",
        "acrylic_manual": "Acrylic (manual)",
        "acrylic": "Acrylic (system)",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        store = prefs()
        self.design_row = QWidget()
        design_layout = QHBoxLayout(self.design_row)
        design_layout.setContentsMargins(54, 10, 16, 10)
        design_label = QLabel("Design")
        design_label.setObjectName("CardTitle")
        design_layout.addWidget(design_label, 1)
        self.design_dropdown = Dropdown([], "")
        self.design_dropdown.value_changed.connect(lambda value: store.set("window_bg_design", value))
        design_layout.addWidget(self.design_dropdown)
        self._details.layout().addWidget(self.design_row)
        self.design_dim_row = _SliderRow("Dimming", 0, 100, store.get("window_design_dim"), "%")
        self.design_dim_row.slider.valueChanged.connect(lambda value: store.set("window_design_dim", value))
        self._details.layout().addWidget(self.design_dim_row)
        self.mica_blur_row = _SliderRow("Blur", 0, MAX_MICA_BLUR, store.get("window_mica_blur"), "")
        self.mica_blur_row.slider.valueChanged.connect(lambda value: store.set("window_mica_blur", value))
        self._details.layout().addWidget(self.mica_blur_row)
        self.acrylic_blur_row = _SliderRow("Blur", 0, MAX_MICA_BLUR, store.get("window_acrylic_blur"), "")
        self.acrylic_blur_row.slider.valueChanged.connect(lambda value: store.set("window_acrylic_blur", value))
        self._details.layout().addWidget(self.acrylic_blur_row)
        backdrop().availability_changed.connect(self.sync)  # Transparency effects was switched in Windows
        self.sync()

    def _mode_options(self) -> list[tuple[str, str]]:
        return [(self.MODE_LABELS[mode], mode) for mode in backdrop().supported_modes()]

    def _shown_mode(self, mode: str) -> str:
        if mode in backdrop().disabled_modes() and "acrylic_manual" in backdrop().supported_modes():
            return "acrylic_manual"  # an Acrylic that Windows cannot give now shows as the manual one
        if mode in backdrop().supported_modes():
            return mode
        return "none"

    def _description(self) -> str:
        modes = backdrop().supported_modes()
        if "mica" not in modes:
            return self.DESCRIPTION
        if backdrop().disabled_modes():
            return "Show a picture, your blurred wallpaper (Mica) or Acrylic behind the whole window. Acrylic (system) needs Transparency effects, in Windows settings"
        if "acrylic" in modes:
            return "Show a picture, your blurred wallpaper (Mica) or Acrylic behind the whole window"
        return "Show a picture, your blurred wallpaper (Mica) or an Acrylic look behind the whole window"

    def sync(self) -> None:
        store = prefs()
        mode = self._shown_mode(store.get(self._key("mode")))
        self.dropdown.set_options(self._mode_options(), mode, backdrop().disabled_modes())
        self.description_label.setText(self._description())
        path = store.get(self._key("path"))
        self.path_label.setText(Path(path).name if path else "No picture chosen")
        self.dim_row.set_value(store.get(self._key("dim")))
        self.dim_row.set_title("Dimming" if mode == "picture" else "Tint")
        self.blur_row.set_value(store.get(self._key("blur")))
        if hasattr(self, "mica_blur_row"):  # sync() also runs once from the base constructor, before these rows exist
            self.mica_blur_row.set_value(store.get("window_mica_blur"))
            self.mica_blur_row.setVisible(mode == "mica")
            self.acrylic_blur_row.set_value(store.get("window_acrylic_blur"))
            self.acrylic_blur_row.setVisible(mode == "acrylic_manual")
            designs = skins.current().backgrounds
            self.design_dropdown.set_options([(label, key) for key, label in designs.items()], backdrop().design())
            self.design_row.setVisible(mode == "skin")
            self.design_dim_row.set_value(store.get("window_design_dim"))
            self.design_dim_row.setVisible(mode == "skin" and skins.current().id == "cyberpunk")
        self.dim_row.setVisible(mode != "skin")  # the skin's backgrounds are drawn dim already
        self.picture_row.setVisible(mode == "picture")
        self.blur_row.setVisible(mode == "picture")
        self._details.setVisible(mode != "none")

    def _source_pixmap(self, path: str):
        return backdrop().source_pixmap(path)

    def _frame(self, picture, path, start_crop):
        measure = getattr(self.window(), "backdrop_size", None)
        window = measure() if callable(measure) else QSize(1360, 860)
        dialog = BackdropCropDialog(self.window(), picture, window, start_crop, path)
        return dialog.crop() if dialog.exec() == dialog.DialogCode.Accepted else None


class HiddenFoldersDialog(FloatDialog):
    """Dialog showing hidden subfolders with a Restore button for each one."""

    restore_requested = Signal(object)  # Path

    def __init__(self, folders: list[Path], parent=None):
        super().__init__("Hidden folders", parent, width=560)
        self.body.addWidget(
            dialog_label(
                "These folders and their photos are hidden from the gallery. Restore a folder to show it again.",
                "detail",
                wrap=True,
            )
        )

        self._scroll = SmoothScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setMaximumHeight(320)

        container = QWidget()
        self._rows_layout = QVBoxLayout(container)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(6)
        self._scroll.setWidget(container)
        self.body.addWidget(self._scroll)

        self._empty_label = dialog_label("No hidden folders", "detail")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setMinimumHeight(72)
        self.body.addWidget(self._empty_label)

        self.set_folders(folders)
        self.finish()

    def set_folders(self, folders: list[Path]) -> None:
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        has_items = bool(folders)
        self._scroll.setVisible(has_items)
        self._empty_label.setVisible(not has_items)

        for folder in folders:
            row_card = QFrame()
            row_card.setObjectName("SettingCard")
            row_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            row = QHBoxLayout(row_card)
            row.setContentsMargins(14, 10, 14, 10)
            row.setSpacing(12)
            row.addWidget(Glyph("folder", 18), 0, Qt.AlignmentFlag.AlignVCenter)

            texts = QVBoxLayout()
            texts.setSpacing(1)
            name_label = QLabel(folder.name or str(folder))
            name_label.setObjectName("CardTitle")
            path_label = QLabel(str(folder))
            path_label.setObjectName("CardDesc")
            path_label.setWordWrap(True)
            texts.addWidget(name_label)
            texts.addWidget(path_label)
            row.addLayout(texts, 1)

            restore_btn = make_button("Restore", "secondary")
            restore_btn.clicked.connect(lambda _checked=False, p=folder: self.restore_requested.emit(p))
            row.addWidget(restore_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            self._rows_layout.addWidget(row_card)

        if has_items:
            row_height = 60
            visible_rows = min(len(folders), 5)
            self._scroll.setFixedHeight(visible_rows * row_height + max(0, visible_rows - 1) * 6)
        self.refit()


class _LevelControl(QWidget):
    """Compact three-step slider + the name of the step, the right-hand control of a setting card."""

    def __init__(self, value: int, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        self.slider = SmoothSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("SettingSlider")
        self.slider.setRange(0, len(SIMILAR_LEVELS) - 1)
        self.slider.setValue(max(0, min(len(SIMILAR_LEVELS) - 1, value)))
        self.slider.setFixedWidth(200)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignVCenter)
        self.value_label = QLabel()
        self.value_label.setObjectName("CardState")
        self.value_label.setMinimumWidth(64)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.value_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self.slider.valueChanged.connect(self._show_value)
        self._show_value(self.slider.value())

    def _show_value(self, value: int) -> None:
        self.value_label.setText(SIMILAR_LEVELS[max(0, min(len(SIMILAR_LEVELS) - 1, value))])


class _SettingsOverlay(QWidget):
    """Transparent decoration layer painted over SettingsPage (e.g. Winter snow caps & festive art)."""

    def __init__(self, page: "SettingsPage"):
        super().__init__(page)
        self._page = page
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, event) -> None:
        skin = skins.current()
        if skin.id != "winter":
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = theme.palette()
        # Snow cap over the left category nav list card
        nav_card = self._page._nav_card
        if nav_card.isVisible():
            pos = nav_card.mapTo(self._page, QPoint(0, 0))
            skin.paint_settings_nav_card(painter, QRectF(pos.x(), pos.y(), nav_card.width(), nav_card.height()), palette)
        # Snow caps over visible setting cards inside the scroll viewport
        vp = self._page._scroll.viewport()
        vp_rect = QRectF(vp.mapTo(self._page, QPoint(0, 0)), vp.size())
        fade = max(1.0, float(self._page._scroll.fade_height()))
        painter.save()
        painter.setClipRect(vp_rect.adjusted(-16, -24, 32, 0))
        for index, card in enumerate(self._page.findChildren(QFrame, "SettingCard")):
            if card.isVisible():
                pos = card.mapTo(self._page, QPoint(0, 0))
                card_rect = QRectF(pos.x(), pos.y(), card.width(), card.height())
                if card_rect.bottom() >= vp_rect.top() - 40 and card_rect.top() <= vp_rect.bottom() + 40:
                    # the snow fades together with its card at the top and bottom of the column
                    strength = min(1.0, (card_rect.center().y() - vp_rect.top()) / fade,
                                   (vp_rect.bottom() - card_rect.center().y()) / fade)
                    painter.setOpacity(max(0.0, strength))
                    skin.paint_settings_card(painter, card_rect, palette, index)
        painter.restore()
        skin.paint_settings_page_decorations(painter, self, self._page, palette)
        painter.end()


class SettingsPage(QWidget):
    """Category list on the left; on the right ONE long column with every category, one under the other.

    The list works as an index: a click glides the column so that category sits on the sidebar's middle
    line, and while you scroll the list highlights the category that is on that line."""

    clear_cache_requested = Signal()
    dump_requested = Signal()
    restore_requested = Signal()
    convert_requested = Signal()
    restore_folder_requested = Signal(object)
    find_duplicates_requested = Signal()
    review_duplicates_requested = Signal()
    reset_ignored_requested = Signal()
    find_similar_requested = Signal()
    review_similar_requested = Signal()
    reset_ignored_similar_requested = Signal()
    similar_scope_changed = Signal()
    similar_level_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Content")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        p = prefs()
        self._hidden_folders: list[Path] = []
        self._hidden_dialog: HiddenFoldersDialog | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._nav = QWidget()
        self._nav.setObjectName("SettingsNav")
        self._nav.setFixedWidth(NAV_WIDTH)
        nav_layout = QVBoxLayout(self._nav)
        nav_layout.setContentsMargins(12, 12, 12, 12)  # the top margin is set by _place_nav
        self._nav_layout = nav_layout
        self._center_ref: QWidget | None = None
        self._nav_list = NavList()
        for key, label, glyph in CATEGORIES:
            self._nav_list.add_item(key, glyph, label)
        self._nav_list.selected.connect(self.show_category)
        self._nav_items = self._nav_list.items
        self._nav_card = QFrame()
        self._nav_card.setObjectName("SettingsNavCard")
        nav_card_layout = QVBoxLayout(self._nav_card)
        nav_card_layout.setContentsMargins(6, 10, 6, 10)
        nav_card_layout.setSpacing(0)
        nav_card_layout.addWidget(self._nav_list)
        nav_layout.addWidget(self._nav_card)
        nav_layout.addStretch(1)
        root.addWidget(self._nav)

        self._pages: dict[str, QWidget] = {}  # category key -> its section in the column
        self._centre = 0  # the sidebar's middle line, in page (= scroll viewport) coordinates
        self._navigating = False  # a click on the list is scrolling the column: do not re-select while it glides
        self._layout_pending = False
        self._tabbed: TabbedSettings | None = None
        self._scroll = FadingScrollArea()
        self._scroll.setObjectName("SettingsScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("SettingsBody")
        self._body_layout = QVBoxLayout(body)
        self._body_layout.setContentsMargins(32, 0, 32, 0)  # top / bottom are set by _layout_sections
        self._body_layout.setSpacing(SECTION_GAP)
        self._scroll.setWidget(body)
        # laid out at once (not on the next loop turn): PageTransition grabs this page as a pixmap before it is
        # ever shown, and a deferred layout would leave that first picture with the initial 0 top margin
        self._scroll.resized.connect(self._layout_sections)
        self._scroll.user_scrolled.connect(self._on_user_scrolled)
        self._scroll.verticalScrollBar().valueChanged.connect(self._on_scrolled)
        root.addWidget(self._scroll, 1)

        # Personalization
        self._begin_page("personalization")
        self.theme_dropdown = Dropdown(THEME_OPTIONS, p.get("theme"))
        self.theme_dropdown.value_changed.connect(lambda value: p.set("theme", value))
        self._theme_description = "Choose a color theme to give Modern Photos more personality"
        self._theme_card = self._card("moon", "Customize theme", self._theme_description, self.theme_dropdown)

        self.skin_dropdown = Dropdown(SKIN_OPTIONS, p.get("skin"))
        self.skin_dropdown.value_changed.connect(lambda value: p.set("skin", value))
        self._skin_card = self._card("brush", "Skin", "Change the layout of the main window; features and icons stay the same", self.skin_dropdown)

        self.accent_card = AccentCard()
        self._column.addWidget(self.accent_card)

        self.window_background_card = WindowBackgroundCard()
        self._column.addWidget(self.window_background_card)

        self.float_opacity_control = _OpacityControl(p.get("float_opacity"))
        self.float_opacity_control.slider.valueChanged.connect(lambda value: p.set("float_opacity", value))
        self._card(
            "adjust", "Floating panel opacity",
            "How see-through the floating panels and menus are, in the gallery and the photo viewer",
            self.float_opacity_control,
        )

        self.background_card = SidebarBackgroundCard()
        self._column.addWidget(self.background_card)
        self._end_page()

        # General: things that apply to every kind of media
        self._begin_page("general")
        self.location_switch = SwitchRow(p.get("location_features"))
        self.location_switch.switch.toggled.connect(lambda on: p.set("location_features", on))
        self._card(
            "location", "Enable location based features",
            "Show GPS coordinates from photo metadata in the info panel", self.location_switch,
        )

        self.confirm_switch = SwitchRow(p.get("confirm_delete"))
        self.confirm_switch.switch.toggled.connect(lambda on: p.set("confirm_delete", on))
        self._card("trash", "Ask for permission to delete photos", "Show a confirmation dialog when deleting items", self.confirm_switch)

        self.tile_switch = SwitchRow(p.get("tile_attributes"))
        self.tile_switch.switch.toggled.connect(lambda on: p.set("tile_attributes", on))
        self._card("tile-edit", "Show gallery tile attributes", "Show the file format on gallery tiles", self.tile_switch)

        self.hidden_folders_button = QPushButton("View folders")
        self.hidden_folders_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hidden_folders_button.setEnabled(False)
        self.hidden_folders_button.clicked.connect(self.open_hidden_folders_dialog)
        self.hidden_folders_card = self._card(
            "eye", "Hidden folders", "No hidden folders", self.hidden_folders_button
        )

        self.open_with_button = QPushButton()
        self.open_with_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_with_button.clicked.connect(self._toggle_open_with)
        self.open_with_card = self._card(
            "image-open", "Open with", "Show Modern Photos in the Open with list of Explorer", self.open_with_button
        )
        self.open_with_card.setVisible(shell_registration.is_supported())
        self._refresh_open_with()

        self._end_page()

        # Photos
        self._begin_page("photos")
        self._section("Photo viewer")
        self.wheel_dropdown = Dropdown(WHEEL_OPTIONS, p.get("mouse_wheel"))
        self.wheel_dropdown.value_changed.connect(lambda value: p.set("mouse_wheel", value))
        self._card(
            "mouse", "Mouse Wheel",
            "Choose mouse wheel behavior when viewing a single file (Note: Ctrl + mouse wheel always zooms in or out)",
            self.wheel_dropdown,
        )

        self.zoom_dropdown = Dropdown(ZOOM_OPTIONS, p.get("zoom_preference"))
        self.zoom_dropdown.value_changed.connect(lambda value: p.set("zoom_preference", value))
        self._card(
            "set-zoom-preference", "Zoom preference",
            "Choose how to open and view photos that are smaller than your window", self.zoom_dropdown,
        )

        self.quality_dropdown = Dropdown(QUALITY_OPTIONS, p.get("photo_quality"))
        self.quality_dropdown.value_changed.connect(lambda value: p.set("photo_quality", value))
        self._card(
            "set-photo-loading", "Photo quality",
            "Optimized decodes photos at screen size and saves RAM. Full resolution uses much more RAM",
            self.quality_dropdown,
        )

        self.autohide_switch = SwitchRow(p.get("auto_hide_controls"))
        self.autohide_switch.switch.toggled.connect(lambda on: p.set("auto_hide_controls", on))
        self._card(
            "set-auto-hide", "Auto-hide controls in photo viewer",
            "Fade out the toolbars, zoom bar and filmstrip after a few seconds without mouse movement",
            self.autohide_switch,
        )

        self.zoom_hide_switch = SwitchRow(p.get("hide_controls_on_zoom"))
        self.zoom_hide_switch.switch.toggled.connect(lambda on: p.set("hide_controls_on_zoom", on))
        self._card(
            "set-zoom-hide", "Auto-hide controls while zooming",
            "Hide the controls in the photo viewer while a photo is zoomed with the mouse wheel or a double-click; move the mouse to the top or bottom edge to bring them back",
            self.zoom_hide_switch,
        )
        self._section("Gallery", gap=24)
        self.gif_dropdown = Dropdown(GIF_OPTIONS, p.get("gif_autoplay"))
        self.gif_dropdown.value_changed.connect(lambda value: p.set("gif_autoplay", value))
        self._card(
            "gif", "Play animated GIFs",
            "Animate GIF thumbnails in the gallery: never, only the one under the mouse, or every GIF on screen. "
            "Animations pause while the window is in the background",
            self.gif_dropdown,
        )
        self._end_page()

        # Video
        self._begin_page("video")
        self._section("Playback")
        self.seek_dropdown = Dropdown(SEEK_OPTIONS, p.get("video_seek_seconds"))
        self.seek_dropdown.value_changed.connect(lambda value: p.set("video_seek_seconds", value))
        self._card(
            "set-skip", "Skip forward / back",
            "How far the Left / Right arrow keys skip. A click on the left or right edge of a video goes to "
            "the previous or next item",
            self.seek_dropdown,
        )
        self.duration_switch = SwitchRow(p.get("video_duration"))
        self.duration_switch.switch.toggled.connect(lambda on: p.set("video_duration", on))
        self._card(
            "set-duration", "Show duration on video thumbnails", "Show the clip length on video tiles in the gallery",
            self.duration_switch,
        )
        options = hwaccel_options()
        saved = p.get("video_hwaccel")
        self.hwaccel_dropdown = Dropdown(options, saved if any(key == saved for _label, key in options) else hwdecode.AUTO)
        self.hwaccel_dropdown.value_changed.connect(self._on_hwaccel)
        self._card(
            "chip-bolt", "Hardware acceleration",
            "Decode videos on the graphics processor. Automatic lets the system choose; pick a GPU to run "
            "Modern Photos on it",
            self.hwaccel_dropdown,
        )
        self.restart_button = QPushButton("Restart")
        self.restart_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restart_button.clicked.connect(self._restart)
        self.restart_card = self._card(
            "info", "Restart to apply", "The new hardware acceleration setting is used the next time Modern Photos starts",
            self.restart_button,
        )
        self.restart_card.setVisible(False)
        self._end_page()

        # Files: convert whole folders to .npi and back
        self._begin_page("files")
        self.dump_button = QPushButton("Pack folder...")
        self.dump_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dump_button.clicked.connect(self.dump_requested)
        self._card(
            "export", "Pack folder to .npi",
            "Convert the images in a folder (and its subfolders) to .npi files", self.dump_button,
        )
        self.restore_button = QPushButton("Unpack folder...")
        self.restore_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restore_button.clicked.connect(self.restore_requested)
        self._card(
            "import", "Unpack folder from .npi",
            "Turn the .npi files in a folder (and its subfolders) back into regular images", self.restore_button,
        )

        self.convert_button = QPushButton("Choose folder...")
        self.convert_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.convert_button.clicked.connect(self.convert_requested)
        self._card(
            "set-convert", "Reformat",
            "Change the format of every image in a folder: JPG, PNG, WEBP, HEIC and more", self.convert_button,
        )

        self._npi_reverting = False
        self.npi_switch = SwitchRow(shell_registration.is_npi_registered())
        self.npi_switch.switch.toggled.connect(self._toggle_npi_open_with)
        self.npi_card = self._card(
            "box", "Quick open in file manager",
            "Open .npi files in Modern Photos from the file manager. Off: .npi files are not linked to the app",
            self.npi_switch,
        )
        self.npi_card.setVisible(shell_registration.is_supported())
        self._end_page()

        # Storage
        self._begin_page("storage")
        self.clear_button = QPushButton("Clear cache")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.clicked.connect(self._on_clear)
        self.clear_card = self._card(
            "trash", "Clear thumbnail cache", CLEAR_CACHE_TEXT, self.clear_button,
        )

        self._section("Duplicate photos", gap=24)
        self.review_duplicates_button = QPushButton("Review")
        self.review_duplicates_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.review_duplicates_button.setEnabled(False)
        self.review_duplicates_button.clicked.connect(self.review_duplicates_requested)
        self.find_duplicates_button = QPushButton("Find duplicates")
        self.find_duplicates_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.find_duplicates_button.clicked.connect(self.find_duplicates_requested)
        duplicate_buttons = QWidget()
        duplicate_row = QHBoxLayout(duplicate_buttons)
        duplicate_row.setContentsMargins(0, 0, 0, 0)
        duplicate_row.setSpacing(8)
        duplicate_row.addWidget(self.review_duplicates_button)
        duplicate_row.addWidget(self.find_duplicates_button)
        self.duplicates_card = self._card(
            "copy", "Find duplicate photos", DUPLICATES_TEXT, duplicate_buttons,
        )
        self.reset_ignored_button = QPushButton("Reset")
        self.reset_ignored_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_ignored_button.clicked.connect(self.reset_ignored_requested)
        self.ignored_card = self._card(
            "eye", "Ignored duplicates", IGNORED_TEXT, self.reset_ignored_button,
        )
        self.reset_ignored_button.setEnabled(False)

        self._section("Similar photos", gap=24)
        self.review_similar_button = QPushButton("Review")
        self.review_similar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.review_similar_button.setEnabled(False)
        self.review_similar_button.clicked.connect(self.review_similar_requested)
        self.find_similar_button = QPushButton("Find similar")
        self.find_similar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.find_similar_button.clicked.connect(self.find_similar_requested)
        similar_buttons = QWidget()
        similar_row = QHBoxLayout(similar_buttons)
        similar_row.setContentsMargins(0, 0, 0, 0)
        similar_row.setSpacing(8)
        similar_row.addWidget(self.review_similar_button)
        similar_row.addWidget(self.find_similar_button)
        self.similar_card = self._card("search", "Find similar photos", SIMILAR_TEXT, similar_buttons)

        self.similar_library_button = QPushButton("Whole library")
        self.similar_library_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.similar_library_button.clicked.connect(self._use_whole_library)
        self.similar_folder_button = QPushButton("Choose folder...")
        self.similar_folder_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.similar_folder_button.clicked.connect(self._choose_similar_folder)
        scope_buttons = QWidget()
        scope_row = QHBoxLayout(scope_buttons)
        scope_row.setContentsMargins(0, 0, 0, 0)
        scope_row.setSpacing(8)
        scope_row.addWidget(self.similar_library_button)
        scope_row.addWidget(self.similar_folder_button)
        self.similar_scope_card = self._card("folder-search", "Where to look", "The whole library", scope_buttons)

        self.similar_subfolders_switch = SwitchRow(p.get("similar_subfolders"))
        self.similar_subfolders_switch.switch.toggled.connect(self._on_similar_subfolders)
        self.similar_subfolders_card = self._card(
            "folder", "Include subfolders", "Also look in the folders inside the chosen folder",
            self.similar_subfolders_switch,
        )

        self.similar_level = _LevelControl(p.get("similar_level"))
        self.similar_level.slider.valueChanged.connect(self._on_similar_level)
        self._card(
            "filter", "Sensitivity",
            "Strict finds almost identical photos. Loose also finds photos that only resemble each other",
            self.similar_level,
        )

        self.reset_similar_button = QPushButton("Reset")
        self.reset_similar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_similar_button.clicked.connect(self.reset_ignored_similar_requested)
        self.similar_ignored_card = self._card(
            "eye", "Ignored similar photos", SIMILAR_IGNORED_TEXT, self.reset_similar_button,
        )
        self.reset_similar_button.setEnabled(False)
        self._refresh_similar_scope()
        self._end_page()

        # About
        self._begin_page("about")
        self.about = AboutCard()
        self._column.addWidget(self.about)
        self._add_update_cards()
        self.report_bug_button = QPushButton("Report a bug")
        self.report_bug_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.report_bug_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(updater.ISSUES_PAGE)))
        self.report_bug_card = self._card(
            "bug", "Report a bug",
            "Open GitHub Issues in your default browser. Make sure you're on the latest version, as bugs are often already fixed there",
            self.report_bug_button,
        )
        self._add_whats_new()
        self._section("About Modern Photos", gap=16)
        for glyph, title, text in ABOUT_APP:
            self._card(glyph, title, text, None)
        self._section("Third party software", gap=16)
        for name, version, license_name, purpose, site in third_party():
            value = QLabel(license_name)
            value.setObjectName("CardValue")
            card = self._card(None, f"{name} {version}".strip(), purpose, value)
            card.texts.addWidget(LinkLabel(site), 0, Qt.AlignmentFlag.AlignLeft)
        self._section("Licenses", gap=16)
        self._card(
            None, "Each component keeps its own license",
            "The programs above belong to their authors and are used under the licenses named next to them. "
            "Their websites are linked under each entry; the Inter license is also in modernphotos/assets/fonts. "
            "Qt and FFmpeg are used as separate libraries.",
            None,
        )
        self._end_page()

        self._begin_page("faq")
        for question, answer in FAQ:
            card = FaqCard(question, answer)
            card.resizing.connect(self._follow_card)
            self._column.addWidget(card)
        self._end_page()

        self._nav_list.set_current(CATEGORIES[0][0], animate=False)
        p.changed.connect(self._sync_from_prefs)

        # Created last and kept on top, so no card or the category list can cover the snow
        self._winter_overlay = _SettingsOverlay(self)

    # the category list is centred on the sidebar (the tall card on the left of the window), not on this page

    def set_center_reference(self, widget: QWidget) -> None:
        """Centre the category list vertically on `widget` (the main window's sidebar)."""
        if self._center_ref is not None:
            self._center_ref.removeEventFilter(self)
        self._center_ref = widget
        widget.installEventFilter(self)
        self._place_nav()

    def eventFilter(self, watched, event) -> bool:
        if watched is getattr(self, "_center_ref", None) and event.type() in (QEvent.Type.Resize, QEvent.Type.Move):
            self._place_nav()
        elif event.type() == QEvent.Type.Resize and any(watched is page for page in self._pages.values()):
            self._request_layout()  # a card opened or closed: the section changed height
        return False

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        compact = self.width() < NAV_COMPACT_BELOW
        self._nav.setFixedWidth(NAV_COMPACT_WIDTH if compact else NAV_WIDTH)
        self._nav_list.set_compact(compact)
        self._place_nav()
        if hasattr(self, "_winter_overlay"):
            self._winter_overlay.setGeometry(self.rect())
            self._winter_overlay.raise_()
            self._winter_overlay.update()

    def _place_nav(self) -> None:
        height = self._nav_list.sizeHint().height()
        ref = self._center_ref
        if ref is not None and ref.window() is self.window():
            window = self.window()
            centre = ref.mapTo(window, ref.rect().center()).y() - self.mapTo(window, QPoint(0, 0)).y()
        else:
            centre = self.height() // 2
        top = max(12, min(centre - height // 2, self.height() - height - 12))
        self._nav_layout.setContentsMargins(12, top, 12, 12)
        self._centre = centre
        self._request_layout()

    # categories: one long column, the list on the left is its index

    def category_keys(self) -> list[str]:
        return [key for key, _label, _glyph in CATEGORIES]

    def current_category(self) -> str:
        if self._tabbed is not None:
            return self._tabbed.current()
        return self._nav_list.current or CATEGORIES[0][0]

    def show_category(self, key: str) -> None:
        """Glide the column so that category's section sits on the middle line."""
        if key not in self._pages:
            return
        if self._tabbed is not None:
            self._tabbed.show_category(key)
            return
        self._nav_list.set_current(key)
        self._navigating = True
        self._scroll.scroll_to(self._section_target(key))

    def _edge_gap(self) -> int:
        """Room kept under the top dimming for a section that is too tall to centre."""
        return min(self._scroll.fade_height(), self._scroll.viewport().height() // 5)

    def _is_tall(self, widget: QWidget) -> bool:
        return widget.height() > self._scroll.viewport().height() - 2 * self._edge_gap()

    def _section_target(self, key: str) -> int:
        """Scroll value that puts the section on the middle line (a tall one starts under the dimming)."""
        widget = self._pages[key]
        if self._is_tall(widget):
            return widget.y() - self._edge_gap()
        return round(widget.y() + widget.height() / 2 - self._centre)

    def _request_layout(self, *_args) -> None:
        if not self._layout_pending:
            self._layout_pending = True
            QTimer.singleShot(0, self._layout_sections)

    def _layout_sections(self) -> None:
        """Empty room above the first and below the last section, just enough for each to reach the middle line."""
        self._layout_pending = False
        if self._tabbed is not None or not self._pages or self._scroll.viewport().height() <= 0:
            return
        self._body_layout.activate()
        height = self._scroll.viewport().height()
        gap = self._edge_gap()
        sections = list(self._pages.values())
        first, last = sections[0], sections[-1]
        top = gap if self._is_tall(first) else max(0, round(self._centre - first.height() / 2))
        if self._is_tall(last):
            bottom = max(0, height - gap - last.height())
        else:
            bottom = max(0, round(height - self._centre - last.height() / 2))
        bottom = max(bottom, self._scroll.fade_height())  # the end of the last section can leave the bottom dimming
        self._body_layout.setContentsMargins(32, top, 32, bottom)
        self._body_layout.activate()  # the sections moved: read their new positions
        if hasattr(self, "_winter_overlay"):
            self._winter_overlay.update()
        self._on_scrolled(self._scroll.verticalScrollBar().value())

    def _follow_card(self) -> None:
        """Resize the column now, not on the next event-loop turn.

        Otherwise a frame is painted with the card at its new height inside a column still at the old one;
        the layout shares out the difference, and the cards on the page jump up and down on every step."""
        card = self.sender()
        if self._tabbed is not None:  # the tabbed view's scroll area sizes its own column
            self._tabbed.settle(card)
            return
        body = self._scroll.widget()
        widget = card
        while widget is not None and widget is not body:  # drop the cached sizes from the card up to the column
            widget.updateGeometry()
            widget = widget.parentWidget()
            if widget is not None and widget.layout() is not None:
                widget.layout().invalidate()
        self._fit_body()
        self._layout_sections()  # the room below the last section depends on that section's height
        self._fit_body()

    def _fit_body(self) -> None:
        """Give the scrolling column the height its content asks for (the scroll area would do it one turn later)."""
        body = self._scroll.widget()
        self._body_layout.invalidate()
        viewport = self._scroll.viewport()
        width = viewport.width()
        wanted = self._body_layout.totalHeightForWidth(width) if self._body_layout.hasHeightForWidth() else -1
        if wanted < 0:
            wanted = self._body_layout.totalSizeHint().height()
        body.resize(width, max(viewport.height(), wanted))
        self._body_layout.activate()

    def _on_user_scrolled(self) -> None:
        self._navigating = False

    def _on_scrolled(self, value: int) -> None:
        if hasattr(self, "_winter_overlay"):
            self._winter_overlay.update()
        """Highlight the category that is on the middle line."""
        if self._tabbed is not None or self._navigating or not self._pages:
            return
        line = value + self._centre
        best, best_distance = None, None
        for key, widget in self._pages.items():
            top, bottom = widget.y(), widget.y() + widget.height()
            distance = 0 if top <= line < bottom else min(abs(line - top), abs(line - bottom))
            if best_distance is None or distance < best_distance:
                best, best_distance = key, distance
        if best is not None and best != self._nav_list.current:
            self._nav_list.set_current(best)

    def still_rect(self) -> QRect:
        """The part of the page that must not slide with it in the page transition."""
        steady = skins.current().steady_settings_nav and self._tabbed is None
        return self._nav.geometry() if steady else QRect()

    def prepare_for_display(self) -> None:
        """Bring a page that was never shown to its final layout (PageTransition calls this before it grabs the page).

        The first grab flushes the pending resize / polish events of the hidden page; then the sections are laid out
        again until nothing moves, so the picture matches what the shown page settles into."""
        if self._tabbed is not None:
            self._tabbed.widget.setGeometry(self.rect())
            self._tabbed.settle()
            if self._tabbed.widget.layout() is not None:
                self._tabbed.widget.layout().activate()
        self.grab(QRect(0, 0, 1, 1))
        last = None
        for _ in range(4):
            for widget in self.findChildren(QWidget):
                widget.ensurePolished()
            self._place_nav()
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            self._layout_sections()
            margins = self._body_layout.contentsMargins()
            state = (margins.top(), margins.bottom(), self._centre, tuple(page.height() for page in self._pages.values()))
            if state == last:
                break
            last = state

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._place_nav()
        # lay the sections out right now, not on the next event-loop turn: otherwise the first frame is painted
        # with the initial 0 top margin and the content jumps down a few ms later
        self._layout_sections()
        if self._tabbed is not None:
            self._tabbed.widget.setGeometry(self.rect())
            self._tabbed.settle()
            if self._tabbed.widget.layout() is not None:
                self._tabbed.widget.layout().activate()
        self.apply_skin()

    def apply_skin(self) -> None:
        self.accent_card.sync()
        self.window_background_card.sync()
        locked = skins.current().fixed_theme
        self.theme_dropdown.set_value(locked or prefs().get("theme"))
        self.theme_dropdown.setEnabled(not locked)
        self._theme_card.description_label.setText(
            f"The {skins.current().label} skin has its own theme" if locked else self._theme_description)
        spacing = 14 if skins.current().id == "winter" else 2
        for widget in self._pages.values():
            for inner in widget.findChildren(QWidget, "SettingsBody"):
                lay = inner.layout()
                if isinstance(lay, QVBoxLayout):
                    lay.setSpacing(spacing)
        if hasattr(self, "_winter_overlay"):
            self._winter_overlay.setGeometry(self.rect())
            self._winter_overlay.raise_()
            self._winter_overlay.update()
        self._nav_list.update()
        self._apply_view()

    def _apply_view(self) -> None:
        """Switch between the category list with its long column and the skin's tabs."""
        tabbed = skins.current().tabbed_settings
        if tabbed and self._tabbed is None:
            start = self.current_category()
            for section in self._pages.values():
                self._body_layout.removeWidget(section)
            self._nav.hide()
            self._scroll.hide()
            categories = [(key, label) for key, label, _glyph in CATEGORIES]
            self._tabbed = TabbedSettings(self, categories, self._pages)
            self._tabbed.show_category(start)
        elif not tabbed and self._tabbed is not None:
            key = self._tabbed.current()
            self._tabbed.remove()
            self._tabbed = None
            for section in self._pages.values():
                self._body_layout.addWidget(section)
                section.show()  # the tabs hid all but the current one
            self._nav.show()
            self._scroll.show()
            self._nav_list.set_current(key, animate=False)
            self._request_layout()
        elif self._tabbed is not None:
            self._tabbed.restyle()

    def _begin_page(self, key: str) -> None:
        """Start a category: a title, then its cards, as one section of the long column."""
        label = next(text for k, text, _glyph in CATEGORIES if k == key)
        self._section_key = key
        self._section_widget = QWidget()
        self._section_widget.setObjectName("SettingsBody")
        self._column = QVBoxLayout(self._section_widget)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._column.setSpacing(2)
        title = QLabel(label)
        title.setObjectName("SettingsPageTitle")
        if key == "personalization":
            self._personalization_title = title
        self._column.addWidget(title)
        self._column.addSpacing(10)

    def _end_page(self) -> None:
        holder = self._centered(self._section_widget, (0, 0, 0, 0))
        holder.installEventFilter(self)
        self._body_layout.addWidget(holder)
        self._pages[self._section_key] = holder

    @staticmethod
    def _centered(inner: QWidget, margins: tuple[int, int, int, int]) -> QWidget:
        holder = QWidget()
        holder.setObjectName("SettingsBody")
        row = QHBoxLayout(holder)
        row.setContentsMargins(*margins)
        inner.setMaximumWidth(COLUMN_MAX_WIDTH)
        inner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        row.addStretch(1)
        row.addWidget(inner, 1000)
        row.addStretch(1)
        return holder

    def _section(self, text: str, gap: int = 0) -> None:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        if gap:
            self._column.addSpacing(gap)
        self._column.addWidget(label)
        self._column.addSpacing(6)

    def _card(self, glyph: str, title: str, description: str, control: QWidget) -> SettingCard:
        card = SettingCard(glyph, title, description, control)
        self._column.addWidget(card)
        return card

    def _add_update_cards(self) -> None:
        self.auto_update_switch = SwitchRow(prefs().get("update_auto_check"))
        self.auto_update_switch.switch.toggled.connect(lambda on: prefs().set("update_auto_check", on))
        self._card(
            "cloud-download", "Check for updates automatically",
            "Once a day when the app starts. Nothing is installed without asking you", self.auto_update_switch,
        )

    def _add_whats_new(self) -> None:
        """A fold-out card with the notes of the running version only, read from updates.txt."""
        version = updater.base_version(__version__)  # without "-extended", "(Source only)", ...
        notes = release_notes(version)
        if not notes:
            return
        card = NotesCard(f"What's new in {updater.display_version(__version__)}", NotesBody(notes))
        card.resizing.connect(self._follow_card)
        self._column.addWidget(card)

    def _refresh_open_with(self) -> None:
        registered = shell_registration.is_registered()
        self.open_with_button.setText("Remove" if registered else "Add")
        self.open_with_card.description_label.setText(
            "Modern Photos is listed in Open with for photos and videos"
            if registered
            else "Show Modern Photos in the Open with list of Explorer for photos and videos"
        )

    def _toggle_open_with(self) -> None:
        try:
            if shell_registration.is_registered():
                shell_registration.unregister()
            else:
                shell_registration.register()
        except shell_registration.RegistrationError as error:
            warn(self.window(), "Open with", str(error))
        self._refresh_open_with()

    def _toggle_npi_open_with(self, on: bool) -> None:
        if self._npi_reverting:
            return
        try:
            shell_registration.set_npi_registered(on)
        except shell_registration.RegistrationError as error:
            warn(self.window(), "Open with", str(error))
            self._npi_reverting = True
            self.npi_switch.switch.setChecked(not on)
            self._npi_reverting = False

    def _on_hwaccel(self, value: str) -> None:
        prefs().set("video_hwaccel", value)
        hwdecode.apply_selection(value)  # the Windows GPU entry is written now; the decoder is read at start
        self._update_restart_notice()

    def _update_restart_notice(self) -> None:
        self.restart_card.setVisible(self.hwaccel_dropdown.value() != hwdecode.started_with())

    def _restart(self) -> None:
        hwdecode.restore_environment()  # otherwise the new process keeps the old decoder
        if getattr(sys, "frozen", False):
            os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # start as a fresh instance, not a child
        # Without file arguments: those would be handed over to this (closing) instance
        opened = set(sys.argv[1:])
        arguments = [a for a in hwdecode.restart_arguments() if not (a in opened and os.path.isfile(a))]
        if QProcess.startDetached(sys.executable, arguments):
            QApplication.quit()

    def set_cache_usage(self, count: int, size: int) -> None:
        """Show how much the thumbnail cache holds, right in the Clear card's description."""
        if count <= 0:
            usage = "No thumbnails are saved right now."
        else:
            noun = "thumbnail" if count == 1 else "thumbnails"
            usage = f"Saved thumbnails take {human_size(size)} ({count:,} {noun})."
        self.clear_card.description_label.setText(f"{usage} {CLEAR_CACHE_TEXT}")

    def set_duplicate_summary(self, groups: int, freeable: int, scanned: bool) -> None:
        """Say what the last scan found, in the card's description; Review is only enabled with something to review."""
        if groups:
            noun = "group" if groups == 1 else "groups"
            text = f"{groups} {noun} of identical photos. Removing the copies frees {human_size(freeable)}."
        elif scanned:
            text = "No identical photos were found."
        else:
            text = DUPLICATES_TEXT
        self.duplicates_card.description_label.setText(text)
        self.review_duplicates_button.setEnabled(groups > 0)

    def set_duplicate_progress(self, text: str | None) -> None:
        """While scanning: a progress line in the description and the button locked; None when finished."""
        busy = text is not None
        self.find_duplicates_button.setEnabled(not busy)
        self.find_duplicates_button.setText("Scanning..." if busy else "Find duplicates")
        if busy:
            self.duplicates_card.description_label.setText(text)

    def set_ignored_count(self, count: int) -> None:
        if count:
            noun = "entry" if count == 1 else "entries"
            self.ignored_card.description_label.setText(
                f"{count} {noun} marked as not a duplicate. Reset to let them be found again."
            )
        else:
            self.ignored_card.description_label.setText(IGNORED_TEXT)
        self.reset_ignored_button.setEnabled(count > 0)

    def _refresh_similar_scope(self) -> None:
        folder = prefs().get("similar_folder")
        self.similar_scope_card.description_label.setText(
            folder or "The whole library. Choose a folder to look only in that folder"
        )
        self.similar_library_button.setEnabled(bool(folder))
        self.similar_subfolders_card.setEnabled(bool(folder))

    def _choose_similar_folder(self) -> None:
        store = prefs()
        start = store.get("similar_folder") or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self.window(), "Choose a folder to look in", start)
        if not chosen:
            return
        store.set("similar_folder", str(Path(chosen)))
        self._refresh_similar_scope()
        self.similar_scope_changed.emit()

    def _use_whole_library(self) -> None:
        store = prefs()
        if not store.get("similar_folder"):
            return
        store.set("similar_folder", "")
        self._refresh_similar_scope()
        self.similar_scope_changed.emit()

    def _on_similar_subfolders(self, on: bool) -> None:
        prefs().set("similar_subfolders", bool(on))
        self.similar_scope_changed.emit()

    def _on_similar_level(self, value: int) -> None:
        prefs().set("similar_level", int(value))
        self.similar_level_changed.emit()

    def set_similar_summary(self, groups: int, scanned: bool) -> None:
        """Say what the last scan found, in the card's description; Review is only enabled with something to review."""
        if groups:
            noun = "group" if groups == 1 else "groups"
            text = f"{groups} {noun} of similar photos. Nothing is removed until you tick the photos."
        elif scanned:
            text = "No similar photos were found. A looser sensitivity may find more."
        else:
            text = SIMILAR_TEXT
        self.similar_card.description_label.setText(text)
        self.review_similar_button.setEnabled(groups > 0)

    def set_similar_progress(self, text: str | None) -> None:
        """While scanning: a progress line in the description, and the scope controls locked; None when finished."""
        busy = text is not None
        self.find_similar_button.setEnabled(not busy)
        self.find_similar_button.setText("Scanning..." if busy else "Find similar")
        self.similar_folder_button.setEnabled(not busy)
        self.similar_library_button.setEnabled(not busy and bool(prefs().get("similar_folder")))
        self.similar_subfolders_switch.setEnabled(not busy)
        if busy:
            self.similar_card.description_label.setText(text)

    def set_similar_ignored_count(self, count: int) -> None:
        if count:
            noun = "entry" if count == 1 else "entries"
            self.similar_ignored_card.description_label.setText(
                f"{count} {noun} marked as not similar. Reset to let them be found again."
            )
        else:
            self.similar_ignored_card.description_label.setText(SIMILAR_IGNORED_TEXT)
        self.reset_similar_button.setEnabled(count > 0)

    def set_hidden_folders(self, folders: list[Path]) -> None:
        """Update the Hidden folders card (and open dialog, if any) in Settings > General."""
        self._hidden_folders = list(folders)
        count = len(self._hidden_folders)
        if count == 0:
            self.hidden_folders_card.description_label.setText("No hidden folders")
            self.hidden_folders_button.setEnabled(False)
        else:
            noun = "folder is" if count == 1 else "folders are"
            self.hidden_folders_card.description_label.setText(f"{count} {noun} hidden from the gallery")
            self.hidden_folders_button.setEnabled(True)
        if self._hidden_dialog is not None:
            self._hidden_dialog.set_folders(self._hidden_folders)

    def open_hidden_folders_dialog(self) -> None:
        dialog = HiddenFoldersDialog(self._hidden_folders, self.window())
        dialog.restore_requested.connect(self.restore_folder_requested)
        self._hidden_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._hidden_dialog = None
            dialog.deleteLater()

    def _on_clear(self) -> None:
        self.clear_cache_requested.emit()
        self.clear_button.setText("Cleared")
        self.clear_button.setEnabled(False)
        QTimer.singleShot(1800, self._reset_clear_button)

    def _reset_clear_button(self) -> None:
        self.clear_button.setText("Clear cache")
        self.clear_button.setEnabled(True)

    def _sync_from_prefs(self, key: str) -> None:
        """Keep the controls right if a preference changes from somewhere else."""
        p = prefs()
        if key == "skin":
            self.skin_dropdown.set_value(p.get("skin"))
        elif key == "theme":
            self.theme_dropdown.set_value(skins.current().fixed_theme or p.get("theme"))
        elif key in accent.WATCHED_KEYS or key == "cyber_accent":
            self.accent_card.sync()
        elif key.startswith("sidebar_bg_"):
            self.background_card.sync()
        elif key.startswith(("window_bg_", "window_mica_", "window_acrylic_")):
            self.window_background_card.sync()
        elif key == "mouse_wheel":
            self.wheel_dropdown.set_value(p.get("mouse_wheel"))
        elif key == "zoom_preference":
            self.zoom_dropdown.set_value(p.get("zoom_preference"))
        elif key == "photo_quality":
            self.quality_dropdown.set_value(p.get("photo_quality"))
        elif key == "video_seek_seconds":
            self.seek_dropdown.set_value(p.get("video_seek_seconds"))
        elif key == "video_hwaccel":
            self.hwaccel_dropdown.set_value(p.get("video_hwaccel"))
            self._update_restart_notice()
        else:
            switches = {
                "tile_attributes": self.tile_switch,
                "video_duration": self.duration_switch,
                "location_features": self.location_switch,
                "confirm_delete": self.confirm_switch,
                "auto_hide_controls": self.autohide_switch,
                "hide_controls_on_zoom": self.zoom_hide_switch,
            }
            row = switches.get(key)
            if row is not None and row.switch.isChecked() != p.get(key):
                row.switch.setChecked(p.get(key))