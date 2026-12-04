# Nexus - Main Entry Point

from core.command_handler import process_command

assistant_name = "Nexus"
version = "1.0"


def start_nexus():

    print("======================")
    print("Starting", assistant_name)
    print("Version:", version)
    print("Nexus is ready!")
    print("Type 'exit' to shut down.")
    print("======================")


start_nexus()

while True:

    command = input("You: ").strip()

    if process_command(command) == False:
        break

print("Nexus has stopped.")
