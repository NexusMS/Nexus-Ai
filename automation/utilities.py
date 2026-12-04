import io
import os
import subprocess
import sys
import threading
import time
from datetime import datetime

from config import SCREENSHOTS_DIR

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


def _run_timer_gui(total_seconds):
    import tkinter as tk

    root = tk.Tk()
    root.title("Nexus Timer")
    root.geometry("320x200")
    root.resizable(False, False)
    root.configure(bg="#1e1e2e")

    state = {
        "remaining": float(total_seconds),
        "last_tick": time.monotonic(),
        "running": True,
        "finished": False
    }

    title_label = tk.Label(
        root, text=f"Timer ({format_duration(total_seconds)})",
        font=("Segoe UI", 11), bg="#1e1e2e", fg="#a6adc8"
    )
    title_label.pack(pady=(14, 4))

    time_label = tk.Label(
        root, text=_format_clock(total_seconds),
        font=("Consolas", 36, "bold"), bg="#1e1e2e", fg="#cdd6f4"
    )
    time_label.pack(pady=6)

    status_label = tk.Label(
        root, text="Running",
        font=("Segoe UI", 10), bg="#1e1e2e", fg="#89b4fa"
    )
    status_label.pack(pady=(0, 8))

    btn_frame = tk.Frame(root, bg="#1e1e2e")
    btn_frame.pack(pady=4)

    def toggle_pause():
        if state["finished"]:
            return
        state["running"] = not state["running"]
        state["last_tick"] = time.monotonic()
        pause_btn.config(text="Resume" if not state["running"] else "Pause")
        status_label.config(
            text="Paused" if not state["running"] else "Running",
            fg="#f9e2af" if not state["running"] else "#89b4fa"
        )

    def reset_timer():
        state["remaining"] = float(total_seconds)
        state["last_tick"] = time.monotonic()
        state["running"] = True
        state["finished"] = False
        pause_btn.config(text="Pause", state="normal")
        time_label.config(text=_format_clock(total_seconds), fg="#cdd6f4")
        status_label.config(text="Running", fg="#89b4fa")

    pause_btn = tk.Button(
        btn_frame, text="Pause", width=10, command=toggle_pause,
        bg="#313244", fg="#cdd6f4", relief="flat", font=("Segoe UI", 10)
    )
    pause_btn.pack(side="left", padx=6)

    reset_btn = tk.Button(
        btn_frame, text="Reset", width=10, command=reset_timer,
        bg="#313244", fg="#cdd6f4", relief="flat", font=("Segoe UI", 10)
    )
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
                time_label.config(text="00:00", fg="#a6e3a1")
                status_label.config(text="Time's Up!", fg="#a6e3a1")
                pause_btn.config(state="disabled")
                root.attributes("-topmost", True)
                threading.Thread(target=_play_timer_alert, daemon=True).start()
            else:
                time_label.config(text=_format_clock(int(state["remaining"] + 0.99)))
        else:
            state["last_tick"] = now

        root.after(150, tick)

    root.after(150, tick)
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


def _run_stopwatch_gui():
    import tkinter as tk

    root = tk.Tk()
    root.title("Nexus Stopwatch")
    root.geometry("340x270")
    root.resizable(False, False)
    root.configure(bg="#1e1e2e")

    state = {
        "elapsed": 0.0,
        "last_tick": time.monotonic(),
        "running": True,
        "laps": []
    }

    tk.Label(
        root, text="Stopwatch",
        font=("Segoe UI", 11), bg="#1e1e2e", fg="#a6adc8"
    ).pack(pady=(12, 2))

    time_label = tk.Label(
        root, text="00:00.00",
        font=("Consolas", 34, "bold"), bg="#1e1e2e", fg="#cdd6f4"
    )
    time_label.pack(pady=4)

    btn_frame = tk.Frame(root, bg="#1e1e2e")
    btn_frame.pack(pady=6)

    def toggle_run():
        state["running"] = not state["running"]
        state["last_tick"] = time.monotonic()
        start_btn.config(text="Pause" if state["running"] else "Resume")

    def add_lap():
        if state["elapsed"] <= 0:
            return
        lap_num = len(state["laps"]) + 1
        lap_text = f"Lap {lap_num}: {_format_stopwatch(state['elapsed'])}"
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

    start_btn = tk.Button(
        btn_frame, text="Pause", width=8, command=toggle_run,
        bg="#313244", fg="#cdd6f4", relief="flat", font=("Segoe UI", 10)
    )
    start_btn.pack(side="left", padx=4)

    lap_btn = tk.Button(
        btn_frame, text="Lap", width=8, command=add_lap,
        bg="#313244", fg="#cdd6f4", relief="flat", font=("Segoe UI", 10)
    )
    lap_btn.pack(side="left", padx=4)

    reset_btn = tk.Button(
        btn_frame, text="Reset", width=8, command=reset_sw,
        bg="#313244", fg="#cdd6f4", relief="flat", font=("Segoe UI", 10)
    )
    reset_btn.pack(side="left", padx=4)

    lap_box = tk.Listbox(
        root, height=4, bg="#181825", fg="#cdd6f4",
        relief="flat", font=("Consolas", 10), selectbackground="#313244"
    )
    lap_box.pack(fill="x", padx=20, pady=(6, 10))

    def tick():
        now = time.monotonic()
        if state["running"]:
            state["elapsed"] += (now - state["last_tick"])
            time_label.config(text=_format_stopwatch(state["elapsed"]))
        state["last_tick"] = now
        root.after(50, tick)

    root.after(50, tick)
    root.mainloop()


def start_stopwatch():
    """Opens a live visual Stopwatch window."""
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
