import math
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from config import NEXUS_THEME

_LOGO_PNG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "nexus_logo.png")
_LOGO_ICO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "nexus_logo.ico")


def build_stylesheet():
    """Generates the Qt stylesheet from config.NEXUS_THEME."""
    t = NEXUS_THEME
    return f"""
    * {{
        font-family: "Segoe UI", "Inter", sans-serif;
        color: {t["text"]};
        outline: none;
    }}

    QMainWindow, #RootFrame {{
        background-color: {t["bg"]};
        border: 1px solid {t["border"]};
        border-radius: 12px;
    }}

    #TopBar {{
        background-color: {t["surface"]};
        border-bottom: 1px solid {t["border"]};
        border-top-left-radius: 12px;
        border-top-right-radius: 12px;
    }}

    #AppTitle {{
        font-size: 15px;
        font-weight: 700;
        color: #E2E8F0;
        letter-spacing: 0.6px;
    }}

    #StatusPill {{
        background-color: rgba(104, 185, 181, 0.10);
        border: 1px solid rgba(104, 185, 181, 0.35);
        border-radius: 12px;
        padding: 3px 11px;
        color: {t["status"]};
        font-size: 11px;
        font-weight: 600;
    }}

    #StatusPill[offline="true"] {{
        background-color: rgba(229, 181, 103, 0.10);
        border: 1px solid rgba(229, 181, 103, 0.35);
        color: {t["paused"]};
    }}

    QPushButton.WinBtn {{
        background: transparent;
        border: none;
        border-radius: 7px;
        color: {t["text"]};
        font-size: 14px;
        font-weight: 500;
        min-width: 34px;
        min-height: 28px;
        padding: 0px;
    }}
    QPushButton.WinBtn:hover {{
        background-color: {t["border"]};
        color: {t["text"]};
    }}
    QPushButton#CloseBtn:hover {{
        background-color: #9E3B46;
        color: #FFFFFF;
    }}

    #LeftSidebar {{
        background-color: {t["surface"]};
        border-right: 1px solid {t["border"]};
        border-bottom-left-radius: 12px;
    }}

    #RightDrawer {{
        background-color: {t["surface"]};
        border-left: 1px solid {t["border"]};
        border-bottom-right-radius: 12px;
    }}

    QPushButton.NavBtn {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        text-align: left;
        padding: 9px 12px;
        font-size: 13px;
        font-weight: 500;
        color: {t["muted"]};
    }}
    QPushButton.NavBtn:hover {{
        background-color: rgba(136, 117, 199, 0.10);
        color: {t["text"]};
    }}
    QPushButton.NavBtn[active="true"] {{
        background-color: rgba(136, 117, 199, 0.16);
        border-left: 3px solid {t["accent"]};
        color: #E6EAF0;
        font-weight: 600;
    }}

    QFrame.SurfaceCard {{
        background-color: {t["bg"]};
        border: 1px solid {t["border"]};
        border-radius: 10px;
    }}

    QFrame.PanelCard {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-radius: 10px;
    }}

    QLabel.SectionHeader {{
        font-size: 12px;
        font-weight: 700;
        color: #DCE2EC;
        letter-spacing: 0.3px;
    }}

    QLabel.MutedLabel {{
        font-size: 11px;
        color: {t["muted"]};
    }}

    QPushButton.QuickBtn {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 7px 10px;
        font-size: 12px;
        font-weight: 500;
        color: {t["text"]};
    }}
    QPushButton.QuickBtn:hover {{
        border-color: {t["accent"]};
        background-color: rgba(136, 117, 199, 0.14);
        color: #FFFFFF;
    }}

    QPushButton.AccentBtn {{
        background-color: {t["accent"]};
        border: none;
        border-radius: 8px;
        padding: 8px 16px;
        font-size: 12px;
        font-weight: 700;
        color: {t["accent_text"]};
    }}
    QPushButton.AccentBtn:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton.AccentBtn:disabled {{
        background-color: {t["border"]};
        color: {t["muted"]};
    }}

    QPushButton.DangerBtn {{
        background-color: rgba(229, 181, 103, 0.12);
        border: 1px solid rgba(229, 181, 103, 0.40);
        border-radius: 8px;
        padding: 7px 12px;
        font-size: 12px;
        font-weight: 600;
        color: {t["paused"]};
    }}
    QPushButton.DangerBtn:hover {{
        background-color: rgba(229, 181, 103, 0.22);
    }}

    #InputContainer {{
        background-color: {t["surface"]};
        border: 1px solid {t["border"]};
        border-radius: 11px;
    }}

    QLineEdit, QPlainTextEdit {{
        background-color: transparent;
        border: none;
        font-size: 13px;
        color: #E2E8F0;
        selection-background-color: {t["accent"]};
        selection-color: {t["accent_text"]};
    }}

    QLineEdit.FieldBox {{
        background-color: {t["bg"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 7px 10px;
    }}
    QLineEdit.FieldBox:focus {{
        border-color: {t["accent"]};
    }}

    QProgressBar.VitalBar {{
        background-color: {t["border"]};
        border: none;
        border-radius: 3px;
        max-height: 5px;
        min-height: 5px;
    }}
    QProgressBar.VitalBar::chunk {{
        background-color: {t["status"]};
        border-radius: 3px;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["border"]};
        border-radius: 3px;
        min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t["muted"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QSlider::groove:horizontal {{
        background: {t["border"]};
        height: 5px;
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {t["accent"]};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {t["text"]};
        width: 14px;
        height: 14px;
        margin: -5px 0;
        border-radius: 7px;
    }}
    """


def make_nexus_pixmap(size=22):
    """Loads the custom Nexus PNG logo scaled smoothly (falls back to drawn icon if missing)."""
    if os.path.isfile(_LOGO_PNG_PATH):
        pix = QPixmap(_LOGO_PNG_PATH)
        if not pix.isNull():
            return pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    cx, cy = size / 2.0, size / 2.0
    r = size * 0.38
    pts = [
        QPointF(cx + r * math.cos(math.radians(60 * i - 30)), cy + r * math.sin(math.radians(60 * i - 30)))
        for i in range(6)
    ]

    pen = QPen(QColor(NEXUS_THEME["text"]), 1.5)
    painter.setPen(pen)
    for i in range(6):
        painter.drawLine(pts[i], pts[(i + 1) % 6])

    inner_pen = QPen(QColor(NEXUS_THEME["accent"]), 1.2)
    painter.setPen(inner_pen)
    painter.drawLine(pts[0], pts[3])
    painter.drawLine(pts[1], pts[4])
    painter.drawLine(pts[2], pts[5])

    painter.end()
    return pix


def make_nexus_icon(size=32):
    if os.path.isfile(_LOGO_ICO_PATH):
        icon = QIcon(_LOGO_ICO_PATH)
        if not icon.isNull():
            return icon
    return QIcon(make_nexus_pixmap(size))
