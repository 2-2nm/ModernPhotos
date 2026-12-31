from ...theme.preferences import prefs

LIME, CYAN, PINK, RED = "#d8ff3e", "#3ee6e0", "#ff3d81", "#ff3b4e"
BG, PANEL, RAISED, TEXT, DIM = "#07080c", "#0f111a", "#1b1e2b", "#e8ecf8", "#9a9fb5"
FAMILY = "Chakra Petch"
HEADER_CENTRE = 36

ACCENTS = {"lime": LIME, "red": RED, "cyan": CYAN}
ACCENT_CHOICES = (("Yellow", "lime"), ("Red", "red"), ("Cyan", "cyan"))


def accent_key() -> str:
    key = prefs().get("cyber_accent")
    return key if key in ACCENTS else "lime"


def primary() -> str:
    return ACCENTS[accent_key()]


def secondary() -> str:
    """Cyan, unless cyan is the accent: then the two trade places."""
    return LIME if primary() == CYAN else CYAN


def tertiary() -> str:
    """Pink, unless the accent is red: the two are too close, so lime takes over."""
    return LIME if primary() == RED else PINK


def colors() -> dict:
    accent = primary()
    return dict(
        chrome=BG, content=BG, content_edge=BG, float_bg=PANEL, float_edge="#2a2e42",
        control=RAISED, control_hover="#272b3d", control_pressed=PANEL, stroke="#2a2e42", stroke_hover=accent,
        text=TEXT, text_dim=DIM, text_muted=DIM, card=PANEL, card_stroke="#2a2e42", card_hover=RAISED,
        sidebar_hover=RAISED, sidebar_selected=RAISED, separator="#2a2e42",
        search_bg=PANEL, search_border=PANEL, search_border_bottom=PANEL, search_hover_bg=RAISED,
        search_hover_border=RAISED, search_focus_bg=PANEL, search_focus_border=accent,
        pill_bg=PANEL, pill_border=accent, pill_text=TEXT, timeline_bg=PANEL,
        accent=accent, on_accent=BG, nav_active_bg=accent, nav_active_fg=BG, icon=TEXT,
    )
