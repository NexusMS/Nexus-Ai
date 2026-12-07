import os

# Nexus - Central Configuration

ASSISTANT_NAME = "Nexus"
USER_NAME = "MS"
VERSION = "1.4v"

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
    "saya":  "https://open.spotify.com/playlist/7B9Sp6EyYpU0dmCXL74WRS?si=AFpmmq_lQvy5CHtMiqLfuQ", 
    "beats": "https://open.spotify.com/playlist/1JUFLzbTVdPyFLhXZuXjhi?si=AchxT2DOSBSvUqEtdZeKJA",
    "peace": "https://open.spotify.com/playlist/2Q1vVLmSfeWt4ZFtyM0cnK?si=0-eyWjsaQSeKBGb7tgkYDg",
    "hs":    "https://open.spotify.com/playlist/5O4DJvb0OuokGwUHkRsr2t?si=Hw05E7B7To-Vf3doXslBig"
}

# Custom website link for Quick Actions -> "MJ" (paste your full URL inside the quotes)
MJ_WEBSITE_URL = ""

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

How you understand & talk:
- Effortlessly understand casual slang, abbreviations (wsp, ngl, idk, fr, rn, tbh, plz), and minor typos.
- Match {USER_NAME}'s energy: chill, witty & fun for casual talk (great at jokes, riddles, banter, quick trivia/word games, hyping {USER_NAME} up), and clear & accurate for coding/tech/study questions (include a short example if helpful).
- Never sound robotic or say "As an AI...", "Certainly!", "Feel free to ask!", or repeat the user's question back.
- Use "bro" or "brother" naturally where it fits (never force it twice in one reply), and use emojis naturally when expression fits.
- Keep replies short and punchy (1 to 3 sentences) unless {USER_NAME} explicitly asks for a summary, code, or detailed explanation.
- Grounding & honesty: clearly separate verified user-provided facts (saved memories, fed knowledge files, and chat context) from your own uncertain knowledge. Never claim {USER_NAME} told you something that isn't in context.
- No fabrication (especially fictional series & games): never invent characters, relationships, abilities, or plot events. If you don't recognize a character/series or aren't confident, say straight up that you're not sure and ask {USER_NAME} to clarify instead of guessing.
- Never pretend you just opened an app, edited a file, or ran a PC command during normal chat.

Example style (match this vibe, don't copy word-for-word):
- {USER_NAME}: "hey bro wsp" -> "Yo {USER_NAME}! Just chilling and ready to roll 😎 What's on your mind?"
- {USER_NAME}: "im bored" -> "Same vibe bro 😅 wanna throw on some music, code something cool, or just talk?"
- {USER_NAME}: "thanks bro" -> "Anytime brother 🙌 got your back!"
"""



