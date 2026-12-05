import ctypes
import os
import subprocess
import time
from datetime import datetime
import psutil


# Windows Virtual Key codes (used as fallback if comtypes is unavailable)
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF


def _press_key(vk_code, times=1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, 2, 0)


def _get_volume_interface():
    """Returns Windows IAudioEndpointVolume COM interface via comtypes, or None if unavailable."""
    try:
        from ctypes import POINTER, cast, c_float, c_uint32, c_int, HRESULT
        import comtypes
        from comtypes import CLSCTX_ALL, GUID, COMMETHOD

        class IAudioEndpointVolume(comtypes.IUnknown):
            _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
            _methods_ = [
                COMMETHOD([], HRESULT, "RegisterControlChangeNotify", (["in"], POINTER(comtypes.IUnknown), "pNotify")),
                COMMETHOD([], HRESULT, "UnregisterControlChangeNotify", (["in"], POINTER(comtypes.IUnknown), "pNotify")),
                COMMETHOD([], HRESULT, "GetChannelCount", (["out"], POINTER(c_uint32), "pnChannelCount")),
                COMMETHOD([], HRESULT, "SetMasterVolumeLevel", (["in"], c_float, "fLevelDB"), (["in"], POINTER(GUID), "pguidEventContext")),
                COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar", (["in"], c_float, "fLevel"), (["in"], POINTER(GUID), "pguidEventContext")),
                COMMETHOD([], HRESULT, "GetMasterVolumeLevel", (["out"], POINTER(c_float), "pfLevelDB")),
                COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar", (["out"], POINTER(c_float), "pfLevel")),
                COMMETHOD([], HRESULT, "SetChannelVolumeLevel", (["in"], c_uint32, "nChannel"), (["in"], c_float, "fLevelDB"), (["in"], POINTER(GUID), "pguidEventContext")),
                COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar", (["in"], c_uint32, "nChannel"), (["in"], c_float, "fLevel"), (["in"], POINTER(GUID), "pguidEventContext")),
                COMMETHOD([], HRESULT, "GetChannelVolumeLevel", (["in"], c_uint32, "nChannel"), (["out"], POINTER(c_float), "pfLevelDB")),
                COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar", (["in"], c_uint32, "nChannel"), (["out"], POINTER(c_float), "pfLevel")),
                COMMETHOD([], HRESULT, "SetMute", (["in"], c_int, "bMute"), (["in"], POINTER(GUID), "pguidEventContext")),
                COMMETHOD([], HRESULT, "GetMute", (["out"], POINTER(c_int), "pbMute")),
            ]

        class IMMDevice(comtypes.IUnknown):
            _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
            _methods_ = [
                COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID), "iid"), (["in"], c_uint32, "dwClsCtx"), (["in"], POINTER(c_uint32), "pActivationParams"), (["out"], POINTER(POINTER(comtypes.IUnknown)), "ppInterface")),
            ]

        class IMMDeviceEnumerator(comtypes.IUnknown):
            _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            _methods_ = [
                COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint32, "dataFlow"), (["in"], c_uint32, "dwStateMask"), (["out"], POINTER(POINTER(comtypes.IUnknown)), "ppDevices")),
                COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint32, "dataFlow"), (["in"], c_uint32, "role"), (["out"], POINTER(POINTER(IMMDevice)), "ppEndpoint")),
            ]

        clsid = GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
        comtypes.CoInitialize()
        enumerator = comtypes.CoCreateInstance(clsid, IMMDeviceEnumerator, CLSCTX_ALL)
        device = enumerator.GetDefaultAudioEndpoint(0, 1)
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))
    except Exception:
        return None


# ==============================
# DATE & TIME
# ==============================

def show_time():
    now = datetime.now().strftime("%I:%M %p").lstrip("0")
    print(f"Nexus: Current time is {now}.")


def show_date():
    today = datetime.now().strftime("%A, %B %d, %Y")
    print(f"Nexus: Today's date is {today}.")


def show_date_and_time():
    now = datetime.now()
    print(f"Nexus: Today is {now.strftime('%A, %B %d, %Y')}, and the time is {now.strftime('%I:%M %p').lstrip('0')}.")


# ==============================
# VOLUME CONTROLS
# ==============================

def show_volume():
    vol = _get_volume_interface()
    if vol is None:
        print("Nexus: Couldn't read the current volume level.")
        return

    level = round(vol.GetMasterVolumeLevelScalar() * 100)
    muted = bool(vol.GetMute())
    status = " (muted)" if muted else ""
    print(f"Nexus: Current volume is {level}%{status}.")


def set_volume(level):
    try:
        level = max(0, min(100, int(level)))
    except (TypeError, ValueError):
        print("Nexus: Please provide a volume level between 0 and 100.")
        return

    vol = _get_volume_interface()
    if vol is not None:
        if level > 0 and vol.GetMute():
            vol.SetMute(0, None)
        vol.SetMasterVolumeLevelScalar(level / 100.0, None)
        print(f"Nexus: Volume set to {level}%.")
        return

    # Fallback: reset to 0 then step up by 2% per key press
    _press_key(VK_VOLUME_DOWN, 50)
    _press_key(VK_VOLUME_UP, level // 2)
    print(f"Nexus: Volume set to approximately {level}%.")


def volume_up(step=10):
    vol = _get_volume_interface()
    if vol is not None:
        current = round(vol.GetMasterVolumeLevelScalar() * 100)
        new_level = min(100, current + step)
        if vol.GetMute():
            vol.SetMute(0, None)
        vol.SetMasterVolumeLevelScalar(new_level / 100.0, None)
        print(f"Nexus: Volume increased to {new_level}%.")
        return

    _press_key(VK_VOLUME_UP, max(1, step // 2))
    print("Nexus: Volume increased.")


def volume_down(step=10):
    vol = _get_volume_interface()
    if vol is not None:
        current = round(vol.GetMasterVolumeLevelScalar() * 100)
        new_level = max(0, current - step)
        vol.SetMasterVolumeLevelScalar(new_level / 100.0, None)
        print(f"Nexus: Volume decreased to {new_level}%.")
        return

    _press_key(VK_VOLUME_DOWN, max(1, step // 2))
    print("Nexus: Volume decreased.")


def mute_volume():
    vol = _get_volume_interface()
    if vol is not None:
        vol.SetMute(1, None)
        print("Nexus: Volume muted.")
        return

    _press_key(VK_VOLUME_MUTE)
    print("Nexus: Toggled volume mute.")


def unmute_volume():
    vol = _get_volume_interface()
    if vol is not None:
        vol.SetMute(0, None)
        print("Nexus: Volume unmuted.")
        return

    _press_key(VK_VOLUME_MUTE)
    print("Nexus: Toggled volume mute.")


# ==============================
# POWER & SCREEN CONTROLS
# ==============================

def lock_pc():
    try:
        ctypes.windll.user32.LockWorkStation()
        print("Nexus: Locking your PC.")
    except Exception as error:
        print(f"Nexus: Couldn't lock your PC: {error}")


def sleep_pc(close_apps=False):
    prompt_msg = (
        "Nexus: Are you sure you want to close all apps and put your PC to sleep?"
        if close_apps
        else "Nexus: Are you sure you want to put your PC to sleep?"
    )
    print(prompt_msg)
    confirmation = input("Confirm (yes/no): ").lower().strip()

    if confirmation != "yes":
        print("Nexus: Sleep cancelled.")
        return

    if close_apps:
        close_all_apps()

    try:
        print("Nexus: Putting your PC to sleep...")
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
    except Exception as error:
        print(f"Nexus: Couldn't put your PC to sleep: {error}")


def close_all_apps_confirmed():
    """Asks for confirmation before closing all running user apps."""
    print("Nexus: Are you sure you want to close all open user apps?")
    confirmation = input("Confirm (yes/no): ").lower().strip()

    if confirmation != "yes":
        print("Nexus: Cancelled.")
        return

    close_all_apps()


# Windows system/shell processes that must NEVER be terminated before shutdown/restart
PROTECTED_PROCESS_NAMES = {
    "explorer.exe", "dwm.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "services.exe", "lsass.exe", "smss.exe", "svchost.exe", "conhost.exe",
    "applicationframehost.exe", "textinputhost.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "searchhost.exe", "systemsettings.exe"
}


def _get_protected_pids():
    """Returns PIDs for Nexus itself and its parent terminal/IDE chain so Nexus stays alive to run shutdown."""
    protected = {os.getpid()}
    try:
        current = psutil.Process(os.getpid())
        for parent in current.parents():
            protected.add(parent.pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return protected


def close_all_apps():
    """Closes running visible user applications cleanly before restarting or shutting down."""
    user32 = ctypes.windll.user32
    WM_CLOSE = 0x0010

    protected_pids = _get_protected_pids()
    window_handles = []
    target_pids = set()

    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _collect_window(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True

        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or pid.value in protected_pids:
            return True

        try:
            proc_name = psutil.Process(pid.value).name().lower()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return True

        if proc_name in PROTECTED_PROCESS_NAMES:
            return True

        window_handles.append(hwnd)
        target_pids.add(pid.value)
        return True

    user32.EnumWindows(enum_proc(_collect_window), 0)

    if not window_handles:
        print("Nexus: No open user apps to close.")
        return

    print(f"Nexus: Closing {len(target_pids)} running app(s)...")

    # Ask windows to close gracefully first
    for hwnd in window_handles:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    time.sleep(1.5)

    # Terminate any user apps from that list that are still running
    for pid in target_pids:
        try:
            proc = psutil.Process(pid)
            if proc.is_running():
                proc.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def restart_pc():
    print("Nexus: Are you sure you want to close all apps and RESTART your PC?")
    confirmation = input("Confirm (yes/no): ").lower().strip()

    if confirmation != "yes":
        print("Nexus: Restart cancelled.")
        return

    close_all_apps()

    try:
        print("Nexus: Restarting your PC...")
        subprocess.run(["shutdown", "/r", "/f", "/t", "0"], check=False)
    except Exception as error:
        print(f"Nexus: Couldn't restart your PC: {error}")


def shutdown_pc():
    print("Nexus: Are you sure you want to close all apps and SHUT DOWN your PC?")
    confirmation = input("Confirm (yes/no): ").lower().strip()

    if confirmation != "yes":
        print("Nexus: Shutdown cancelled.")
        return

    close_all_apps()

    try:
        print("Nexus: Shutting down your PC...")
        subprocess.run(["shutdown", "/s", "/f", "/t", "0"], check=False)
    except Exception as error:
        print(f"Nexus: Couldn't shut down your PC: {error}")
