import os
import shutil
from datetime import datetime


def resolve_user_path(path_str):
    """Normalizes any user-supplied path (quotes, ~, %ENV%, or Desktop/Downloads/Documents shortcuts)."""
    if not isinstance(path_str, str):
        return ""
    cleaned = path_str.strip().strip('"').strip("'").strip()
    if not cleaned:
        return ""

    expanded = os.path.expandvars(os.path.expanduser(cleaned))
    lower = expanded.lower()
    if not os.path.isabs(expanded) and not os.path.exists(expanded):
        for folder in ("desktop", "downloads", "documents", "pictures", "music", "videos"):
            if lower == folder or lower.startswith(folder + "/") or lower.startswith(folder + "\\"):
                rest = expanded[len(folder):].lstrip("/\\")
                home_candidate = os.path.join(os.path.expanduser("~"), folder.capitalize(), rest) if rest else os.path.join(os.path.expanduser("~"), folder.capitalize())
                if os.path.exists(os.path.dirname(home_candidate) or home_candidate):
                    return os.path.normpath(home_candidate)
    return os.path.normpath(expanded)


def list_files(folder_path):
    folder_path = resolve_user_path(folder_path)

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
    folder_path = resolve_user_path(folder_path)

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
    file_path = resolve_user_path(file_path)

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

def find_file(search_name, search_path, max_results=50):

    found_files = []
    # Skip noisy or huge folders to keep searches fast
    ignored_dirs = {".git", "__pycache__", "node_modules", ".venv", "venv"}
    truncated = False

    try:

        if not os.path.exists(search_path):
            print("Nexus: Search location doesn't exist.")
            return

        if not os.path.isdir(search_path):
            print("Nexus: Search location is not a folder.")
            return

        for root, directories, files in os.walk(search_path):
            directories[:] = [d for d in directories if d not in ignored_dirs]

            for file in files:

                if search_name.lower() in file.lower():

                    full_path = os.path.join(root, file)

                    found_files.append(full_path)

                    if len(found_files) >= max_results:
                        truncated = True
                        break

            if truncated:
                break

        if found_files:

            print(f"Nexus: Found {len(found_files)} matching file(s):")

            for file_path in found_files:
                print("-", file_path)

            if truncated:
                print(f"Nexus: Stopped after {max_results} matches.")

        else:
            print("Nexus: I couldn't find any matching files.")

    except PermissionError:
        print("Nexus: I don't have permission to search this location.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Reads and prints a text file safely (capped so huge files don't flood the terminal)
def read_file(file_path, max_lines=200):
    file_path = resolve_user_path(file_path)

    try:
        if not os.path.isfile(file_path):
            print("Nexus: File doesn't exist.")
            return

        with open(file_path, "r", encoding="utf-8") as file:
            lines = file.readlines()

        if not lines:
            print("Nexus: This file is empty.")
            return

        print(f"Nexus: Contents of {os.path.abspath(file_path)}:")
        print("-" * 45)
        for line in lines[:max_lines]:
            print(line, end="")
        if lines and not lines[-1].endswith("\n"):
            print()
        if len(lines) > max_lines:
            print(f"... (showing first {max_lines} of {len(lines)} lines)")
        print("-" * 45)

    except UnicodeDecodeError:
        print("Nexus: This doesn't look like a readable text file.")

    except PermissionError:
        print("Nexus: I don't have permission to read this file.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Writes or appends text to a file (asks confirmation before overwriting an existing file)
def write_file(file_path, content, append=False):
    file_path = resolve_user_path(file_path)

    try:
        if not file_path:
            print("Nexus: Please provide a valid file path.")
            return False

        if not append and os.path.isfile(file_path) and os.path.getsize(file_path) > 0:
            full_path = os.path.abspath(file_path)
            print(f"Nexus: {full_path} already exists and has content. Overwrite it?")
            confirmation = input("Confirm (yes/no): ").lower().strip()
            if confirmation != "yes":
                print("Nexus: Write cancelled.")
                return False

        parent_folder = os.path.dirname(file_path)
        if parent_folder:
            os.makedirs(parent_folder, exist_ok=True)

        mode = "a" if append else "w"
        with open(file_path, mode, encoding="utf-8") as file:
            if append and os.path.isfile(file_path) and os.path.getsize(file_path) > 0:
                file.write("\n")
            file.write(content)

        action_word = "updated" if append else "written"
        print(f"Nexus: File {action_word} successfully ({os.path.abspath(file_path)}).")
        return True

    except PermissionError:
        print("Nexus: I don't have permission to write to this file.")
        return False

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")
        return False


# Renames a file or folder (keeps it in the same parent folder if only a new name is given)
def rename_item(old_path, new_name):

    try:
        if not os.path.exists(old_path):
            print("Nexus: Source file or folder doesn't exist.")
            return

        if os.path.dirname(new_name):
            new_path = new_name
        else:
            new_path = os.path.join(os.path.dirname(old_path), new_name)

        if os.path.exists(new_path):
            print("Nexus: A file or folder with that name already exists.")
            return

        os.rename(old_path, new_path)
        print(f"Nexus: Renamed to {os.path.abspath(new_path)}.")

    except PermissionError:
        print("Nexus: I don't have permission to rename this item.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")

# Moves any file or folder into a destination folder
def move_file(source_path, destination_folder):

    try:
        clean_source = os.path.normpath(source_path)

        if not os.path.exists(clean_source):
            print("Nexus: Source file or folder doesn't exist.")
            return

        if not os.path.isdir(destination_folder):
            print("Nexus: Destination folder doesn't exist.")
            return

        destination_path = os.path.join(
            destination_folder,
            os.path.basename(clean_source)
        )

        if os.path.exists(destination_path):
            print("Nexus: An item with that name already exists there.")
            return

        shutil.move(clean_source, destination_path)

        item_type = "Folder" if os.path.isdir(destination_path) else "File"
        print(f"Nexus: {item_type} moved successfully.")
        from ai.memory import record_episode
        record_episode(f"Moved {item_type.lower()} {os.path.abspath(clean_source)} to {os.path.abspath(destination_path)}")

    except PermissionError:
        print("Nexus: I don't have permission to move this item.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Copies any file or folder into a destination folder (without deleting the original)
def copy_item(source_path, destination_folder):

    try:
        clean_source = os.path.normpath(source_path)

        if not os.path.exists(clean_source):
            print("Nexus: Source file or folder doesn't exist.")
            return

        if not os.path.isdir(destination_folder):
            print("Nexus: Destination folder doesn't exist.")
            return

        destination_path = os.path.join(
            destination_folder,
            os.path.basename(clean_source)
        )

        if os.path.exists(destination_path):
            print("Nexus: An item with that name already exists there.")
            return

        # Prevent infinite recursion when copying a folder inside itself
        abs_src = os.path.abspath(clean_source)
        abs_dst = os.path.abspath(destination_path)
        if os.path.isdir(abs_src) and (abs_dst == abs_src or abs_dst.startswith(abs_src + os.sep)):
            print("Nexus: Cannot copy a folder inside itself.")
            return

        if os.path.isdir(clean_source):
            shutil.copytree(clean_source, destination_path)
            print("Nexus: Folder copied successfully.")
            from ai.memory import record_episode
            record_episode(f"Copied folder {os.path.abspath(clean_source)} to {os.path.abspath(destination_path)}")
        else:
            shutil.copy2(clean_source, destination_path)
            print("Nexus: File copied successfully.")
            from ai.memory import record_episode
            record_episode(f"Copied file {os.path.abspath(clean_source)} to {os.path.abspath(destination_path)}")

    except PermissionError:
        print("Nexus: I don't have permission to copy this item.")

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
            from ai.memory import record_episode
            record_episode(f"Deleted file {full_path}")
            return True

        else:
            print("Nexus: Deletion cancelled.")
            return False

    except PermissionError:
        print("Nexus: I don't have permission to delete this file.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Deletes a folder and all its contents after full-path confirmation
def delete_folder(folder_path):

    try:
        if not os.path.isdir(folder_path):
            print("Nexus: Folder doesn't exist.")
            return

        full_path = os.path.abspath(folder_path)
        print(f"Nexus: Are you sure you want to delete folder {full_path} and all its contents?")
        confirmation = input("Confirm (yes/no): ").lower().strip()

        if confirmation == "yes":
            shutil.rmtree(folder_path)
            print("Nexus: Folder deleted successfully.")
            from ai.memory import record_episode
            record_episode(f"Deleted folder {full_path}")
            return True
        else:
            print("Nexus: Deletion cancelled.")
            return False

    except PermissionError:
        print("Nexus: I don't have permission to delete this folder.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Shows size, type, and last modified timestamp for any file or folder
def file_info(path):

    try:
        if not os.path.exists(path):
            print("Nexus: File or folder doesn't exist.")
            return

        full_path = os.path.abspath(path)
        modified = datetime.fromtimestamp(os.path.getmtime(full_path)).strftime("%Y-%m-%d %H:%M:%S")

        if os.path.isdir(full_path):
            items = os.listdir(full_path)
            print(f"Nexus: Folder Info for {full_path}")
            print(f"  Type     : Folder")
            print(f"  Items    : {len(items)}")
            print(f"  Modified : {modified}")
        else:
            size_bytes = os.path.getsize(full_path)
            if size_bytes < 1024:
                size_str = f"{size_bytes} B"
            elif size_bytes < 1024 ** 2:
                size_str = f"{round(size_bytes / 1024, 2)} KB"
            elif size_bytes < 1024 ** 3:
                size_str = f"{round(size_bytes / (1024 ** 2), 2)} MB"
            else:
                size_str = f"{round(size_bytes / (1024 ** 3), 2)} GB"

            print(f"Nexus: File Info for {full_path}")
            print(f"  Type     : File")
            print(f"  Size     : {size_str}")
            print(f"  Modified : {modified}")

    except PermissionError:
        print("Nexus: I don't have permission to inspect that item.")

    except OSError as error:
        print(f"Nexus: Something went wrong: {error}")


# Opens any file in its default Windows app or opens a folder in File Explorer
def open_path(path):

    try:
        if not os.path.exists(path):
            print("Nexus: File or folder doesn't exist.")
            return

        full_path = os.path.abspath(path)
        os.startfile(full_path)
        print(f"Nexus: Opening {full_path}.")

    except OSError as error:
        print(f"Nexus: Couldn't open that path: {error}")