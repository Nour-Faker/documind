import math
import re
from typing import Dict, List, Tuple

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "")]


class BM25Index:
    """Small in-memory BM25 index (Okapi BM25) for one document's chunks.

    This keeps the project dependency-light and easy to understand.
    """

    def __init__(self, chunks: List[Dict]):
        self.chunks = chunks
        self.doc_tokens: List[List[str]] = [_tokenize(c.get("text", "")) for c in chunks]
        self.N = len(chunks)
        self.avgdl = (sum(len(toks) for toks in self.doc_tokens) / self.N) if self.N else 0.0

        self.df: Dict[str, int] = {}
        self.tf: List[Dict[str, int]] = []
        for toks in self.doc_tokens:
            freqs: Dict[str, int] = {}
            for t in toks:
                freqs[t] = freqs.get(t, 0) + 1
            self.tf.append(freqs)
            for term in freqs.keys():
                self.df[term] = self.df.get(term, 0) + 1

    def _idf(self, term: str) -> float:
        # Standard BM25 idf with +0.5 smoothing.
        n_q = self.df.get(term, 0)
        return math.log(1 + (self.N - n_q + 0.5) / (n_q + 0.5))

    def score(self, query: str, k1: float = 1.5, b: float = 0.75) -> List[float]:
        q_terms = _tokenize(query)
        if not q_terms or self.N == 0 or self.avgdl == 0:
            return [0.0] * self.N

        scores = [0.0] * self.N
        for i, freqs in enumerate(self.tf):
            dl = len(self.doc_tokens[i])
            if dl == 0:
                continue
            denom_norm = k1 * (1 - b + b * (dl / self.avgdl))
            s = 0.0
            for term in q_terms:
                f = freqs.get(term, 0)
                if f == 0:
                    continue
                idf = self._idf(term)
                s += idf * ((f * (k1 + 1)) / (f + denom_norm))
            scores[i] = s
        return scores

    def top_k(self, query: str, top_k: int = 10) -> List[Tuple[int, float]]:
        scores = self.score(query)
        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
        out: List[Tuple[int, float]] = []
        for idx, s in ranked:
            if s <= 0:
                continue
            out.append((idx, float(s)))
            if len(out) >= top_k:
                break
        return out
