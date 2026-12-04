
# Nexus - Command Handler

from ai.llm import ask_ai
from core.command_parser import normalize_command
from core.intent_recognition import recognize_intent

from automation.app_launcher import open_app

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
    show_full_system_info
)

from automation.file_manager import (
    list_files,
    create_folder,
    create_file,
    find_file,
    move_file,
    delete_file
)


# ==============================
# GENERAL COMMANDS
# ==============================

commands = {
    "hello": say_hello,
    "help": show_help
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
    "delete file ": delete_file
}


# ==============================
# APPLICATION COMMANDS
# ==============================

launch_commands = ("open ", "launch ", "start ", "run ")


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

    prompt = f"""
You are Nexus, a local PC system analyst.

Analyze the actual system information provided below.

Rules:
1. Use ONLY the provided measurements.
2. Explain the information in simple language.
3. Do not invent missing measurements.
4. Do not make unsupported claims.
5. Distinguish between normal measurements and potential concerns.
6. Keep the response short and useful.
7. If information is unavailable, clearly mention that.
8. Do not pretend to perform actions on the PC.

User's question:
{command}

System information section:
{section}

Actual system information:
{formatted_data}
"""

    response = ask_ai(prompt)

    print("\nNexus:", clean_ai_response(response))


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

        if command_lower.startswith(prefix):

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

    # Move file

    if command_lower.startswith("move file "):

        arguments = command[len("move file "):]

        separator = arguments.lower().find(" to ")

        if separator == -1:
            print("Nexus: Use: move file <source> to <destination folder>")

        else:
            source_path = arguments[:separator].strip()
            destination_folder = arguments[separator + 4:].strip()

            if source_path and destination_folder:
                move_file(source_path, destination_folder)
            else:
                print("Nexus: Please provide both paths.")

        return True

    # Application and website launching

    if normalized.startswith(launch_commands):

        app_name = normalized.split(" ", 1)[1].strip()

        if app_name:
            open_app(app_name)
        else:
            print("Nexus: Please specify an application or website.")

        return True

    # ==============================
    # AI FALLBACK
    # ==============================

    print("\nNexus: Understanding your request...")

    result = recognize_intent(command)

    if not isinstance(result, dict):
        print("Nexus: Invalid intent response.")
        return True

    intent = result.get("intent")
    target = result.get("target")

    if intent == "open_app":

        if isinstance(target, str) and target.strip():
            print("Nexus: Opening", target)
            open_app(target)
        else:
            print("Nexus: Please specify an application.")

    elif intent == "system_info":

        if not isinstance(target, str):
            print("Nexus: Please specify what system information you need.")
            return True

        analyze_system_info(command, target.lower().strip())

    elif intent == "general_question":

        print("\nNexus: Thinking...")

        response = ask_ai(target)

        print("\nNexus:", clean_ai_response(response))

    else:

        print("Nexus: Sorry, I couldn't understand that request.")

    return True
