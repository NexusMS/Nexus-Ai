import json
import os
import re
from datetime import datetime

from config import MEMORY_FILE


# Stopwords excluded from fast keyword indexing
_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "am", "be", "to", "of",
    "in", "on", "at", "for", "with", "and", "or", "my", "me", "i", "you",
    "your", "it", "this", "that", "about", "what", "when", "where", "who",
    "how", "why", "do", "does", "did", "can", "could", "would", "should",
    "remember", "nexus", "bro", "brother", "please", "tell", "show"
}

# Patterns indicating a durable personal fact worth remembering automatically
_IMPORTANT_FACT_PATTERNS = (
    re.compile(r"\bmy\s+(?:birthday|bday|exam|test|deadline|goal|dream|hobby|hobbies|project|favorite|favourite|college|school|university|job|work|major|skill|schedule)\b", re.IGNORECASE),
    re.compile(r"\bi\s+(?:am\s+allergic|live\s+in|study|work\s+(?:at|as|in)|prefer|always|usually|love|hate|dislike)\b", re.IGNORECASE),
    re.compile(r"\bi\s+have\s+(?:a|an)\s+(?:exam|test|meeting|interview|deadline|appointment|class|project)\b", re.IGNORECASE),
)

# Temporary questions / fleeting moods that must NEVER be saved to long-term memory
_TEMP_QUESTION_START = re.compile(
    r"^(?:what|why|how|when|where|who|which|whose|whom|is|are|was|were|do|does|did|can|could|would|should|will|explain|define|tell me)\b",
    re.IGNORECASE
)
_TEMP_MOOD_PATTERN = re.compile(
    r"\b(?:bored|tired|sleepy|hungry|right now|at the moment|just checking|today i feel)\b",
    re.IGNORECASE
)


_memory_cache = None
_keyword_index = {}  # word -> set of fact indices in _memory_cache["facts"]


def _tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 1 and w not in _STOPWORDS}


def _rebuild_index():
    global _keyword_index
    _keyword_index = {}
    if _memory_cache is None:
        return
    for idx, fact in enumerate(_memory_cache.get("facts", [])):
        for kw in fact.get("keywords", []):
            _keyword_index.setdefault(kw, set()).add(idx)


def _load_memory():
    global _memory_cache
    if _memory_cache is not None:
        return _memory_cache

    default_data = {"facts": [], "tasks": [], "notes": []}
    if os.path.isfile(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                default_data["facts"] = loaded.get("facts", []) if isinstance(loaded.get("facts"), list) else []
                default_data["tasks"] = loaded.get("tasks", []) if isinstance(loaded.get("tasks"), list) else []
                default_data["notes"] = loaded.get("notes", []) if isinstance(loaded.get("notes"), list) else []
        except (json.JSONDecodeError, OSError):
            pass

    _memory_cache = default_data
    _rebuild_index()
    return _memory_cache


def _save_memory():
    if _memory_cache is None:
        return
    parent = os.path.dirname(MEMORY_FILE)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(_memory_cache, f, indent=2, ensure_ascii=False)


def reset_memory_cache():
    """Clears the RAM cache (used when switching MEMORY_FILE in tests)."""
    global _memory_cache, _keyword_index
    _memory_cache = None
    _keyword_index = {}


def is_important_fact(text):
    """Distinguishes durable personal info from temporary questions or fleeting moods."""
    cleaned = text.strip()
    if not cleaned or "?" in cleaned:
        return False
    if _TEMP_QUESTION_START.match(cleaned):
        return False
    if _TEMP_MOOD_PATTERN.search(cleaned):
        return False
    return any(pattern.search(cleaned) for pattern in _IMPORTANT_FACT_PATTERNS)


def remember_fact(text, quiet=False):
    """Saves a durable fact into fast RAM cache + index and persists to disk."""
    fact_text = text.strip().rstrip(".")
    if not fact_text:
        if not quiet:
            print("Nexus: Tell me what you want me to remember.")
        return False

    mem = _load_memory()
    lower_new = fact_text.lower()

    # Avoid duplicate facts
    for existing in mem["facts"]:
        if existing.get("text", "").lower() == lower_new:
            if not quiet:
                print(f"Nexus: I already remember that: \"{existing['text']}\"")
            return False

    keywords = sorted(_tokenize(fact_text))
    mem["facts"].append({
        "text": fact_text,
        "keywords": keywords,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    _rebuild_index()
    _save_memory()

    if not quiet:
        print(f"Nexus: Got it, I'll remember that: \"{fact_text}\"")
    return True


def maybe_auto_remember(user_input):
    """Passively saves important personal facts mentioned in chat while ignoring temporary questions."""
    if is_important_fact(user_input):
        saved = remember_fact(user_input, quiet=True)
        if saved:
            print(f"[Memory saved: {user_input.strip()}]")
        return saved
    return False


def forget_fact(target):
    """Removes matching facts by 1-based number, keyword, or 'all'."""
    mem = _load_memory()
    facts = mem["facts"]
    if not facts:
        print("Nexus: I don't have any saved memories to forget.")
        return

    query = target.strip().lower()
    if query in ("all", "everything"):
        count = len(facts)
        mem["facts"] = []
        _rebuild_index()
        _save_memory()
        print(f"Nexus: Cleared {count} saved memor{'y' if count == 1 else 'ies'}.")
        return

    if query.isdigit():
        idx = int(query) - 1
        if 0 <= idx < len(facts):
            removed = facts.pop(idx)
            _rebuild_index()
            _save_memory()
            print(f"Nexus: Forgot \"{removed['text']}\".")
            return

    q_words = _tokenize(query)
    kept = []
    removed_list = []
    for fact in facts:
        text_low = fact.get("text", "").lower()
        if query in text_low or (q_words and q_words.issubset(set(fact.get("keywords", [])))):
            removed_list.append(fact["text"])
        else:
            kept.append(fact)

    if not removed_list:
        print(f"Nexus: Couldn't find any memory matching '{target}'.")
        return

    mem["facts"] = kept
    _rebuild_index()
    _save_memory()
    print(f"Nexus: Forgot {len(removed_list)} memor{'y' if len(removed_list) == 1 else 'ies'}.")


def show_memories():
    """Displays all saved facts, pending tasks, and notes."""
    mem = _load_memory()
    facts = mem["facts"]
    tasks = mem["tasks"]
    notes = mem["notes"]

    if not facts and not tasks and not notes:
        print("Nexus: Nothing saved in memory yet.")
        return

    if facts:
        print("\nNexus Long-Term Memories:")
        for i, fact in enumerate(facts, 1):
            print(f"  [{i}] {fact['text']}")

    if tasks:
        print("\nTasks:")
        for i, task in enumerate(tasks, 1):
            mark = "x" if task.get("done") else " "
            print(f"  [{i}] [{mark}] {task['text']}")

    if notes:
        print("\nNotes:")
        for i, note in enumerate(notes, 1):
            print(f"  [{i}] {note['text']}")


def get_relevant_memory_context(query, max_facts=5):
    """
    Retrieves only the most relevant facts from RAM using the keyword index (O(1) lookup per word)
    plus pending tasks, keeping the LLM prompt fast and focused.
    """
    mem = _load_memory()
    facts = mem["facts"]
    pending_tasks = [t["text"] for t in mem["tasks"] if not t.get("done")]

    selected_facts = []
    if facts:
        q_tokens = _tokenize(query)
        scores = {}
        for token in q_tokens:
            for idx in _keyword_index.get(token, ()):
                scores[idx] = scores.get(idx, 0) + 1

        if scores:
            ranked_idxs = sorted(scores.keys(), key=lambda i: (scores[i], i), reverse=True)
            selected_facts = [facts[i]["text"] for i in ranked_idxs[:max_facts]]
        else:
            # No keyword overlap -> include only the latest 3 facts for general awareness
            selected_facts = [f["text"] for f in facts[-3:]]

    lines = []
    if selected_facts:
        lines.append("Saved facts about MS:")
        for item in selected_facts:
            lines.append(f"- {item}")
    if pending_tasks:
        lines.append("MS's pending tasks:")
        for item in pending_tasks[:5]:
            lines.append(f"- {item}")

    return "\n".join(lines)


# ==============================
# TASKS & NOTES
# ==============================

def add_task(text):
    task_text = text.strip()
    if not task_text:
        print("Nexus: Tell me what task to add.")
        return
    mem = _load_memory()
    mem["tasks"].append({
        "text": task_text,
        "done": False,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    _save_memory()
    print(f"Nexus: Added task #{len(mem['tasks'])}: \"{task_text}\"")


def show_tasks():
    mem = _load_memory()
    tasks = mem["tasks"]
    if not tasks:
        print("Nexus: Your to-do list is empty.")
        return
    print("Nexus: Your To-Do List:")
    for i, task in enumerate(tasks, 1):
        mark = "x" if task.get("done") else " "
        print(f"  [{i}] [{mark}] {task['text']}")


def complete_task(target):
    mem = _load_memory()
    tasks = mem["tasks"]
    if not tasks:
        print("Nexus: Your to-do list is empty.")
        return

    q = target.strip().lower()
    if q.isdigit():
        idx = int(q) - 1
        if 0 <= idx < len(tasks):
            tasks[idx]["done"] = True
            _save_memory()
            print(f"Nexus: Marked task #{idx + 1} done: \"{tasks[idx]['text']}\"")
            return

    for i, task in enumerate(tasks):
        if q in task["text"].lower():
            task["done"] = True
            _save_memory()
            print(f"Nexus: Marked task #{i + 1} done: \"{task['text']}\"")
            return

    print(f"Nexus: Couldn't find a task matching '{target}'.")


def delete_task(target):
    mem = _load_memory()
    tasks = mem["tasks"]
    if not tasks:
        print("Nexus: Your to-do list is empty.")
        return

    q = target.strip().lower()
    if q in ("all", "done", "completed"):
        if q == "all":
            mem["tasks"] = []
            _save_memory()
            print("Nexus: Cleared all tasks.")
        else:
            before = len(tasks)
            mem["tasks"] = [t for t in tasks if not t.get("done")]
            _save_memory()
            print(f"Nexus: Removed {before - len(mem['tasks'])} completed task(s).")
        return

    if q.isdigit():
        idx = int(q) - 1
        if 0 <= idx < len(tasks):
            removed = tasks.pop(idx)
            _save_memory()
            print(f"Nexus: Deleted task: \"{removed['text']}\"")
            return

    for i, task in enumerate(tasks):
        if q in task["text"].lower():
            removed = tasks.pop(i)
            _save_memory()
            print(f"Nexus: Deleted task: \"{removed['text']}\"")
            return

    print(f"Nexus: Couldn't find a task matching '{target}'.")


def add_note(text):
    note_text = text.strip()
    if not note_text:
        print("Nexus: Tell me what note to save.")
        return
    mem = _load_memory()
    mem["notes"].append({
        "text": note_text,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    _save_memory()
    print(f"Nexus: Saved note #{len(mem['notes'])}: \"{note_text}\"")


def show_notes():
    mem = _load_memory()
    notes = mem["notes"]
    if not notes:
        print("Nexus: No saved notes yet.")
        return
    print("Nexus: Your Notes:")
    for i, note in enumerate(notes, 1):
        print(f"  [{i}] {note['text']} ({note.get('created_at', '')})")


def delete_note(target):
    mem = _load_memory()
    notes = mem["notes"]
    if not notes:
        print("Nexus: No saved notes to delete.")
        return

    q = target.strip().lower()
    if q == "all":
        mem["notes"] = []
        _save_memory()
        print("Nexus: Cleared all notes.")
        return

    if q.isdigit():
        idx = int(q) - 1
        if 0 <= idx < len(notes):
            removed = notes.pop(idx)
            _save_memory()
            print(f"Nexus: Deleted note: \"{removed['text']}\"")
            return

    for i, note in enumerate(notes):
        if q in note["text"].lower():
            removed = notes.pop(i)
            _save_memory()
            print(f"Nexus: Deleted note: \"{removed['text']}\"")
            return

    print(f"Nexus: Couldn't find a note matching '{target}'.")
