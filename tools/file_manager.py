import os
import shutil
from pathlib import Path


def file_state(path):
    """Detect a changed target while a user is reviewing a file operation."""
    target = Path(path)
    try:
        stat = target.lstat()
    except FileNotFoundError:
        return None
    return (
        stat.st_dev,
        stat.st_ino,
        stat.st_mode,
        stat.st_size,
        stat.st_mtime_ns,
        target.resolve(),
    )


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
    Path(path).write_text(content, encoding="utf-8")
    return f"Saved {path}."


def move_file(src, dst):
    target = Path(dst) / Path(src).name if Path(dst).is_dir() else Path(dst)
    if target.exists():
        raise FileExistsError(f"{target} already exists.")
    return f"Moved {src} to {shutil.move(src, dst)}."


def delete_file(path):
    target = Path(path)
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        resolved = target.resolve()
        if (
            resolved == Path.home()
            or resolved == Path(resolved.anchor)
            or Path.cwd().is_relative_to(resolved)
        ):
            raise ValueError("Refusing to remove a protected directory.")
        shutil.rmtree(path)
    else:
        raise FileNotFoundError(path)
    return f"Deleted {target}."


def create_folder(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    return f"Created folder {path}."


def open_file(path):
    os.startfile(str(Path(path).resolve(strict=True)))
    return f"Opened {path}."
