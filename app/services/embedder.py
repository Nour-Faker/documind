import os
from typing import List

import ollama

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"

EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
client = ollama.Client(host=OLLAMA_HOST)


def _extract_embedding(response) -> List[float]:
    """Support both old and new ollama python client response shapes."""
    if hasattr(response, "embedding"):
        return list(response.embedding)
    if isinstance(response, dict):
        if "embedding" in response:
            return list(response["embedding"])
        if "embeddings" in response and response["embeddings"]:
            return list(response["embeddings"][0])
    raise ValueError(f"Unexpected embedding response format: {type(response)!r}")


def embed_texts(texts: List[str]) -> List[List[float]]:
    embeddings: List[List[float]] = []
    total = len(texts)
    for i, text in enumerate(texts, start=1):
        response = client.embeddings(model=EMBED_MODEL, prompt=text)
        embeddings.append(_extract_embedding(response))
        if i % 10 == 0 or i == total:
            print(f"[embed] {i}/{total} chunks embedded")
    return embeddings


def embed_query(text: str) -> List[float]:
    response = client.embeddings(model=EMBED_MODEL, prompt=text)
    return _extract_embedding(response)
