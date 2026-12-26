def stylesheet(p) -> str:
    """Flat, square-cornered chrome of the Legacy skin, limited to the main window."""
    w = "QMainWindow#GalleryWindow"
    return f"""
{w} QFrame#SidebarCard, {w} QFrame#SidebarCard[floatTint="true"] {{ background: transparent; border: none; border-radius: 0; }}
{w} QFrame#Pill {{ background: transparent; border: none; border-radius: 0; }}
{w} QFrame#PillIconHolder {{ background: transparent; }}
{w} QFrame#PillDivider {{ background: transparent; }}
{w} QFrame#Pill QToolButton#Tool {{ border-radius: 5px; }}
{w} QFrame#Pill QPushButton#Bordered {{ background: {p.control}; border: 1px solid {p.stroke}; border-radius: 5px; font-weight: 400; }}
{w} QFrame#Pill QPushButton#Bordered:hover {{ background: {p.control_hover}; }}
{w} QLabel#PillTitle {{ font-size: 16pt; font-weight: 600; }}
{w} QLabel#PillSubtitle {{ font-size: 9.5pt; color: {p.text_dim}; }}
{w} QToolButton#Caption, {w} QToolButton#CaptionClose {{ border-radius: 0; }}
{w} QLineEdit#Search {{ background: {p.control}; border: 1px solid {p.stroke}; border-radius: 5px; }}
{w} QLineEdit#Search:hover {{ background: {p.control_hover}; }}
{w} QLineEdit#Search:focus {{ border-bottom: 2px solid {p.focus_line}; }}
{w} QPushButton#TitleButton {{ padding: 4px 13px; }}
{w} QLabel#AppName {{ color: {p.text}; background: transparent; }}
"""
