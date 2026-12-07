import os
import sys

STARTUP_DIR = os.path.join(
    os.environ.get("APPDATA", ""),
    "Microsoft",
    "Windows",
    "Start Menu",
    "Programs",
    "Startup",
)
VBS_PATH = os.path.join(STARTUP_DIR, "Nexus.vbs")


def enable_startup():
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(pythonw):
        pythonw = sys.executable

    project_dir = os.path.dirname(os.path.abspath(__file__))
    gui_entry = os.path.join(project_dir, "gui_main.py")

    vbs_content = (
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.CurrentDirectory = "{project_dir}"\n'
        f'WshShell.Run """{pythonw}"" ""{gui_entry}""", 0, False\n'
    )
    os.makedirs(STARTUP_DIR, exist_ok=True)
    with open(VBS_PATH, "w", encoding="utf-8") as f:
        f.write(vbs_content)
    print(f"Nexus startup enabled: {VBS_PATH}")


def disable_startup():
    if os.path.isfile(VBS_PATH):
        os.remove(VBS_PATH)
        print(f"Nexus startup removed: {VBS_PATH}")
    else:
        print("Nexus startup entry was not present.")


if __name__ == "__main__":
    if "--remove" in sys.argv:
        disable_startup()
    else:
        enable_startup()
