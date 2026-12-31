"""Window skins. To add one: make a folder with a Skin subclass and list it in SKINS."""

from dataclasses import replace

from ..theme.preferences import prefs
from .base import Metrics, Skin
from .cyberpunk import CyberpunkSkin
from .legacy import LegacySkin
from .modern import ModernSkin
from .winter import WinterSkin

SKINS = {skin.id: skin for skin in (ModernSkin(), LegacySkin(), WinterSkin(), CyberpunkSkin())}
SKIN_OPTIONS = [(skin.label, skin.id) for skin in SKINS.values()]


def current() -> Skin:
    return SKINS.get(prefs().get("skin"), SKINS[ModernSkin.id])


def metrics() -> Metrics:
    return current().metrics


def apply_palette(palette):
    skin = current()
    colors = skin.dark_colors if palette.dark else skin.light_colors
    return replace(palette, **colors) if colors else palette
