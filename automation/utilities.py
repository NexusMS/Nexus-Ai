import io
import os
import subprocess
import sys
import threading
import time
from datetime import datetime

from config import SCREENSHOTS_DIR, NEXUS_THEME

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ==============================
# SCREENSHOT
# ==============================

def _copy_image_to_clipboard(image):
    """Copies a PIL Image to the Windows clipboard as a DIB bitmap."""
    import win32clipboard

    output = io.BytesIO()
    image.convert("RGB").save(output, "BMP")
    # Strip the 14-byte BMP file header to get raw CF_DIB data
    dib_data = output.getvalue()[14:]

    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, dib_data)
    finally:
        win32clipboard.CloseClipboard()


def get_clipboard_text(max_chars=4000):
    """Reads text safely from the Windows clipboard on demand (capped for fast LLM speed)."""
    try:
        import win32clipboard
        import win32con

        win32clipboard.OpenClipboard()
        try:
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                if isinstance(data, str):
                    return data[:max_chars], len(data) > max_chars
            return "", False
        finally:
            win32clipboard.CloseClipboard()
    except Exception:
        return "", False


def take_screenshot(copy_to_clipboard=False):
    """Captures the screen, saves a PNG into SCREENSHOTS_DIR, and optionally copies it to clipboard."""
    try:
        from PIL import ImageGrab
    except ImportError:
        print("Nexus: Pillow is required for screenshots. Install with: pip install Pillow")
        return

    try:
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        file_path = os.path.join(SCREENSHOTS_DIR, f"nexus_ss_{timestamp}.png")

        try:
            image = ImageGrab.grab(all_screens=True)
        except Exception:
            image = ImageGrab.grab()

        image.save(file_path, "PNG")
        print(f"Nexus: Screenshot saved to {file_path}.")

        if copy_to_clipboard:
            try:
                _copy_image_to_clipboard(image)
                print("Nexus: Screenshot copied to clipboard.")
            except Exception as error:
                print(f"Nexus: Screenshot saved, but couldn't copy to clipboard: {error}")

    except Exception as error:
        print(f"Nexus: Couldn't take screenshot: {error}")


# ==============================
# TIMER (LIVE GUI WINDOW)
# ==============================

def format_duration(total_seconds):
    total_seconds = max(0, int(round(total_seconds)))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)

    parts = []
    if hours:
        parts.append(f"{hours} hr")
    if minutes:
        parts.append(f"{minutes} min")
    if seconds or not parts:
        parts.append(f"{seconds} sec")
    return " ".join(parts)


def _format_clock(total_seconds):
    total_seconds = max(0, int(total_seconds))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _play_timer_alert():
    try:
        import winsound
        winsound.Beep(1000, 300)
        winsound.Beep(1200, 400)
    except Exception:
        pass


def _apply_dark_titlebar(root):
    """Requests Windows dark title bar for the Tkinter window when supported."""
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def _make_button(parent, text, command, primary=False, width=10):
    import tkinter as tk

    bg = NEXUS_THEME["accent"] if primary else NEXUS_THEME["border"]
    hover_bg = NEXUS_THEME["accent_hover"] if primary else "#363346"
    fg = NEXUS_THEME["accent_text"] if primary else NEXUS_THEME["text"]

    btn = tk.Button(
        parent,
        text=text,
        width=width,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        disabledforeground=NEXUS_THEME["muted"],
        relief="flat",
        bd=0,
        pady=6,
        cursor="hand2",
        font=("Segoe UI", 10, "bold" if primary else "normal")
    )
    btn.bind("<Enter>", lambda _e: btn.config(bg=hover_bg) if btn["state"] != "disabled" else None)
    btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
    return btn


def _run_timer_gui(total_seconds, auto_close_ms=None):
    import tkinter as tk

    t = NEXUS_THEME
    root = tk.Tk()
    root.title("Nexus Timer")
    root.geometry("360x250")
    root.resizable(False, False)
    root.configure(bg=t["bg"])
    _apply_dark_titlebar(root)

    # Obsidian card with Phantom 1px border
    card = tk.Frame(
        root, bg=t["surface"],
        highlightbackground=t["border"], highlightthickness=1
    )
    card.pack(fill="both", expand=True, padx=14, pady=14)

    state = {
        "remaining": float(total_seconds),
        "last_tick": time.monotonic(),
        "running": True,
        "finished": False,
        "after_id": None
    }

    # Header bar: "NEXUS TIMER" on left, live status on right
    header = tk.Frame(card, bg=t["surface"])
    header.pack(fill="x", padx=16, pady=(14, 2))

    tk.Label(
        header, text=f"NEXUS  \u2022  {format_duration(total_seconds).upper()}",
        font=("Segoe UI", 9, "bold"), bg=t["surface"], fg=t["muted"]
    ).pack(side="left")

    status_label = tk.Label(
        header, text="\u25cf Running",
        font=("Segoe UI", 9, "bold"), bg=t["surface"], fg=t["status"]
    )
    status_label.pack(side="right")

    # Main countdown digits
    time_label = tk.Label(
        card, text=_format_clock(total_seconds),
        font=("Consolas", 38, "bold"), bg=t["surface"], fg=t["text"]
    )
    time_label.pack(pady=(10, 8))

    # Smooth progress bar (Phantom track + Ultraviolet fill)
    bar_width = 292
    progress_canvas = tk.Canvas(
        card, width=bar_width, height=6,
        bg=t["border"], highlightthickness=0
    )
    progress_canvas.pack(pady=(0, 14))
    progress_fill = progress_canvas.create_rectangle(
        0, 0, bar_width, 6, fill=t["accent"], width=0
    )

    btn_frame = tk.Frame(card, bg=t["surface"])
    btn_frame.pack(pady=(2, 12))

    def toggle_pause():
        if state["finished"]:
            return
        state["running"] = not state["running"]
        state["last_tick"] = time.monotonic()
        pause_btn.config(text="Resume" if not state["running"] else "Pause")
        status_label.config(
            text="\u25cf Paused" if not state["running"] else "\u25cf Running",
            fg=t["paused"] if not state["running"] else t["status"]
        )

    def reset_timer():
        state["remaining"] = float(total_seconds)
        state["last_tick"] = time.monotonic()
        state["running"] = True
        state["finished"] = False
        pause_btn.config(text="Pause", state="normal", bg=t["accent"])
        time_label.config(text=_format_clock(total_seconds), fg=t["text"])
        status_label.config(text="\u25cf Running", fg=t["status"])
        progress_canvas.coords(progress_fill, 0, 0, bar_width, 6)
        progress_canvas.itemconfig(progress_fill, fill=t["accent"])

    pause_btn = _make_button(btn_frame, "Pause", toggle_pause, primary=True, width=11)
    pause_btn.pack(side="left", padx=6)

    reset_btn = _make_button(btn_frame, "Reset", reset_timer, primary=False, width=11)
    reset_btn.pack(side="left", padx=6)

    def tick():
        now = time.monotonic()
        if state["running"] and not state["finished"]:
            state["remaining"] -= (now - state["last_tick"])
            state["last_tick"] = now

            if state["remaining"] <= 0:
                state["remaining"] = 0
                state["finished"] = True
                state["running"] = False
                time_label.config(text="00:00", fg=t["status"])
                status_label.config(text="\u25cf Time's Up!", fg=t["status"])
                pause_btn.config(state="disabled", bg=t["border"])
                progress_canvas.coords(progress_fill, 0, 0, 0, 6)
                root.attributes("-topmost", True)
                threading.Thread(target=_play_timer_alert, daemon=True).start()
            else:
                time_label.config(text=_format_clock(int(state["remaining"] + 0.99)))
                ratio = max(0.0, min(1.0, state["remaining"] / total_seconds))
                progress_canvas.coords(progress_fill, 0, 0, int(bar_width * ratio), 6)
        else:
            state["last_tick"] = now

        state["after_id"] = root.after(100, tick)

    def on_close():
        if state["after_id"] is not None:
            root.after_cancel(state["after_id"])
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    state["after_id"] = root.after(100, tick)
    if auto_close_ms is not None:
        root.after(auto_close_ms, on_close)
    root.mainloop()


def start_timer(seconds):
    """Opens a live visual Timer window for the given duration."""
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        print("Nexus: Please provide a valid duration (for example: 'start timer for 10 mins').")
        return

    if seconds <= 0:
        print("Nexus: Timer duration must be greater than 0 seconds.")
        return

    from core.ui_bridge import launch_utility_in_ui
    if launch_utility_in_ui("timer", seconds):
        print(f"Nexus: Started timer for {format_duration(seconds)}.")
        return

    try:
        subprocess.Popen(
            [sys.executable, "-m", "automation.utilities", "--timer", str(seconds)],
            cwd=PROJECT_ROOT
        )
        print(f"Nexus: Opening live timer for {format_duration(seconds)}.")
    except Exception as error:
        print(f"Nexus: Couldn't open timer window: {error}")


# ==============================
# STOPWATCH (LIVE GUI WINDOW)
# ==============================

def _format_stopwatch(elapsed):
    minutes, rem = divmod(elapsed, 60)
    hours, minutes = divmod(int(minutes), 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{rem:05.2f}"
    return f"{minutes:02d}:{rem:05.2f}"


def _run_stopwatch_gui(auto_close_ms=None):
    import tkinter as tk

    t = NEXUS_THEME
    root = tk.Tk()
    root.title("Nexus Stopwatch")
    root.geometry("360x320")
    root.resizable(False, False)
    root.configure(bg=t["bg"])
    _apply_dark_titlebar(root)

    card = tk.Frame(
        root, bg=t["surface"],
        highlightbackground=t["border"], highlightthickness=1
    )
    card.pack(fill="both", expand=True, padx=14, pady=14)

    state = {
        "elapsed": 0.0,
        "last_tick": time.monotonic(),
        "running": True,
        "laps": [],
        "after_id": None
    }

    header = tk.Frame(card, bg=t["surface"])
    header.pack(fill="x", padx=16, pady=(14, 2))

    tk.Label(
        header, text="NEXUS  \u2022  STOPWATCH",
        font=("Segoe UI", 9, "bold"), bg=t["surface"], fg=t["muted"]
    ).pack(side="left")

    status_label = tk.Label(
        header, text="\u25cf Running",
        font=("Segoe UI", 9, "bold"), bg=t["surface"], fg=t["status"]
    )
    status_label.pack(side="right")

    time_label = tk.Label(
        card, text="00:00.00",
        font=("Consolas", 36, "bold"), bg=t["surface"], fg=t["text"]
    )
    time_label.pack(pady=(8, 10))

    btn_frame = tk.Frame(card, bg=t["surface"])
    btn_frame.pack(pady=4)

    def toggle_run():
        state["running"] = not state["running"]
        state["last_tick"] = time.monotonic()
        start_btn.config(text="Pause" if state["running"] else "Resume")
        status_label.config(
            text="\u25cf Running" if state["running"] else "\u25cf Paused",
            fg=t["status"] if state["running"] else t["paused"]
        )

    def add_lap():
        if state["elapsed"] <= 0:
            return
        lap_num = len(state["laps"]) + 1
        lap_text = f"  Lap {lap_num:02d}   {_format_stopwatch(state['elapsed'])}"
        state["laps"].append(lap_text)
        lap_box.insert(0, lap_text)

    def reset_sw():
        state["elapsed"] = 0.0
        state["last_tick"] = time.monotonic()
        state["running"] = False
        state["laps"].clear()
        lap_box.delete(0, tk.END)
        time_label.config(text="00:00.00")
        start_btn.config(text="Start")
        status_label.config(text="\u25cf Ready", fg=t["muted"])

    start_btn = _make_button(btn_frame, "Pause", toggle_run, primary=True, width=8)
    start_btn.pack(side="left", padx=4)

    lap_btn = _make_button(btn_frame, "Lap", add_lap, primary=False, width=8)
    lap_btn.pack(side="left", padx=4)

    reset_btn = _make_button(btn_frame, "Reset", reset_sw, primary=False, width=8)
    reset_btn.pack(side="left", padx=4)

    lap_container = tk.Frame(
        card, bg=t["bg"],
        highlightbackground=t["border"], highlightthickness=1
    )
    lap_container.pack(fill="both", expand=True, padx=18, pady=(10, 14))

    lap_box = tk.Listbox(
        lap_container, height=4, bg=t["bg"], fg=t["text"],
        relief="flat", bd=0, highlightthickness=0,
        font=("Consolas", 10), selectbackground=t["border"],
        selectforeground=t["status"]
    )
    lap_box.pack(fill="both", expand=True, padx=4, pady=4)

    def tick():
        now = time.monotonic()
        if state["running"]:
            state["elapsed"] += (now - state["last_tick"])
            time_label.config(text=_format_stopwatch(state["elapsed"]))
        state["last_tick"] = now
        state["after_id"] = root.after(50, tick)

    def on_close():
        if state["after_id"] is not None:
            root.after_cancel(state["after_id"])
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    state["after_id"] = root.after(50, tick)
    if auto_close_ms is not None:
        root.after(auto_close_ms, on_close)
    root.mainloop()


def start_stopwatch():
    """Opens a live visual Stopwatch window."""
    from core.ui_bridge import launch_utility_in_ui
    if launch_utility_in_ui("stopwatch", 0):
        print("Nexus: Started live stopwatch.")
        return

    try:
        subprocess.Popen(
            [sys.executable, "-m", "automation.utilities", "--stopwatch"],
            cwd=PROJECT_ROOT
        )
        print("Nexus: Opening live stopwatch.")
    except Exception as error:
        print(f"Nexus: Couldn't open stopwatch window: {error}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--timer":
        _run_timer_gui(int(sys.argv[2]))
    elif len(sys.argv) >= 2 and sys.argv[1] == "--stopwatch":
        _run_stopwatch_gui()
