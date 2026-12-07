
import ctypes
import json
import re
import subprocess
import time
import webbrowser
import os
import shutil
import winreg
import psutil

from config import MJ_WEBSITE_URL


# Favourite websites
websites = {
    "youtube": "https://www.youtube.com",
    "spotify": "https://open.spotify.com",
    "gemini": "https://gemini.google.com",
    "chatgpt": "https://chatgpt.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "instagram": "https://www.instagram.com",
    "gmail": "https://mail.google.com",
    "mj": MJ_WEBSITE_URL
}


# Desktop applications
def open_notepad():
    try:
        subprocess.Popen(["notepad.exe"])
        print("Nexus: Launching Notepad.")
    except OSError:
        print("Nexus: Couldn't open Notepad.")


def open_calculator():
    try:
        subprocess.Popen(["calc.exe"])
        print("Nexus: Launching Calculator.")
    except OSError:
        print("Nexus: Couldn't open Calculator.")


def open_file_explorer():
    try:
        subprocess.Popen(["explorer.exe"])
        print("Nexus: Opening File Explorer.")
    except OSError:
        print("Nexus: Couldn't open File Explorer.")


def open_discord():
    try:
        possible_paths = [
            os.path.join(
                os.environ.get("LOCALAPPDATA", ""),
                "Discord", "Update.exe"
            )
        ]

        discord_updater = possible_paths[0]

        if os.path.exists(discord_updater):
            subprocess.Popen(
                [discord_updater, "--processStart", "Discord.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            print("Nexus: Launching Discord.")

        else:
            print("Nexus: Discord installation wasn't found.")

    except OSError:
        print("Nexus: Couldn't open Discord.")



def open_brave():
    try:
        # Check whether Brave is available through PATH
        brave_path = shutil.which("brave")

        # Common Windows installation locations
        if brave_path is None:

            possible_paths = [
                os.path.join(
                    os.environ.get("PROGRAMFILES", ""),
                    "BraveSoftware", "Brave-Browser",
                    "Application", "brave.exe"
                ),
                os.path.join(
                    os.environ.get("PROGRAMFILES(X86)", ""),
                    "BraveSoftware", "Brave-Browser",
                    "Application", "brave.exe"
                ),
                os.path.join(
                    os.environ.get("LOCALAPPDATA", ""),
                    "BraveSoftware", "Brave-Browser",
                    "Application", "brave.exe"
                )
            ]

            for path in possible_paths:
                if os.path.exists(path):
                    brave_path = path
                    break

        if brave_path:
            subprocess.Popen([brave_path])
            print("Nexus: Launching Brave.")
        else:
            print("Nexus: Brave wasn't found on this PC.")

    except OSError:
        print("Nexus: Couldn't open Brave.")


# Website launcher
def open_website(name, background=False):

    if name not in websites:
        print("Nexus: I don't know that website yet.")
        return

    url = (websites[name] or "").strip()
    if not url:
        print(f"Nexus: Set your {name.upper()} website link inside config.py ({name.upper()}_WEBSITE_URL = 'https://...') first!")
        return

    try:
        prev_hwnd, before_hwnds = snapshot_window_state() if background else (0, set())
        webbrowser.open(url)
        if background:
            minimize_opened_window(prev_hwnd, before_hwnds)
            print(f"Nexus: Opening {name.capitalize()} in background.")
        else:
            print(f"Nexus: Opening {name.capitalize()}.")
    except Exception as error:
        print("Nexus: Couldn't open the website.")
        print("Error:", error)


# General launcher registry
apps = {
    "notepad": open_notepad,
    "calculator": open_calculator,
    "file explorer": open_file_explorer,
    "explorer": open_file_explorer,
    "discord": open_discord,
    "brave": open_brave
}

# Application and website aliases
aliases = {
    "dc": "discord",
    "cal": "calculator",
    "files": "file explorer",
    "yt": "youtube",
    "insta": "instagram"
}


NOISE_APP_WORDS = {
    "uninstall", "setup", "install", "updater", "update", "crash",
    "helper", "repair", "remove", "log", "readme", "manual", "documentation"
}

APP_SEARCH_ALIASES = {
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "arduino": "arduino ide",
    "ppt": "powerpoint",
    "ms word": "word",
    "ms excel": "excel"
}

_uwp_apps_cache = None


def _is_noisy_name(stem, query_words):
    tokens = set(re.findall(r"[a-z0-9]+", stem.lower()))
    # Allow a noise word only if the user specifically asked for it
    return any(w in tokens and w not in query_words for w in NOISE_APP_WORDS)


def _match_score(candidate_name, query):
    """Lower score is a better match; returns None if not a match."""
    cand = candidate_name.lower().strip()
    if cand == query:
        return 0
    if cand.startswith(query + " ") or cand.startswith(query + "-") or cand.startswith(query + "."):
        return 1
    if re.search(rf"(?<!\w){re.escape(query)}(?!\w)", cand):
        return 2
    return None


def _search_start_menu(query, query_words):
    roots = [
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
    ]
    best = None

    for root_dir in roots:
        if not root_dir or not os.path.isdir(root_dir):
            continue
        for current_root, _, files in os.walk(root_dir):
            for filename in files:
                stem, ext = os.path.splitext(filename)
                # Only allow real app shortcuts/executables (never .log, .txt, etc.)
                if ext.lower() not in (".lnk", ".exe"):
                    continue
                if _is_noisy_name(stem, query_words):
                    continue
                score = _match_score(stem, query)
                if score is not None:
                    full_path = os.path.join(current_root, filename)
                    if best is None or score < best[0]:
                        best = (score, ("file", full_path, stem))
                        if score == 0:
                            return best

    return best


def _search_registry_app_paths(query):
    subkey_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    best = None
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, subkey_path) as base_key:
                count = winreg.QueryInfoKey(base_key)[0]
                for i in range(count):
                    key_name = winreg.EnumKey(base_key, i)
                    stem, ext = os.path.splitext(key_name)
                    if ext.lower() != ".exe":
                        continue
                    score = _match_score(stem, query)
                    if score is None:
                        continue
                    try:
                        with winreg.OpenKey(base_key, key_name) as app_key:
                            exe_path, _ = winreg.QueryValueEx(app_key, "")
                            exe_path = os.path.expandvars(exe_path.strip().strip('"'))
                            if exe_path.lower().endswith(".exe") and os.path.isfile(exe_path):
                                if best is None or score < best[0]:
                                    best = (score, ("exe", exe_path, stem))
                                    if score == 0:
                                        return best
                    except OSError:
                        continue
        except OSError:
            continue
    return best


def _search_uwp_apps(query, query_words):
    global _uwp_apps_cache
    if _uwp_apps_cache is None:
        try:
            output = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=8
            ).strip()
            if not output:
                _uwp_apps_cache = []
            else:
                items = json.loads(output)
                _uwp_apps_cache = [items] if isinstance(items, dict) else items
        except Exception:
            return None

    best = None
    for item in _uwp_apps_cache:
        app_name = item.get("Name", "")
        app_id = item.get("AppID", "")
        if not app_name or not app_id or _is_noisy_name(app_name, query_words):
            continue
        score = _match_score(app_name, query)
        if score is not None and (best is None or score < best[0]):
            best = (score, ("uwp", app_id, app_name))
            if score == 0:
                return best

    return best


def _find_installed_app(name):
    """Searches Start Menu shortcuts, App Paths registry, PATH executables, and Store apps (never .log/.txt files)."""
    query = name.strip().lower()
    query = APP_SEARCH_ALIASES.get(query, query)
    if not query:
        return None
    query_words = set(re.findall(r"[a-z0-9]+", query))

    candidates = []

    # 1. Start Menu shortcuts (.lnk / .exe)
    sm_match = _search_start_menu(query, query_words)
    if sm_match:
        if sm_match[0] == 0:
            return sm_match[1]
        candidates.append(sm_match)

    # 2. Windows Registry App Paths (.exe)
    reg_match = _search_registry_app_paths(query)
    if reg_match:
        if reg_match[0] == 0:
            return reg_match[1]
        candidates.append(reg_match)

    # 3. Executables on PATH (e.g. cmd, mspaint, code)
    which_path = shutil.which(query)
    if which_path and os.path.splitext(which_path)[1].lower() in (".exe", ".cmd", ".bat"):
        stem = os.path.splitext(os.path.basename(which_path))[0]
        score = _match_score(stem, query)
        which_match = (score if score is not None else 0, ("exe", which_path, stem))
        if which_match[0] == 0:
            return which_match[1]
        candidates.append(which_match)

    # 4. Windows Store / UWP apps (only query PowerShell if no exact/prefix match yet)
    if not candidates or min(c[0] for c in candidates) > 1:
        uwp_match = _search_uwp_apps(query, query_words)
        if uwp_match:
            candidates.append(uwp_match)

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def snapshot_window_state():
    """Captures current foreground window and all visible top-level HWNDs before launching something."""
    try:
        import win32gui
        prev_hwnd = win32gui.GetForegroundWindow()
        before_hwnds = set()

        def _collect(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and (win32gui.GetWindowText(hwnd) or "").strip():
                before_hwnds.add(hwnd)

        win32gui.EnumWindows(_collect, None)
        return prev_hwnd, before_hwnds
    except Exception:
        return 0, set()


def minimize_opened_window(prev_hwnd, before_hwnds, wait_seconds=4.0):
    """Minimizes newly opened or focus-stealing windows and restores focus to prev_hwnd."""
    try:
        import win32con
        import win32gui
    except ImportError:
        return

    deadline = time.time() + wait_seconds
    minimized_any = False

    while time.time() < deadline:
        current_hwnds = set()

        def _collect(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and (win32gui.GetWindowText(hwnd) or "").strip():
                current_hwnds.add(hwnd)

        win32gui.EnumWindows(_collect, None)

        new_hwnds = current_hwnds - before_hwnds
        fg = win32gui.GetForegroundWindow()

        targets = set(new_hwnds)
        if fg and prev_hwnd and fg != prev_hwnd:
            targets.add(fg)

        if targets:
            for hwnd in targets:
                if hwnd != prev_hwnd:
                    try:
                        win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
                        minimized_any = True
                    except Exception:
                        pass
            if prev_hwnd:
                try:
                    win32gui.SetForegroundWindow(prev_hwnd)
                except Exception:
                    pass
            if minimized_any:
                return

        time.sleep(0.25)


def _launch_found_app(match, original_name, background=False):
    kind, target, label = match
    # Fully detach stdio and console so Electron/CLI apps (Arduino IDE, Antigravity, VS Code, etc.) never print logs into Nexus
    detached_flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    base_kwargs = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "stdin": subprocess.DEVNULL,
        "close_fds": True
    }
    if background and kind == "exe" and not target.lower().endswith((".cmd", ".bat")):
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 7  # SW_SHOWMINNOACTIVE
        base_kwargs["startupinfo"] = si

    if kind == "file":
        # Launch shortcuts via explorer.exe so Windows Shell spawns the app completely detached from Nexus's console
        subprocess.Popen(["explorer.exe", target], creationflags=detached_flags, **base_kwargs)
    elif kind == "exe":
        flags = subprocess.CREATE_NO_WINDOW if target.lower().endswith((".cmd", ".bat")) else detached_flags
        subprocess.Popen([target], creationflags=flags, **base_kwargs)
    elif kind == "uwp":
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{target}"], creationflags=detached_flags, **base_kwargs)

    suffix = " in background" if background else ""
    print(f"Nexus: Launching {label or original_name}{suffix}.")


def open_app(name, background=False):

    name = name.strip().lower()

    # Convert aliases into actual names
    name = aliases.get(name, name)

    try:
        if name in apps:
            prev_hwnd, before_hwnds = snapshot_window_state() if background else (0, set())
            apps[name]()
            if background:
                minimize_opened_window(prev_hwnd, before_hwnds)

        elif name in websites:
            open_website(name, background=background)

        else:
            match = _find_installed_app(name)
            if match:
                prev_hwnd, before_hwnds = snapshot_window_state() if background else (0, set())
                _launch_found_app(match, name, background=background)
                if background:
                    minimize_opened_window(prev_hwnd, before_hwnds)
            else:
                print(f"Nexus: App '{name}' not found.")

    except Exception as error:
        print(f"Nexus: Something went wrong while opening {name}.")
        print("Error:", error)


# Common app names whose Windows process (.exe) name differs from the spoken name
CLOSE_EXE_ALIASES = {
    "calculator": ["calculatorapp", "calc"],
    "vs code": ["code"],
    "vscode": ["code"],
    "visual studio code": ["code"],
    "google chrome": ["chrome"],
    "microsoft edge": ["msedge"],
    "edge": ["msedge"],
    "word": ["winword"],
    "powerpoint": ["powerpnt"],
    "file explorer": ["explorer"],
    "windows media player": ["wmplayer"]
}

PROTECTED_CLOSE_PROCESSES = {
    "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
    "lsass.exe", "smss.exe", "svchost.exe", "dwm.exe", "conhost.exe"
}


def _protected_app_pids():
    protected = {os.getpid()}
    try:
        for parent in psutil.Process(os.getpid()).parents():
            protected.add(parent.pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return protected


def _visible_windows_by_pid():
    """Returns a dict of {pid: [(hwnd, window_title), ...]} for visible Windows app windows."""
    user32 = ctypes.windll.user32
    windows = {}
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _collect(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            windows.setdefault(pid.value, []).append((hwnd, title))
        return True

    user32.EnumWindows(enum_proc(_collect), 0)
    return windows


def close_app(name):
    """Closes a running Windows application cleanly by process name or window title."""
    query = name.strip().lower()
    query = re.sub(r"^(?:the)\s+", "", query)
    query = re.sub(r"\s+(?:app|application|program|window)$", "", query).strip()
    if query.endswith(".exe"):
        query = query[:-4]

    query = aliases.get(query, query)
    if not query:
        print("Nexus: Please specify an application to close.")
        return

    # Special safe handling for File Explorer: close folder windows only, never kill the Windows taskbar shell
    if query in ("file explorer", "explorer"):
        user32 = ctypes.windll.user32
        WM_CLOSE = 0x0010
        closed = 0
        for _pid, hwnd_list in _visible_windows_by_pid().items():
            for hwnd, _title in hwnd_list:
                cls_buf = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls_buf, 64)
                if cls_buf.value == "CabinetWClass":
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    closed += 1
        if closed:
            print("Nexus: Closed File Explorer.")
        else:
            print("Nexus: File Explorer is not open.")
        return

    target_stems = {query}
    target_stems.update(CLOSE_EXE_ALIASES.get(query, []))
    protected_pids = _protected_app_pids()
    windows_map = _visible_windows_by_pid()

    matched_procs = []
    matched_hwnds = []

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pid = proc.info["pid"]
            proc_name = (proc.info["name"] or "").lower()
            if pid in protected_pids or not proc_name or proc_name in PROTECTED_CLOSE_PROCESSES or proc_name == "explorer.exe":
                continue

            stem = proc_name[:-4] if proc_name.endswith(".exe") else proc_name
            name_match = any(
                stem == t or stem.startswith(t + " ") or re.search(rf"(?<!\w){re.escape(t)}(?!\w)", stem)
                for t in target_stems
            )

            win_entries = windows_map.get(pid, [])
            title_match = any(
                re.search(rf"(?<!\w){re.escape(query)}(?!\w)", title.lower())
                for _hwnd, title in win_entries if title
            )

            if name_match or title_match:
                matched_procs.append(proc)
                for hwnd, _title in win_entries:
                    matched_hwnds.append(hwnd)

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not matched_procs:
        print(f"Nexus: {name.strip().title()} is not running.")
        return

    # Ask windows to close gracefully first
    user32 = ctypes.windll.user32
    WM_CLOSE = 0x0010
    for hwnd in matched_hwnds:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    if matched_hwnds:
        time.sleep(0.5)

    # Terminate any matched processes still running
    for proc in matched_procs:
        try:
            if proc.is_running():
                proc.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    print(f"Nexus: Closed {query.title()}.")