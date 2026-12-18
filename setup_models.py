"""Fetch the offline speech assets explicitly. No downloads from the wake listener."""

import hashlib
import tarfile
import time
from pathlib import Path

import requests

from core.config import ROOT
from memory.embeddings import model_folder

HASHES = {
    "melspectrogram.onnx": "ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f",
    "embedding_model.onnx": "70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f",
    "hey_jarvis_v0.1.onnx": "94a13cfe60075b132f6a472e7e462e8123ee70861bc3fb58434a73712ee0d2cb",
    "en_US-ryan-medium.onnx.json": "d29061675e660113d51f81650e922134d94cab750271f9ce2bcb05121f925a60",
    "en_US-ryan-medium.onnx": "33b53106e049f68a51f014e4fa10bf5a04e0f7d6668692dc05228cc4554c1d71",
    "hi_IN-rohan-medium.onnx.json": "1432f8a0649ffdd1ef43a78f2289028a5e2a9eecb9e4d3cb0071da26badc90ec",
    "hi_IN-rohan-medium.onnx": "e82106e40596a508ee0fabea75cdcd0386cb2a7df87a26e81aef9b08d79eb592",
    "minilm.tar.gz": "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3",
}

MODELS = ROOT / "data" / "speech"
WAKE = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1"
PIPER = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/890beba2eedb4aa016bdea94cd4f8b0b47dfd359"
)
ASSETS = {
    name: f"{WAKE}/{name}"
    for name in ("melspectrogram.onnx", "embedding_model.onnx", "hey_jarvis_v0.1.onnx")
}
for locale, speaker in [("en_US", "ryan"), ("hi_IN", "rohan")]:
    for suffix in (".onnx.json", ".onnx"):
        name = f"{locale}-{speaker}-medium{suffix}"
        ASSETS[name] = f"{PIPER}/{locale[:2]}/{locale}/{speaker}/medium/{name}"


def digest(path: Path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def download(name, url):
    target = MODELS / name
    temp = target.with_suffix(target.suffix + ".part")
    if target.is_file() and digest(target) == HASHES[name]:
        return
    for attempt in range(5):
        try:
            offset = temp.stat().st_size if temp.exists() else 0
            headers = {"Range": f"bytes={offset}-"} if offset else {}
            with requests.get(url, stream=True, headers=headers, timeout=(20, 90)) as response:
                response.raise_for_status()
                with temp.open("ab" if response.status_code == 206 else "wb") as dest:
                    for part in response.iter_content(65536):
                        dest.write(part)
            if digest(temp) != HASHES[name]:
                temp.unlink()
                raise ValueError("Unexpected model checksum")
            temp.replace(target)
            return
        except (requests.RequestException, ValueError) as exc:
            print(f"Retry {attempt + 1} for {name} ({type(exc).__name__})", flush=True)
            if attempt == 4:
                raise RuntimeError(f"Download failed for {name}") from None
            time.sleep(2**attempt)


def prepare_memory():
    if model_folder():
        return
    name = "minilm.tar.gz"
    download(name, "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz")
    folder = ROOT / "data" / "minilm"
    folder.mkdir(exist_ok=True)
    with tarfile.open(MODELS / name, "r:gz") as bundle:
        for entry in bundle:
            basename = Path(entry.name).name
            if entry.isfile() and basename in ("tokenizer.json", "model.onnx"):
                temp = folder / (basename + ".part")
                temp.write_bytes(bundle.extractfile(entry).read())
                temp.replace(folder / basename)
    if not model_folder():
        raise RuntimeError("The MiniLM archive is missing model files.")


def main():
    MODELS.mkdir(exist_ok=True, parents=True)
    for name, url in ASSETS.items():
        print("Preparing", name, flush=True)
        download(name, url)
        print(digest(MODELS / name), flush=True)
    prepare_memory()


if __name__ == "__main__":
    main()
