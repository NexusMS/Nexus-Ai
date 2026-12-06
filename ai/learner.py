import json
import math
import os
import re
import urllib.request
from datetime import datetime

from config import OLLAMA_URL

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LEARNING_FILE = os.path.join(DATA_DIR, "nexus_learning.json")
KNOWLEDGE_FILE = os.path.join(DATA_DIR, "nexus_knowledge.json")
KNOWLEDGE_DIR = os.path.join(DATA_DIR, "knowledge")
TRAINING_LOG_FILE = os.path.join(DATA_DIR, "training.jsonl")
EMBED_MODEL = "nomic-embed-text"

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "am", "be", "been", "to", "of",
    "in", "on", "at", "for", "with", "about", "and", "or", "my", "me", "i", "you",
    "your", "it", "this", "that", "what", "when", "where", "who", "how", "why",
    "do", "did", "does", "can", "could", "would", "should", "will", "please",
}

_learning_cache = None
_knowledge_cache = None
_embed_available = None


def _tokenize(text):
    words = re.findall(r"[a-z0-9_]+", (text or "").lower())
    return [w for w in words if len(w) > 1 and w not in _STOPWORDS]


def _load_learning():
    global _learning_cache
    if _learning_cache is not None:
        return _learning_cache

    data = {"rules": [], "aliases": {}}
    if os.path.isfile(LEARNING_FILE):
        try:
            with open(LEARNING_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                if isinstance(loaded.get("rules"), list):
                    data["rules"] = loaded["rules"]
                if isinstance(loaded.get("aliases"), dict):
                    data["aliases"] = loaded["aliases"]
        except (json.JSONDecodeError, OSError):
            pass

    _learning_cache = data
    return _learning_cache


def _save_learning():
    if _learning_cache is None:
        return
    try:
        os.makedirs(os.path.dirname(LEARNING_FILE), exist_ok=True)
        with open(LEARNING_FILE, "w", encoding="utf-8") as f:
            json.dump(_learning_cache, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def reset_learner_cache():
    global _learning_cache, _knowledge_cache, _knowledge_synced
    _learning_cache = None
    _knowledge_cache = None
    _knowledge_synced = False


# ==============================
# 1. CORRECTION & STYLE LEARNING
# ==============================

_CORRECTION_PATTERNS = (
    re.compile(r"^(?:please\s+)?(?:always|never|don't|do not|stop)\s+(?:reply|respond|talk|speak|answer|use|suggest|add|include|say|explain|write)\b", re.IGNORECASE),
    re.compile(r"^(?:please\s+)?(?:be|keep\s+(?:replies|answers|responses))\s+(?:short|shorter|concise|brief|detailed|simpler|direct)\b", re.IGNORECASE),
    re.compile(r"^(?:no,?\s*)?(?:i\s+meant|from\s+now\s+on|next\s+time)\b", re.IGNORECASE),
    re.compile(r"^remember\s+to\s+(?:always|never)\b", re.IGNORECASE),
)

_RULE_CONFLICT_GROUPS = (
    ("length", re.compile(r"\b(?:short|shorter|concise|brief|long|detailed|detail)\b", re.IGNORECASE)),
    ("emoji", re.compile(r"\b(?:emoji|emojis)\b", re.IGNORECASE)),
    ("bro", re.compile(r"\b(?:say\s+bro|use\s+bro|brother)\b", re.IGNORECASE)),
    ("language", re.compile(r"\b(?:hindi|english|hinglish)\b", re.IGNORECASE)),
)


def _infer_rule_slot(text):
    for slot, pat in _RULE_CONFLICT_GROUPS:
        if pat.search(text):
            return slot
    return None


def record_correction(rule_text, quiet=False):
    """Saves or updates a learned behavior/style rule from user feedback."""
    cleaned = rule_text.strip().rstrip(".")
    if not cleaned or "?" in cleaned:
        return False

    data = _load_learning()
    rules = data["rules"]
    lower_new = cleaned.lower()
    for r in rules:
        if r.get("text", "").lower() == lower_new:
            return False

    slot = _infer_rule_slot(cleaned)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    if slot:
        for r in rules:
            if r.get("slot") == slot:
                r["previous"] = r.get("text", "")
                r["text"] = cleaned
                r["updated_at"] = now_str
                _save_learning()
                if not quiet:
                    print(f"[Learned updated preference: {cleaned}]")
                return True

    rules.append({
        "text": cleaned,
        "slot": slot,
        "created_at": now_str,
        "updated_at": now_str,
    })
    if len(rules) > 30:
        del rules[:-30]
    _save_learning()
    if not quiet:
        print(f"[Learned rule: {cleaned}]")
    return True


def maybe_learn_correction(user_input):
    """Automatically detects corrections/style feedback in chat & saves them."""
    cleaned = (user_input or "").strip()
    if not cleaned or "?" in cleaned or len(cleaned) > 180:
        return False

    # Check if it's teaching a command alias first ("when i say X open/run/do Y")
    alias_match = re.match(
        r"^(?:when\s+i\s+say|if\s+i\s+say)\s+[\"']?([^\"']+?)[\"']?\s*(?:,|then|->|=|\bdo\b|\brun\b|\bmean\b|\bi\s+mean\b)\s+(.+)$",
        cleaned,
        re.IGNORECASE,
    )
    if alias_match:
        trigger = alias_match.group(1).strip().lower()
        target_cmd = alias_match.group(2).strip().strip('"').strip("'")
        if trigger and target_cmd and len(trigger.split()) <= 6:
            learn_alias(trigger, target_cmd)
            return True

    if any(pat.search(cleaned) for pat in _CORRECTION_PATTERNS):
        return record_correction(cleaned, quiet=False)
    return False


# ==============================
# 2. PERSONAL ALIAS LEARNING
# ==============================

def learn_alias(trigger, target_command):
    """Saves a custom user phrase -> Nexus command shortcut."""
    key = " ".join(trigger.lower().split())
    val = target_command.strip()
    if not key or not val:
        return False
    data = _load_learning()
    data["aliases"][key] = val
    _save_learning()
    print(f"Nexus: Learned shortcut '{key}' -> '{val}'")
    return True


def resolve_learned_alias(command):
    """Returns mapped command if user taught an exact custom shortcut, else None."""
    key = " ".join((command or "").lower().split())
    aliases = _load_learning().get("aliases", {})
    return aliases.get(key)


# ==============================
# 3. LOCAL KNOWLEDGE BASE (RAG)
# ==============================

def _load_knowledge():
    global _knowledge_cache
    if _knowledge_cache is not None:
        return _knowledge_cache

    chunks = []
    if os.path.isfile(KNOWLEDGE_FILE):
        try:
            with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, list):
                chunks = loaded
        except (json.JSONDecodeError, OSError):
            pass

    _knowledge_cache = chunks
    return _knowledge_cache


def _save_knowledge():
    if _knowledge_cache is None:
        return
    try:
        os.makedirs(os.path.dirname(KNOWLEDGE_FILE), exist_ok=True)
        with open(KNOWLEDGE_FILE, "w", encoding="utf-8") as f:
            json.dump(_knowledge_cache, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def _try_ollama_embed(text):
    """Uses Ollama embeddings API if nomic-embed-text is available; returns list[float] or None."""
    global _embed_available
    if _embed_available is False:
        return None
    embed_url = OLLAMA_URL.rsplit("/api/", 1)[0] + "/api/embeddings"
    payload = json.dumps({"model": EMBED_MODEL, "prompt": text[:1500]}).encode("utf-8")
    req = urllib.request.Request(
        embed_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            vec = body.get("embedding")
            if isinstance(vec, list) and vec:
                _embed_available = True
                return vec
    except Exception:
        _embed_available = False
    return None


def _cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _chunk_text(text, chunk_size=420, overlap=60):
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    chunks = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end].strip())
        if end >= len(clean):
            break
        start = max(start + 1, end - overlap)
    return chunks


def ingest_knowledge_file(path):
    """Reads a text/code/markdown file (or folder) and indexes its chunks into local knowledge."""
    from automation.file_manager import resolve_user_path

    target = resolve_user_path(path)
    if not target or not os.path.exists(target):
        print(f"Nexus: Couldn't find '{path}' to learn from.")
        return 0

    files = []
    if os.path.isdir(target):
        for root_dir, _dirs, names in os.walk(target):
            for name in names:
                if name.lower().endswith((".txt", ".md", ".py", ".json", ".csv", ".log")):
                    files.append(os.path.join(root_dir, name))
    else:
        files.append(target)

    store = _load_knowledge()
    added_chunks = 0
    for fpath in files:
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                raw = f.read(60000)
        except (UnicodeDecodeError, OSError):
            continue

        abs_p = os.path.abspath(fpath)
        # Replace older chunks from the same file so updates stay fresh
        store[:] = [c for c in store if c.get("source") != abs_p]

        for idx, chunk in enumerate(_chunk_text(raw)):
            vec = _try_ollama_embed(chunk)
            store.append({
                "source": abs_p,
                "name": os.path.basename(abs_p),
                "mtime": os.path.getmtime(abs_p),
                "chunk_idx": idx,
                "text": chunk,
                "tokens": sorted(set(_tokenize(chunk))),
                "embedding": vec,
            })
            added_chunks += 1

    if len(store) > 500:
        del store[:-500]
    _save_knowledge()
    print(f"Nexus: Learned {added_chunks} knowledge chunk(s) from {len(files)} file(s).")
    return added_chunks


def search_knowledge(query, top_k=3):
    """Retrieves top matching knowledge chunks via embeddings or fast token overlap."""
    store = _load_knowledge()
    if not store:
        return []

    q_tokens = set(_tokenize(query))
    q_vec = _try_ollama_embed(query) if any(c.get("embedding") for c in store) else None

    scored = []
    for item in store:
        score = 0.0
        if q_vec and item.get("embedding"):
            score += _cosine(q_vec, item["embedding"]) * 5.0
        if q_tokens:
            overlap = len(q_tokens & set(item.get("tokens", [])))
            if overlap:
                score += overlap * 1.5
        if score > 0.4:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _s, item in scored[:top_k]]


def show_learned_status():
    """Displays learned rules, aliases, and indexed knowledge files."""
    data = _load_learning()
    rules = data.get("rules", [])
    aliases = data.get("aliases", {})
    store = _load_knowledge()

    print("\nNexus Self-Learning Status:")
    print(f"  Behavior rules : {len(rules)}")
    for i, r in enumerate(rules, 1):
        print(f"    [{i}] {r['text']}")
    print(f"  Custom aliases : {len(aliases)}")
    for k, v in aliases.items():
        print(f"    '{k}' -> '{v}'")
    sources = sorted({c.get("name", "unknown") for c in store})
    print(f"  Knowledge base : {len(store)} chunk(s) across {len(sources)} file(s)")
    if sources:
        print("    Files:", ", ".join(sources[:10]))


_knowledge_synced = False


def sync_knowledge_folder(force=False):
    """Auto-indexes any new or modified files placed inside data/knowledge/."""
    global _knowledge_synced
    if _knowledge_synced and not force:
        return 0
    _knowledge_synced = True

    if not os.path.isdir(KNOWLEDGE_DIR):
        return 0

    store = _load_knowledge()
    known_mtimes = {}
    for c in store:
        src = c.get("source")
        if src:
            known_mtimes[src] = max(known_mtimes.get(src, 0.0), c.get("mtime", 0.0))

    changed = 0
    for root_dir, _dirs, names in os.walk(KNOWLEDGE_DIR):
        for name in names:
            if not name.lower().endswith((".txt", ".md", ".py", ".json", ".csv", ".log")):
                continue
            full_path = os.path.abspath(os.path.join(root_dir, name))
            try:
                mtime = os.path.getmtime(full_path)
            except OSError:
                continue
            if known_mtimes.get(full_path, 0.0) < mtime:
                changed += ingest_knowledge_file(full_path)
    return changed


def get_learned_context(query, max_chars=550):
    """Formats learned behavior rules + relevant knowledge chunks within a prompt budget."""
    sync_knowledge_folder()
    parts = []
    rules = _load_learning().get("rules", [])
    if rules:
        parts.append("Learned user preferences & rules for MS (follow strictly):")
        for r in rules[-6:]:
            parts.append(f"- {r['text']}")

    hits = search_knowledge(query, top_k=2)
    if hits:
        parts.append("Relevant snippets from MS's fed knowledge files:")
        for h in hits:
            parts.append(f"- [{h.get('name', 'file')}] {h.get('text', '')[:220]}")

    text = "\n".join(parts)
    if len(text) > max_chars:
        text = text[: max_chars - 3].rstrip() + "..."
    return text


# ==============================
# 4. CHAT DATASET LOGGER
# ==============================

def log_training_sample(user_msg, assistant_reply):
    """Logs clean chat turns to data/training.jsonl for optional future fine-tuning."""
    u = (user_msg or "").strip()
    a = (assistant_reply or "").strip()
    if not u or not a or a.startswith("Nexus AI:") or len(u) < 4:
        return
    try:
        os.makedirs(os.path.dirname(TRAINING_LOG_FILE), exist_ok=True)
        record = {
            "messages": [
                {"role": "user", "content": u},
                {"role": "assistant", "content": a},
            ],
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open(TRAINING_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass
