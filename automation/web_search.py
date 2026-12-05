import ctypes
import re
import tempfile
import time
import urllib.parse
import webbrowser

from config import SPOTIFY_PLAYLISTS
from automation.app_launcher import snapshot_window_state, minimize_opened_window


# Supported search engines: (URL template, uses_path_encoding)
SEARCH_ENGINES = {
    "google": ("https://www.google.com/search?q={query}", False),
    "youtube": ("https://www.youtube.com/results?search_query={query}", False),
    "spotify": ("https://open.spotify.com/search/{query}", True),
    "github": ("https://github.com/search?q={query}", False)
}


# Encodes the search query and opens it in the user's default browser
def search_web(engine, query, background=False):

    query = query.strip()
    if not query:
        print("Nexus: Please provide something to search for.")
        return

    engine_key = engine.strip().lower()
    if engine_key not in SEARCH_ENGINES:
        print(f"Nexus: Unsupported search engine '{engine}'.")
        return

    url_template, use_path_encoding = SEARCH_ENGINES[engine_key]
    encoded_query = (
        urllib.parse.quote(query)
        if use_path_encoding
        else urllib.parse.quote_plus(query)
    )
    url = url_template.format(query=encoded_query)

    try:
        prev_hwnd, before_hwnds = snapshot_window_state() if background else (0, set())
        webbrowser.open(url)
        if background:
            minimize_opened_window(prev_hwnd, before_hwnds)
            print(f"Nexus: Searching {engine_key.capitalize()} for '{query}' in background.")
        else:
            print(f"Nexus: Searching {engine_key.capitalize()} for '{query}'.")
    except Exception as error:
        print("Nexus: Couldn't open the search page.")
        print("Error:", error)


def search_google(query, background=False):
    search_web("google", query, background=background)


def search_youtube(query, background=False):
    search_web("youtube", query, background=background)


def search_spotify(query, background=False):
    search_web("spotify", query, background=background)


def search_github(query, background=False):
    search_web("github", query, background=background)


def _find_spotify_window():
    """Returns the HWND of a visible window with 'Spotify' in its title, or None."""
    import win32gui

    found = []

    def _enum_cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd) or ""
            if "spotify" in title.lower():
                found.append(hwnd)

    win32gui.EnumWindows(_enum_cb, None)
    return found[0] if found else None


def _find_play_button_rect(hwnd, prefer_named=False):
    """Uses Windows UI Automation to locate the Spotify Play button's screen coordinates."""
    import comtypes
    import comtypes.client

    comtypes.CoInitialize()
    comtypes.client.gen_dir = tempfile.gettempdir()
    uia_mod = comtypes.client.GetModule("UIAutomationCore.dll")
    uia = comtypes.client.CreateObject(
        "{ff48dba4-60ef-4201-aa87-54103eef594e}",
        interface=uia_mod.IUIAutomation
    )

    root_el = uia.ElementFromHandle(hwnd)
    if not root_el:
        return None

    # UIA_ControlTypePropertyId = 30003, UIA_ButtonControlTypeId = 50000
    btn_condition = uia.CreatePropertyCondition(30003, 50000)
    buttons = root_el.FindAll(uia_mod.TreeScope_Descendants, btn_condition)
    if not buttons:
        return None

    best_rect = None
    best_height = -1
    for i in range(buttons.Length):
        btn = buttons.GetElement(i)
        name = (btn.CurrentName or "").strip()
        name_lower = name.lower()
        is_named_play = name_lower.startswith("play ") and not name_lower.startswith("play on ")
        # On search results, prefer a named card button ("Play Lofi Beats") over the bottom bar "Play"
        if is_named_play or (not prefer_named and name_lower == "play"):
            rect = btn.CurrentBoundingRectangle
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if width > 0 and height > 0 and height > best_height:
                best_height = height
                best_rect = (rect.left, rect.top, rect.right, rect.bottom)

    return best_rect


def _click_screen_point(x, y):
    """Moves the cursor to (x, y) and performs a real left-click so browser audio autoplay is allowed."""
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    ctypes.windll.user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def _click_spotify_play(timeout=12, prefer_named=False):
    """Waits for the Spotify window/page to load and clicks its Play button."""
    import win32con
    import win32gui

    deadline = time.time() + timeout
    while time.time() < deadline:
        hwnd = _find_spotify_window()
        if hwnd:
            try:
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
            except Exception:
                pass

            try:
                rect = _find_play_button_rect(hwnd, prefer_named=prefer_named)
            except Exception:
                rect = None

            if rect:
                left, top, right, bottom = rect
                cx = (left + right) // 2
                cy = (top + bottom) // 2
                _click_screen_point(cx, cy)
                return True

        time.sleep(1.0)

    return False


def _open_and_autoplay_spotify(url, label, background=False, prefer_named=False):
    """Opens a Spotify URL, clicks Play, and minimizes if background=True."""
    prev_hwnd, before_hwnds = snapshot_window_state() if background else (0, set())
    webbrowser.open(url)
    print(f"Nexus: Opening Spotify for '{label}'... waiting to press Play.")
    clicked = _click_spotify_play(prefer_named=prefer_named)

    if background:
        if clicked:
            time.sleep(0.15)
        hwnd = _find_spotify_window()
        if hwnd:
            try:
                import win32con
                import win32gui
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            except Exception:
                pass
        minimize_opened_window(prev_hwnd, before_hwnds, wait_seconds=1.0)
        if prev_hwnd:
            try:
                import win32gui
                win32gui.SetForegroundWindow(prev_hwnd)
            except Exception:
                pass

    if clicked:
        suffix = " in background" if background else ""
        print(f"Nexus: Playing '{label}' on Spotify{suffix}.")
    else:
        print("Nexus: Opened Spotify, but couldn't auto-click Play (click Play once in Spotify).")


def play_spotify(query, background=False):
    """Opens a saved Spotify playlist or searches Spotify and clicks Play on the first result."""
    raw = query.strip()
    cleaned = re.sub(r"^(?:my|the)\s+", "", raw, flags=re.IGNORECASE).strip()
    playlist_key = re.sub(r"\s+(?:playlist|songs|music)$", "", cleaned, flags=re.IGNORECASE).strip().lower()

    saved_url = SPOTIFY_PLAYLISTS.get(playlist_key, "").strip()
    if saved_url:
        try:
            _open_and_autoplay_spotify(saved_url, playlist_key, background=background, prefer_named=False)
        except Exception as error:
            print("Nexus: Couldn't open your Spotify playlist.")
            print("Error:", error)
        return

    search_term = playlist_key or cleaned or raw
    encoded = urllib.parse.quote(search_term)
    search_url = (
        f"https://open.spotify.com/search/{encoded}/playlists"
        if "playlist" in raw.lower()
        else f"https://open.spotify.com/search/{encoded}"
    )
    try:
        _open_and_autoplay_spotify(search_url, search_term, background=background, prefer_named=True)
    except Exception as error:
        print("Nexus: Couldn't open Spotify search.")
        print("Error:", error)
