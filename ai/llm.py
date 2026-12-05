
import json
import urllib.request
import urllib.error

from config import OLLAMA_URL, MODEL, REQUEST_TIMEOUT, SYSTEM_PROMPT


# Sends a prompt to the local Ollama server.
# When stream=True, prints tokens live as they arrive and returns the full text.
# Set use_system_prompt=False for internal tasks like JSON intent classification.
def ask_ai(message, stream=False, use_system_prompt=True):

    messages = []
    if use_system_prompt and SYSTEM_PROMPT:
        messages.append({
            "role": "system",
            "content": SYSTEM_PROMPT
        })

    messages.append({
        "role": "user",
        "content": message
    })

    data = {
        "model": MODEL,
        "messages": messages,
        "stream": stream
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            if not stream:
                result = json.loads(response.read().decode("utf-8"))
                return result["message"]["content"]

            # Read newline-delimited JSON chunks from Ollama as they stream in
            chunks = []
            for raw_line in response:
                line = raw_line.decode("utf-8").strip()
                if not line:
                    continue

                part = json.loads(line)
                token = part.get("message", {}).get("content", "")
                if token:
                    print(token, end="", flush=True)
                    chunks.append(token)

                if part.get("done"):
                    break

            print()
            return "".join(chunks)

    # Handle connection failures (e.g. Ollama is not running)
    except urllib.error.URLError as error:
        msg = f"Nexus AI: Could not connect to Ollama. {error}"

    # Handle slow responses that exceed the timeout
    except TimeoutError:
        msg = "Nexus AI: Request timed out while waiting for Ollama."

    # Handle unexpected JSON structure from Ollama
    except (KeyError, ValueError) as error:
        msg = f"Nexus AI: Invalid response. {error}"

    # Catch any other unexpected error so Nexus never crashes
    except Exception as error:
        msg = f"Nexus AI: Unexpected error. {error}"

    if stream:
        print(msg)

    return msg
