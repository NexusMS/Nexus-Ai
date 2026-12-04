import os
import shutil

def list_files(folder_path):

    try:
        if not os.path.exists(folder_path):
            print("Nexus: That folder doesn't exist.")
            return

        if not os.path.isdir(folder_path):
            print("Nexus: That's not a folder.")
            return

        items = os.listdir(folder_path)

        if not items:
            print("Nexus: This folder is empty.")
            return

        print(f"Nexus: Here are the contents of {folder_path}:")

        folders = []
        files = []

        for item in items:

            item_path = os.path.join(folder_path, item)

            if os.path.isdir(item_path):
                folders.append(item)

            elif os.path.isfile(item_path):
                files.append(item)

        print("\nFolders:")

        for folder in folders:
            print("  [DIR]", folder)

        print("\nFiles:")

        for file in files:
            print("  [FILE]", file)

    except PermissionError:
        print("Nexus: I don't have permission to access that folder.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")

def create_folder(folder_path):

    try:

        if os.path.exists(folder_path):
            print("Nexus: This folder or file already exists.")
            return

        os.makedirs(folder_path)

        print("Nexus: Folder created successfully.")

    except PermissionError:
        print("Nexus: I don't have permission to create that folder.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


def create_file(file_path):

    try:

        if os.path.exists(file_path):
            print("Nexus: This file already exists.")
            return

        # Create missing parent folders automatically if a nested path was given
        parent_folder = os.path.dirname(file_path)
        if parent_folder:
            os.makedirs(parent_folder, exist_ok=True)

        with open(file_path, "x", encoding="utf-8"):
            pass

        print("Nexus: File created successfully.")

    except PermissionError:
        print("Nexus: I don't have permission to create this file.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")

def find_file(search_name, search_path):

    found_files = []

    try:

        if not os.path.exists(search_path):
            print("Nexus: Search location doesn't exist.")
            return

        if not os.path.isdir(search_path):
            print("Nexus: Search location is not a folder.")
            return

        for root, directories, files in os.walk(search_path):

            for file in files:

                if search_name.lower() in file.lower():

                    full_path = os.path.join(root, file)

                    found_files.append(full_path)

        if found_files:

            print(f"Nexus: Found {len(found_files)} matching file(s):")

            for file_path in found_files:
                print("-", file_path)

        else:
            print("Nexus: I couldn't find any matching files.")

    except PermissionError:
        print("Nexus: I don't have permission to search this location.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")

def move_file(source_path, destination_folder):

    try:
        if not os.path.isfile(source_path):
            print("Nexus: Source file doesn't exist.")
            return

        if not os.path.isdir(destination_folder):
            print("Nexus: Destination folder doesn't exist.")
            return

        destination_path = os.path.join(
            destination_folder,
            os.path.basename(source_path)
        )

        if os.path.exists(destination_path):
            print("Nexus: A file with that name already exists there.")
            return

        shutil.move(source_path, destination_path)

        print("Nexus: File moved successfully.")

    except PermissionError:
        print("Nexus: I don't have permission to move this file.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")

def delete_file(file_path):

    try:

        if not os.path.isfile(file_path):
            print("Nexus: File doesn't exist.")
            return

        # Show full path so duplicate filenames in different folders aren't confused
        full_path = os.path.abspath(file_path)

        print(f"Nexus: Are you sure you want to delete {full_path}?")

        confirmation = input("Confirm (yes/no): ").lower().strip()

        if confirmation == "yes":

            os.remove(file_path)

            print("Nexus: File deleted successfully.")

        else:
            print("Nexus: Deletion cancelled.")

    except PermissionError:
        print("Nexus: I don't have permission to delete this file.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")