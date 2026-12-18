"""Small CPU-only MiniLM encoder shared by document and chat retrieval."""

from functools import lru_cache
from pathlib import Path

from core.config import ROOT


def model_folder():
    candidates = [
        ROOT / "data" / "minilm",
        Path.home() / ".cache" / "chroma" / "onnx_models" / "all-MiniLM-L6-v2" / "onnx",
    ]
    return next(
        (p for p in candidates if (p / "model.onnx").exists() and (p / "tokenizer.json").exists()),
        None,
    )


@lru_cache(maxsize=1)
def encoder():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = model_folder()
    if not folder:
        raise FileNotFoundError("Run setup_models.py to install MiniLM.")
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.enable_truncation(max_length=256)
    tok.enable_padding(pad_id=0, pad_token="[PAD]")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        str(folder / "model.onnx"), sess_options=options, providers=["CPUExecutionProvider"]
    )
    return tok, session


def encode(texts):
    import numpy as np

    tok, session = encoder()
    vectors = []
    for offset in range(0, len(texts), 8):
        batch = tok.encode_batch(texts[offset : offset + 8])
        inputs = {
            key: np.array([getattr(entry, attr) for entry in batch], dtype=np.int64)
            for key, attr in (
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            )
        }
        hidden = session.run(None, inputs)[0]
        pooled = (hidden * inputs["attention_mask"][:, :, None]).sum(axis=1)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        vectors.extend((pooled / np.maximum(norms, 1e-9)).astype(np.float32))
    return np.asarray(vectors)


def relevant(rows, query, limit):
    """Lazily index up to the last 250 SQLite turns, without changing Chroma archives."""
    import numpy as np

    from memory import database

    missing = [row for row in rows if row["vector"] is None]
    if missing:
        vecs = encode([row["question"] + "\n" + row["reply"] for row in missing])
        cache = {row["id"]: vec for row, vec in zip(missing, vecs, strict=True)}
        with database.connect() as db:
            db.executemany(
                "UPDATE conversations SET vector=? WHERE id=?",
                [(v.tobytes(), key) for key, v in cache.items()],
            )
    else:
        cache = {}
    matrix = np.stack(
        [
            cache[row["id"]]
            if row["vector"] is None
            else np.frombuffer(row["vector"], dtype=np.float32)
            for row in rows
        ]
    )
    scores = matrix @ encode([query])[0]
    return [rows[i] for i in scores.argsort()[::-1][:limit] if scores[i] > 0.22]
