import re
import sys
import threading
import urllib.request

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizeGrip,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ai.llm import clear_chat_history
from ai.memory import get_due_reminders, record_episode
from config import ASSISTANT_NAME, MODEL, NEXUS_THEME, OLLAMA_URL, SPOTIFY_PLAYLISTS, VERSION
from core.ui_bridge import run_command_async, set_confirm_handler, set_utility_handler
from gui.theme import build_stylesheet, make_nexus_icon, make_nexus_pixmap
from gui.views import ChatView, ControlsView, MemoryView, TasksNotesView
from gui.widgets import (
    ConfirmDialog,
    FloatingUtilityPopup,
    ReminderToast,
    RightDrawer,
    SystemVitalsCard,
    TimerStopwatchWidget,
)


class _BridgeSignals(QObject):
    chunk_received = Signal(str)
    command_finished = Signal(bool)
    confirm_requested = Signal(str, object)
    ollama_status = Signal(bool)
    utility_requested = Signal(str, int)


class _TopBar(QFrame):
    """Custom frameless draggable header bar with branding, Ollama status pill & window controls."""

    def __init__(self, parent_window):
        super().__init__(parent_window)
        self._win = parent_window
        self._drag_pos = None
        self.setObjectName("TopBar")
        self.setFixedHeight(48)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 10, 0)
        lay.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(make_nexus_pixmap(20))
        lay.addWidget(logo)

        title = QLabel(f"{ASSISTANT_NAME.upper()} {VERSION}")
        title.setObjectName("AppTitle")
        lay.addWidget(title)

        self.status_pill = QLabel(f"●  Checking • {MODEL}")
        self.status_pill.setObjectName("StatusPill")
        self.status_pill.setFixedHeight(24)
        lay.addWidget(self.status_pill, 0, Qt.AlignVCenter)

        lay.addStretch(1)

        self.drawer_btn = QPushButton("Recent Activity")
        self.drawer_btn.setProperty("class", "QuickBtn")
        self.drawer_btn.setCursor(Qt.PointingHandCursor)
        self.drawer_btn.clicked.connect(parent_window.toggle_right_drawer)
        lay.addWidget(self.drawer_btn, 0, Qt.AlignVCenter)

        self.mini_btn = QPushButton("Mini")
        self.mini_btn.setProperty("class", "QuickBtn")
        self.mini_btn.setCursor(Qt.PointingHandCursor)
        self.mini_btn.clicked.connect(parent_window.toggle_mini_mode)
        lay.addWidget(self.mini_btn, 0, Qt.AlignVCenter)

        self.shutdown_btn = QPushButton("Shutdown")
        self.shutdown_btn.setProperty("class", "DangerBtn")
        self.shutdown_btn.setCursor(Qt.PointingHandCursor)
        self.shutdown_btn.clicked.connect(parent_window.shutdown_nexus)
        lay.addWidget(self.shutdown_btn, 0, Qt.AlignVCenter)

        min_btn = QPushButton("─")
        min_btn.setProperty("class", "WinBtn")
        min_btn.setFixedSize(34, 28)
        min_btn.clicked.connect(parent_window.showMinimized)

        max_btn = QPushButton("□")
        max_btn.setProperty("class", "WinBtn")
        max_btn.setFixedSize(34, 28)
        max_btn.clicked.connect(parent_window.toggle_maximize)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("CloseBtn")
        close_btn.setProperty("class", "WinBtn")
        close_btn.setFixedSize(34, 28)
        close_btn.clicked.connect(parent_window.close)

        lay.addWidget(min_btn)
        lay.addWidget(max_btn)
        lay.addWidget(close_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._win.isMaximized():
            self._drag_pos = event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self._win.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._win.toggle_maximize()


class NexusWindow(QMainWindow):
    """Main Nexus 1.4v Desktop GUI window matching NEXUS_THEME."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{ASSISTANT_NAME} {VERSION}")
        self.setWindowIcon(make_nexus_icon(32))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.resize(1160, 720)
        self.setMinimumSize(940, 600)
        self._mini_mode = False
        self._full_geometry = None
        self._last_cmd_launched_external = False

        self._signals = _BridgeSignals()
        self._signals.chunk_received.connect(self._on_chunk)
        self._signals.command_finished.connect(self._on_command_finished)
        self._signals.confirm_requested.connect(self._on_confirm_dialog)
        self._signals.ollama_status.connect(self._update_status_pill)
        self._signals.utility_requested.connect(self._open_utility_widget)

        self._busy = False
        self._active_utility = None
        self._floating_utility = None
        self._toasts = []
        set_confirm_handler(self._gui_confirm_handler)
        set_utility_handler(lambda kind, val: self._signals.utility_requested.emit(kind, val))

        root_frame = QFrame()
        root_frame.setObjectName("RootFrame")
        self.setCentralWidget(root_frame)

        outer_lay = QVBoxLayout(root_frame)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.top_bar = _TopBar(self)
        outer_lay.addWidget(self.top_bar)

        # Main 3-column body
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)

        self.left_sidebar = self._build_left_sidebar()
        body_row.addWidget(self.left_sidebar)

        # Center Stack
        self.stack = QStackedWidget()
        self.chat_view = ChatView()
        self.memory_view = MemoryView()
        self.tasks_view = TasksNotesView()
        self.controls_view = ControlsView()

        self.stack.addWidget(self.chat_view)
        self.stack.addWidget(self.memory_view)
        self.stack.addWidget(self.tasks_view)
        self.stack.addWidget(self.controls_view)
        body_row.addWidget(self.stack, 1)

        # Right Collapsible Drawer
        self.right_drawer = RightDrawer()
        body_row.addWidget(self.right_drawer)

        outer_lay.addLayout(body_row, 1)

        # Bottom-right resize grip
        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 4, 2)
        grip_row.addStretch(1)
        grip_row.addWidget(QSizeGrip(self))
        outer_lay.addLayout(grip_row)

        # Wire view signals
        self.chat_view.send_requested.connect(self.run_user_command)
        self.controls_view.command_requested.connect(lambda cmd: self.run_user_command(cmd, switch_to_chat=True))
        self.memory_view.memory_changed.connect(self.right_drawer.refresh)
        self.tasks_view.data_changed.connect(self.right_drawer.refresh)

        self._select_tab(0)
        self._check_ollama_async()
        self._ollama_timer = QTimer(self)
        self._ollama_timer.timeout.connect(self._check_ollama_async)
        self._ollama_timer.start(15000)

        self._reminder_timer = QTimer(self)
        self._reminder_timer.timeout.connect(self._check_due_reminders)
        self._reminder_timer.start(4000)

    def _build_left_sidebar(self):
        bar = QFrame()
        bar.setObjectName("LeftSidebar")
        bar.setFixedWidth(220)

        lay = QVBoxLayout(bar)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        # Navigation buttons
        nav_labels = [
            ("💬  Chat", 0),
            ("🧠  Memory", 1),
            ("☑   Tasks && Notes", 2),
            ("⚙   PC Controls", 3),
        ]
        self._nav_buttons = []
        for label, idx in nav_labels:
            btn = QPushButton(label)
            btn.setProperty("class", "NavBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, i=idx: self._select_tab(i))
            lay.addWidget(btn)
            self._nav_buttons.append(btn)

        # Live System Vitals Card
        self.vitals_card = SystemVitalsCard()
        lay.addWidget(self.vitals_card)

        # Quick Actions Card
        qa_card = QFrame()
        qa_card.setStyleSheet(
            f"QFrame {{ background-color: {NEXUS_THEME['bg']}; border: 1px solid {NEXUS_THEME['border']}; border-radius: 10px; }}"
        )
        qa_lay = QVBoxLayout(qa_card)
        qa_lay.setContentsMargins(12, 10, 12, 12)
        qa_lay.setSpacing(7)

        qa_hdr = QLabel("Quick Actions")
        qa_hdr.setStyleSheet("font-size: 12px; font-weight: 700; color: #DCE2EC; border: none;")
        qa_lay.addWidget(qa_hdr)

        first_playlist = next(iter(SPOTIFY_PLAYLISTS.keys()), None)
        spotify_cmd = f"play my {first_playlist} playlist" if first_playlist else "open spotify"

        quick_specs = [
            ("Screenshot", lambda: self.run_user_command("take screenshot", switch_to_chat=True)),
            ("Play Spotify", lambda: self.run_user_command(spotify_cmd, switch_to_chat=True)),
            ("Clear Chat", self._clear_chat),
            ("Show Memories", lambda: self._select_tab(1)),
            ("Discord", lambda: self.run_user_command("open discord", switch_to_chat=True)),
            ("MJ", lambda: self.run_user_command("open mj", switch_to_chat=True)),
        ]
        for label, handler in quick_specs:
            btn = QPushButton(label)
            btn.setProperty("class", "QuickBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(handler)
            qa_lay.addWidget(btn)

        lay.addWidget(qa_card)
        lay.addStretch(1)
        return bar

    def _select_tab(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if index == 1:
            self.memory_view.refresh()
        elif index == 2:
            self.tasks_view.refresh()

    def toggle_right_drawer(self):
        self.right_drawer.setVisible(not self.right_drawer.isVisible())

    def toggle_mini_mode(self):
        self.set_mini_mode(not self._mini_mode)

    def set_mini_mode(self, enabled):
        if enabled == self._mini_mode:
            return
        self._mini_mode = enabled
        if enabled:
            if not self.isMaximized():
                self._full_geometry = self.geometry()
            self.showNormal()
            self._select_tab(0)
            self.left_sidebar.hide()
            self.right_drawer.hide()
            self.top_bar.drawer_btn.hide()
            self.top_bar.status_pill.hide()
            self.top_bar.mini_btn.setText("Expand")
            self.setMinimumSize(440, 240)
            w, h = 500, 300
            self.resize(w, h)
            screen = QApplication.primaryScreen()
            if screen is not None:
                avail = screen.availableGeometry()
                self.move(avail.right() - w - 16, avail.bottom() - h - 16)
        else:
            self.left_sidebar.show()
            self.right_drawer.show()
            self.top_bar.drawer_btn.show()
            self.top_bar.status_pill.show()
            self.top_bar.mini_btn.setText("Mini")
            self.setMinimumSize(940, 600)
            if self._full_geometry is not None:
                self.setGeometry(self._full_geometry)
            else:
                self.resize(1160, 720)

    def toggle_maximize(self):
        if self._mini_mode:
            self.set_mini_mode(False)
            return
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _clear_chat(self):
        clear_chat_history()
        self.chat_view.clear_messages()
        self._select_tab(0)

    def run_user_command(self, text, switch_to_chat=False):
        cmd = text.strip()
        if not cmd or self._busy:
            return
        if switch_to_chat:
            self._select_tab(0)

        self._busy = True
        self._last_cmd_launched_external = bool(
            re.match(r"^(?:(?:please|can you|could you)\s+)*(?:open|launch|start|run|play|search)\b", cmd, re.IGNORECASE)
            and not re.search(r"\b(?:timer|stopwatch)\b", cmd, re.IGNORECASE)
        )
        self.chat_view.set_busy(True)
        self.chat_view.add_user_message(cmd)
        self.chat_view.start_nexus_stream()

        run_command_async(
            cmd,
            on_chunk=lambda c: self._signals.chunk_received.emit(c),
            on_done=lambda cont: self._signals.command_finished.emit(bool(cont)),
            on_error=lambda err: (
                self._signals.chunk_received.emit(f"\nError: {err}\n"),
                self._signals.command_finished.emit(True),
            ),
        )

    def _on_chunk(self, chunk):
        self.chat_view.append_stream_chunk(chunk)

    def _on_command_finished(self, should_continue):
        self._busy = False
        self.chat_view.set_busy(False)
        self.chat_view.finish_stream()
        self.right_drawer.refresh()
        self.memory_view.refresh()
        self.tasks_view.refresh()
        if should_continue and self._last_cmd_launched_external:
            self._last_cmd_launched_external = False
            self.set_mini_mode(True)
        if not should_continue:
            QTimer.singleShot(350, self.close)

    def _gui_confirm_handler(self, prompt):
        """Called from worker thread by core.ui_bridge.confirm_action; marshals dialog onto GUI thread."""
        done_event = threading.Event()
        result_box = {"ok": False, "event": done_event}
        self._signals.confirm_requested.emit(prompt, result_box)
        done_event.wait()
        return result_box["ok"]

    def _on_confirm_dialog(self, prompt, result_box):
        dlg = ConfirmDialog(prompt, parent=self)
        result_box["ok"] = dlg.exec() == ConfirmDialog.Accepted
        result_box["event"].set()

    def _check_ollama_async(self):
        tags_url = OLLAMA_URL.rsplit("/api/", 1)[0] + "/api/tags"

        def _probe():
            ok = False
            try:
                req = urllib.request.Request(tags_url, method="GET")
                with urllib.request.urlopen(req, timeout=2):
                    ok = True
            except Exception:
                ok = False
            self._signals.ollama_status.emit(ok)

        threading.Thread(target=_probe, daemon=True).start()

    def _update_status_pill(self, online):
        pill = self.top_bar.status_pill
        if online:
            pill.setText(f"●  Online • {MODEL}")
            pill.setProperty("offline", False)
        else:
            pill.setText(f"●  Offline • {MODEL}")
            pill.setProperty("offline", True)
        pill.style().unpolish(pill)
        pill.style().polish(pill)

    def shutdown_nexus(self):
        """Cleanly saves session summary and exits the Nexus GUI."""
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _open_utility_widget(self, kind, value):
        self._close_utility_widget()
        self._active_utility = TimerStopwatchWidget(mode=kind, total_seconds=value)
        self._active_utility.close_requested.connect(self._close_utility_widget)
        if self.isMinimized():
            self._detach_utility_popup()
        else:
            self.right_drawer.show()
            self.right_drawer.dock_utility_widget(self._active_utility)

    def _detach_utility_popup(self):
        if self._active_utility is None:
            return
        self.right_drawer.clear_utility_slot()
        if self._floating_utility is not None:
            self._floating_utility.close()
        self._floating_utility = FloatingUtilityPopup(self._active_utility)
        self._floating_utility.show()

    def _dock_utility_back(self):
        if self._active_utility is None:
            return
        if self._floating_utility is not None:
            self._active_utility.setParent(None)
            self._floating_utility.close()
            self._floating_utility = None
        self.right_drawer.dock_utility_widget(self._active_utility)

    def _close_utility_widget(self):
        self.right_drawer.clear_utility_slot()
        if self._floating_utility is not None:
            self._floating_utility.close()
            self._floating_utility = None
        if self._active_utility is not None:
            self._active_utility.stop()
            self._active_utility.deleteLater()
            self._active_utility = None

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange and self._active_utility is not None:
            if self.isMinimized():
                self._detach_utility_popup()
            else:
                self._dock_utility_back()
        super().changeEvent(event)

    def _check_due_reminders(self):
        due_list = get_due_reminders()
        if not due_list:
            return
        for msg in due_list:
            toast = ReminderToast(msg)
            toast.closed.connect(lambda t: self._toasts.remove(t) if t in self._toasts else None)
            self._toasts.append(toast)
            toast.show()
            self.chat_view.add_nexus_banner(f"🔔 Reminder: {msg}")
            record_episode(f"Reminder: {msg}")
        self.right_drawer.refresh()

    def closeEvent(self, event):
        from ai.llm import flush_session_summary
        flush_session_summary()
        self._close_utility_widget()
        for t in list(self._toasts):
            t.close()
        set_confirm_handler(None)
        set_utility_handler(None)
        super().closeEvent(event)


def launch_gui():
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Nexus.AI.1.4v")
    except Exception:
        pass
    app = QApplication.instance() or QApplication(sys.argv)
    app.setWindowIcon(make_nexus_icon(32))
    app.setStyleSheet(build_stylesheet())
    win = NexusWindow()
    win.show()
    return app.exec()
