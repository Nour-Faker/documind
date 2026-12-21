import os
from typing import List

EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "ollama").lower()
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
HF_EMBED_MODEL = os.getenv("HF_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

_ollama_client = None
_hf_model = None


def _get_ollama_client():
    global _ollama_client
    if _ollama_client is None:
        import ollama  # lazy import so HF-only/CI environments don't require ollama

        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if not host.startswith("http"):
            host = f"http://{host}"
        _ollama_client = ollama.Client(host=host)
    return _ollama_client


def _get_hf_model():
    global _hf_model
    if _hf_model is None:
        from sentence_transformers import SentenceTransformer  # lazy import

        print(f"[embed] loading Hugging Face embedding model: {HF_EMBED_MODEL}")
        _hf_model = SentenceTransformer(HF_EMBED_MODEL)
    return _hf_model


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
    if EMBED_PROVIDER == "huggingface":
        model = _get_hf_model()
        vectors = model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]

    client = _get_ollama_client()
    embeddings: List[List[float]] = []
    total = len(texts)
    for i, text in enumerate(texts, start=1):
        response = client.embeddings(model=EMBED_MODEL, prompt=text)
        embeddings.append(_extract_embedding(response))
        if i % 10 == 0 or i == total:
            print(f"[embed] {i}/{total} chunks embedded")
    return embeddings


def embed_query(text: str) -> List[float]:
    if EMBED_PROVIDER == "huggingface":
        model = _get_hf_model()
        vector = model.encode([text], normalize_embeddings=True)[0]
        return vector.tolist()

    client = _get_ollama_client()
    response = client.embeddings(model=EMBED_MODEL, prompt=text)
    return _extract_embedding(response)
