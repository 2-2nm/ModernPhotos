def stylesheet(p) -> str:
    """Crisp icy-bordered floating pills and rounded cards for the Winter skin."""
    w = "QMainWindow#GalleryWindow"
    return f"""
{w} QFrame#SidebarCard {{ border: 1.5px solid {p.float_edge}; border-radius: 22px; }}
{w} QFrame#Pill {{ border: 1.5px solid {p.float_edge}; border-radius: 23px; }}
{w} QFrame#PillIconHolder {{ background: #1e6b3a; border: none; border-radius: 18px; }}
{w} QLineEdit#Search {{ border: 1.5px solid {p.float_edge}; border-radius: 22px; }}
{w} QLineEdit#Search:hover {{ border-color: {p.stroke_hover}; }}
{w} QLineEdit#Search:focus {{ border: 1.5px solid {p.nav_active_bg}; }}
{w} QFrame#SettingCard {{ background: {p.card}; border: 1.5px solid {p.card_stroke}; border-radius: 14px; }}
{w} QFrame#SettingCard:hover {{ background: {p.card_hover}; }}
{w} QFrame#SettingsNavCard {{ background: {p.card}; border: 1.5px solid {p.card_stroke}; border-radius: 16px; }}
{w} QPushButton#Dropdown {{
    background: {p.control}; border: 1px solid {p.stroke}; border-radius: 8px;
    color: {p.text}; padding: 4px 30px 4px 12px; text-align: left; min-height: 22px;
}}
{w} QPushButton#Dropdown:hover {{ background: {p.control_hover}; border-color: {p.stroke_hover}; }}
{w} QPushButton#Dropdown:pressed {{ background: {p.control_pressed}; }}
"""
