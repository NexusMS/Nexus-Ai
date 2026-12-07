import os
import psutil
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ai.memory import _load_memory
from config import NEXUS_THEME, USER_NAME
from gui.theme import make_nexus_pixmap


class ChatBubble(QWidget):
    """Chat message bubble styled to match the dark Obsidian/Void Nexus mockup."""

    def __init__(self, role, text="", parent=None):
        super().__init__(parent)
        self.role = role
        self._raw_text = ""

        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(10)

        t = NEXUS_THEME

        if role == "user":
            outer.addStretch(1)

            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {t['surface']}; border: 1px solid {t['border']}; border-radius: 10px; }}"
            )
            card.setMaximumWidth(560)
            card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

            card_lay = QVBoxLayout(card)
            card_lay.setContentsMargins(14, 10, 14, 10)
            card_lay.setSpacing(0)

            self.body_lbl = QLabel(text)
            self.body_lbl.setWordWrap(True)
            self.body_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.body_lbl.setStyleSheet("color: #DCE3EC; font-size: 13px; border: none;")
            card_lay.addWidget(self.body_lbl)

            outer.addWidget(card, 0, Qt.AlignTop)

            avatar = QLabel(USER_NAME[:2].upper())
            avatar.setFixedSize(28, 28)
            avatar.setAlignment(Qt.AlignCenter)
            avatar.setStyleSheet(
                f"background-color: {t['surface']}; border: 1px solid {t['border']}; "
                f"border-radius: 14px; color: {t['accent']}; font-size: 11px; font-weight: 700;"
            )
            outer.addWidget(avatar, 0, Qt.AlignTop)

        else:
            avatar = QLabel()
            avatar.setFixedSize(28, 28)
            avatar.setAlignment(Qt.AlignCenter)
            avatar.setPixmap(make_nexus_pixmap(18))
            avatar.setStyleSheet(
                f"background-color: {t['surface']}; border: 1px solid {t['border']}; border-radius: 14px;"
            )
            outer.addWidget(avatar, 0, Qt.AlignTop)

            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {t['surface']}; border: 1px solid {t['border']}; border-radius: 10px; }}"
            )
            card.setMaximumWidth(580)
            card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

            card_lay = QVBoxLayout(card)
            card_lay.setContentsMargins(14, 10, 14, 10)
            card_lay.setSpacing(5)

            hdr_row = QHBoxLayout()
            hdr_row.setContentsMargins(0, 0, 0, 0)
            hdr_row.setSpacing(6)
            name_lbl = QLabel("Nexus")
            name_lbl.setStyleSheet("color: #E2E8F0; font-size: 12px; font-weight: 700; border: none;")
            dot = QLabel()
            dot.setFixedSize(7, 7)
            dot.setStyleSheet(f"background-color: {t['status']}; border-radius: 3px; border: none;")
            hdr_row.addWidget(name_lbl)
            hdr_row.addWidget(dot)
            hdr_row.addStretch(1)
            card_lay.addLayout(hdr_row)

            self.body_lbl = QLabel(text or "Thinking...")
            self.body_lbl.setWordWrap(True)
            self.body_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.body_lbl.setStyleSheet(
                f"color: {t['muted'] if not text else t['text']}; font-size: 13px; border: none;"
            )
            card_lay.addWidget(self.body_lbl)

            outer.addWidget(card, 0, Qt.AlignTop)
            outer.addStretch(1)

    def append_chunk(self, chunk):
        self._raw_text += chunk
        display = self._format_output(self._raw_text)
        self.body_lbl.setStyleSheet(f"color: {NEXUS_THEME['text']}; font-size: 13px; border: none;")
        self.body_lbl.setText(display if display else "Thinking...")

    def set_text(self, text):
        self._raw_text = text
        self.body_lbl.setStyleSheet(f"color: {NEXUS_THEME['text']}; font-size: 13px; border: none;")
        self.body_lbl.setText(text)

    _STATUS_LINES = {
        "Nexus: Understanding your request...",
        "Nexus: Thinking...",
        "Nexus: Checking your PC...",
        "Nexus: Building a Windows command for that...",
        "Nexus: Generating content...",
    }

    @classmethod
    def _format_output(cls, raw):
        status_seen = []
        answer_lines = []
        for line in raw.replace("\r\n", "\n").split("\n"):
            stripped = line.strip()
            if stripped in cls._STATUS_LINES:
                status_seen.append(stripped[7:] if stripped.startswith("Nexus: ") else stripped)
                continue
            if line.startswith("Nexus: "):
                line = line[7:]
            answer_lines.append(line)

        answer = "\n".join(answer_lines).strip()
        if answer:
            return answer
        return status_seen[-1] if status_seen else ""


class SystemVitalsCard(QFrame):
    """Live CPU / RAM / Disk status widget updated asynchronously via QTimer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "SurfaceCard")
        self.setStyleSheet(
            f"QFrame {{ background-color: {NEXUS_THEME['bg']}; border: 1px solid {NEXUS_THEME['border']}; border-radius: 10px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)

        title = QLabel("Live System Vitals")
        title.setStyleSheet("font-size: 12px; font-weight: 700; color: #DCE2EC; border: none;")
        lay.addWidget(title)

        self.cpu_val, self.cpu_bar = self._add_metric(lay, "CPU")
        self.ram_val, self.ram_bar = self._add_metric(lay, "RAM")
        self.disk_val, self.disk_bar = self._add_metric(lay, "Disk")

        # Prime psutil cpu_percent counter cleanly
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

        self.refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2500)

    def _add_metric(self, parent_lay, label_text):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(label_text)
        lbl.setStyleSheet(f"color: {NEXUS_THEME['muted']}; font-size: 11px; border: none;")
        val = QLabel("--")
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        val.setStyleSheet("color: #DCE2EC; font-size: 11px; font-weight: 600; border: none;")
        row.addWidget(lbl)
        row.addStretch(1)
        row.addWidget(val)
        parent_lay.addLayout(row)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(False)
        bar.setProperty("class", "VitalBar")
        bar.setStyleSheet(
            f"QProgressBar {{ background-color: {NEXUS_THEME['border']}; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }}"
            f"QProgressBar::chunk {{ background-color: {NEXUS_THEME['status']}; border-radius: 2px; }}"
        )
        parent_lay.addWidget(bar)
        return val, bar

    def refresh(self):
        try:
            cpu = int(round(psutil.cpu_percent(interval=None)))
            self.cpu_val.setText(f"{cpu}%")
            self.cpu_bar.setValue(max(0, min(100, cpu)))
        except Exception:
            self.cpu_val.setText("N/A")

        try:
            vm = psutil.virtual_memory()
            used_gb = vm.used / (1024 ** 3)
            total_gb = vm.total / (1024 ** 3)
            pct = int(round(vm.percent))
            self.ram_val.setText(f"{used_gb:.1f} / {total_gb:.1f} GB")
            self.ram_bar.setValue(max(0, min(100, pct)))
        except Exception:
            self.ram_val.setText("N/A")

        try:
            drive = os.path.splitdrive(os.getcwd())[0] or "C:"
            du = psutil.disk_usage(drive + os.sep)
            pct = int(round(du.percent))
            status = "High" if pct >= 90 else "OK"
            self.disk_val.setText(status)
            self.disk_bar.setValue(max(0, min(100, pct)))
        except Exception:
            self.disk_val.setText("OK")
            self.disk_bar.setValue(45)


class RightDrawer(QFrame):
    """Collapsible Memory & Recent Actions drawer matching the mockup's right pane."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("RightDrawer")
        self.setFixedWidth(260)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(0, 0, 0, 0)
        hdr_lbl = QLabel("Recent Activity")
        hdr_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #E2E8F0;")
        self.collapse_btn = QPushButton("⌄")
        self.collapse_btn.setFixedSize(24, 24)
        self.collapse_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {NEXUS_THEME['muted']}; font-size: 14px; }}"
            f"QPushButton:hover {{ color: {NEXUS_THEME['text']}; }}"
        )
        self.collapse_btn.clicked.connect(self._toggle_body)
        hdr_row.addWidget(hdr_lbl)
        hdr_row.addStretch(1)
        hdr_row.addWidget(self.collapse_btn)
        root.addLayout(hdr_row)

        self.body = QWidget()
        body_lay = QVBoxLayout(self.body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.cards_lay = QVBoxLayout(inner)
        self.cards_lay.setContentsMargins(0, 0, 4, 0)
        self.cards_lay.setSpacing(8)
        scroll.setWidget(inner)
        body_lay.addWidget(scroll)

        root.addWidget(self.body, 1)
        self.refresh()

    def _toggle_body(self):
        visible = not self.body.isVisible()
        self.body.setVisible(visible)
        self.collapse_btn.setText("⌄" if visible else "›")

    def refresh(self):
        while self.cards_lay.count():
            item = self.cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        t = NEXUS_THEME
        mem = _load_memory()
        episodes = mem.get("episodes", [])

        if episodes:
            for ep in reversed(episodes[-25:]):
                card = QFrame()
                card.setStyleSheet(
                    f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['border']}; border-radius: 8px; }}"
                )
                row = QHBoxLayout(card)
                row.setContentsMargins(10, 8, 10, 8)
                row.setSpacing(8)

                ts = str(ep.get("timestamp", ""))
                hhmm = ts[11:16] if len(ts) >= 16 else ts
                ts_lbl = QLabel(hhmm or "--:--")
                ts_lbl.setStyleSheet(f"color: {t['status']}; font-size: 11px; font-weight: 600; border: none;")
                ts_lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

                msg_lbl = QLabel(ep.get("text", ""))
                msg_lbl.setWordWrap(True)
                msg_lbl.setStyleSheet(f"color: {t['text']}; font-size: 12px; border: none;")

                row.addWidget(ts_lbl, 0, Qt.AlignTop)
                row.addWidget(msg_lbl, 1)
                self.cards_lay.addWidget(card)
        else:
            empty_e = QLabel("No recent activity yet. Commands and actions run by Nexus will appear here.")
            empty_e.setWordWrap(True)
            empty_e.setStyleSheet(f"color: {t['muted']}; font-size: 11px;")
            self.cards_lay.addWidget(empty_e)

        self.cards_lay.addStretch(1)


class ConfirmDialog(QDialog):
    """Dark-themed modal confirmation popup wired to core.ui_bridge.confirm_action."""

    def __init__(self, prompt_text, parent=None):
        super().__init__(parent)
        t = NEXUS_THEME
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setStyleSheet(
            f"QDialog {{ background-color: {t['surface']}; border: 1px solid {t['accent']}; border-radius: 12px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        title = QLabel("Confirm Action")
        title.setStyleSheet(f"color: {t['paused']}; font-size: 14px; font-weight: 700;")
        lay.addWidget(title)

        msg = QLabel(prompt_text.replace("Nexus: ", "").strip())
        msg.setWordWrap(True)
        msg.setStyleSheet(f"color: {t['text']}; font-size: 13px;")
        lay.addWidget(msg)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("class", "QuickBtn")
        cancel_btn.clicked.connect(self.reject)

        yes_btn = QPushButton("Confirm")
        yes_btn.setProperty("class", "AccentBtn")
        yes_btn.clicked.connect(self.accept)

        btns.addWidget(cancel_btn)
        btns.addWidget(yes_btn)
        lay.addLayout(btns)
