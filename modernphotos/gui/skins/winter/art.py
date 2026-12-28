"""Artwork of the Winter skin: the SVG drawings of the design, and a few things painted directly."""
from __future__ import annotations

import math
import re
from random import Random

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtSvg import QSvgRenderer

CANDY_RED = QColor("#c62f3c")
CANDY_WHITE = QColor("#ffffff")
PINE_GREEN = QColor("#1f6b4a")
SWITCH_GREEN = QColor("#1e6b3a")
LIGHT_COLORS = (QColor("#e0444f"), QColor("#f2c14e"), QColor("#4f9be8"), QColor("#3fae78"))

# --- SVG drawings (same shapes as the design) ----------------------------------------
BACK_HILL = """<path d="M0 190 Q55 150 110 185 T206 170 V300 H0Z" fill="{hill2}"></path>"""
TREES = """<g fill="{pine}"><path d="M34 90 L52 122 H43 L60 150 H49 L68 186 H0 L19 150 H8 L25 122 H16Z"></path><path d="M172 118 L186 142 H179 L193 165 H184 L199 192 H145 L160 165 H151 L165 142 H158Z"></path></g>
<g fill="{snow}"><path d="M34 90 L45 110 L38 107 L34 113 L29 106 L23 110Z"></path><path d="M172 118 L181 133 L175 131 L172 136 L168 131 L163 133Z"></path></g>"""
HILL = """<path d="M0 228 Q50 196 112 222 T206 212 V300 H0Z" fill="{hill}"></path>"""
ACTORS = """<g>
<path d="M82 173 C70 160 66 150 68 138 M70 154 L58 147 M68 145 L76 137 M122 173 C134 160 138 150 136 138 M134 154 L146 147 M136 145 L128 137" fill="none" stroke="#9a6a3f" stroke-width="5" stroke-linecap="round"></path>
<ellipse cx="73" cy="188" rx="14" ry="7" transform="rotate(25 73 188)" fill="#a8713f"></ellipse>
<ellipse cx="131" cy="188" rx="14" ry="7" transform="rotate(-25 131 188)" fill="#a8713f"></ellipse>
<ellipse cx="102" cy="196" rx="28" ry="31" fill="#b9804a"></ellipse>
<ellipse cx="102" cy="211" rx="19" ry="14" fill="#e9cca5"></ellipse>
<ellipse cx="102" cy="207" rx="8" ry="6" fill="#4a2f22"></ellipse>
<circle cx="91" cy="192" r="4" fill="#24170f"></circle><circle cx="113" cy="192" r="4" fill="#24170f"></circle>
<circle cx="92.5" cy="190.5" r="1.3" fill="#fff"></circle><circle cx="114.5" cy="190.5" r="1.3" fill="#fff"></circle>
<path d="M78 222 Q102 236 126 222 L128 232 Q102 248 76 232Z" fill="#c62f3c"></path>
<path d="M112 236 L124 233 L130 260 L118 262Z" fill="#c62f3c"></path>
<path d="M116 246 L127 243 M118 254 L129 251" stroke="#fff" stroke-width="3"></path>
</g>
<g><rect x="30" y="248" width="30" height="24" rx="3" fill="#1f6b4a"></rect><rect x="42" y="248" width="6" height="24" fill="#f2c14e"></rect><path d="M45 248 C32 236 38 232 45 248 C52 232 58 236 45 248" fill="none" stroke="#f2c14e" stroke-width="3"></path></g>
<g transform="translate(6 236) scale(0.633)"><rect x="4" y="24" width="52" height="38" rx="3" fill="#c62f3c"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#e0444f"></rect><rect x="25" y="16" width="10" height="46" fill="#ffd978"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#ffd978" stroke-width="5" stroke-linejoin="round"></path></g>
<g transform="translate(146 228) scale(0.833)"><rect x="4" y="24" width="52" height="38" rx="3" fill="#1f6b4a"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#2f8a61"></rect><rect x="25" y="16" width="10" height="46" fill="#fff"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#fff" stroke-width="5" stroke-linejoin="round"></path></g>
<g transform="translate(134 252) scale(0.500)"><rect x="4" y="24" width="52" height="38" rx="3" fill="#e0a82e"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#f2c14e"></rect><rect x="25" y="16" width="10" height="46" fill="#b32633"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#b32633" stroke-width="5" stroke-linejoin="round"></path></g>
<g transform="translate(180 246) scale(0.433)"><rect x="4" y="24" width="52" height="38" rx="3" fill="#2f6fb8"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#4389d6"></rect><rect x="25" y="16" width="10" height="46" fill="#ff8b93"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#ff8b93" stroke-width="5" stroke-linejoin="round"></path></g>"""
GINGERBREAD = """<g fill="#b8733a" stroke="#8a4f22" stroke-width="2.5" stroke-linejoin="round"><path d="M40 4 C55 4 62 17 56 29 C54 33 54 35 60 36 L71 37 C80 39 79 53 69 53 L57 52 L58 62 L70 79 C76 89 63 98 55 89 L40 72 L25 89 C17 98 4 89 10 79 L22 62 L23 52 L11 53 C1 53 0 39 9 37 L20 36 C26 35 26 33 24 29 C18 17 25 4 40 4Z"/></g>
<circle cx="33" cy="18" r="3" fill="#3a1f10"/><circle cx="47" cy="18" r="3" fill="#3a1f10"/><path d="M32 26 Q40 33 48 26" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M28 38 L40 43 L28 49Z M52 38 L40 43 L52 49Z" fill="#c62f3c"/><circle cx="40" cy="43" r="3.5" fill="#e0444f"/>
<circle cx="40" cy="55" r="3.5" fill="#1f6b4a"/><circle cx="40" cy="66" r="3.5" fill="#c62f3c"/><path d="M8 42 l4 5 l-4 4 M72 42 l-4 5 l4 4 M14 81 l5 1 l2 6 M66 81 l-5 1 l-2 6" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>"""
FRONT_DRIFT = """<path d="M0 270 Q60 252 120 268 T206 262 V300 H0Z" fill="{snow}"></path>"""
PEEKING_REINDEER = """<path d="M34 32 C22 24 18 16 20 6 M22 19 L11 14 M70 32 C82 24 86 16 84 6 M82 19 L93 14" fill="none" stroke="#9a6a3f" stroke-width="5" stroke-linecap="round"></path>
<ellipse cx="24" cy="42" rx="13" ry="6" transform="rotate(22 24 42)" fill="#a8713f"></ellipse><ellipse cx="80" cy="42" rx="13" ry="6" transform="rotate(-22 80 42)" fill="#a8713f"></ellipse>
<path d="M26 66 C24 36 36 26 52 26 C68 26 80 36 78 66Z" fill="#b9804a"></path>
<ellipse cx="52" cy="60" rx="17" ry="11" fill="#e9cca5"></ellipse><ellipse cx="52" cy="56" rx="7" ry="5" fill="#4a2f22"></ellipse>
<circle cx="41" cy="45" r="3.500" fill="#24170f"></circle><circle cx="63" cy="45" r="3.500" fill="#24170f"></circle>
<ellipse cx="33" cy="65" rx="9" ry="6" fill="#8d5c33"></ellipse><ellipse cx="71" cy="65" rx="9" ry="6" fill="#8d5c33"></ellipse>"""
SLEIGH = """<path d="M66 46 Q120 60 164 42 Q200 58 250 42" stroke="#f2c14e" stroke-width="1.8" fill="none"></path><g><circle cx="22" cy="38" r="17" fill="#1f6b4a"></circle><path d="M14 23 L22 15 L30 23Z" fill="#2f8a61"></path><path d="M34 54 C32 30 66 28 66 54Z" fill="#c62f3c"></path><circle cx="51" cy="26" r="10" fill="#f1c7a3"></circle><path d="M41 28 C40 46 62 46 61 28 C55 34 47 34 41 28Z" fill="#fff"></path><path d="M40 21 C42 6 54 6 62 20Z" fill="#c62f3c"></path><path d="M41 21 H62" stroke="#fff" stroke-width="5" stroke-linecap="round"></path><path d="M41 20 C36 12 34 14 32 18" stroke="#c62f3c" stroke-width="5" fill="none"></path><circle cx="31" cy="19" r="4" fill="#fff"></circle><circle cx="55" cy="24" r="1.5" fill="#24170f"></circle><path d="M6 44 C8 68 30 66 58 64 C76 62 84 56 84 42 C76 52 68 50 62 46 C50 56 26 56 6 44Z" fill="#b32633"></path><path d="M10 72 H74 C90 72 94 58 84 58 M24 64 V72 M58 64 V72" stroke="#f2c14e" stroke-width="3.5" fill="none" stroke-linecap="round"></path></g><g transform="translate(122 0)"><path d="M14 46 L2 62 M24 52 L18 70 M42 52 L58 66 M50 46 L68 56" stroke="#8d5c33" stroke-width="4" stroke-linecap="round" fill="none"></path><path d="M10 40 L3 35" stroke="#e9cca5" stroke-width="5" stroke-linecap="round"></path><ellipse cx="31" cy="44" rx="23" ry="12" fill="#b9804a"></ellipse><path d="M42 40 L54 20 L65 26 L53 48Z" fill="#b9804a"></path><path d="M57 18 C54 8 57 4 55 1 M55 9 L49 4 M62 18 C66 10 72 9 73 3 M68 11 L74 11" stroke="#9a6a3f" stroke-width="2.5" fill="none" stroke-linecap="round"></path><ellipse cx="63" cy="25" rx="11" ry="7" transform="rotate(18 63 25)" fill="#b9804a"></ellipse><ellipse cx="54" cy="20" rx="6" ry="3" transform="rotate(30 54 20)" fill="#a8713f"></ellipse><circle cx="73" cy="28" r="3" fill="#4a2f22"></circle><circle cx="63" cy="23" r="1.8" fill="#24170f"></circle><path d="M45 34 L57 44" stroke="#c62f3c" stroke-width="4"></path><circle cx="52" cy="44" r="3" fill="#f2c14e"></circle></g><g transform="translate(208 -2)"><path d="M14 46 L2 62 M24 52 L18 70 M42 52 L58 66 M50 46 L68 56" stroke="#8d5c33" stroke-width="4" stroke-linecap="round" fill="none"></path><path d="M10 40 L3 35" stroke="#e9cca5" stroke-width="5" stroke-linecap="round"></path><ellipse cx="31" cy="44" rx="23" ry="12" fill="#b9804a"></ellipse><path d="M42 40 L54 20 L65 26 L53 48Z" fill="#b9804a"></path><path d="M57 18 C54 8 57 4 55 1 M55 9 L49 4 M62 18 C66 10 72 9 73 3 M68 11 L74 11" stroke="#9a6a3f" stroke-width="2.5" fill="none" stroke-linecap="round"></path><ellipse cx="63" cy="25" rx="11" ry="7" transform="rotate(18 63 25)" fill="#b9804a"></ellipse><ellipse cx="54" cy="20" rx="6" ry="3" transform="rotate(30 54 20)" fill="#a8713f"></ellipse><circle cx="73" cy="28" r="3" fill="#4a2f22"></circle><circle cx="63" cy="23" r="1.8" fill="#24170f"></circle><path d="M45 34 L57 44" stroke="#c62f3c" stroke-width="4"></path><circle cx="52" cy="44" r="3" fill="#f2c14e"></circle></g>"""
PEPPERMINT = """<path d="M9 12 L0 4 V20Z M31 12 L40 4 V20Z" fill="#e0444f"></path><circle cx="20" cy="12" r="11" fill="#fff" stroke="#c62f3c"></circle><path d="M20 12 L20 1 A11 11 0 0 1 28 4.500Z M20 12 L31 12 A11 11 0 0 1 27.500 20Z M20 12 L20 23 A11 11 0 0 1 12 19.500Z M20 12 L9 12 A11 11 0 0 1 12.500 4Z" fill="#c62f3c"></path>"""
CANDY_CANE = """<path d="M20 90 V30 C20 4 54 4 54 30 V38" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"></path><path d="M20 90 V30 C20 4 54 4 54 30 V38" fill="none" stroke="#c62f3c" stroke-width="12" stroke-dasharray="9 11"></path>"""
GIFTS = {
    "gr": '<rect x="4" y="24" width="52" height="38" rx="3" fill="#c62f3c"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#e0444f"></rect><rect x="25" y="16" width="10" height="46" fill="#ffd978"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#ffd978" stroke-width="5" stroke-linejoin="round"></path>',
    "gg": '<rect x="4" y="24" width="52" height="38" rx="3" fill="#1f6b4a"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#2f8a61"></rect><rect x="25" y="16" width="10" height="46" fill="#fff"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#fff" stroke-width="5" stroke-linejoin="round"></path>',
    "gb": '<rect x="4" y="24" width="52" height="38" rx="3" fill="#2f6fb8"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#4389d6"></rect><rect x="25" y="16" width="10" height="46" fill="#ff8b93"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#ff8b93" stroke-width="5" stroke-linejoin="round"></path>',
    "gy": '<rect x="4" y="24" width="52" height="38" rx="3" fill="#e0a82e"></rect><rect x="1" y="16" width="58" height="12" rx="3" fill="#f2c14e"></rect><rect x="25" y="16" width="10" height="46" fill="#b32633"></rect><path d="M30 16 C14 -2 6 10 30 16 C54 10 46 -2 30 16" fill="none" stroke="#b32633" stroke-width="5" stroke-linejoin="round"></path>',
}

# name: (path data, width, height) of the snow shapes, stretched to whatever they cover
SNOW_SHAPES = {
    "title": ('M4 13 C6 3 20 3 40 3 C90 0 140 5 176 3 C190 3 196 7 197 13 C185 8 176 9 168 9 C162 9 163 16 157 16 C151 16 153 8 142 8 C110 7 90 10 66 8 C58 8 60 17 53 17 C46 17 49 8 38 8 C24 8 14 8 4 13Z', 200, 18),
    "search": ('M4 12 C8 3 30 4 60 3 C100 1 150 5 180 3 C190 3 196 7 197 13 C180 7 160 9 140 8 C132 8 134 15 127 15 C120 15 123 8 112 8 C80 9 40 7 4 12Z', 200, 18),
    "toolbar": ('M5 13 C8 3 30 4 70 3 C140 0 240 6 320 3 C370 2 395 4 397 13 C380 7 366 9 352 9 C345 9 347 16 340 16 C333 16 336 8 322 8 C260 6 220 11 160 8 C148 8 151 17 143 17 C135 17 139 8 124 8 C90 7 50 11 30 8 C18 7 12 9 5 13Z', 400, 18),
    "window": ('M8 13 C10 3 40 4 80 3 C120 1 170 2 192 12 C170 7 150 9 120 8 C112 8 114 16 105 16 C96 16 100 8 86 8 C60 7 30 9 8 13Z', 200, 18),
    "card1": ('M6 16 C6 7 16 4 34 5 C120 1 200 9 300 5 C420 0 520 9 620 4 C690 2 734 5 735 17 C724 16 722 11 708 11 C700 11 702 20 694 20 C686 20 690 10 676 10 C610 8 560 13 500 10 C488 10 492 18 483 18 C474 18 479 10 464 10 C380 8 300 13 220 10 C206 10 211 21 201 21 C191 21 197 10 180 10 C130 9 80 13 40 10 C22 9 16 15 6 16Z', 740, 22),
    "card2": ('M6 17 C7 6 24 4 60 5 C160 9 240 1 360 5 C480 9 580 1 660 5 C710 4 734 6 735 16 C715 9 680 11 640 10 C627 10 632 19 622 19 C612 19 618 10 602 10 C520 12 440 8 370 10 C357 10 361 20 352 20 C343 20 348 10 332 10 C260 9 180 12 110 10 C98 10 101 17 93 17 C85 17 89 10 76 10 C50 9 24 10 6 17Z', 740, 22),
    "sidebar": ('M3 22 C3 9 12 3 26 4 C48 -1 70 6 100 3 C132 -1 160 7 184 3 C198 3 206 11 205 23 C200 25 197 18 190 15 C182 12 178 16 170 15 C164 14 163 26 157 26 C151 26 153 14 143 13 C128 11 120 17 104 14 C92 12 88 14 80 15 C73 16 75 31 68 31 C61 31 65 15 54 14 C42 13 36 18 26 15 C14 13 12 22 3 22Z', 208, 34),
    "drift": ('M0 46 C40 18 110 16 190 30 C290 46 360 14 480 24 C600 36 680 44 780 28 C880 10 970 14 1048 30 V46Z', 1048, 46),
}

_renderers: dict[str, QSvgRenderer] = {}
_paths: dict[str, QPainterPath] = {}


def paint_svg(painter: QPainter, body: str, view_width: float, view_height: float, target: QRectF, angle: float = 0.0) -> None:
    """Draw an SVG fragment into `target`, optionally turned around its centre."""
    source = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{view_width}" height="{view_height}" '
        f'viewBox="0 0 {view_width} {view_height}">{body}</svg>'
    )
    renderer = _renderers.get(source)
    if renderer is None:
        renderer = _renderers[source] = QSvgRenderer(QByteArray(source.encode()))
        renderer.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
    painter.save()
    if angle:
        painter.translate(target.center())
        painter.rotate(angle)
        painter.translate(-target.center())
    renderer.render(painter, target)
    painter.restore()


def paint_gift(painter: QPainter, kind: str, x: float, y: float, width: float, angle: float = 0.0) -> None:
    paint_svg(painter, GIFTS[kind], 60, 64, QRectF(x, y, width, width * 64 / 60), angle)


def paint_gift_pile(painter: QPainter, left: float, bottom: float, pile, scale: float = 1.0) -> None:
    """`pile` is (kind, x, height above the bottom, width, angle) for each present, back to front."""
    for kind, x, lift, width, angle in pile:
        paint_gift(painter, kind, left + x * scale, bottom - lift * scale, width * scale, angle)


def paint_sleigh(painter: QPainter, target: QRectF) -> None:
    paint_svg(painter, f'<g transform="translate(0 5)">{SLEIGH}</g>', 300, 88, target, -3.0)


def paint_peeking_reindeer(painter: QPainter, x: float, y: float) -> None:
    paint_svg(painter, PEEKING_REINDEER, 104, 78, QRectF(x, y, 104, 78))


def paint_peppermint_candy(painter: QPainter, x: float, y: float, width: float, angle: float) -> None:
    paint_svg(painter, PEPPERMINT, 40, 24, QRectF(x, y, width, width * 0.6), angle)


def paint_candy_cane(painter: QPainter, x: float, y: float, width: float, angle: float) -> None:
    paint_svg(painter, CANDY_CANE, 64, 96, QRectF(x, y, width, width * 1.5), angle)


def _snow_path(name: str) -> QPainterPath:
    """The path data of a snow shape as a QPainterPath (absolute M, L, H, V, C and Z only)."""
    if name in _paths:
        return _paths[name]
    path = QPainterPath()
    for command, arguments in re.findall(r"([MLHVCZ])([^MLHVCZ]*)", SNOW_SHAPES[name][0]):
        n = [float(value) for value in arguments.split()]
        if command == "M":
            path.moveTo(n[0], n[1])
        elif command == "L":
            path.lineTo(n[0], n[1])
        elif command == "H":
            path.lineTo(n[0], path.currentPosition().y())
        elif command == "V":
            path.lineTo(path.currentPosition().x(), n[0])
        elif command == "C":
            for i in range(0, len(n), 6):
                path.cubicTo(*n[i:i + 6])
        else:
            path.closeSubpath()
    _paths[name] = path
    return path


def _snow_colors(dark: bool) -> tuple[QColor, QColor]:
    if dark:
        return QColor("#eef6ff"), QColor("#eef6ff")
    return QColor("#ffffff"), QColor("#9dbbd9")


def paint_snow(painter: QPainter, name: str, target: QRectF, dark: bool) -> None:
    """Stretch a snow shape over `target`; the outline stays one pixel wide."""
    _data, width, height = SNOW_SHAPES[name]
    painter.save()
    painter.translate(target.topLeft())
    painter.scale(target.width() / width, target.height() / height)
    fill, edge = _snow_colors(dark)
    pen = QPen(edge, 1.0)
    pen.setCosmetic(True)
    painter.setPen(pen)
    painter.setBrush(fill)
    painter.drawPath(_snow_path(name))
    painter.restore()


def paint_pill_cap(painter: QPainter, name: str, pill: QRectF, dark: bool) -> None:
    paint_snow(painter, name, QRectF(pill.left() - 1, pill.top() - 6, pill.width() + 2, 17), dark)


def paint_card_cap(painter: QPainter, name: str, card: QRectF, dark: bool) -> None:
    paint_snow(painter, name, QRectF(card.left() - 2, card.top() - 8, card.width() + 4, 22), dark)


def paint_bottom_snowdrift(painter: QPainter, rect: QRectF, dark: bool) -> None:
    paint_snow(painter, "drift", QRectF(rect.left(), rect.bottom() - 45, rect.width(), 46), dark)


SCENE_WIDTH = 206.0


def paint_sidebar_winter_scene(painter: QPainter, rect: QRectF, corner_radius: float, dark: bool) -> None:
    """Hills, pines, the reindeer with its scarf, the gingerbread man and the presents at the bottom of the sidebar.

    The hills stretch with the sidebar; the pines, reindeer, gingerbread man and presents keep their shape and stay centred."""
    inner = rect.adjusted(1.0, 1.0, -1.0, -1.0)
    colors = (
        dict(hill2="#a9c4e0", hill="#dbe9f7", pine="#2f7d57", snow="#eef6ff")
        if dark else dict(hill2="#b9d3ec", hill="#dcebf8", pine="#2c7a53", snow="#ffffff")
    )
    scale = min(1.0, inner.width() / SCENE_WIDTH)
    height = 300.0 * scale
    wide = QRectF(inner.left(), inner.bottom() - height, inner.width(), height)
    centred = QRectF(inner.center().x() - SCENE_WIDTH * scale / 2, wide.top(), SCENE_WIDTH * scale, height)
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(inner, max(0.0, corner_radius - 1.0), max(0.0, corner_radius - 1.0))
    painter.setClipPath(clip)
    for body, target in ((BACK_HILL, wide), (TREES, centred), (HILL, wide), (ACTORS, centred),
                         (f'<g transform="translate(152 180) rotate(8 25 30) scale(0.62)">{GINGERBREAD}</g>', centred),
                         (FRONT_DRIFT, wide)):
        for key, value in colors.items():
            body = body.replace("{" + key + "}", value)
        paint_svg(painter, body, SCENE_WIDTH, 300, target)
    painter.restore()


# --- painted directly ----------------------------------------------------------------

def paint_snow_dots(painter: QPainter, rect: QRectF, dark: bool, seed: int = 1, spacing: int = 10000) -> None:
    """Scatter still snow dots across `rect`, about one for every `spacing` square pixels."""
    if rect.width() <= 0 or rect.height() <= 0:
        return
    painter.save()
    # On a light page pale dots need a bluish rim to be seen.
    painter.setPen(Qt.PenStyle.NoPen if dark else QPen(QColor(128, 164, 200, 150), 1.0))

    # Deterministic pseudo-random distribution so dots don't jitter on repaint.
    count = max(8, min(220, int((rect.width() * rect.height()) / spacing)))
    random = Random(seed)
    for _ in range(count):
        x = rect.left() + random.random() * rect.width()
        y = rect.top() + random.random() * rect.height()
        size = random.random() ** 1.6  # mostly small flakes, a few big ones
        radius = 1.1 + size * 2.2
        alpha = int(80 + size * 90)
        painter.setBrush(QColor(220, 235, 250, alpha) if dark else QColor(255, 255, 255, alpha + 60))
        painter.drawEllipse(QPointF(x, y), radius, radius)
    painter.restore()


# --- knitted scarf -------------------------------------------------------------------

SCARF_COLORS = ("#c22b3a", "#f7f1e6", "#e8b54a")  # wool, stripe, thin accent line


def _scarf_stitches(painter: QPainter, x: float, y: float) -> None:
    """One knit "V": a shadow and, just above it, a catch of light."""
    for color, lift in ((QColor(0, 0, 0, 55), 0.0), (QColor(255, 255, 255, 50), -0.8)):
        painter.setPen(QPen(color, 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPolyline(QPolygonF([
            QPointF(x - 1.5, y - 1.3 + lift), QPointF(x, y + 0.5 + lift), QPointF(x + 1.5, y - 1.3 + lift),
        ]))


def _scarf_tail(painter: QPainter, x: float, y: float, length: float, angle: float, colors) -> None:
    wool, stripe, accent = colors
    painter.save()
    painter.translate(x, y)
    painter.rotate(angle)

    painter.setPen(QPen(wool.darker(108), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i in range(5):
        fx = -5.0 + i * 2.5
        painter.drawLine(QPointF(fx, length - 1.0), QPointF(fx * 1.18, length + 5.0 - (i % 2)))

    body = QPainterPath()
    body.moveTo(-4.5, 0.0)
    body.lineTo(4.5, 0.0)
    body.quadTo(5.2, length * 0.6, 6.2, length)
    body.quadTo(0.0, length + 1.2, -6.2, length)
    body.quadTo(-5.2, length * 0.6, -4.5, 0.0)
    painter.setClipPath(body, Qt.ClipOperation.IntersectClip)
    painter.fillRect(QRectF(-8, -2, 16, length + 6), wool)
    painter.fillRect(QRectF(-8, length - 9.0, 16, 3.6), stripe)
    painter.fillRect(QRectF(-8, length - 4.4, 16, 1.2), accent)
    for row in range(int(length // 3.4)):
        for column in (-2.8, 0.6, 4.0):
            _scarf_stitches(painter, column - 0.6, 3.0 + row * 3.4)
    # the wrap above casts a shadow on the tail
    painter.fillRect(QRectF(-8, -2, 16, 7), QColor(0, 0, 0, 60))
    painter.restore()


def paint_scarf(painter: QPainter, x: float, y: float, width: float, sag: float = 6.0) -> None:
    """A knitted scarf draped from (x, y) to (x + width, y): thick wool, stripes, fringed tails and a little snow."""
    if width < 60:
        return
    colors = tuple(QColor(c) for c in SCARF_COLORS)
    wool, stripe, accent = colors
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def point(t: float, offset: float = 0.0) -> QPointF:
        # the drape, plus a slight ripple so the fabric does not look ruled
        ripple = math.sin(t * math.pi * 5.0) * 0.55
        return QPointF(x + width * t, y + 4.0 * sag * t * (1.0 - t) + ripple + offset)

    def half(t: float) -> float:
        return 5.2 + 1.3 * math.sin(math.pi * t)  # fuller in the middle

    def ribbon(t0: float, t1: float, top: float, bottom: float, slant: float = 0.0) -> QPainterPath:
        """The piece of the band between two positions; top and bottom run from -1 to 1."""
        steps = max(2, int((t1 - t0) * 60))
        ts = [t0 + (t1 - t0) * i / steps for i in range(steps + 1)]
        upper = [point(t + slant, top * half(t)) for t in ts]
        lower = [point(t - slant, bottom * half(t)) for t in reversed(ts)]
        path = QPainterPath()
        path.addPolygon(QPolygonF(upper + lower))
        path.closeSubpath()
        return path

    _scarf_tail(painter, x + 4.0, y + 1.0, 21.0, 7.0, colors)
    _scarf_tail(painter, x + width - 4.0, y + 1.0, 17.0, -9.0, colors)

    band = ribbon(0.0, 1.0, -1.0, 1.0)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 45))
    painter.drawPath(band.translated(0.0, 2.2))  # soft shadow on the card
    painter.setBrush(wool)
    painter.drawPath(band)

    stripes = max(3, round(width / 34.0))
    slant = 2.0 / width
    for i in range(stripes):
        t = (i + 0.5) / stripes
        painter.setBrush(stripe)
        painter.drawPath(ribbon(t - 4.2 / width, t + 4.2 / width, -1.0, 1.0, slant))
        painter.setBrush(accent)
        for side in (-7.0, 7.0):
            painter.drawPath(ribbon(t + (side - 0.7) / width, t + (side + 0.7) / width, -1.0, 1.0, slant))

    columns = int(width / 3.6)
    for i in range(1, columns):
        t = i / columns
        for row in (-0.42, 0.42):
            at = point(t, row * half(t))
            _scarf_stitches(painter, at.x(), at.y())

    # rounded volume: light on top, shade underneath, and the crease where the scarf is folded over
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 45))
    painter.drawPath(ribbon(0.0, 1.0, -0.88, -0.48))
    painter.setBrush(QColor(0, 0, 0, 55))
    painter.drawPath(ribbon(0.0, 1.0, 0.52, 1.0))
    painter.setPen(QPen(QColor(0, 0, 0, 60), 0.9))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    crease = QPainterPath(point(0.04, 0.5))
    for i in range(1, 25):
        t = 0.04 + 0.92 * i / 24
        crease.lineTo(point(t, 0.5 - math.sin(math.pi * i / 24) * 1.9))
    painter.drawPath(crease)

    # the wraps that hold both ends
    for cx, angle in ((x + 3.5, -14.0), (x + width - 3.5, 14.0)):
        painter.save()
        painter.translate(cx, y + 0.8)
        painter.rotate(angle)
        knot = QRectF(-6.0, -7.8, 12.0, 15.6)
        painter.setPen(QPen(wool.darker(150), 0.8))
        painter.setBrush(wool)
        painter.drawRoundedRect(knot, 5.0, 5.0)
        painter.setPen(QPen(QColor(0, 0, 0, 55), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for fold in (-2.0, 2.0):
            painter.drawLine(QPointF(fold, -5.2), QPointF(fold * 0.7, 5.2))
        painter.setPen(QPen(QColor(255, 255, 255, 70), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(-3.6, -4.6), QPointF(3.0, -5.4))
        painter.restore()

    # snow resting on the wraps and a few spots along the top
    painter.setPen(QPen(QColor(150, 180, 210, 120), 0.6))
    painter.setBrush(QColor("#f4f9ff"))
    for cx in (x + 3.5, x + width - 3.5):
        cap = QPainterPath(QPointF(cx - 5.5, y - 5.5))
        cap.cubicTo(cx - 4.0, y - 11.0, cx + 4.0, y - 11.0, cx + 5.5, y - 5.5)
        cap.cubicTo(cx + 2.0, y - 7.0, cx - 1.0, y - 4.5, cx - 5.5, y - 5.5)
        painter.drawPath(cap)
    for t, length in ((0.27, 13.0), (0.66, 19.0)):
        start, end = point(t, -half(t) + 0.6), point(t + length / width, -half(t + length / width) + 0.6)
        patch = QPainterPath(start)
        patch.quadTo((start.x() + end.x()) / 2, (start.y() + end.y()) / 2 - 4.0, end.x(), end.y())
        patch.quadTo((start.x() + end.x()) / 2, (start.y() + end.y()) / 2 + 0.8, start.x(), start.y())
        painter.drawPath(patch)
    painter.restore()


def paint_snowflake(painter: QPainter, cx: float, cy: float, radius: float, color: QColor, stroke: float = 1.5) -> None:
    """Draw a crisp 6-branch geometric snowflake centered at (cx, cy)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for i in range(6):
        angle = i * math.pi / 3.0
        dx = math.cos(angle)
        dy = math.sin(angle)
        tip_x = cx + dx * radius
        tip_y = cy + dy * radius
        painter.drawLine(QPointF(cx, cy), QPointF(tip_x, tip_y))

        # Small chevron barbs near branch tip
        mid_x = cx + dx * radius * 0.56
        mid_y = cy + dy * radius * 0.56
        barb_len = radius * 0.34
        for offset in (-math.pi / 4.2, math.pi / 4.2):
            bx = mid_x + math.cos(angle + offset) * barb_len
            by = mid_y + math.sin(angle + offset) * barb_len
            painter.drawLine(QPointF(mid_x, mid_y), QPointF(bx, by))
    painter.restore()


def paint_snow_switch(painter: QPainter, rect: QRectF, position: float, off_color: QColor) -> None:
    """On/Off switch with a snowflake on its knob: pine green when on, outlined when off."""
    on = max(0.0, min(1.0, position))
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    radius = rect.height() / 2
    opacity = painter.opacity()
    painter.setOpacity(opacity * (1.0 - on))
    painter.setPen(QPen(off_color, 1.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(rect, radius, radius)
    painter.setOpacity(opacity * on)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(SWITCH_GREEN)
    painter.drawRoundedRect(rect, radius, radius)
    painter.setOpacity(opacity)

    knob = 7.0  # radius
    left, right = rect.left() + knob + 2.5, rect.right() - knob - 2.5
    centre = QPointF(left + (right - left) * on, rect.center().y())
    lit = on > 0.5
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(CANDY_WHITE if lit else off_color)
    painter.drawEllipse(centre, knob, knob)
    paint_snowflake(painter, centre.x(), centre.y(), 5.2, SWITCH_GREEN if lit else CANDY_WHITE, 1.0)
    painter.restore()


def paint_candy_stripe_edge(painter: QPainter, rect: QRectF, radius: float = 12.0, strip_width: float = 7.0) -> None:
    """Draw a red-and-white diagonal candy-cane strip on the left edge of a selected nav pill."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Clip to the pill's shape intersected with the left strip.
    pill_clip = QPainterPath()
    pill_clip.addRoundedRect(rect, radius, radius)
    strip_clip = QPainterPath()
    strip_clip.addRect(QRectF(rect.left(), rect.top(), strip_width, rect.height()))
    painter.setClipPath(pill_clip.intersected(strip_clip))

    painter.fillRect(QRectF(rect.left(), rect.top(), strip_width + 2, rect.height()), CANDY_WHITE)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(CANDY_RED)
    step = 9.0
    y = rect.top() - rect.height()
    while y < rect.bottom() + rect.height():
        poly = QPolygonF([
            QPointF(rect.left() - 2, y),
            QPointF(rect.left() + strip_width + 4, y - 5.0),
            QPointF(rect.left() + strip_width + 4, y - 5.0 + step * 0.52),
            QPointF(rect.left() - 2, y + step * 0.52),
        ])
        painter.drawPolygon(poly)
        y += step
    painter.restore()


def paint_candy_slider(
    painter: QPainter,
    groove_rect: QRectF,
    handle_rect: QRectF,
    dark: bool,
    bounds: QRectF,
) -> None:
    """Draw a festive candy-cane striped slider track and pine-green snowflake thumb."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    track_h = 6.0
    cy = groove_rect.center().y()
    track_rect = QRectF(groove_rect.left(), cy - track_h / 2.0, groove_rect.width(), track_h)

    # Unfilled background track
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#324761") if dark else QColor("#d4e2ef"))
    painter.drawRoundedRect(track_rect, track_h / 2.0, track_h / 2.0)

    # Filled candy-cane portion
    fill_right = min(track_rect.right(), handle_rect.center().x())
    fill_w = max(0.0, fill_right - track_rect.left())
    if fill_w > 1.0:
        fill_rect = QRectF(track_rect.left(), track_rect.top(), fill_w, track_h)
        clip = QPainterPath()
        clip.addRoundedRect(fill_rect, track_h / 2.0, track_h / 2.0)
        painter.save()
        painter.setClipPath(clip)
        painter.fillRect(fill_rect, CANDY_WHITE)
        painter.setBrush(CANDY_RED)
        step = 11.0
        sx = fill_rect.left() - track_h
        while sx < fill_rect.right() + track_h:
            poly = QPolygonF([
                QPointF(sx, fill_rect.bottom() + 1),
                QPointF(sx + 5.0, fill_rect.top() - 1),
                QPointF(sx + 5.0 + step * 0.48, fill_rect.top() - 1),
                QPointF(sx + step * 0.48, fill_rect.bottom() + 1),
            ])
            painter.drawPolygon(poly)
            sx += step
        painter.restore()

    # Pine-green circular thumb with white ring & snowflake inside
    r = max(5.0, min(10.0, bounds.height() / 2.0 - 1.5))  # the whole thumb stays inside the widget
    hx = max(bounds.left() + r + 1.0, min(bounds.right() - r - 1.0, handle_rect.center().x()))
    hy = cy
    painter.setPen(QPen(CANDY_WHITE, 1.8))
    painter.setBrush(PINE_GREEN)
    painter.drawEllipse(QPointF(hx, hy), r, r)
    paint_snowflake(painter, hx, hy, r * 0.58, CANDY_WHITE, stroke=1.35)
    painter.restore()