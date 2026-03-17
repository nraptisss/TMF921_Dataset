"""
NL deduplication using sentence-transformers cosine similarity.
Removes near-duplicate natural language intents based on embedding similarity.
"""

import numpy as np
from sentence_transformers import SentenceTransformer


def deduplicate_nl(records: list[dict], threshold: float = 0.92) -> list[dict]:
    """Remove near-duplicate NL intents using embedding cosine similarity.

    Args:
        records: List of dataset records with 'nl_intent' key.
        threshold: Cosine similarity threshold above which records are considered duplicates.

    Returns:
        Deduplicated list of records.
    """
    model = SentenceTransformer("all-MiniLM-L6-v2", device="cuda")
    nls   = [r["nl_intent"] for r in records]
    embs  = model.encode(nls, batch_size=512, show_progress_bar=True,
                         normalize_embeddings=True)
    keep  = []
    kept_embs = []
    for i, (rec, emb) in enumerate(zip(records, embs)):
        if kept_embs:
            sims = np.array(kept_embs) @ emb
            if sims.max() >= threshold:
                continue  # too similar to an existing record
        keep.append(rec)
        kept_embs.append(emb)
    return keep
