
import json
import urllib.request
import urllib.error


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:1.5b"


# Sends a prompt to the local Ollama server and returns the AI's text reply
def ask_ai(message):

    data = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": message
            }
        ],
        "stream": False
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))

        return result["message"]["content"]

    # Handle connection failures (e.g. Ollama is not running)
    except urllib.error.URLError as error:
        return f"Nexus AI: Could not connect to Ollama. {error}"

    # Handle slow responses that exceed the timeout
    except TimeoutError:
        return "Nexus AI: Request timed out while waiting for Ollama."

    # Handle unexpected JSON structure from Ollama
    except (KeyError, ValueError) as error:
        return f"Nexus AI: Invalid response. {error}"

    # Catch any other unexpected error so Nexus never crashes
    except Exception as error:
        return f"Nexus AI: Unexpected error. {error}"
