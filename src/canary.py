"""Model-vintage check before new embeddings are added (ADR 0024).

`text-embedding-3-large` is an alias without dated snapshots, so the model behind it can change.
Before vectors are added to an existing set (another strategy or the questions), the stored texts
at CANARY_PROBE_POSITIONS (first, middle, last) of every existing vector file are embedded again
and compared with their stored vectors. A cosine below CANARY_MIN_COSINE means the model
changed; mixing vectors would then let more than the chunking vary (ADR 0006).
"""

from pathlib import Path

import numpy as np

from config import (
    CANARY_MIN_COSINE,
    CANARY_PROBE_POSITIONS,
    CONTROL_EMBEDDING_FILES,
    EMBEDDING_FILES,
    EMBEDDING_MODEL,
    QUERY_EMBEDDINGS_FILE,
    ROOT,
)
from embedding_client import Embedder


def _probes(path: Path) -> tuple[list[str], np.ndarray]:
    with np.load(path, allow_pickle=False) as data:
        texts, vectors = data["texts"].tolist(), data["vectors"]
    last = len(texts) - 1
    picks = sorted({int(p * last + 0.5) for p in CANARY_PROBE_POSITIONS})
    return [texts[i] for i in picks], vectors[picks]


def check_vintage(
    embedder: Embedder, files: list[Path], model: str = EMBEDDING_MODEL
) -> tuple[float | None, int]:
    """Lowest cosine between fresh and stored probe vectors (None if nothing stored) and tokens;
    `model` names the embedder's model (default config.EMBEDDING_MODEL; another one for the
    embedding check of the robustness runs, whose own `files` are named then, ADR 0053)."""
    texts: list[str] = []
    stored: list[np.ndarray] = []
    for path in files:
        if path.exists():
            probe_texts, probe_vectors = _probes(path)
            texts += probe_texts
            stored.append(probe_vectors)
    if not texts:
        return None, 0
    result = embedder(texts)
    reference = np.vstack(stored)
    norms = np.linalg.norm(result.vectors, axis=1) * np.linalg.norm(reference, axis=1)
    lowest = float(((result.vectors * reference).sum(axis=1) / norms).min())
    if lowest < CANARY_MIN_COSINE:
        if model == EMBEDDING_MODEL:
            stored_files = [
                *EMBEDDING_FILES.values(),
                *CONTROL_EMBEDDING_FILES.values(),
                QUERY_EMBEDDINGS_FILE,
            ]
            names = ", ".join(str(p.relative_to(ROOT)) for p in stored_files)
        else:
            names = ", ".join(str(p) for p in files)
        raise RuntimeError(
            f"the model behind {model} changed (canary cosine {lowest:.6f} < "
            f"{CANARY_MIN_COSINE}); delete all embedding files deliberately "
            f"({names}) and embed again"
        )
    return lowest, result.input_tokens
