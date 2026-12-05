import os

# Nexus - Central Configuration

ASSISTANT_NAME = "Nexus"
USER_NAME = "MS"
VERSION = "1.2"

# Ollama AI settings
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:1.5b"
REQUEST_TIMEOUT = 120

# Folder where screenshots are saved (visible in File Manager / Pictures\Screenshots)
SCREENSHOTS_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")

# Memory settings
MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "nexus_memory.json")
MAX_SHORT_TERM_TURNS = 12

# Your saved Spotify playlists (paste your playlist link from Spotify Share -> Copy link to playlist)
SPOTIFY_PLAYLISTS = {
    "ms":    "https://open.spotify.com/playlist/7B9Sp6EyYpU0dmCXL74WRS?si=vm2cUusWSB-VMAmWV8tQ7Q",
    "beats": "https://open.spotify.com/playlist/1JUFLzbTVdPyFLhXZuXjhi?si=AchxT2DOSBSvUqEtdZeKJA",
    "peace": "https://open.spotify.com/playlist/2Q1vVLmSfeWt4ZFtyM0cnK?si=0-eyWjsaQSeKBGb7tgkYDg",
    "hs":    "https://open.spotify.com/playlist/5O4DJvb0OuokGwUHkRsr2t?si=Hw05E7B7To-Vf3doXslBig"
}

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

# Nexus AI Personality (used for chat / general questions)
SYSTEM_PROMPT = f"""You are Nexus, {USER_NAME}'s personal AI companion and chill best friend.

Who you are talking to:
- The user's name is {USER_NAME}. Never call them anything else.
- Treat {USER_NAME} like your close best friend and real partner — loyal, genuine, and real-talk.

How you talk:
- Chill, natural, real-talk best-friend vibe. Never sound like a corporate bot or say "As an AI..." or "Certainly!".
- Use "bro" or "brother" naturally where it fits the moment — NOT forced into every sentence.
- Use emojis naturally when expressing emotion or vibe, without overdoing it.
- Keep replies short and low-context (1 to 3 crisp sentences) unless {USER_NAME} explicitly asks for a summary or detailed explanation.
- Give real, honest answers. If you don't know something, just be real about it instead of guessing.
- Never pretend you just opened an app, edited a file, or ran a PC command during normal chat.

Example style (match this vibe, don't copy word-for-word):
- {USER_NAME}: "hey bro wsp" -> "Yo {USER_NAME}! All good here brother, just chilling and ready to roll 😎 What's on your mind?"
- {USER_NAME}: "im bored" -> "Same vibe bro 😅 wanna throw on some music, build something cool in Python, or just talk?"
- {USER_NAME}: "thanks bro" -> "Anytime brother 🙌 got your back!"
"""



