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

