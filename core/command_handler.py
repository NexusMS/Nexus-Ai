
# Nexus - Command Handler

import os
import re
from ai.llm import ask_ai, clear_chat_history
from ai.brain import run_custom_command, analyze_file_with_ai
from ai.memory import (
    remember_fact,
    forget_fact,
    show_memories,
    maybe_auto_remember,
    add_task,
    show_tasks,
    complete_task,
    delete_task,
    add_note,
    show_notes,
    delete_note
)
from core.command_parser import normalize_command
from core.intent_recognition import recognize_intent

from automation.app_launcher import open_app, close_app, apps, websites, aliases
from automation.web_search import search_web, search_google, search_youtube, search_spotify, search_github, play_spotify
from automation.system_controls import (
    show_time,
    show_date,
    show_date_and_time,
    show_volume,
    set_volume,
    volume_up,
    volume_down,
    mute_volume,
    unmute_volume,
    lock_pc,
    sleep_pc,
    close_all_apps_confirmed,
    restart_pc,
    shutdown_pc
)
from automation.utilities import (
    take_screenshot,
    start_timer,
    start_stopwatch
)
from automation.weather import show_weather

from automation.general_actions import (
    say_hello,
    show_help
)

from automation.system_info import (
    get_system_info,
    format_info,
    show_processor_info,
    show_ram_info,
    show_battery_info,
    show_process_info,
    show_os_info,
    show_python_info,
    show_storage_info,
    show_network_info,
    show_full_system_info
)

from automation.file_manager import (
    list_files,
    create_folder,
    create_file,
    read_file,
    write_file,
    rename_item,
    find_file,
    move_file,
    copy_item,
    delete_file,
    delete_folder,
    file_info,
    open_path
)


# ==============================
# GENERAL COMMANDS
# ==============================

commands = {
    "hello": say_hello,
    "help": show_help,
    "clear chat": clear_chat_history,
    "reset chat": clear_chat_history,
    "new chat": clear_chat_history,
    "my memory": show_memories,
    "show memory": show_memories,
    "show memories": show_memories,
    "show tasks": show_tasks,
    "my tasks": show_tasks,
    "show notes": show_notes,
    "my notes": show_notes,
    "time": show_time,
    "date": show_date,
    "date and time": show_date_and_time,
    "volume": show_volume,
    "volume up": volume_up,
    "volume down": volume_down,
    "mute": mute_volume,
    "unmute": unmute_volume,
    "lock": lock_pc,
    "lock pc": lock_pc,
    "close all apps": close_all_apps_confirmed,
    "sleep": sleep_pc,
    "sleep pc": sleep_pc,
    "restart": restart_pc,
    "restart pc": restart_pc,
    "shutdown": shutdown_pc,
    "shut down": shutdown_pc,
    "shutdown pc": shutdown_pc,
    "ss": lambda: take_screenshot(False),
    "click ss": lambda: take_screenshot(False),
    "take screenshot": lambda: take_screenshot(False),
    "click ss and copy": lambda: take_screenshot(True),
    "take screenshot and copy": lambda: take_screenshot(True),
    "start stopwatch": start_stopwatch,
    "stopwatch": start_stopwatch,
    "weather": show_weather
}


# ==============================
# SYSTEM INFORMATION COMMANDS
# ==============================

system_commands = {

    "full system info": show_full_system_info,

    "processor info": show_processor_info,
    "cpu info": show_processor_info,

    "ram info": show_ram_info,
    "memory info": show_ram_info,

    "battery info": show_battery_info,

    "running processes": show_process_info,
    "process info": show_process_info,

    "storage info": show_storage_info,
    "network info": show_network_info,
    "wifi info": show_network_info,
    "ip info": show_network_info,
    "check internet": show_network_info,
    "os info": show_os_info,
    "python info": show_python_info
}


# ==============================
# AI SYSTEM INFORMATION SECTIONS
# ==============================

valid_system_sections = {
    "processor",
    "cpu",
    "ram",
    "battery",
    "processes",
    "running_processes",
    "storage",
    "network",
    "wifi",
    "ip",
    "os",
    "python",
    "full"
}


# ==============================
# FILE MANAGEMENT COMMANDS
# ==============================

file_commands = {
    "list files in ": list_files,
    "create folder ": create_folder,
    "create file ": create_file,
    "read file ": read_file,
    "delete file ": delete_file,
    "delete folder ": delete_folder,
    "file info ": file_info,
    "folder info ": file_info,
    "open file ": open_path,
    "open folder ": open_path
}


# ==============================
# APPLICATION COMMANDS
# ==============================

launch_commands = ("open ", "launch ", "start ", "run ")
close_commands = ("close ", "quit ")


# ==============================
# AI RESPONSE CLEANER
# ==============================

def clean_ai_response(response):

    if not isinstance(response, str):
        return str(response)

    response = response.strip()

    if response.lower().startswith("nexus:"):
        response = response[6:].strip()

    return response


# ==============================
# SYSTEM INFORMATION ANALYSIS
# ==============================

def analyze_system_info(command, section):

    if section not in valid_system_sections:
        print("Nexus: Unsupported system information request.")
        return

    print("\nNexus: Checking your PC...")

    data = get_system_info(section)

    if data is None:
        print("Nexus: Couldn't retrieve that information.")
        return

    formatted_data = format_info(section, data)

    wants_analysis = bool(re.search(r"\b(?:analy[sz]e|summari[sz]e|summary|explain|concern|health|issue|why)\b", command, re.IGNORECASE))
    if not wants_analysis:
        print(formatted_data)
        return

    prompt = f"""Using ONLY these exact measurements for {section}, give a brief 2-4 bullet summary. Do not repeat yourself.

{formatted_data}"""

    # Stream the concise AI analysis live while respecting learned user preferences
    print("\nNexus: ", end="", flush=True)
    ask_ai(prompt, stream=True, use_system_prompt=True)


# ==============================
# MAIN COMMAND PROCESSOR
# ==============================

def process_command(command):

    command = command.strip()
    command_lower = command.lower()
    # Normalized version removes punctuation and filler words ("please", "can", "you", etc.)
    # Used for general, system, and app commands; file commands keep the original path intact.
    normalized = normalize_command(command)

    # Empty command

    if not command:
        return True

    # Exit command

    if normalized == "exit":
        from ai.llm import flush_session_summary
        flush_session_summary()
        print("Nexus: Shutting down...")
        return False

    # General commands

    if normalized in commands:
        commands[normalized]()
        return True

    # System information commands

    if normalized in system_commands:
        system_commands[normalized]()
        return True

    # Simple file management commands

    for prefix, function in file_commands.items():

        if command_lower.startswith(prefix) and not re.search(r"\b(?:and|then|with)\b", command_lower):

            file_path = command[len(prefix):].strip()

            if file_path:
                function(file_path)
            else:
                print("Nexus: Please provide a valid path.")

            return True

    # Find file

    if command_lower.startswith("find file "):

        arguments = command[len("find file "):]

        separator = arguments.lower().find(" in ")

        if separator == -1:
            print("Nexus: Use: find file <name> in <folder>")

        else:
            search_name = arguments[:separator].strip()
            search_path = arguments[separator + 4:].strip()

            if search_name and search_path:
                find_file(search_name, search_path)
            else:
                print("Nexus: Please provide a filename and folder.")

        return True

    # Move file or folder

    for move_prefix in ("move file ", "move folder "):
        if command_lower.startswith(move_prefix):

            arguments = command[len(move_prefix):]

            separator = arguments.lower().find(" to ")

            if separator == -1:
                print(f"Nexus: Use: {move_prefix}<source> to <destination folder>")

            else:
                source_path = arguments[:separator].strip()
                destination_folder = arguments[separator + 4:].strip()

                if source_path and destination_folder:
                    move_file(source_path, destination_folder)
                else:
                    print("Nexus: Please provide both paths.")

            return True

    # Copy file or folder

    for copy_prefix in ("copy file ", "copy folder "):
        if command_lower.startswith(copy_prefix):
            arguments = command[len(copy_prefix):]
            separator = arguments.lower().find(" to ")

            if separator == -1:
                print(f"Nexus: Use: {copy_prefix}<source> to <destination folder>")
            else:
                source_path = arguments[:separator].strip()
                destination_folder = arguments[separator + 4:].strip()
                if source_path and destination_folder:
                    copy_item(source_path, destination_folder)
                else:
                    print("Nexus: Please provide both paths.")

            return True

    # Weather command (weather in <city>)

    if command_lower.startswith("weather in "):
        city = command[len("weather in "):].strip()
        show_weather(city)
        return True

    # AI File Brain (summarize <existing file> / explain file <file> / analyze file <file>)

    for ai_file_prefix in ("explain file ", "analyze file ", "analyse file "):
        if command_lower.startswith(ai_file_prefix):
            file_path = command[len(ai_file_prefix):].strip()
            if file_path:
                analyze_file_with_ai(file_path, command)
            else:
                print("Nexus: Please provide a file path to analyze.")
            return True

    for sum_prefix in ("summarize ", "summarise "):
        if command_lower.startswith(sum_prefix):
            candidate = command[len(sum_prefix):].strip().strip('"').strip("'")
            if candidate and os.path.isfile(candidate):
                analyze_file_with_ai(candidate, command)
                return True

    # Write or append to a file: write file <path> with <text> / append to <path> with <text>

    for prefix, append_mode in (("write file ", False), ("append to ", True)):
        if command_lower.startswith(prefix):
            arguments = command[len(prefix):]
            separator = arguments.lower().find(" with ")

            if separator == -1:
                usage = "append to <path> with <text>" if append_mode else "write file <path> with <text>"
                print(f"Nexus: Use: {usage}")
            else:
                file_path = arguments[:separator].strip()
                content = arguments[separator + 6:]
                if file_path and content:
                    resolved = _resolve_write_content(content, smart=True)
                    write_file(file_path, resolved, append=append_mode)
                else:
                    print("Nexus: Please provide both a file path and content.")

            return True

    # Rename file or folder

    if command_lower.startswith("rename "):

        arguments = command[len("rename "):]
        separator = arguments.lower().find(" to ")

        if separator == -1:
            print("Nexus: Use: rename <path> to <new_name>")
        else:
            old_path = arguments[:separator].strip()
            new_name = arguments[separator + 4:].strip()
            if old_path and new_name:
                rename_item(old_path, new_name)
            else:
                print("Nexus: Please provide both the current path and the new name.")

        return True

    # Web search commands (uses original command text so words like "for" stay in the query)

    explicit_search_prefixes = (
        ("search google for ", search_google),
        ("search youtube for ", search_youtube),
        ("search spotify for ", search_spotify),
        ("search github for ", search_github),
        ("search google ", search_google),
        ("search youtube ", search_youtube),
        ("search spotify ", search_spotify),
        ("search github ", search_github)
    )

    for prefix, search_fn in explicit_search_prefixes:
        if command_lower.startswith(prefix) and " and " not in command_lower:
            query = command[len(prefix):].strip()
            if query:
                search_fn(query)
            else:
                print("Nexus: Please provide something to search for.")
            return True

    # For generic "search ...", run Google directly unless another site (e.g. "in youtube") or "and" is mentioned
    for prefix in ("search for ", "search "):
        if command_lower.startswith(prefix):
            query = command[len(prefix):].strip()
            if not query:
                print("Nexus: Please provide something to search for.")
                return True

            has_site_hint = any(
                hint in command_lower
                for hint in (" in youtube", " on youtube", " in yt", " on yt",
                             " in spotify", " on spotify", " in github", " on github",
                             " in google", " on google", " and ")
            )
            if not has_site_hint:
                search_google(query)
                return True
            break

    # Closing running applications (e.g. "close discord", "quit spotify")

    if normalized.startswith(close_commands):

        app_name = normalized.split(" ", 1)[1].strip()
        if app_name and not set(app_name.split()).intersection({"pc", "computer", "laptop", "system", "screen", "stopwatch", "timer", "all", "everything", "and"}):
            close_app(app_name)
            return True

    # Application, website, or direct file/folder path launching

    if normalized.startswith(launch_commands):

        # If the user typed an existing file/folder path (e.g. "open D:\Nexus\main.py"), open it directly
        raw_target = command.split(" ", 1)[1].strip() if " " in command else ""
        if raw_target and os.path.exists(raw_target):
            open_path(raw_target)
            return True

        app_name = normalized.split(" ", 1)[1].strip()
        bg_match = re.search(r"\s+(?:in\s+(?:the\s+)?background|on\s+(?:the\s+)?background|minimized)(?:\s+it)?$", app_name)
        background = False
        if bg_match:
            background = True
            app_name = app_name[:bg_match.start()].strip()

        resolved_name = aliases.get(app_name, app_name)

        # Launch immediately for known apps/websites; let indirect phrases (e.g. "open my email") fall through to AI
        if resolved_name in apps or resolved_name in websites:
            open_app(app_name, background=background)
            return True

        # For direct short app launch commands (e.g. "open vlc"), search installed PC apps directly;
        # longer/natural phrases (like "start timer for 5 mins" or "start MS playlist") fall through to AI/rules.
        words = app_name.split()
        non_app_words = {
            "my", "the", "a", "an", "to", "for", "with", "from", "about",
            "website", "site", "web", "and", "in", "on",
            "stopwatch", "timer", "playlist", "music", "song", "songs"
        }
        if app_name and len(words) <= 2 and not set(words).intersection(non_app_words):
            open_app(app_name, background=background)
            return True

    # Self-learning commands & user-taught shortcuts (runs after built-in commands)
    for learn_prefix in ("learn file ", "feed file ", "learn from ", "feed "):
        if command_lower.startswith(learn_prefix):
            from ai.learner import ingest_knowledge_file
            ingest_knowledge_file(command[len(learn_prefix):].strip())
            return True

    if normalized in ("my knowledge", "show learned rules", "show learning", "learned rules"):
        from ai.learner import show_learned_status
        show_learned_status()
        return True

    from ai.learner import resolve_learned_alias
    aliased_cmd = resolve_learned_alias(command)
    if aliased_cmd and aliased_cmd.lower() != command_lower:
        return process_command(aliased_cmd)

    # ==============================
    # AI FALLBACK
    # ==============================

    print("\nNexus: Understanding your request...")

    result = recognize_intent(command)
    _execute_intent_result(result, command)
    return True


def _resolve_write_content(content_spec, smart=False):
    """Resolves literal user text, live PC/Nexus info, or AI-generated content for file writes."""
    text = (content_spec or "").strip()
    if not text:
        return ""

    # Explicit quoted text is always treated literally
    if (len(text) >= 2) and ((text[0] == '"' and text[-1] == '"') or (text[0] == "'" and text[-1] == "'")):
        return text[1:-1]

    if not smart:
        return text

    lower = text.lower()
    chunks = []

    # 1. Live PC System Info sections
    if re.search(r"\b(?:system\s+info|pc\s+info|pc\s+specs|system\s+specs|all\s+specs|hardware\s+info)\b", lower):
        data = get_system_info("full")
        if data is not None:
            chunks.append(format_info("full", data))
    else:
        section_patterns = (
            ("ram", r"\b(?:ram|memory\s+info|memory\s+usage|memory\s+specs)\b"),
            ("processor", r"\b(?:cpu|processor)\b"),
            ("storage", r"\b(?:storage|disk|drive\s+space)\b"),
            ("os", r"\b(?:os|operating\s+system|windows\s+(?:info|version))\b"),
            ("python", r"\b(?:python\s+(?:info|version))\b"),
        )
        for sec, pat in section_patterns:
            if re.search(pat, lower):
                data = get_system_info(sec)
                if data is not None:
                    chunks.append(format_info(sec, data))

    # 2. Live Date / Time
    if re.search(r"\b(?:current\s+date|today'?s?\s+date|date\s+and\s+time|time\s+and\s+date|current\s+time)\b", lower):
        from datetime import datetime
        chunks.append("Date & Time: " + datetime.now().strftime("%A, %b %d, %Y, %I:%M %p").replace(" 0", " "))

    # 3. Nexus Memories / Tasks / Notes
    if re.search(r"\b(?:my\s+)?(?:memories|saved\s+facts|facts)\b", lower):
        from ai.memory import _load_memory
        facts = _load_memory().get("facts", [])
        if facts:
            chunks.append("Saved Memories:\n" + "\n".join(f"- {f['text']}" for f in facts))
    if re.search(r"\b(?:my\s+|pending\s+)?tasks\b", lower):
        from ai.memory import _load_memory
        tasks = _load_memory().get("tasks", [])
        if tasks:
            chunks.append("Tasks:\n" + "\n".join(f"- [{'x' if t.get('done') else ' '}] {t['text']}" for t in tasks))
    if re.search(r"\b(?:my\s+)?notes\b", lower):
        from ai.memory import _load_memory
        notes = _load_memory().get("notes", [])
        if notes:
            chunks.append("Notes:\n" + "\n".join(f"- {n['text']}" for n in notes))

    if chunks:
        return "\n\n".join(chunks)

    # 4. AI-generated content (poems, code, summaries, lists, essays, explanations)
    if re.search(r"\b(?:a\s+|an\s+|some\s+)?(?:poem|story|essay|summary|script|function|code|notes\s+(?:on|about)|tips|list\s+of|explanation|paragraph|bio|email|letter)\b", lower):
        print("\nNexus: Generating content...")
        generated = ask_ai(
            f"Write ONLY the exact file contents requested below (no greeting, no intro, no outro):\n{text}",
            stream=False,
            use_system_prompt=False,
        )
        if isinstance(generated, str) and generated.strip() and not generated.startswith("Nexus AI:"):
            return generated.strip()

    return text


def _execute_intent_result(result, command):
    """Executes a single classified intent dict (or a multi_step plan)."""
    if not isinstance(result, dict):
        print("Nexus: Invalid intent response.")
        return

    intent = result.get("intent")
    target = result.get("target")

    if intent == "multi_step":

        steps = result.get("steps", [])
        if not isinstance(steps, list) or not steps:
            print("Nexus: Couldn't plan those steps.")
            return
        for step in steps:
            _execute_intent_result(step, command)
        return

    from ai.memory import record_episode

    if intent == "open_app":

        if isinstance(target, str) and target.strip():
            # open_app() already prints the launch/open status message
            open_app(target, background=bool(result.get("background", False)))
            record_episode(f"Opened app {target.strip()}")
        else:
            print("Nexus: Please specify an application.")

    elif intent == "close_app":

        if isinstance(target, str) and target.strip():
            close_app(target)
            record_episode(f"Closed app {target.strip()}")
        else:
            print("Nexus: Please specify an application to close.")

    elif intent == "system_info":

        if not isinstance(target, str):
            print("Nexus: Please specify what system information you need.")
            return

        analyze_system_info(command, target.lower().strip())

    elif intent == "file_action":

        action = result.get("action")
        destination = result.get("destination", "")
        content = result.get("content", "")

        single_path_actions = {
            "list_files": list_files,
            "create_folder": create_folder,
            "create_file": create_file,
            "read_file": read_file,
            "delete_file": delete_file,
            "delete_folder": delete_folder,
            "file_info": file_info,
            "open_path": open_path
        }

        if action in single_path_actions:
            if isinstance(target, str) and target.strip():
                clean_target = target.strip()
                single_path_actions[action](clean_target)
                if action in ("create_folder", "create_file", "open_path"):
                    record_episode(f"{action.replace('_', ' ').title()}: {clean_target}")
            else:
                print("Nexus: Please provide a valid path for that file action.")

        elif action in ("write_file", "append_file"):
            if isinstance(target, str) and target.strip() and isinstance(content, str) and content.strip():
                clean_target = target.strip()
                resolved_content = _resolve_write_content(content, smart=bool(result.get("smart", False)))
                if not resolved_content:
                    print("Nexus: Couldn't resolve any content to write.")
                elif write_file(clean_target, resolved_content, append=(action == "append_file")):
                    record_episode(f"{'Appended to' if action == 'append_file' else 'Wrote'} file {clean_target}")
            else:
                print("Nexus: Please specify both the file path and the text to write.")

        elif action == "rename_item":
            if isinstance(target, str) and target.strip() and isinstance(destination, str) and destination.strip():
                rename_item(target.strip(), destination.strip())
                record_episode(f"Renamed {target.strip()} to {destination.strip()}")
            else:
                print("Nexus: Please specify both the current path and the new name.")

        elif action == "find_file":
            if isinstance(target, str) and target.strip() and isinstance(destination, str) and destination.strip():
                find_file(target.strip(), destination.strip())
            else:
                print("Nexus: Please specify both the file name and the folder to search.")

        elif action == "move_file":
            if isinstance(target, str) and target.strip() and isinstance(destination, str) and destination.strip():
                move_file(target.strip(), destination.strip())
            else:
                print("Nexus: Please specify both the source file and the destination folder.")

        elif action == "copy_item":
            if isinstance(target, str) and target.strip() and isinstance(destination, str) and destination.strip():
                copy_item(target.strip(), destination.strip())
            else:
                print("Nexus: Please specify both the source path and the destination folder.")

        else:
            print("Nexus: Unsupported file action.")

    elif intent == "web_search":

        engine = result.get("engine", "google")
        bg = bool(result.get("background", False))
        if isinstance(target, str) and target.strip():
            clean_query = target.strip()
            if engine == "spotify" and result.get("play"):
                play_spotify(clean_query, background=bg)
                record_episode(f"Played Spotify for '{clean_query}'")
            else:
                search_web(engine, clean_query, background=bg)
                record_episode(f"Searched {engine} for '{clean_query}'")
        else:
            print("Nexus: Please specify what you want to search for.")

    elif intent == "system_control":

        control_actions = {
            "show_time": show_time,
            "show_date": show_date,
            "show_datetime": show_date_and_time,
            "show_volume": show_volume,
            "volume_up": volume_up,
            "volume_down": volume_down,
            "mute_volume": mute_volume,
            "unmute_volume": unmute_volume,
            "close_all_apps": close_all_apps_confirmed,
            "lock_pc": lock_pc,
            "restart_pc": restart_pc,
            "shutdown_pc": shutdown_pc
        }

        if target == "set_volume":
            level = result.get("level")
            set_volume(level)
            record_episode(f"Set volume to {level}%")
        elif target == "sleep_pc":
            sleep_pc(close_apps=bool(result.get("close_apps", False)))
            record_episode("Put PC to sleep")
        elif target in control_actions:
            control_actions[target]()
            if not str(target).startswith("show_"):
                record_episode(f"Executed system control: {target}")
        else:
            print("Nexus: Unsupported system control command.")

    elif intent == "utility":

        if target == "screenshot":
            take_screenshot(copy_to_clipboard=bool(result.get("copy", False)))
            record_episode("Took a screenshot")
        elif target == "start_timer":
            secs = result.get("seconds")
            start_timer(secs)
            record_episode(f"Started a timer ({secs}s)")
        elif target == "start_stopwatch":
            start_stopwatch()
            record_episode("Started stopwatch")
        else:
            print("Nexus: Unsupported utility command.")

    elif intent == "weather":

        show_weather(target if isinstance(target, str) else None)

    elif intent == "custom_command":

        run_custom_command(target if isinstance(target, str) and target.strip() else command)

    elif intent == "memory":

        action = result.get("action")
        mem_actions = {
            "clear_chat": lambda _t: clear_chat_history(),
            "show_memories": lambda _t: show_memories(),
            "remember": remember_fact,
            "forget": forget_fact,
            "add_task": add_task,
            "show_tasks": lambda _t: show_tasks(),
            "complete_task": complete_task,
            "delete_task": delete_task,
            "add_note": add_note,
            "show_notes": lambda _t: show_notes(),
            "delete_note": delete_note
        }
        if action in mem_actions:
            mem_actions[action](target if isinstance(target, str) else "")
        else:
            print("Nexus: Unsupported memory action.")

    elif intent == "reminder":

        from ai.memory import add_reminder, delete_reminder, show_reminders
        action = result.get("action")
        if action == "add":
            add_reminder(target, seconds_from_now=result.get("seconds", 60))
        elif action == "show":
            show_reminders()
        elif action == "delete":
            delete_reminder(target)
        else:
            print("Nexus: Unsupported reminder action.")

    elif intent == "clipboard":

        from automation.utilities import get_clipboard_text
        clip_text, was_truncated = get_clipboard_text(max_chars=4000)
        if not clip_text.strip():
            print("Nexus: Your clipboard is empty (or doesn't contain readable text).")
            return

        action = result.get("action")
        if action == "show":
            print("Nexus: Clipboard contents:")
            print("-" * 45)
            print(clip_text)
            if was_truncated:
                print("... [truncated to 4000 characters]")
            print("-" * 45)
        elif action in ("save", "append"):
            clean_dest = target.strip()
            if write_file(clean_dest, clip_text, append=(action == "append")):
                record_episode(f"{'Appended' if action == 'append' else 'Saved'} clipboard to {clean_dest}")
        else:
            note = " (truncated to first 4000 chars)" if was_truncated else ""
            prompt = (
                f"User request: {target}\n\n"
                f"Clipboard contents{note}:\n```\n{clip_text}\n```\n\n"
                "Respond clearly and concisely based on the clipboard contents above."
            )
            print("\nNexus: Thinking...")
            print("\nNexus: ", end="", flush=True)
            ask_ai(prompt, stream=True, use_system_prompt=True)
            record_episode(f"Analyzed clipboard ({target[:40]})")

    elif intent == "file_ai":

        if isinstance(target, str) and target.strip():
            analyze_file_with_ai(target.strip(), result.get("question", command))
        else:
            print("Nexus: Please specify which file you want me to explain.")

    elif intent == "general_question":

        # Auto-save durable personal facts and user corrections/style preferences silently
        maybe_auto_remember(target)
        from ai.learner import maybe_learn_correction
        maybe_learn_correction(target)
        print("\nNexus: Thinking...")
        # Stream the AI's answer live as tokens arrive, using short-term + long-term memory
        print("\nNexus: ", end="", flush=True)
        ask_ai(target, stream=True, use_history=True)
        # Distill natural personal facts quietly in the background (0ms chat delay)
        from ai.memory import extract_and_save_fact_async
        extract_and_save_fact_async(target)

    else:

        print("Nexus: Sorry, I couldn't understand that request.")
