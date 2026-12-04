
import subprocess
import webbrowser
import os
import shutil


# Favourite websites
websites = {
    "youtube": "https://www.youtube.com",
    "spotify": "https://open.spotify.com",
    "gemini": "https://gemini.google.com",
    "chatgpt": "https://chatgpt.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "instagram": "https://www.instagram.com",
    "gmail": "https://mail.google.com"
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
def open_website(name):

    if name not in websites:
        print("Nexus: I don't know that website yet.")
        return

    try:
        webbrowser.open(websites[name])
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


def open_app(name):

    name = name.strip().lower()

    # Convert aliases into actual names
    name = aliases.get(name, name)

    try:
        if name in apps:
            apps[name]()

        elif name in websites:
            open_website(name)

        else:
            print(f"Nexus: I don't know '{name}' yet.")

    except Exception as error:
        print(f"Nexus: Something went wrong while opening {name}.")
        print("Error:", error)