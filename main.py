# Nexus - Main Entry Point

from config import ASSISTANT_NAME, VERSION
from core.command_handler import process_command

assistant_name = ASSISTANT_NAME
version = VERSION


def start_nexus():

    print("======================")
    print("Starting", assistant_name)
    print("Version:", version)
    print("Nexus is ready!")
    print("Type 'exit' to shut down.")
    print("======================")


# Only start the assistant loop when main.py is run directly (not when imported)
if __name__ == "__main__":

    start_nexus()

    while True:

        command = input("You: ").strip()

        if process_command(command) == False:
            break

    print("Nexus has stopped.")
