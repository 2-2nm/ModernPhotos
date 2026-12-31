from .palette import BG, FAMILY, RAISED, TEXT, primary, secondary, tertiary

def style() -> str:
    return f"""
* {{ font-family: "{FAMILY}"; }}
QFrame#Pill {{ border-radius: 0; }}
QFrame#Pill QAbstractButton {{ background: {RAISED}; color: {TEXT}; border: none; border-radius: 0;
    padding: 0 12px; font-weight: 600; }}
QFrame#Pill QAbstractButton:hover, QFrame#Pill QAbstractButton:checked {{ background: {primary()}; color: {BG}; }}
QFrame#Pill QToolButton::menu-indicator {{ image: none; }}
QFrame#SidebarCard {{ border: none; border-radius: 0; }}
QLineEdit#Search {{ border: none; border-radius: 0; font-size: 13px; }}
QLineEdit#Search:hover {{ border: none; }}
QLineEdit#Search:focus {{ border: none; }}
QToolButton#SidebarMenu {{ color: {primary()}; font-size: 24px; font-weight: 700; background: transparent; border: none; }}
QLabel#PillTitle {{ font-size: 44px; font-weight: 700; color: {TEXT}; }}
QLabel#PillSubtitle {{ font-size: 11px; color: {secondary()}; }}
QFrame#Pill QAbstractButton#Caption, QFrame#Pill QAbstractButton#CaptionClose {{ background: transparent;
    padding: 0; min-height: 0; }}
QFrame#Pill QAbstractButton#Caption:hover {{ background: {RAISED}; }}
QLabel#SidebarTitle {{ color: {primary()}; font-size: 20px; font-weight: 700; }}
QLabel#CyberSummary {{ color: {TEXT}; font-weight: 600; padding: 0 16px 0 8px; }}
QLabel#DialogTitle {{ font-size: 14pt; }}
QLabel#DialogLabel, QLabel#DialogText, QLabel#DialogName, QLabel#DialogDanger {{ font-size: 12pt; }}
QLabel#DialogDetail {{ font-size: 10.5pt; }}
QDialog QCheckBox, QLineEdit#DialogInput, QDialog QPushButton {{ font-size: 11.5pt; }}
"""


def bar_style() -> str:
    return f"QAbstractButton {{ border-radius: 0; background: {RAISED}; }} QAbstractButton:hover {{ background: {primary()}; color: {BG}; }} QFrame#Pill {{ border-radius: 0; border: 1px solid {primary()}; }}"


BARE_STYLE = "QFrame#Pill { background: transparent; border: none; }"


def edit_style() -> str:
    return f"QPushButton {{ background: {primary()}; color: {BG}; }} QPushButton:hover {{ background: {secondary()}; }}"


def delete_style() -> str:
    return f"QToolButton {{ color: {tertiary()}; }} QToolButton:hover {{ background: {primary()}; color: {BG}; }}"
