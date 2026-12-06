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
    re.compile(r"\bmy\s+(?:birthday|bday|exam|test|deadline|goal|dream|hobby|hobbies|project|favorite|favourite|college|school|university|job|work|major|skill|schedule|pc|laptop|setup|ram|gpu|cpu|specs)\b", re.IGNORECASE),
    re.compile(r"\bi\s+(?:am\s+allergic|live\s+in|study|work\s+(?:at|as|in)|prefer|always|usually|love|hate|dislike)\b", re.IGNORECASE),
    re.compile(r"\b(?:i'm|i\s+am)\s+(?:building|working\s+on|developing|learning|making|creating|using)\b", re.IGNORECASE),
    re.compile(r"\bi\s+have\s+(?:a|an)\s+(?:exam|test|meeting|interview|deadline|appointment|class|project|pc|laptop)\b", re.IGNORECASE),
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

MAX_EPISODES = 50

_CATEGORY_PATTERNS = (
    ("preference", re.compile(r"\b(?:prefer|favorite|favourite|love|hate|dislike|like\s+using|always|usually)\b", re.IGNORECASE)),
    ("project", re.compile(r"\b(?:project|nexus|building|developing|working\s+on|creating|making|app|repo|codebase|coding|programming|learning)\b", re.IGNORECASE)),
    ("hardware", re.compile(r"\b(?:pc|laptop|cpu|ram|gpu|specs|hardware|processor|memory|gb|ollama|windows|linux|os)\b", re.IGNORECASE)),
    ("profile", re.compile(r"\b(?:birthday|bday|college|school|university|job|work|major|live\s+in|allergic|exam|test|deadline|meeting|interview|goal|dream|hobby|hobbies|schedule)\b", re.IGNORECASE)),
)


_memory_cache = None
_keyword_index = {}  # word -> set of fact indices in _memory_cache["facts"]


_SYNONYMS = {
    "laptop": "pc",
    "computer": "pc",
    "desktop": "pc",
    "memory": "ram",
    "processor": "cpu",
    "code": "coding",
    "program": "programming",
}


def _normalize_token(word):
    if word in _SYNONYMS:
        return _SYNONYMS[word]
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s"):
        return word[:-1]
    return word


def _tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    tokens = set()
    for w in words:
        if len(w) > 1 and w not in _STOPWORDS:
            tokens.add(w)
            tokens.add(_normalize_token(w))
    return tokens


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

    default_data = {"facts": [], "episodes": [], "tasks": [], "notes": [], "session_summary": ""}
    if os.path.isfile(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                default_data["facts"] = loaded.get("facts", []) if isinstance(loaded.get("facts"), list) else []
                default_data["episodes"] = loaded.get("episodes", []) if isinstance(loaded.get("episodes"), list) else []
                default_data["tasks"] = loaded.get("tasks", []) if isinstance(loaded.get("tasks"), list) else []
                default_data["notes"] = loaded.get("notes", []) if isinstance(loaded.get("notes"), list) else []
                if isinstance(loaded.get("session_summary"), str):
                    default_data["session_summary"] = loaded["session_summary"]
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


def get_saved_session_summary():
    """Returns the persisted summary from the previous session."""
    return _load_memory().get("session_summary", "")


def save_session_summary(summary_text):
    """Persists the rolling conversation summary to disk for cross-session continuity."""
    mem = _load_memory()
    mem["session_summary"] = (summary_text or "").strip()
    _save_memory()


def reset_memory_cache():
    """Clears the RAM cache (used when switching MEMORY_FILE in tests)."""
    global _memory_cache, _keyword_index
    _memory_cache = None
    _keyword_index = {}


def _classify_fact(text):
    """Infers (category, importance 1-5, slot_key) for smart retrieval & contradiction updates."""
    cleaned = text.strip()
    lower = cleaned.lower()

    category = "general"
    for cat, pattern in _CATEGORY_PATTERNS:
        if pattern.search(cleaned):
            category = cat
            break

    importance = 3
    if category in ("preference", "project", "hardware", "profile"):
        importance = 4
    if re.search(r"\b(?:nexus|allergic|exam|deadline|birthday|bday|goal|dream|important)\b", lower):
        importance = 5

    slot_key = None
    fav_match = re.match(r"^(?:my\s+)?favou?rite\s+(.+?)\s+(?:is|are|=)\b", lower)
    if fav_match:
        subject = re.sub(r"\s+", " ", fav_match.group(1).strip())
        slot_key = f"favorite:{subject}"
    else:
        attr_match = re.match(
            r"^my\s+(name|birthday|bday|job|work|college|school|university|major|goal|dream|exam|deadline|pc|laptop|setup|specs|ram|cpu|gpu)\s+(?:is|are|=)\b",
            lower
        )
        if attr_match:
            attr = attr_match.group(1)
            if attr == "bday":
                attr = "birthday"
            slot_key = f"attr:{attr}"
        elif re.match(r"^i\s+live\s+in\b", lower):
            slot_key = "profile:live_in"
        elif re.search(r"\b(?:vs\s*code|vscode|cursor|pycharm|sublime|neovim|vim|intellij)\b", lower):
            slot_key = "tool:editor"
        elif re.search(r"\b(?:chrome|firefox|brave|edge|opera|safari)\b", lower):
            slot_key = "tool:browser"
        elif re.search(r"\b(?:dark\s+mode|light\s+mode|dark\s+theme|light\s+theme)\b", lower):
            slot_key = "pref:theme"

    return category, importance, slot_key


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


def remember_fact(text, quiet=False, category=None, importance=None, slot_key=None, confidence="confirmed"):
    """Saves or updates a durable fact (with category, importance & contradiction check)."""
    fact_text = text.strip().rstrip(".")
    if not fact_text:
        if not quiet:
            print("Nexus: Tell me what you want me to remember.")
        return False

    mem = _load_memory()
    lower_new = fact_text.lower()

    # Avoid exact duplicates
    for existing in mem["facts"]:
        if existing.get("text", "").lower() == lower_new:
            if not quiet:
                print(f"Nexus: I already remember that: \"{existing['text']}\"")
            return False

    inferred_cat, inferred_imp, inferred_slot = _classify_fact(fact_text)
    cat = category or inferred_cat
    imp = importance if importance is not None else inferred_imp
    s_key = slot_key if slot_key is not None else inferred_slot
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    keywords = sorted(_tokenize(fact_text))

    # Contradiction update: replace conflicting fact sharing the same slot_key
    if s_key:
        for existing in mem["facts"]:
            if existing.get("slot_key") == s_key:
                prev_text = existing.get("text", "")
                existing["previous"] = prev_text
                existing["text"] = fact_text
                existing["keywords"] = keywords
                existing["category"] = cat
                existing["importance"] = imp
                existing["updated_at"] = now_str
                _rebuild_index()
                _save_memory()
                if not quiet:
                    print(f"Nexus: Updated memory ({s_key}): \"{prev_text}\" -> \"{fact_text}\"")
                return True

    mem["facts"].append({
        "text": fact_text,
        "keywords": keywords,
        "category": cat,
        "importance": imp,
        "confidence": confidence,
        "slot_key": s_key,
        "recall_count": 0,
        "created_at": now_str,
        "updated_at": now_str,
    })
    if len(mem["facts"]) > 15:
        consolidate_memories(quiet=True)
    _rebuild_index()
    _save_memory()

    if not quiet:
        print(f"Nexus: Got it, I'll remember that: \"{fact_text}\"")
    return True


def consolidate_memories(quiet=False):
    """Merges near-duplicate facts (high token overlap in same category) to keep memory lean."""
    mem = _load_memory()
    facts = mem["facts"]
    if len(facts) < 2:
        return 0

    kept = []
    merged_count = 0
    for fact in facts:
        f_tokens = set(fact.get("keywords", []))
        f_cat = fact.get("category", "general")
        matched_idx = None

        if f_tokens:
            for idx, existing in enumerate(kept):
                if existing.get("category", "general") != f_cat:
                    continue
                e_tokens = set(existing.get("keywords", []))
                if not e_tokens:
                    continue
                union = len(f_tokens | e_tokens)
                jaccard = len(f_tokens & e_tokens) / union if union else 0.0
                if jaccard >= 0.75:
                    matched_idx = idx
                    break

        if matched_idx is not None:
            existing = kept[matched_idx]
            # Keep the higher-confidence / higher-importance / newer one
            f_rank = (1 if fact.get("confidence") == "confirmed" else 0, fact.get("importance", 3))
            e_rank = (1 if existing.get("confidence") == "confirmed" else 0, existing.get("importance", 3))
            if f_rank >= e_rank:
                fact["previous"] = existing.get("text", "")
                kept[matched_idx] = fact
            merged_count += 1
        else:
            kept.append(fact)

    if merged_count:
        mem["facts"] = kept
        _rebuild_index()
        _save_memory()
        if not quiet:
            print(f"Nexus: Consolidated {merged_count} duplicate memor{'y' if merged_count == 1 else 'ies'}.")
    return merged_count


def record_episode(summary, kind="action"):
    """Records a short-term episodic action/event (up to MAX_EPISODES) so Nexus remembers what it did."""
    text = (summary or "").strip()
    if not text:
        return False

    mem = _load_memory()
    episodes = mem.setdefault("episodes", [])
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Skip exact back-to-back duplicate within the same second/entry
    if episodes and episodes[-1].get("text") == text:
        return False

    episodes.append({
        "text": text,
        "kind": kind,
        "keywords": sorted(_tokenize(text)),
        "timestamp": now_str,
    })
    if len(episodes) > MAX_EPISODES:
        del episodes[:-MAX_EPISODES]

    _save_memory()
    return True


def ensure_hardware_memory():
    """Saves MS's basic PC hardware profile once into long-term memory for contextual advice."""
    try:
        mem = _load_memory()
        for fact in mem["facts"]:
            if fact.get("slot_key") == "hardware:specs" or fact.get("category") == "hardware":
                return False

        import platform
        import psutil

        os_info = f"{platform.system()} {platform.release()}".strip()
        cpu_name = platform.processor() or platform.machine() or "Unknown CPU"
        threads = psutil.cpu_count(logical=True) or "?"
        ram_gb = round(psutil.virtual_memory().total / (1024 ** 3), 1)
        spec_text = f"MS's PC specs: OS {os_info}, CPU {cpu_name} ({threads} threads), RAM {ram_gb} GB"
        return remember_fact(spec_text, quiet=True, category="hardware", importance=4, slot_key="hardware:specs")
    except Exception:
        return False


def maybe_auto_remember(user_input):
    """Passively saves important personal facts mentioned in chat while ignoring temporary questions."""
    if is_important_fact(user_input):
        saved = remember_fact(user_input, quiet=True, confidence="inferred")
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
    """Displays all saved facts (with category, importance, timestamps), recent episodes, tasks, and notes."""
    mem = _load_memory()
    facts = mem["facts"]
    episodes = mem.get("episodes", [])
    tasks = mem["tasks"]
    notes = mem["notes"]

    if not facts and not episodes and not tasks and not notes:
        print("Nexus: Nothing saved in memory yet.")
        return

    if facts:
        print("\nNexus Long-Term Memories:")
        for i, fact in enumerate(facts, 1):
            cat = fact.get("category", "general")
            imp = fact.get("importance", 3)
            stamp = fact.get("updated_at") or fact.get("created_at") or "unknown"
            extra = f" (updated from: \"{fact['previous']}\")" if fact.get("previous") else ""
            print(f"  [{i}] [{cat} | imp {imp}/5 | {stamp}] {fact['text']}{extra}")

    if episodes:
        print("\nRecent Actions & Events:")
        for ep in episodes[-10:]:
            print(f"  - [{ep.get('timestamp', '')}] {ep['text']}")

    if tasks:
        print("\nTasks:")
        for i, task in enumerate(tasks, 1):
            mark = "x" if task.get("done") else " "
            print(f"  [{i}] [{mark}] {task['text']}")

    if notes:
        print("\nNotes:")
        for i, note in enumerate(notes, 1):
            print(f"  [{i}] {note['text']}")


_HARDWARE_QUERY_HINTS = {"pc", "laptop", "computer", "cpu", "ram", "gpu", "specs", "hardware", "model", "ollama", "run", "7b", "14b", "system"}


def get_relevant_memory_context(query, max_facts=5, max_episodes=6):
    """
    Retrieves relevant long-term facts (weighted by keyword match, importance & hardware hints),
    recent episodic PC actions, and pending tasks for prompt injection.
    """
    ensure_hardware_memory()
    mem = _load_memory()
    facts = mem["facts"]
    episodes = mem.get("episodes", [])
    pending_tasks = [t["text"] for t in mem["tasks"] if not t.get("done")]

    selected_facts = []
    q_tokens = _tokenize(query)
    if facts:
        wants_hardware = bool(q_tokens & _HARDWARE_QUERY_HINTS)
        scores = {}
        for token in q_tokens:
            for idx in _keyword_index.get(token, ()):
                scores[idx] = scores.get(idx, 0) + 2.0

        if wants_hardware:
            for idx, f in enumerate(facts):
                if f.get("category") == "hardware":
                    scores[idx] = scores.get(idx, 0) + 3.0

        if scores:
            def _rank_key(i):
                f = facts[i]
                conf_bonus = 0.5 if f.get("confidence", "confirmed") == "confirmed" else 0.0
                usage_bonus = min(f.get("recall_count", 0), 5) * 0.25
                return (scores[i] + f.get("importance", 3) * 0.4 + conf_bonus + usage_bonus, i)

            ranked_idxs = sorted(scores.keys(), key=_rank_key, reverse=True)
            chosen_idxs = ranked_idxs[:max_facts]
            selected_facts = [facts[i]["text"] for i in chosen_idxs]

            now_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            for i in chosen_idxs:
                facts[i]["recall_count"] = facts[i].get("recall_count", 0) + 1
                facts[i]["last_recalled"] = now_stamp
        else:
            # No keyword overlap -> include top facts by importance, confidence & recency
            ranked_all = sorted(
                range(len(facts)),
                key=lambda i: (
                    facts[i].get("importance", 3) + (0.5 if facts[i].get("confidence", "confirmed") == "confirmed" else 0.0),
                    i,
                ),
                reverse=True,
            )
            selected_facts = [facts[i]["text"] for i in ranked_all[:3]]

    selected_episodes = []
    if episodes:
        recent_eps = episodes[-max_episodes:]
        seen_eps = {id(ep) for ep in recent_eps}
        matched_eps = []
        if q_tokens:
            for ep in episodes[:-max_episodes]:
                if q_tokens & set(ep.get("keywords", [])):
                    matched_eps.append(ep)
        combined = matched_eps[-3:] + [ep for ep in recent_eps if id(ep) not in {id(m) for m in matched_eps[-3:]}]
        selected_episodes = combined[-max_episodes:]

    lines = []
    if selected_facts:
        lines.append("Saved facts about MS:")
        for item in selected_facts:
            lines.append(f"- {item}")
    if selected_episodes:
        lines.append("Recent PC actions & events (most recent last):")
        for ep in selected_episodes:
            lines.append(f"- [{ep.get('timestamp', '')}] {ep['text']}")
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
