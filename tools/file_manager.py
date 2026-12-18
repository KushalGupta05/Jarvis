import os
import shutil
from pathlib import Path

from send2trash import send2trash


def list_files(path):
    entries = sorted(os.listdir(path), key=str.casefold)
    return f"Files in {path}:\n" + "\n".join(entries[:50])


def search_files(query, start_path="."):
    results = []
    for root, dirs, files in os.walk(start_path):
        dirs[:] = [d for d in dirs if d not in {".git", "venv", ".venv", "__pycache__"}]
        for name in files:
            if query.casefold() in name.casefold():
                results.append(os.path.join(root, name))
                if len(results) >= 10:
                    return "\n".join(results)
    return "\n".join(results) or f"No files matching {query} found."


def read_file(path):
    with open(path, encoding="utf-8") as file:
        text = file.read(2001)
    return text[:2000] + ("\n… [truncated]" if len(text) > 2000 else "")


def create_file(path, content):
    with Path(path).open("x", encoding="utf-8") as output:
        output.write(content)
    return f"Saved {path}."


def overwrite_file(path, content):
    target = Path(path)
    if not target.is_file() or target.is_symlink():
        raise ValueError("Choose an existing regular file to overwrite.")
    with target.open("r+", encoding="utf-8") as output:
        output.write(content)
        output.truncate()
    return f"Replaced the contents of {path}."


def move_file(src, dst):
    target = Path(dst) / Path(src).name if Path(dst).is_dir() else Path(dst)
    if target.exists():
        raise FileExistsError(f"{target} already exists.")
    return f"Moved {src} to {shutil.move(src, dst)}."


def delete_file(path):
    target = Path(path)
    if not target.exists() and not target.is_symlink():
        raise FileNotFoundError(path)
    if target.is_dir():
        resolved = target.resolve()
        if (
            resolved == Path.home()
            or resolved == Path(resolved.anchor)
            or Path.cwd().is_relative_to(resolved)
        ):
            raise ValueError("Refusing to remove a protected directory.")
    send2trash(str(target))
    return f"Sent {target} to the Recycle Bin."


def create_folder(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    return f"Created folder {path}."


def open_file(path):
    os.startfile(str(Path(path).resolve(strict=True)))
    return f"Opened {path}."
