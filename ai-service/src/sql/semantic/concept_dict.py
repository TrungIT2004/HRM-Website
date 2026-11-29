# -*- coding: utf-8 -*-
"""Business Concept Dictionary loader."""
import math
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any

from ...embeddings.local_embedder import LocalEmbedder


CONCEPTS_PATH = Path(__file__).parent.parent.parent.parent / "config" / "concepts.yaml"

_concepts_cache: Optional[Dict] = None
_embedder: Optional[LocalEmbedder] = None


def _get_embedder() -> LocalEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = LocalEmbedder()
    return _embedder


def _embed_text(text: str) -> List[float]:
    embedder = _get_embedder()
    return embedder.generate_embedding(text)


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def load_concepts() -> Dict:
    """Load Business Concept Dictionary from YAML."""
    global _concepts_cache
    if _concepts_cache is None:
        with open(CONCEPTS_PATH, "r", encoding="utf-8") as f:
            _concepts_cache = yaml.safe_load(f)
    return _concepts_cache


def get_concept(name: str) -> Optional[Dict]:
    """Get a single concept by name (exact match)."""
    concepts = load_concepts()
    return concepts.get("concepts", {}).get(name)


def get_all_concept_names() -> List[str]:
    """Get all concept names for embedding/indexing."""
    concepts = load_concepts()
    return list(concepts.get("concepts", {}).keys())


def get_concept_tags() -> Dict[str, List[str]]:
    """Map concept name -> tags."""
    concepts = load_concepts()
    return {name: meta.get("tags", []) for name, meta in concepts.get("concepts", {}).items()}


def find_relevant_concepts(question: str, top_k: int = 5) -> List[Dict]:
    """Find relevant business concepts for a question using embedding similarity."""
    concepts = load_concepts().get("concepts", {})
    if not concepts:
        return []

    concept_names = list(concepts.keys())
    concept_texts = [
        f"{name}: {meta.get('description', '')} {meta.get('formula', '')}"
        for name, meta in concepts.items()
    ]

    q_emb = _embed_text(question)
    scored = []

    for i, (name, text) in enumerate(zip(concept_names, concept_texts)):
        c_emb = _embed_text(text)
        score = _cosine_similarity(q_emb, c_emb)
        scored.append((name, concepts[name], score))

    scored.sort(key=lambda x: x[2], reverse=True)
    return [{"name": name, **meta, "similarity": score} for name, meta, score in scored[:top_k]]