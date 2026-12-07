import contextlib
import json
import math
import os
import re
import sqlite3
import threading
import urllib.request
from datetime import datetime, timedelta

from config import MEMORY_FILE, OLLAMA_URL

EMBED_MODEL = "nomic-embed-text"
_embed_model_available = None
_backfill_started = False

_DEFAULT_MEMORY_FILE = MEMORY_FILE
DB_FILE = os.path.join(os.path.dirname(MEMORY_FILE), "nexus.db")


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
_mem_lock = threading.RLock()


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


def _get_db_path():
    if MEMORY_FILE == _DEFAULT_MEMORY_FILE:
        return DB_FILE
    base, _ = os.path.splitext(MEMORY_FILE)
    return base + ".db"


def _connect_db():
    db_path = _get_db_path()
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            keywords TEXT DEFAULT '[]',
            category TEXT DEFAULT 'general',
            importance INTEGER DEFAULT 3,
            confidence TEXT DEFAULT 'confirmed',
            slot_key TEXT,
            recall_count INTEGER DEFAULT 0,
            previous TEXT,
            created_at TEXT,
            updated_at TEXT,
            last_recalled TEXT
        );
        CREATE TABLE IF NOT EXISTS episodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            kind TEXT DEFAULT 'action',
            keywords TEXT DEFAULT '[]',
            timestamp TEXT
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            done INTEGER DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            due_at TEXT NOT NULL,
            fired INTEGER DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
            text, category, keywords, content='facts', content_rowid='id', tokenize='porter unicode61'
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts USING fts5(
            text, content='episodes', content_rowid='id', tokenize='porter unicode61'
        );
        """
    )
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(facts)").fetchall()}
    if "embedding" not in cols:
        conn.execute("ALTER TABLE facts ADD COLUMN embedding TEXT")
    if "expires_at" not in cols:
        conn.execute("ALTER TABLE facts ADD COLUMN expires_at TEXT")
    return conn


@contextlib.contextmanager
def _db_conn():
    """Opens, configures, commits/closes SQLite connections cleanly so Windows never holds file locks."""
    conn = _connect_db()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrate_json_into_db(conn):
    row = conn.execute("SELECT value FROM meta WHERE key = 'migrated_json'").fetchone()
    if row is not None or not os.path.isfile(MEMORY_FILE):
        return

    count = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    if count == 0:
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for fact in loaded.get("facts", []):
                    conn.execute(
                        "INSERT INTO facts (text, keywords, category, importance, confidence, slot_key, recall_count, previous, created_at, updated_at, last_recalled) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            fact.get("text", ""),
                            json.dumps(fact.get("keywords", [])),
                            fact.get("category", "general"),
                            int(fact.get("importance", 3)),
                            fact.get("confidence", "confirmed"),
                            fact.get("slot_key"),
                            int(fact.get("recall_count", 0)),
                            fact.get("previous"),
                            fact.get("created_at", ""),
                            fact.get("updated_at", ""),
                            fact.get("last_recalled", ""),
                        ),
                    )
                for ep in loaded.get("episodes", []):
                    conn.execute(
                        "INSERT INTO episodes (text, kind, keywords, timestamp) VALUES (?, ?, ?, ?)",
                        (ep.get("text", ""), ep.get("kind", "action"), json.dumps(ep.get("keywords", [])), ep.get("timestamp", "")),
                    )
                for t in loaded.get("tasks", []):
                    conn.execute(
                        "INSERT INTO tasks (text, done, created_at) VALUES (?, ?, ?)",
                        (t.get("text", ""), 1 if t.get("done") else 0, t.get("created_at", "")),
                    )
                for n in loaded.get("notes", []):
                    conn.execute(
                        "INSERT INTO notes (text, created_at) VALUES (?, ?)",
                        (n.get("text", ""), n.get("created_at", "")),
                    )
                sess = loaded.get("session_summary", "")
                if isinstance(sess, str) and sess:
                    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('session_summary', ?)", (sess,))
        except (json.JSONDecodeError, OSError):
            pass

    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('migrated_json', '1')")
    conn.execute("INSERT INTO facts_fts(facts_fts) VALUES('rebuild')")
    conn.execute("INSERT INTO episodes_fts(episodes_fts) VALUES('rebuild')")
    conn.commit()


def _load_memory():
    global _memory_cache
    with _mem_lock:
        if _memory_cache is not None:
            return _memory_cache

        default_data = {"facts": [], "episodes": [], "tasks": [], "notes": [], "reminders": [], "session_summary": ""}
        try:
            with _db_conn() as conn:
                _migrate_json_into_db(conn)
                for row in conn.execute("SELECT * FROM facts ORDER BY id ASC"):
                    try:
                        kws = json.loads(row["keywords"] or "[]")
                    except json.JSONDecodeError:
                        kws = []
                    item = {
                        "id": row["id"],
                        "text": row["text"],
                        "keywords": kws,
                        "category": row["category"] or "general",
                        "importance": row["importance"] or 3,
                        "confidence": row["confidence"] or "confirmed",
                        "slot_key": row["slot_key"],
                        "recall_count": row["recall_count"] or 0,
                        "created_at": row["created_at"] or "",
                        "updated_at": row["updated_at"] or "",
                    }
                    if row["previous"]:
                        item["previous"] = row["previous"]
                    if row["last_recalled"]:
                        item["last_recalled"] = row["last_recalled"]
                    if "expires_at" in row.keys() and row["expires_at"]:
                        item["expires_at"] = row["expires_at"]
                    if "embedding" in row.keys() and row["embedding"]:
                        try:
                            emb = json.loads(row["embedding"])
                            if isinstance(emb, list) and emb:
                                item["embedding"] = emb
                        except json.JSONDecodeError:
                            pass
                    default_data["facts"].append(item)

                for row in conn.execute("SELECT * FROM episodes ORDER BY id ASC"):
                    try:
                        kws = json.loads(row["keywords"] or "[]")
                    except json.JSONDecodeError:
                        kws = []
                    default_data["episodes"].append({
                        "id": row["id"],
                        "text": row["text"],
                        "kind": row["kind"] or "action",
                        "keywords": kws,
                        "timestamp": row["timestamp"] or "",
                    })

                for row in conn.execute("SELECT * FROM tasks ORDER BY id ASC"):
                    default_data["tasks"].append({
                        "text": row["text"],
                        "done": bool(row["done"]),
                        "created_at": row["created_at"] or "",
                    })

                for row in conn.execute("SELECT * FROM notes ORDER BY id ASC"):
                    default_data["notes"].append({
                        "text": row["text"],
                        "created_at": row["created_at"] or "",
                    })

                for row in conn.execute("SELECT * FROM reminders ORDER BY id ASC"):
                    default_data["reminders"].append({
                        "text": row["text"],
                        "due_at": row["due_at"],
                        "fired": bool(row["fired"]),
                        "created_at": row["created_at"] or "",
                    })

                sess_row = conn.execute("SELECT value FROM meta WHERE key = 'session_summary'").fetchone()
                if sess_row and isinstance(sess_row["value"], str):
                    default_data["session_summary"] = sess_row["value"]
        except sqlite3.Error:
            pass

        _memory_cache = default_data
        _rebuild_index()
        return _memory_cache


def _save_memory():
    with _mem_lock:
        if _memory_cache is None:
            return
        try:
            with _db_conn() as conn:
                conn.execute("DELETE FROM facts")
                for fact in _memory_cache.get("facts", []):
                    emb_json = json.dumps(fact["embedding"]) if isinstance(fact.get("embedding"), list) else None
                    cur = conn.execute(
                        "INSERT INTO facts (text, keywords, category, importance, confidence, slot_key, recall_count, previous, created_at, updated_at, last_recalled, embedding, expires_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            fact.get("text", ""),
                            json.dumps(fact.get("keywords", []), ensure_ascii=False),
                            fact.get("category", "general"),
                            int(fact.get("importance", 3)),
                            fact.get("confidence", "confirmed"),
                            fact.get("slot_key"),
                            int(fact.get("recall_count", 0)),
                            fact.get("previous"),
                            fact.get("created_at", ""),
                            fact.get("updated_at", ""),
                            fact.get("last_recalled", ""),
                            emb_json,
                            fact.get("expires_at"),
                        ),
                    )
                    fact["id"] = cur.lastrowid

                conn.execute("DELETE FROM episodes")
                for ep in _memory_cache.get("episodes", []):
                    cur = conn.execute(
                        "INSERT INTO episodes (text, kind, keywords, timestamp) VALUES (?, ?, ?, ?)",
                        (
                            ep.get("text", ""),
                            ep.get("kind", "action"),
                            json.dumps(ep.get("keywords", []), ensure_ascii=False),
                            ep.get("timestamp", ""),
                        ),
                    )
                    ep["id"] = cur.lastrowid

                conn.execute("DELETE FROM tasks")
                for t in _memory_cache.get("tasks", []):
                    conn.execute(
                        "INSERT INTO tasks (text, done, created_at) VALUES (?, ?, ?)",
                        (t.get("text", ""), 1 if t.get("done") else 0, t.get("created_at", "")),
                    )

                conn.execute("DELETE FROM notes")
                for n in _memory_cache.get("notes", []):
                    conn.execute(
                        "INSERT INTO notes (text, created_at) VALUES (?, ?)",
                        (n.get("text", ""), n.get("created_at", "")),
                    )

                conn.execute("DELETE FROM reminders")
                for r in _memory_cache.get("reminders", []):
                    conn.execute(
                        "INSERT INTO reminders (text, due_at, fired, created_at) VALUES (?, ?, ?, ?)",
                        (r.get("text", ""), r.get("due_at", ""), 1 if r.get("fired") else 0, r.get("created_at", "")),
                    )

                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('session_summary', ?)",
                    (_memory_cache.get("session_summary", ""),),
                )
                conn.execute("INSERT INTO facts_fts(facts_fts) VALUES('rebuild')")
                conn.execute("INSERT INTO episodes_fts(episodes_fts) VALUES('rebuild')")
                conn.commit()
        except sqlite3.Error:
            pass


def _fts_search_ids(table_fts, query, limit=10):
    """Runs safe FTS5 BM25 search and returns {rowid: positive_score}."""
    terms = sorted({re.sub(r"[^a-z0-9]", "", t) for t in _tokenize(query)})
    terms = [t for t in terms if len(t) > 1]
    if not terms:
        return {}
    fts_expr = " OR ".join(f'"{t}"' for t in terms)
    scores = {}
    try:
        with _db_conn() as conn:
            sql = f"SELECT rowid, bm25({table_fts}) AS rank FROM {table_fts} WHERE {table_fts} MATCH ? ORDER BY rank LIMIT ?"
            for row in conn.execute(sql, (fts_expr, limit)):
                scores[row["rowid"]] = max(0.5, abs(float(row["rank"]))) + 2.0
    except sqlite3.Error:
        pass
    return scores


def get_saved_session_summary():
    """Returns the persisted summary from the previous session."""
    return _load_memory().get("session_summary", "")


def save_session_summary(summary_text):
    """Persists the rolling conversation summary to disk for cross-session continuity."""
    mem = _load_memory()
    mem["session_summary"] = (summary_text or "").strip()
    _save_memory()


def _try_embed_fact(text):
    """Generates a semantic vector using Ollama nomic-embed-text; returns None cleanly if unavailable."""
    global _embed_model_available
    if _embed_model_available is False or not text:
        return None
    embed_url = OLLAMA_URL.rsplit("/api/", 1)[0] + "/api/embeddings"
    payload = json.dumps({"model": EMBED_MODEL, "prompt": text[:1000]}).encode("utf-8")
    req = urllib.request.Request(
        embed_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=2) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            vec = body.get("embedding")
            if isinstance(vec, list) and vec:
                _embed_model_available = True
                return vec
    except Exception:
        _embed_model_available = False
    return None


def _cosine_similarity(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def reset_memory_cache():
    """Clears the RAM cache (used when switching MEMORY_FILE in tests)."""
    global _memory_cache, _keyword_index, _embed_model_available, _backfill_started
    _memory_cache = None
    _keyword_index = {}
    _embed_model_available = None
    _backfill_started = False


def _infer_expiry_date(text):
    """Returns YYYY-MM-DD for time-bound events (today/tomorrow/next week), else None."""
    lower = (text or "").lower()
    # Never expire recurring annual/profile dates like birthdays
    if re.search(r"\b(?:birthday|bday)\b", lower):
        return None
    today = datetime.now().date()
    if re.search(r"\b(?:today|tonight)\b", lower):
        return today.strftime("%Y-%m-%d")
    if re.search(r"\btomorrow\b", lower):
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")
    if re.search(r"\b(?:this|next)\s+week\b", lower):
        return (today + timedelta(days=7)).strftime("%Y-%m-%d")
    if re.search(r"\b(?:this|next)\s+month\b", lower):
        return (today + timedelta(days=30)).strftime("%Y-%m-%d")
    return None


def _is_fact_expired(fact, today_str=None):
    exp = fact.get("expires_at")
    if not exp:
        return False
    today_str = today_str or datetime.now().strftime("%Y-%m-%d")
    return str(exp) < today_str


def backfill_missing_embeddings():
    """Generates semantic embeddings for older facts that don't have one yet."""
    mem = _load_memory()
    facts = mem.get("facts", [])
    updated = 0
    for fact in facts:
        if _embed_model_available is False:
            break
        if not fact.get("embedding") and not _is_fact_expired(fact):
            vec = _try_embed_fact(fact.get("text", ""))
            if vec:
                with _mem_lock:
                    fact["embedding"] = vec
                updated += 1
    if updated:
        _save_memory()
    return updated


def backfill_missing_embeddings_async():
    """Runs embedding backfill quietly once per session without delaying chat."""
    global _backfill_started
    if _backfill_started or _embed_model_available is False:
        return None
    _backfill_started = True
    t = threading.Thread(target=backfill_missing_embeddings, daemon=True)
    t.start()
    return t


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
        "embedding": _try_embed_fact(fact_text),
        "expires_at": _infer_expiry_date(fact_text),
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


def clear_episodes():
    """Clears recent activity episodes from memory and SQLite."""
    with _mem_lock:
        mem = _load_memory()
        mem["episodes"] = []
        _save_memory()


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


_VALID_FACT_CATEGORIES = {"preference", "project", "hardware", "profile", "general"}
_SKIP_DISTILL_COMMAND_START = re.compile(
    r"^(?:open|launch|start|run|close|quit|delete|create|make|move|copy|rename|read|write|append|play|search|set|mute|unmute|lock|sleep|restart|shutdown)\b",
    re.IGNORECASE,
)


def maybe_auto_remember(user_input):
    """Passively saves important personal facts silently without cluttering chat."""
    if is_important_fact(user_input):
        with _mem_lock:
            return remember_fact(user_input, quiet=True, confidence="inferred")
    return False


def _extract_json_dict(raw):
    if not isinstance(raw, str):
        return None
    start = raw.find("{")
    if start == -1:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(raw[start:])
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, ValueError):
        return None


def _should_skip_distill(text):
    cleaned = (text or "").strip()
    if not cleaned or "?" in cleaned or len(cleaned.split()) <= 3:
        return True
    if _TEMP_QUESTION_START.match(cleaned) or _TEMP_MOOD_PATTERN.search(cleaned):
        return True
    if _SKIP_DISTILL_COMMAND_START.match(cleaned):
        return True
    return False


def distill_fact_with_ai(user_input):
    """Uses the local LLM to extract a clean third-person fact from natural chat (returns True if saved)."""
    cleaned = (user_input or "").strip()
    if _should_skip_distill(cleaned):
        return False

    prompt = f"""You are Nexus's long-term memory extractor for MS.
Analyze MS's message and decide if it contains durable personal information worth remembering long-term.

SAVE ONLY:
- Personal profile/identity (name, college, job, birthday, city, people MS knows)
- Durable preferences & habits (tools, languages, playlists, likes/dislikes, reply style)
- Ongoing projects, goals, deadlines, or hardware/setup details

DO NOT SAVE:
- Questions ("what is python?", "how is my ram?")
- PC/app/file commands ("open brave", "create waste.txt", "play beats")
- Greetings, reactions, or temporary moods ("hey", "lol", "im bored right now")

HOW TO FORMAT THE FACT:
- Rewrite into ONE clear, accurate, neutral third-person fact starting with "MS" or "MS's".
- Never write it as an imperative command (so later retrieval treats it purely as information, not an action).
- Pick category from: preference, project, hardware, profile, general.
- Pick importance from 1 to 5 (5 = critical goal/project/deadline, 4 = strong preference/tool, 3 = general).
- Set slot_key if it replaces a changeable value (e.g. "tool:editor", "favorite:playlist", "pref:theme"), otherwise null.

EXAMPLES:
- "hey bro wsp" -> {{"save": false}}
- "what is python?" -> {{"save": false}}
- "open discord and play beats" -> {{"save": false}}
- "wow i didn't saw my ram is already 5.7 used" -> {{"save": false}}
- "Sam is my friend helping me with the backend" -> {{"save": true, "fact": "MS's friend Sam is helping with the backend", "category": "project", "importance": 4, "slot_key": null}}
- "actually i switched from vs code to cursor today" -> {{"save": true, "fact": "MS uses Cursor as their code editor", "category": "preference", "importance": 4, "slot_key": "tool:editor"}}
- "playing wuthering waves rn" -> {{"save": true, "fact": "MS plays Wuthering Waves", "category": "preference", "importance": 3, "slot_key": null}}

Return ONLY valid JSON:
Message: "{cleaned}"
"""
    try:
        from ai.llm import ask_ai
        raw = ask_ai(prompt, stream=False, use_system_prompt=False, use_history=False)
    except Exception:
        return False

    if not isinstance(raw, str) or raw.startswith("Nexus AI:"):
        return False

    data = _extract_json_dict(raw)
    if not data or data.get("save") is not True:
        return False

    fact = str(data.get("fact", "")).strip().rstrip(".")
    if not fact or len(fact) > 180:
        return False

    # Ensure it reads strictly as third-person information about MS
    if not re.match(r"^MS(?:'s)?\b", fact):
        fact = f"MS: {fact}"

    cat = str(data.get("category", "general")).lower().strip()
    if cat not in _VALID_FACT_CATEGORIES:
        cat = "general"

    try:
        imp = max(1, min(5, int(data.get("importance", 3))))
    except (TypeError, ValueError):
        imp = 3

    slot_key = data.get("slot_key")
    if not isinstance(slot_key, str) or not slot_key.strip():
        slot_key = None
    else:
        slot_key = slot_key.strip().lower()[:60]

    with _mem_lock:
        return remember_fact(
            fact,
            quiet=True,
            category=cat,
            importance=imp,
            slot_key=slot_key,
            confidence="inferred",
        )


def extract_and_save_fact_async(user_input):
    """Runs AI fact distillation quietly on a background thread with 0ms delay to chat."""
    if _should_skip_distill(user_input):
        return None
    t = threading.Thread(target=distill_fact_with_ai, args=(user_input,), daemon=True)
    t.start()
    return t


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

    if facts and any(not f.get("embedding") for f in facts):
        backfill_missing_embeddings_async()

    selected_facts = []
    q_tokens = _tokenize(query)
    today_str = datetime.now().strftime("%Y-%m-%d")
    active_idxs = {idx for idx, f in enumerate(facts) if not _is_fact_expired(f, today_str)}
    if active_idxs:
        wants_hardware = bool(q_tokens & _HARDWARE_QUERY_HINTS)
        scores = {}
        for token in q_tokens:
            for idx in _keyword_index.get(token, ()):
                if idx in active_idxs:
                    scores[idx] = scores.get(idx, 0) + 1.5

        fts_fact_scores = _fts_search_ids("facts_fts", query, limit=max_facts * 2)
        if fts_fact_scores:
            id_to_idx = {f.get("id"): idx for idx, f in enumerate(facts) if f.get("id") is not None and idx in active_idxs}
            for row_id, bm_score in fts_fact_scores.items():
                idx = id_to_idx.get(row_id)
                if idx is not None:
                    scores[idx] = scores.get(idx, 0) + bm_score

        if any(facts[i].get("embedding") for i in active_idxs):
            q_vec = _try_embed_fact(query)
            if q_vec:
                for idx in active_idxs:
                    f_vec = facts[idx].get("embedding")
                    if f_vec:
                        cos = _cosine_similarity(q_vec, f_vec)
                        if cos >= 0.42:
                            scores[idx] = scores.get(idx, 0) + (cos - 0.35) * 6.0

        if wants_hardware:
            for idx in active_idxs:
                if facts[idx].get("category") == "hardware":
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
            # No keyword overlap -> include top active facts by importance, confidence & recency
            ranked_all = sorted(
                active_idxs,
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
        fts_ep_ids = set(_fts_search_ids("episodes_fts", query, limit=4).keys())
        matched_eps = []
        for ep in episodes[:-max_episodes]:
            if (ep.get("id") in fts_ep_ids) or (q_tokens and (q_tokens & set(ep.get("keywords", [])))):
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


# ==============================
# PROACTIVE REMINDERS / ALERTS
# ==============================

def add_reminder(text, seconds_from_now=None, due_at=None):
    """Stores a timed reminder in SQLite and prints confirmation."""
    msg = (text or "").strip()
    if not msg:
        print("Nexus: Tell me what to remind you about.")
        return None

    now = datetime.now()
    if due_at:
        due_str = str(due_at).strip()
    else:
        try:
            secs = max(1, int(seconds_from_now or 60))
        except (TypeError, ValueError):
            secs = 60
        due_str = (now + timedelta(seconds=secs)).strftime("%Y-%m-%d %H:%M:%S")

    with _mem_lock:
        mem = _load_memory()
        reminders = mem.setdefault("reminders", [])
        item = {
            "text": msg,
            "due_at": due_str,
            "fired": False,
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
        }
        reminders.append(item)
        _save_memory()

    record_episode(f"Set reminder: {msg} (at {due_str[11:16]})")
    print(f"Nexus: Reminder set for {due_str[11:16]}: \"{msg}\"")
    return item


def show_reminders():
    """Displays active upcoming reminders."""
    mem = _load_memory()
    active = [r for r in mem.get("reminders", []) if not r.get("fired")]
    if not active:
        print("Nexus: You have no active reminders.")
        return
    print("Nexus: Upcoming Reminders:")
    for i, r in enumerate(active, 1):
        print(f"  [{i}] {r['text']} (at {r.get('due_at', '')})")


def delete_reminder(target):
    """Deletes an active reminder by 1-based index, keyword, or 'all'."""
    with _mem_lock:
        mem = _load_memory()
        reminders = mem.get("reminders", [])
        active = [r for r in reminders if not r.get("fired")]
        if not active:
            print("Nexus: You have no active reminders to delete.")
            return

        q = (target or "").strip().lower()
        if q in ("all", "everything"):
            mem["reminders"] = [r for r in reminders if r.get("fired")]
            _save_memory()
            print("Nexus: Cleared all active reminders.")
            return

        to_remove = None
        if q.isdigit():
            idx = int(q) - 1
            if 0 <= idx < len(active):
                to_remove = active[idx]
        else:
            for r in active:
                if q in r.get("text", "").lower():
                    to_remove = r
                    break

        if to_remove is None:
            print(f"Nexus: Couldn't find a reminder matching '{target}'.")
            return

        reminders.remove(to_remove)
        _save_memory()
        print(f"Nexus: Deleted reminder: \"{to_remove['text']}\".")


def get_due_reminders():
    """Returns due unfired reminder texts and marks them fired atomically."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    due_texts = []
    with _mem_lock:
        mem = _load_memory()
        reminders = mem.get("reminders", [])
        changed = False
        for r in reminders:
            if not r.get("fired") and r.get("due_at", "") <= now_str:
                r["fired"] = True
                due_texts.append(r.get("text", ""))
                changed = True
        if changed:
            _save_memory()
    return due_texts
