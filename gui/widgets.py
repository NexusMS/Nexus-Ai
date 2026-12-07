import os
import time
import psutil
from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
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

from ai.memory import _load_memory, clear_episodes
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
        self.setFixedWidth(275)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Slot for live in-app Timer / Stopwatch popup card when Nexus is open
        self.utility_slot = QVBoxLayout()
        self.utility_slot.setContentsMargins(0, 0, 0, 0)
        self.utility_slot.setSpacing(6)
        root.addLayout(self.utility_slot)

        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(0, 0, 0, 0)
        hdr_row.setSpacing(6)
        hdr_lbl = QLabel("Recent Activity")
        hdr_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #E2E8F0;")

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setProperty("class", "QuickBtn")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setStyleSheet("padding: 2px 8px; font-size: 10px; border-radius: 6px;")
        self.clear_btn.clicked.connect(self._on_clear)

        self.collapse_btn = QPushButton("⌄")
        self.collapse_btn.setFixedSize(24, 24)
        self.collapse_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {NEXUS_THEME['muted']}; font-size: 14px; }}"
            f"QPushButton:hover {{ color: {NEXUS_THEME['text']}; }}"
        )
        self.collapse_btn.clicked.connect(self._toggle_body)
        hdr_row.addWidget(hdr_lbl)
        hdr_row.addStretch(1)
        hdr_row.addWidget(self.clear_btn)
        hdr_row.addWidget(self.collapse_btn)
        root.addLayout(hdr_row)

        self.body = QWidget()
        body_lay = QVBoxLayout(self.body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.cards_lay = QVBoxLayout(inner)
        self.cards_lay.setContentsMargins(0, 0, 4, 0)
        self.cards_lay.setSpacing(8)
        scroll.setWidget(inner)
        body_lay.addWidget(scroll)

        root.addWidget(self.body, 1)
        self.refresh()

    def dock_utility_widget(self, widget):
        self.clear_utility_slot()
        if widget is not None:
            self.utility_slot.addWidget(widget)
            widget.show()

    def clear_utility_slot(self):
        while self.utility_slot.count():
            item = self.utility_slot.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)

    def _toggle_body(self):
        visible = not self.body.isVisible()
        self.body.setVisible(visible)
        self.collapse_btn.setText("⌄" if visible else "›")

    def _on_clear(self):
        clear_episodes()
        self.refresh()

    @staticmethod
    def _activity_badge(text):
        low = text.lower()
        if any(w in low for w in ("file", "folder", "renamed", "moved", "copied", "deleted", "wrote", "appended")):
            return "FILE", NEXUS_THEME["accent_hover"], "rgba(136, 117, 199, 0.16)"
        if any(w in low for w in ("spotify", "played")):
            return "MUSIC", NEXUS_THEME["status"], "rgba(104, 185, 181, 0.15)"
        if any(w in low for w in ("timer", "stopwatch", "reminder")):
            return "ALERT", NEXUS_THEME["paused"], "rgba(229, 181, 103, 0.14)"
        if any(w in low for w in ("opened app", "closed app", "open path")):
            return "APP", "#93C5FD", "rgba(147, 197, 253, 0.14)"
        if any(w in low for w in ("searched", "clipboard", "screenshot")):
            return "TOOL", NEXUS_THEME["status"], "rgba(104, 185, 181, 0.14)"
        return "SYSTEM", NEXUS_THEME["muted"], "rgba(113, 106, 136, 0.16)"

    def refresh(self):
        while self.cards_lay.count():
            item = self.cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        t = NEXUS_THEME
        mem = _load_memory()
        episodes = mem.get("episodes", [])
        self.clear_btn.setVisible(bool(episodes))

        if episodes:
            for ep in reversed(episodes[-25:]):
                ep_text = ep.get("text", "")
                badge_txt, badge_fg, badge_bg = self._activity_badge(ep_text)

                card = QFrame()
                card.setStyleSheet(
                    f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['border']}; border-radius: 9px; }}"
                )
                c_lay = QVBoxLayout(card)
                c_lay.setContentsMargins(10, 8, 10, 8)
                c_lay.setSpacing(5)

                top_row = QHBoxLayout()
                top_row.setContentsMargins(0, 0, 0, 0)
                badge = QLabel(badge_txt)
                badge.setStyleSheet(
                    f"background-color: {badge_bg}; color: {badge_fg}; border: none; "
                    f"border-radius: 6px; padding: 1px 6px; font-size: 9px; font-weight: 700; letter-spacing: 0.4px;"
                )

                ts = str(ep.get("timestamp", ""))
                hhmm = ts[11:16] if len(ts) >= 16 else ts
                ts_lbl = QLabel(hhmm or "--:--")
                ts_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 10px; font-weight: 600; border: none;")

                top_row.addWidget(badge)
                top_row.addStretch(1)
                top_row.addWidget(ts_lbl)
                c_lay.addLayout(top_row)

                msg_lbl = QLabel(ep_text)
                msg_lbl.setWordWrap(True)
                msg_lbl.setStyleSheet("color: #DCE3EC; font-size: 12px; border: none;")
                c_lay.addWidget(msg_lbl)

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


class TimerStopwatchWidget(QFrame):
    """Live Timer / Stopwatch card that docks inside Nexus and floats independently when minimized."""

    close_requested = Signal()

    def __init__(self, mode="timer", total_seconds=0, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.total_seconds = max(1, int(total_seconds)) if mode == "timer" else 0
        self.remaining = float(self.total_seconds)
        self.elapsed = 0.0
        self.running = True
        self.finished = False
        self._last_tick = time.monotonic()

        t = NEXUS_THEME
        self.setStyleSheet(
            f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['accent']}; border-radius: 10px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(7)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        title_txt = "Timer" if mode == "timer" else "Stopwatch"
        self.title_lbl = QLabel(title_txt)
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #E2E8F0; border: none;")
        self.status_lbl = QLabel("● Running")
        self.status_lbl.setStyleSheet(f"color: {t['status']}; font-size: 10px; font-weight: 600; border: none;")

        close_b = QPushButton("×")
        close_b.setFixedSize(20, 20)
        close_b.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {t['muted']}; font-size: 14px; }}"
            f"QPushButton:hover {{ color: #FFFFFF; }}"
        )
        close_b.clicked.connect(self.close_requested.emit)

        hdr.addWidget(self.title_lbl)
        hdr.addSpacing(6)
        hdr.addWidget(self.status_lbl)
        hdr.addStretch(1)
        hdr.addWidget(close_b)
        lay.addLayout(hdr)

        self.clock_lbl = QLabel(self._format_display())
        self.clock_lbl.setAlignment(Qt.AlignCenter)
        self.clock_lbl.setStyleSheet(
            "font-family: 'Consolas', monospace; font-size: 24px; font-weight: 700; color: #E2E8F0; border: none;"
        )
        lay.addWidget(self.clock_lbl)

        self.progress = None
        if mode == "timer":
            self.progress = QProgressBar()
            self.progress.setRange(0, 1000)
            self.progress.setValue(1000)
            self.progress.setTextVisible(False)
            self.progress.setStyleSheet(
                f"QProgressBar {{ background-color: {t['border']}; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }}"
                f"QProgressBar::chunk {{ background-color: {t['accent']}; border-radius: 2px; }}"
            )
            lay.addWidget(self.progress)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.toggle_btn = QPushButton("Pause")
        self.toggle_btn.setProperty("class", "AccentBtn")
        self.toggle_btn.setStyleSheet("padding: 5px 10px; font-size: 11px;")
        self.toggle_btn.clicked.connect(self._toggle_run)

        extra_label = "+1m" if mode == "timer" else "Lap"
        self.extra_btn = QPushButton(extra_label)
        self.extra_btn.setProperty("class", "QuickBtn")
        self.extra_btn.setStyleSheet("padding: 5px 8px; font-size: 11px;")
        self.extra_btn.clicked.connect(self._on_extra)

        reset_btn = QPushButton("Reset")
        reset_btn.setProperty("class", "QuickBtn")
        reset_btn.setStyleSheet("padding: 5px 8px; font-size: 11px;")
        reset_btn.clicked.connect(self._reset)

        btn_row.addWidget(self.toggle_btn)
        btn_row.addWidget(self.extra_btn)
        btn_row.addWidget(reset_btn)
        lay.addLayout(btn_row)

        self.lap_lbl = QLabel("")
        self.lap_lbl.setWordWrap(True)
        self.lap_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px; border: none;")
        self.lap_lbl.hide()
        lay.addWidget(self.lap_lbl)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start(50)

    def _format_display(self):
        if self.mode == "timer":
            secs = max(0, int(round(self.remaining)))
            h, rem = divmod(secs, 3600)
            m, s = divmod(rem, 60)
            return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
        m, rem = divmod(self.elapsed, 60.0)
        return f"{int(m):02d}:{rem:05.2f}"

    def _toggle_run(self):
        if self.mode == "timer" and self.finished:
            return
        self.running = not self.running
        self._last_tick = time.monotonic()
        self.toggle_btn.setText("Pause" if self.running else "Resume")
        self.status_lbl.setText("● Running" if self.running else "● Paused")
        color = NEXUS_THEME["status"] if self.running else NEXUS_THEME["paused"]
        self.status_lbl.setStyleSheet(f"color: {color}; font-size: 10px; font-weight: 600; border: none;")

    def _on_extra(self):
        if self.mode == "timer":
            self.remaining += 60.0
            self.total_seconds += 60
            self.finished = False
            self.clock_lbl.setText(self._format_display())
        else:
            self.lap_lbl.setText(f"Last Lap: {self._format_display()}")
            self.lap_lbl.show()

    def _reset(self):
        self._last_tick = time.monotonic()
        self.running = True
        self.finished = False
        if self.mode == "timer":
            self.remaining = float(self.total_seconds)
            if self.progress:
                self.progress.setValue(1000)
        else:
            self.elapsed = 0.0
            self.lap_lbl.hide()
        self.toggle_btn.setText("Pause")
        self.status_lbl.setText("● Running")
        self.status_lbl.setStyleSheet(f"color: {NEXUS_THEME['status']}; font-size: 10px; font-weight: 600; border: none;")
        self.clock_lbl.setText(self._format_display())

    def _on_tick(self):
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        if not self.running:
            return

        if self.mode == "timer":
            self.remaining = max(0.0, self.remaining - dt)
            self.clock_lbl.setText(self._format_display())
            if self.progress and self.total_seconds > 0:
                self.progress.setValue(int(1000 * (self.remaining / self.total_seconds)))
            if self.remaining <= 0 and not self.finished:
                self.finished = True
                self.running = False
                self.status_lbl.setText("● Time's up!")
                self.status_lbl.setStyleSheet(f"color: {NEXUS_THEME['paused']}; font-size: 10px; font-weight: 700; border: none;")
                self.toggle_btn.setText("Done")
                try:
                    import winsound
                    winsound.Beep(1000, 250)
                except Exception:
                    pass
        else:
            self.elapsed += dt
            self.clock_lbl.setText(self._format_display())

    def stop(self):
        self._tick_timer.stop()


class FloatingUtilityPopup(QWidget):
    """Independent always-on-top floating window for Timer/Stopwatch when Nexus is minimized."""

    def __init__(self, utility_widget):
        super().__init__(None)
        self._drag_pos = None
        t = NEXUS_THEME
        self.setWindowTitle("Nexus Timer")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFixedWidth(275)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background-color: {t['surface']}; border: 1px solid {t['accent']}; border-radius: 12px; }}"
        )
        f_lay = QVBoxLayout(frame)
        f_lay.setContentsMargins(10, 8, 10, 10)
        f_lay.setSpacing(6)

        bar = QHBoxLayout()
        bar.setContentsMargins(2, 0, 0, 0)
        lbl = QLabel("NEXUS")
        lbl.setStyleSheet(f"color: {t['muted']}; font-size: 10px; font-weight: 700; letter-spacing: 0.6px; border: none;")
        min_btn = QPushButton("─")
        min_btn.setFixedSize(24, 22)
        min_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {t['text']}; font-size: 12px; }}"
            f"QPushButton:hover {{ background-color: {t['border']}; border-radius: 5px; }}"
        )
        min_btn.clicked.connect(self.showMinimized)

        bar.addWidget(lbl)
        bar.addStretch(1)
        bar.addWidget(min_btn)
        f_lay.addLayout(bar)

        self.content_lay = QVBoxLayout()
        self.content_lay.setContentsMargins(0, 0, 0, 0)
        self.content_lay.addWidget(utility_widget)
        f_lay.addLayout(self.content_lay)
        outer.addWidget(frame)

        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.adjustSize()
            self.move(avail.right() - self.width() - 18, avail.bottom() - self.height() - 18)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


class ReminderToast(QWidget):
    """Gentle always-on-top notification toast for due reminders (works even when Nexus is minimized)."""

    closed = Signal(object)

    def __init__(self, message, auto_close_ms=12000):
        super().__init__(None)
        t = NEXUS_THEME
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFixedWidth(320)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background-color: {t['surface']}; border: 1px solid {t['status']}; border-radius: 12px; }}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        title = QLabel("🔔  Nexus Reminder")
        title.setStyleSheet(f"color: {t['status']}; font-size: 12px; font-weight: 700; border: none;")
        dismiss = QPushButton("Dismiss")
        dismiss.setProperty("class", "QuickBtn")
        dismiss.setStyleSheet("padding: 3px 9px; font-size: 11px;")
        dismiss.clicked.connect(self.close)
        hdr.addWidget(title)
        hdr.addStretch(1)
        hdr.addWidget(dismiss)
        lay.addLayout(hdr)

        msg = QLabel(message)
        msg.setWordWrap(True)
        msg.setStyleSheet("color: #E2E8F0; font-size: 13px; border: none;")
        lay.addWidget(msg)

        outer.addWidget(card)
        self.adjustSize()

        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.move(avail.right() - self.width() - 18, avail.bottom() - self.height() - 18)

        try:
            import winsound
            winsound.Beep(880, 140)
            winsound.Beep(1100, 180)
        except Exception:
            pass

        if auto_close_ms:
            QTimer.singleShot(auto_close_ms, self.close)

    def closeEvent(self, event):
        self.closed.emit(self)
        super().closeEvent(event)
