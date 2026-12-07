import os
import sys


def create_nexus_shortcuts():
    """Creates Windows Start Menu & Desktop shortcuts for Nexus 1.4v with its custom .ico logo."""
    import win32com.client

    project_dir = os.path.dirname(os.path.abspath(__file__))
    gui_entry = os.path.join(project_dir, "gui_main.py")
    icon_path = os.path.join(project_dir, "gui", "assets", "nexus_logo.ico")

    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(pythonw):
        pythonw = sys.executable

    desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
    start_menu_dir = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft",
        "Windows",
        "Start Menu",
        "Programs",
    )

    shell = win32com.client.Dispatch("WScript.Shell")
    targets = [
        os.path.join(desktop_dir, "Nexus.lnk"),
        os.path.join(start_menu_dir, "Nexus.lnk"),
    ]

    for lnk_path in targets:
        os.makedirs(os.path.dirname(lnk_path), exist_ok=True)
        shortcut = shell.CreateShortCut(lnk_path)
        shortcut.Targetpath = pythonw
        shortcut.Arguments = f'"{gui_entry}"'
        shortcut.WorkingDirectory = project_dir
        if os.path.isfile(icon_path):
            shortcut.IconLocation = f"{icon_path},0"
        shortcut.Description = "Nexus 1.4v AI Assistant"
        shortcut.save()
        print(f"Created shortcut: {lnk_path}")


if __name__ == "__main__":
    create_nexus_shortcuts()
