import json
import os
import re
import subprocess

from ai.llm import ask_ai


# Patterns for destructive commands that Nexus should never generate/run automatically
DANGEROUS_COMMAND_PATTERNS = (
    re.compile(r"\bformat\s+[a-z]:", re.IGNORECASE),
    re.compile(r"\bdiskpart\b", re.IGNORECASE),
    re.compile(r"\bbcdedit\b", re.IGNORECASE),
    re.compile(r"\bcipher\s+/w\b", re.IGNORECASE),
    re.compile(r"\b(?:rd|rmdir|del|erase)\b[^\n]*/s\b[^\n]*[a-z]:\\", re.IGNORECASE),
    re.compile(r"\bremove-item\b[^\n]*-recurse[^\n]*[a-z]:\\", re.IGNORECASE),
    re.compile(r"\breg\s+delete\b", re.IGNORECASE),
    re.compile(r"\bnet\s+user\b", re.IGNORECASE)
)


def is_dangerous_command(cmd):
    """Returns True if a shell command matches known destructive Windows patterns."""
    return any(pattern.search(cmd) for pattern in DANGEROUS_COMMAND_PATTERNS)


def _extract_json(text):
    decoder = json.JSONDecoder()
    index = 0
    while True:
        start = text.find("{", index)
        if start == -1:
            return None
        try:
            obj, _ = decoder.raw_decode(text[start:])
            if isinstance(obj, dict):
                return obj
        except (json.JSONDecodeError, ValueError):
            pass
        index = start + 1


def generate_custom_command(user_input):
    """Asks the local LLM to write a safe Windows PowerShell command for requests without a built-in function."""
    prompt = f"""
You are Nexus's Windows command generator.
The user wants to do a PC/Windows task that has no built-in shortcut in Nexus.

Write ONE safe Windows PowerShell command (no destructive disk wipes, no formatting) to accomplish the user's request, plus a 1-sentence explanation.

Examples:
- "open task manager" -> {{"command": "Start-Process taskmgr", "explanation": "Opens Windows Task Manager."}}
- "open device manager" -> {{"command": "Start-Process devmgmt.msc", "explanation": "Opens Windows Device Manager."}}
- "empty my recycle bin" -> {{"command": "Clear-RecycleBin -Force", "explanation": "Empties the Windows Recycle Bin."}}
- "flush dns" -> {{"command": "ipconfig /flushdns", "explanation": "Clears the Windows DNS cache."}}
- "show windows uptime" -> {{"command": "(Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime | Select-Object Days, Hours, Minutes", "explanation": "Shows how long Windows has been running since last boot."}}

Return ONLY valid JSON:
{{"command": "...", "explanation": "..."}}

User request:
{user_input}
"""
    try:
        response = ask_ai(prompt, use_system_prompt=False)
    except Exception:
        return None

    if not isinstance(response, str) or response.startswith("Nexus AI:"):
        return None

    data = _extract_json(response)
    if not isinstance(data, dict):
        return None

    cmd = data.get("command")
    explanation = data.get("explanation", "")
    if not isinstance(cmd, str) or not cmd.strip():
        return None

    return {
        "command": cmd.strip(),
        "explanation": explanation.strip() if isinstance(explanation, str) else ""
    }


def run_custom_command(user_input):
    """Generates a Windows PowerShell command, asks MS for confirmation, and runs it if approved."""
    print("\nNexus: Building a Windows command for that...")
    plan = generate_custom_command(user_input)

    if not plan:
        print("Nexus: I couldn't figure out a safe command for that request.")
        return

    cmd = plan["command"]
    explanation = plan["explanation"] or "Runs the generated Windows command."

    if is_dangerous_command(cmd):
        print("Nexus: Blocked — that command looks potentially destructive.")
        return

    from core.ui_bridge import confirm_action
    prompt_text = (
        f"\nNexus: Here is what I can run:\n"
        f"  What it does : {explanation}\n"
        f"  Command      : {cmd}"
    )
    if not confirm_action(prompt_text, label="Run this command? (yes/no): "):
        print("Nexus: Cancelled — didn't run it.")
        return

    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=30
        )
        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()

        if stdout:
            print("\nNexus Output:")
            print(stdout)
        if completed.returncode != 0 and stderr:
            print(f"Nexus: Command returned an error:\n{stderr}")
        elif not stdout:
            print("Nexus: Done!")

    except subprocess.TimeoutExpired:
        print("Nexus: That command took too long and timed out.")
    except Exception as error:
        print(f"Nexus: Couldn't run that command: {error}")


# Splits natural multi-action sentences like "close all apps and make my pc sleep"
MULTI_STEP_SPLIT_PATTERN = re.compile(r"\s*(?:,|\bthen\b|\band\s+then\b|\band\b)\s*", re.IGNORECASE)


def plan_multi_step(user_input, single_step_fn):
    """
    Splits a compound sentence into 2+ validated Nexus steps when every chunk maps to a real command.
    Returns a list of intent dicts, or None if it isn't a multi-step command.
    """
    cleaned = user_input.strip()
    if not MULTI_STEP_SPLIT_PATTERN.search(cleaned):
        return None

    parts = [p.strip() for p in MULTI_STEP_SPLIT_PATTERN.split(cleaned) if p.strip()]
    if len(parts) < 2:
        return None

    steps = []
    for part in parts:
        step = single_step_fn(part)
        if not isinstance(step, dict):
            return None
        intent = step.get("intent")
        # Only treat as multi-step if every part is an actual actionable command (not casual chat/unknown)
        if intent in ("unknown", "general_question", "multi_step"):
            return None
        steps.append(step)

    # Merge "close_all_apps" followed by sleep/restart/shutdown so confirmation runs BEFORE closing apps
    merged = []
    i = 0
    while i < len(steps):
        cur = steps[i]
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        if (
            cur.get("intent") == "system_control"
            and cur.get("target") == "close_all_apps"
            and nxt
            and nxt.get("intent") == "system_control"
            and nxt.get("target") in ("sleep_pc", "restart_pc", "shutdown_pc")
        ):
            combined = dict(nxt)
            if nxt.get("target") == "sleep_pc":
                combined["close_apps"] = True
            merged.append(combined)
            i += 2
            continue
        merged.append(cur)
        i += 1

    return merged if merged else None


# ==============================
# AI FILE BRAIN (SUMMARIZE / EXPLAIN FILES)
# ==============================

def analyze_file_with_ai(file_path, user_question=""):
    """Reads a text/code file safely (up to 8000 chars) and streams Nexus's explanation/summary."""
    from automation.file_manager import resolve_user_path
    target_path = resolve_user_path(file_path)
    if not target_path or not os.path.isfile(target_path):
        print(f"Nexus: Couldn't find the file '{target_path}'.")
        return

    try:
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read(8001)
    except UnicodeDecodeError:
        print("Nexus: That doesn't look like a readable text or code file.")
        return
    except PermissionError:
        print("Nexus: I don't have permission to read that file.")
        return
    except OSError as error:
        print(f"Nexus: Couldn't read that file: {error}")
        return

    if not content.strip():
        print("Nexus: That file is empty.")
        return

    truncated_note = "\n... [file truncated to first 8000 characters]" if len(content) > 8000 else ""
    content = content[:8000]
    task = user_question.strip() or "Summarize what this file does in simple, clear points."

    prompt = f"""File path: {os.path.abspath(target_path)}
User request: {task}

File contents:
```
{content}{truncated_note}
```

Explain or answer clearly based ONLY on the file contents above."""

    print(f"\nNexus: Reading {os.path.basename(target_path)}...")
    print("\nNexus: ", end="", flush=True)
    ask_ai(prompt, stream=True, use_system_prompt=True, use_history=False)

