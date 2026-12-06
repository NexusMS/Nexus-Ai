
import json
import urllib.request
import urllib.error
from datetime import datetime

from config import OLLAMA_URL, MODEL, REQUEST_TIMEOUT, SYSTEM_PROMPT, MAX_SHORT_TERM_TURNS
from ai.memory import get_relevant_memory_context
from ai.learner import get_learned_context, log_training_sample


# Rolling short-term conversation buffer (RAM only; kept separate from classifier calls)
_chat_history = []
_session_summary = ""


def clear_chat_history():
    """Clears short-term conversation memory and rolling session summary."""
    global _session_summary
    _chat_history.clear()
    _session_summary = ""
    print("Nexus: Cleared our current chat memory, fresh slate bro!")


def get_session_summary():
    """Returns the condensed summary of earlier trimmed conversation turns."""
    return _session_summary


def _summarize_trimmed_turns(trimmed_msgs):
    """Condenses trimmed conversation turns into _session_summary without calling the LLM."""
    global _session_summary
    snippets = []
    for msg in trimmed_msgs:
        role = msg.get("role")
        content = " ".join(msg.get("content", "").split())
        if not content:
            continue
        if role == "user":
            snippets.append(f"MS: {content[:90]}")
        elif role == "assistant":
            snippets.append(f"Nexus: {content[:90]}")

    if not snippets:
        return

    addition = " | ".join(snippets)
    if _session_summary:
        combined = f"{_session_summary} | {addition}"
    else:
        combined = addition

    if len(combined) > 500:
        combined = "..." + combined[-497:]
    _session_summary = combined


def get_chat_history():
    """Returns a copy of the active short-term conversation turns."""
    return list(_chat_history)


# Sends a prompt to the local Ollama server.
# When stream=True, prints tokens live as they arrive and returns the full text.
# Set use_system_prompt=False for internal tasks like JSON intent classification.
# Set use_history=True for multi-turn chat so Nexus remembers follow-up messages.
def ask_ai(message, stream=False, use_system_prompt=True, use_history=False):

    messages = []
    if use_system_prompt and SYSTEM_PROMPT:
        now_str = datetime.now().strftime("%A, %b %d, %Y, %I:%M %p").replace(" 0", " ")
        sys_content = f"{SYSTEM_PROMPT}\nCurrent date & time: {now_str}"
        if use_history and _session_summary:
            sys_content = f"{sys_content}\n\nEarlier in this conversation: {_session_summary}"
        memory_ctx = get_relevant_memory_context(message)
        if memory_ctx:
            sys_content = f"{sys_content}\n\n{memory_ctx}"
        learned_ctx = get_learned_context(message)
        if learned_ctx:
            sys_content = f"{sys_content}\n\n{learned_ctx}"
        messages.append({
            "role": "system",
            "content": sys_content
        })

    if use_history and _chat_history:
        messages.extend(_chat_history)

    messages.append({
        "role": "user",
        "content": message
    })

    # Tune generation parameters: focused & less repetitive for chat, deterministic for JSON classification
    options = (
        {"temperature": 0.65, "top_p": 0.9, "repeat_penalty": 1.15, "num_predict": 350}
        if use_system_prompt
        else {"temperature": 0.1, "repeat_penalty": 1.05}
    )

    data = {
        "model": MODEL,
        "messages": messages,
        "stream": stream,
        "options": options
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
                reply = result["message"]["content"]
            else:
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
                reply = "".join(chunks)

        if use_history and reply and not reply.startswith("Nexus AI:"):
            log_training_sample(message, reply)
            _chat_history.append({"role": "user", "content": message})
            _chat_history.append({"role": "assistant", "content": reply})
            max_msgs = MAX_SHORT_TERM_TURNS * 2
            if len(_chat_history) > max_msgs:
                trimmed = _chat_history[:-max_msgs]
                _summarize_trimmed_turns(trimmed)
                del _chat_history[:-max_msgs]

        return reply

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
