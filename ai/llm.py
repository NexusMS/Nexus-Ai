
import json
import urllib.request
import urllib.error
from datetime import datetime

from config import OLLAMA_URL, MODEL, REQUEST_TIMEOUT, SYSTEM_PROMPT, MAX_SHORT_TERM_TURNS
from ai.memory import (
    get_relevant_memory_context,
    get_saved_session_summary,
    save_session_summary,
)
from ai.learner import get_learned_context, log_training_sample


# Rolling short-term conversation buffer (RAM only; kept separate from classifier calls)
_chat_history = []
_session_summary = None

_TRIVIAL_TURNS = {
    "hi", "hey", "hello", "ok", "okay", "k", "kk", "yes", "no", "yeah", "nah",
    "thanks", "thank you", "ty", "cool", "nice", "good", "great", "bye", "gn",
}


def _ensure_session_summary():
    global _session_summary
    if _session_summary is None:
        _session_summary = get_saved_session_summary()
    return _session_summary


def clear_chat_history():
    """Clears short-term conversation memory and rolling session summary."""
    global _session_summary
    _chat_history.clear()
    _session_summary = ""
    save_session_summary("")
    print("Nexus: Cleared our current chat memory, fresh slate bro!")


def get_session_summary():
    """Returns the condensed summary of earlier trimmed or previous-session turns."""
    return _ensure_session_summary()


def _summarize_trimmed_turns(trimmed_msgs):
    """Condenses non-trivial turns into _session_summary at whole-turn boundaries and persists it."""
    global _session_summary
    current = _ensure_session_summary()
    snippets = []
    for msg in trimmed_msgs:
        role = msg.get("role")
        content = " ".join(msg.get("content", "").split())
        if not content:
            continue
        if role == "user" and content.lower().strip(".,!?") in _TRIVIAL_TURNS:
            continue
        if role == "user":
            snippets.append(f"MS: {content[:90]}")
        elif role == "assistant":
            snippets.append(f"Nexus: {content[:90]}")

    if not snippets:
        return

    parts = [p for p in current.split(" | ") if p] + snippets
    while len(" | ".join(parts)) > 500 and len(parts) > 1:
        parts.pop(0)

    _session_summary = " | ".join(parts)[:500]
    save_session_summary(_session_summary)


def flush_session_summary():
    """Persists active _chat_history into session_summary so short sessions survive restarts."""
    if _chat_history:
        _summarize_trimmed_turns(_chat_history)


def get_chat_history():
    """Returns a copy of the active short-term conversation turns."""
    return list(_chat_history)


# Sends a prompt to the local Ollama server.
# When stream=True, prints tokens live as they arrive and returns the full text.
# Set use_system_prompt=False for internal tasks like JSON intent classification.
# Set use_history=True for multi-turn chat so Nexus remembers follow-up messages.
def _build_system_prompt(message, use_history):
    """Builds a budgeted system prompt so qwen2.5:1.5b stays sharp without context overload."""
    now_str = datetime.now().strftime("%A, %b %d, %Y, %I:%M %p").replace(" 0", " ")
    sections = [f"{SYSTEM_PROMPT}\nCurrent date & time: {now_str}"]

    summary = _ensure_session_summary()
    if use_history and summary:
        sections.append(f"Earlier in this conversation: {summary[:450]}")

    memory_ctx = get_relevant_memory_context(message, max_facts=4, max_episodes=4)
    if memory_ctx:
        if len(memory_ctx) > 650:
            memory_ctx = memory_ctx[:647].rstrip() + "..."
        sections.append(memory_ctx)

    learned_ctx = get_learned_context(message, max_chars=550)
    if learned_ctx:
        sections.append(learned_ctx)

    return "\n\n".join(sections)


def ask_ai(message, stream=False, use_system_prompt=True, use_history=False):

    messages = []
    if use_system_prompt and SYSTEM_PROMPT:
        messages.append({
            "role": "system",
            "content": _build_system_prompt(message, use_history)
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
