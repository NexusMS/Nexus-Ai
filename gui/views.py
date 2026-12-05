from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ai.memory import (
    _load_memory,
    _save_memory,
    add_note,
    add_task,
    delete_note,
    delete_task,
    forget_fact,
    remember_fact,
)
from config import NEXUS_THEME, SPOTIFY_PLAYLISTS, USER_NAME
from gui.widgets import ChatBubble


class ChatView(QWidget):
    """Main center conversation stream + floating prompt input bar."""

    send_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_bubble = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.setSpacing(12)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.msg_container = QWidget()
        self.msg_lay = QVBoxLayout(self.msg_container)
        self.msg_lay.setContentsMargins(4, 4, 8, 8)
        self.msg_lay.setSpacing(10)
        self.msg_lay.addStretch(1)

        self.scroll.setWidget(self.msg_container)
        lay.addWidget(self.scroll, 1)

        # Floating input bar
        input_box = QFrame()
        input_box.setObjectName("InputContainer")
        input_lay = QHBoxLayout(input_box)
        input_lay.setContentsMargins(14, 8, 8, 8)
        input_lay.setSpacing(10)

        self.prompt_input = QLineEdit()
        self.prompt_input.setPlaceholderText("Ask Nexus anything or run a PC command...")
        self.prompt_input.returnPressed.connect(self._emit_send)

        self.send_btn = QPushButton("Send")
        self.send_btn.setProperty("class", "AccentBtn")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self._emit_send)

        input_lay.addWidget(self.prompt_input, 1)
        input_lay.addWidget(self.send_btn)
        lay.addWidget(input_box)

        self.add_nexus_banner(
            f"Ready when you are, {USER_NAME}. Ask anything, manage files, or control your PC."
        )

    def _emit_send(self):
        text = self.prompt_input.text().strip()
        if not text:
            return
        self.prompt_input.clear()
        self.send_requested.emit(text)

    def set_busy(self, busy):
        self.send_btn.setEnabled(not busy)
        self.send_btn.setText("Running..." if busy else "Send")

    def add_user_message(self, text):
        bubble = ChatBubble("user", text)
        self._insert_widget(bubble)

    def add_nexus_banner(self, text):
        bubble = ChatBubble("nexus", text)
        self._insert_widget(bubble)
        return bubble

    def start_nexus_stream(self):
        self._active_bubble = ChatBubble("nexus", "")
        self._insert_widget(self._active_bubble)
        return self._active_bubble

    def append_stream_chunk(self, chunk):
        if self._active_bubble is None:
            self.start_nexus_stream()
        self._active_bubble.append_chunk(chunk)
        self._scroll_to_bottom()

    def finish_stream(self):
        if self._active_bubble is not None and not self._active_bubble._raw_text.strip():
            self._active_bubble.set_text("Done.")
        self._active_bubble = None
        self._scroll_to_bottom()

    def clear_messages(self):
        while self.msg_lay.count() > 1:
            item = self.msg_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._active_bubble = None
        self.add_nexus_banner("Cleared our current chat memory, fresh slate bro!")

    def _insert_widget(self, widget):
        self.msg_lay.insertWidget(self.msg_lay.count() - 1, widget)
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        QTimer.singleShot(
            15,
            lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()),
        )


class MemoryView(QWidget):
    """Full Memory v2 inspector: search, add, remove, and view categories/importance/episodes."""

    memory_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        t = NEXUS_THEME
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(12)

        hdr = QLabel("Memory Vault")
        hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #E2E8F0;")
        lay.addWidget(hdr)

        # Add + Filter controls
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)
        self.add_input = QLineEdit()
        self.add_input.setProperty("class", "FieldBox")
        self.add_input.setPlaceholderText("Add a fact to remember (e.g. my exam is next Monday)...")
        self.add_input.returnPressed.connect(self._on_add)

        add_btn = QPushButton("Remember")
        add_btn.setProperty("class", "AccentBtn")
        add_btn.clicked.connect(self._on_add)

        self.search_input = QLineEdit()
        self.search_input.setProperty("class", "FieldBox")
        self.search_input.setPlaceholderText("Filter memories...")
        self.search_input.setFixedWidth(180)
        self.search_input.textChanged.connect(lambda _txt: self.refresh())

        ctrl_row.addWidget(self.add_input, 1)
        ctrl_row.addWidget(add_btn)
        ctrl_row.addWidget(self.search_input)
        lay.addLayout(ctrl_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.list_lay = QVBoxLayout(inner)
        self.list_lay.setContentsMargins(0, 0, 6, 0)
        self.list_lay.setSpacing(8)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        self.refresh()

    def _on_add(self):
        txt = self.add_input.text().strip()
        if not txt:
            return
        remember_fact(txt, quiet=True)
        self.add_input.clear()
        self.refresh()
        self.memory_changed.emit()

    def _on_delete_fact(self, idx_1based):
        forget_fact(str(idx_1based))
        self.refresh()
        self.memory_changed.emit()

    def refresh(self):
        while self.list_lay.count():
            item = self.list_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        t = NEXUS_THEME
        mem = _load_memory()
        facts = mem.get("facts", [])
        episodes = mem.get("episodes", [])
        query = self.search_input.text().strip().lower()

        f_hdr = QLabel(f"Long-Term Facts ({len(facts)})")
        f_hdr.setProperty("class", "SectionHeader")
        self.list_lay.addWidget(f_hdr)

        shown = 0
        for i, fact in enumerate(facts, 1):
            text = fact.get("text", "")
            cat = fact.get("category", "general")
            if query and query not in text.lower() and query not in cat.lower():
                continue
            shown += 1

            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {t['surface']}; border: 1px solid {t['border']}; border-radius: 9px; }}"
            )
            row = QHBoxLayout(card)
            row.setContentsMargins(12, 9, 12, 9)
            row.setSpacing(10)

            info_col = QVBoxLayout()
            info_col.setSpacing(4)

            meta = f"{cat.upper()}  •  Importance {fact.get('importance', 3)}/5  •  {fact.get('updated_at') or fact.get('created_at', '')}"
            meta_lbl = QLabel(meta)
            meta_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 10px; font-weight: 600; border: none;")
            info_col.addWidget(meta_lbl)

            txt_lbl = QLabel(text)
            txt_lbl.setWordWrap(True)
            txt_lbl.setStyleSheet("color: #DCE3EC; font-size: 13px; border: none;")
            info_col.addWidget(txt_lbl)

            if fact.get("previous"):
                prev_lbl = QLabel(f"Updated from: \"{fact['previous']}\"")
                prev_lbl.setWordWrap(True)
                prev_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px; font-style: italic; border: none;")
                info_col.addWidget(prev_lbl)

            row.addLayout(info_col, 1)

            del_btn = QPushButton("Forget")
            del_btn.setProperty("class", "QuickBtn")
            del_btn.setFixedWidth(68)
            del_btn.clicked.connect(lambda _checked=False, idx=i: self._on_delete_fact(idx))
            row.addWidget(del_btn)
            self.list_lay.addWidget(card)

        if shown == 0:
            empty = QLabel("No matching long-term memories found.")
            empty.setStyleSheet(f"color: {t['muted']}; font-size: 12px;")
            self.list_lay.addWidget(empty)

        e_hdr = QLabel(f"Recent PC Actions ({len(episodes)})")
        e_hdr.setProperty("class", "SectionHeader")
        e_hdr.setStyleSheet("font-size: 12px; font-weight: 700; color: #DCE2EC; margin-top: 10px;")
        self.list_lay.addWidget(e_hdr)

        for ep in reversed(episodes[-15:]):
            if query and query not in ep.get("text", "").lower():
                continue
            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['border']}; border-radius: 8px; }}"
            )
            r = QHBoxLayout(card)
            r.setContentsMargins(10, 7, 10, 7)
            ts = QLabel(ep.get("timestamp", ""))
            ts.setStyleSheet(f"color: {t['muted']}; font-size: 11px; border: none;")
            msg = QLabel(ep.get("text", ""))
            msg.setWordWrap(True)
            msg.setStyleSheet(f"color: {t['text']}; font-size: 12px; border: none;")
            r.addWidget(ts)
            r.addWidget(msg, 1)
            self.list_lay.addWidget(card)

        self.list_lay.addStretch(1)


class TasksNotesView(QWidget):
    """Interactive Tasks checklist & Notes board synced with ai/memory.py."""

    data_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        t = NEXUS_THEME
        root = QHBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(14)

        # Tasks column
        tasks_card = QFrame()
        tasks_card.setProperty("class", "PanelCard")
        t_lay = QVBoxLayout(tasks_card)
        t_lay.setContentsMargins(14, 14, 14, 14)
        t_lay.setSpacing(10)

        t_hdr = QLabel("Tasks")
        t_hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #E2E8F0; border: none;")
        t_lay.addWidget(t_hdr)

        t_row = QHBoxLayout()
        self.task_input = QLineEdit()
        self.task_input.setProperty("class", "FieldBox")
        self.task_input.setPlaceholderText("New task...")
        self.task_input.returnPressed.connect(self._add_task)
        t_add_btn = QPushButton("Add")
        t_add_btn.setProperty("class", "AccentBtn")
        t_add_btn.clicked.connect(self._add_task)
        t_row.addWidget(self.task_input, 1)
        t_row.addWidget(t_add_btn)
        t_lay.addLayout(t_row)

        t_scroll = QScrollArea()
        t_scroll.setWidgetResizable(True)
        t_inner = QWidget()
        self.tasks_list_lay = QVBoxLayout(t_inner)
        self.tasks_list_lay.setContentsMargins(0, 0, 4, 0)
        self.tasks_list_lay.setSpacing(6)
        t_scroll.setWidget(t_inner)
        t_lay.addWidget(t_scroll, 1)

        # Notes column
        notes_card = QFrame()
        notes_card.setProperty("class", "PanelCard")
        n_lay = QVBoxLayout(notes_card)
        n_lay.setContentsMargins(14, 14, 14, 14)
        n_lay.setSpacing(10)

        n_hdr = QLabel("Notes")
        n_hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #E2E8F0; border: none;")
        n_lay.addWidget(n_hdr)

        n_row = QHBoxLayout()
        self.note_input = QLineEdit()
        self.note_input.setProperty("class", "FieldBox")
        self.note_input.setPlaceholderText("Quick note...")
        self.note_input.returnPressed.connect(self._add_note)
        n_add_btn = QPushButton("Save")
        n_add_btn.setProperty("class", "AccentBtn")
        n_add_btn.clicked.connect(self._add_note)
        n_row.addWidget(self.note_input, 1)
        n_row.addWidget(n_add_btn)
        n_lay.addLayout(n_row)

        n_scroll = QScrollArea()
        n_scroll.setWidgetResizable(True)
        n_inner = QWidget()
        self.notes_list_lay = QVBoxLayout(n_inner)
        self.notes_list_lay.setContentsMargins(0, 0, 4, 0)
        self.notes_list_lay.setSpacing(6)
        n_scroll.setWidget(n_inner)
        n_lay.addWidget(n_scroll, 1)

        root.addWidget(tasks_card, 1)
        root.addWidget(notes_card, 1)
        self.refresh()

    def _add_task(self):
        txt = self.task_input.text().strip()
        if not txt:
            return
        add_task(txt)
        self.task_input.clear()
        self.refresh()
        self.data_changed.emit()

    def _toggle_task(self, idx0):
        mem = _load_memory()
        if 0 <= idx0 < len(mem["tasks"]):
            mem["tasks"][idx0]["done"] = not mem["tasks"][idx0].get("done", False)
            _save_memory()
        self.refresh()
        self.data_changed.emit()

    def _remove_task(self, idx1):
        delete_task(str(idx1))
        self.refresh()
        self.data_changed.emit()

    def _add_note(self):
        txt = self.note_input.text().strip()
        if not txt:
            return
        add_note(txt)
        self.note_input.clear()
        self.refresh()
        self.data_changed.emit()

    def _remove_note(self, idx1):
        delete_note(str(idx1))
        self.refresh()
        self.data_changed.emit()

    def refresh(self):
        for container in (self.tasks_list_lay, self.notes_list_lay):
            while container.count():
                item = container.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

        t = NEXUS_THEME
        mem = _load_memory()

        tasks = mem.get("tasks", [])
        if not tasks:
            lbl = QLabel("No tasks yet.")
            lbl.setStyleSheet(f"color: {t['muted']}; font-size: 12px;")
            self.tasks_list_lay.addWidget(lbl)
        else:
            for i, task in enumerate(tasks):
                row_w = QFrame()
                row_w.setStyleSheet(
                    f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['border']}; border-radius: 8px; }}"
                )
                r = QHBoxLayout(row_w)
                r.setContentsMargins(10, 7, 10, 7)
                cb = QCheckBox(task.get("text", ""))
                cb.setChecked(bool(task.get("done", False)))
                cb.setStyleSheet(
                    f"QCheckBox {{ color: {t['muted'] if task.get('done') else t['text']}; font-size: 12px; border: none; }}"
                )
                cb.stateChanged.connect(lambda _s, idx=i: self._toggle_task(idx))

                del_b = QPushButton("×")
                del_b.setFixedSize(22, 22)
                del_b.setStyleSheet(f"background: transparent; border: none; color: {t['muted']}; font-size: 14px;")
                del_b.clicked.connect(lambda _c=False, idx=i + 1: self._remove_task(idx))
                r.addWidget(cb, 1)
                r.addWidget(del_b)
                self.tasks_list_lay.addWidget(row_w)

        notes = mem.get("notes", [])
        if not notes:
            lbl = QLabel("No notes yet.")
            lbl.setStyleSheet(f"color: {t['muted']}; font-size: 12px;")
            self.notes_list_lay.addWidget(lbl)
        else:
            for i, note in enumerate(notes):
                row_w = QFrame()
                row_w.setStyleSheet(
                    f"QFrame {{ background-color: {t['bg']}; border: 1px solid {t['border']}; border-radius: 8px; }}"
                )
                r = QHBoxLayout(row_w)
                r.setContentsMargins(10, 7, 10, 7)
                lbl = QLabel(note.get("text", ""))
                lbl.setWordWrap(True)
                lbl.setStyleSheet(f"color: {t['text']}; font-size: 12px; border: none;")

                del_b = QPushButton("×")
                del_b.setFixedSize(22, 22)
                del_b.setStyleSheet(f"background: transparent; border: none; color: {t['muted']}; font-size: 14px;")
                del_b.clicked.connect(lambda _c=False, idx=i + 1: self._remove_note(idx))
                r.addWidget(lbl, 1)
                r.addWidget(del_b)
                self.notes_list_lay.addWidget(row_w)

        self.tasks_list_lay.addStretch(1)
        self.notes_list_lay.addStretch(1)


class ControlsView(QWidget):
    """One-click PC controls, Spotify playlists, system checks, and power actions."""

    command_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        t = NEXUS_THEME
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(14)
        scroll.setWidget(body)

        hdr = QLabel("PC Controls & Shortcuts")
        hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #E2E8F0;")
        lay.addWidget(hdr)

        # Card 1: Audio & Utilities
        audio_card = self._make_card("Audio & Utilities")
        a_lay = audio_card.layout()

        vol_row = QHBoxLayout()
        vol_lbl = QLabel("Volume")
        vol_lbl.setStyleSheet("border: none; font-size: 12px;")
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(50)
        self.vol_pct = QLabel("50%")
        self.vol_pct.setFixedWidth(36)
        self.vol_pct.setStyleSheet("border: none; font-size: 12px;")
        self.vol_slider.valueChanged.connect(lambda v: self.vol_pct.setText(f"{v}%"))
        set_vol_btn = QPushButton("Apply")
        set_vol_btn.setProperty("class", "AccentBtn")
        set_vol_btn.clicked.connect(lambda: self.command_requested.emit(f"set volume to {self.vol_slider.value()}"))
        vol_row.addWidget(vol_lbl)
        vol_row.addWidget(self.vol_slider, 1)
        vol_row.addWidget(self.vol_pct)
        vol_row.addWidget(set_vol_btn)
        a_lay.addLayout(vol_row)

        u_grid = QGridLayout()
        u_grid.setSpacing(8)
        util_buttons = [
            ("Mute", "mute"),
            ("Unmute", "unmute"),
            ("Screenshot", "take screenshot"),
            ("SS + Copy", "take screenshot and copy"),
            ("5m Timer", "start timer for 5 minutes"),
            ("Stopwatch", "start stopwatch"),
        ]
        for idx, (label, cmd) in enumerate(util_buttons):
            btn = QPushButton(label)
            btn.setProperty("class", "QuickBtn")
            btn.clicked.connect(lambda _c=False, c=cmd: self.command_requested.emit(c))
            u_grid.addWidget(btn, idx // 3, idx % 3)
        a_lay.addLayout(u_grid)
        lay.addWidget(audio_card)

        # Card 2: Spotify Playlists & App Launcher
        media_card = self._make_card("Spotify Playlists & Apps")
        m_lay = media_card.layout()

        pl_row = QHBoxLayout()
        pl_row.setSpacing(8)
        for name in SPOTIFY_PLAYLISTS.keys():
            btn = QPushButton(f"▶  {name.upper()}")
            btn.setProperty("class", "QuickBtn")
            btn.clicked.connect(lambda _c=False, n=name: self.command_requested.emit(f"play my {n} playlist"))
            pl_row.addWidget(btn)
        pl_row.addStretch(1)
        m_lay.addLayout(pl_row)

        app_row = QHBoxLayout()
        self.app_input = QLineEdit()
        self.app_input.setProperty("class", "FieldBox")
        self.app_input.setPlaceholderText("App name to open or close (e.g. notepad, discord, chrome)...")
        open_btn = QPushButton("Open App")
        open_btn.setProperty("class", "AccentBtn")
        open_btn.clicked.connect(lambda: self._emit_app("open"))
        close_btn = QPushButton("Close App")
        close_btn.setProperty("class", "QuickBtn")
        close_btn.clicked.connect(lambda: self._emit_app("close"))
        app_row.addWidget(self.app_input, 1)
        app_row.addWidget(open_btn)
        app_row.addWidget(close_btn)
        m_lay.addLayout(app_row)
        lay.addWidget(media_card)

        # Card 3: System Info & Power
        sys_card = self._make_card("System Info & Power")
        s_lay = sys_card.layout()

        s_grid = QGridLayout()
        s_grid.setSpacing(8)
        info_buttons = [
            ("CPU Info", "cpu info"),
            ("RAM Info", "ram info"),
            ("Storage Info", "storage info"),
            ("Battery Info", "battery info"),
            ("Network Info", "network info"),
            ("Full Specs", "full system info"),
        ]
        for idx, (label, cmd) in enumerate(info_buttons):
            btn = QPushButton(label)
            btn.setProperty("class", "QuickBtn")
            btn.clicked.connect(lambda _c=False, c=cmd: self.command_requested.emit(c))
            s_grid.addWidget(btn, idx // 3, idx % 3)
        s_lay.addLayout(s_grid)

        power_row = QHBoxLayout()
        power_row.setSpacing(8)
        for label, cmd, danger in (
            ("Lock PC", "lock pc", False),
            ("Sleep PC", "sleep pc", True),
            ("Close All Apps", "close all apps", True),
            ("Restart PC", "restart pc", True),
            ("Shutdown PC", "shutdown pc", True),
        ):
            btn = QPushButton(label)
            btn.setProperty("class", "DangerBtn" if danger else "QuickBtn")
            btn.clicked.connect(lambda _c=False, c=cmd: self.command_requested.emit(c))
            power_row.addWidget(btn)
        s_lay.addLayout(power_row)
        lay.addWidget(sys_card)

        lay.addStretch(1)

    def _emit_app(self, verb):
        name = self.app_input.text().strip()
        if name:
            self.command_requested.emit(f"{verb} {name}")
            self.app_input.clear()

    @staticmethod
    def _make_card(title_text):
        card = QFrame()
        card.setProperty("class", "PanelCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)
        lbl = QLabel(title_text)
        lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #E2E8F0; border: none;")
        lay.addWidget(lbl)
        return card
