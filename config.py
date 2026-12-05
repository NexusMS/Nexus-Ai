import os

# Nexus - Central Configuration

ASSISTANT_NAME = "Nexus"
VERSION = "1.1"

# Ollama AI settings
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:1.5b"
REQUEST_TIMEOUT = 120

# Folder where screenshots are saved (visible in File Manager / Pictures\Screenshots)
SCREENSHOTS_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")

# Nexus UI Theme Palette
NEXUS_THEME = {
    "bg": "#090A0F",           # Void - Main background
    "surface": "#14151D",      # Obsidian - Panels and surfaces
    "border": "#292735",       # Phantom - Borders and separators
    "accent": "#8875C7",       # Ultraviolet - Primary interactions
    "accent_hover": "#9B8AD6", # Lighter Ultraviolet on hover
    "accent_text": "#090A0F",  # High-contrast Void text on Ultraviolet buttons
    "text": "#B8C1CC",         # Glacial Silver - Main text and digits
    "status": "#68B9B5",       # Arctic Teal - System activity and active status
    "muted": "#716A88",        # Muted Lavender - Secondary labels
    "paused": "#E5B567"        # Soft amber for paused state
}


