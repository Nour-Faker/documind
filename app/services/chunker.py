import re
from typing import Dict, List

from langchain_text_splitters import RecursiveCharacterTextSplitter

_PAGE_MARKER = re.compile(r"\[\[PAGE (\d+)\]\]")


def _split_by_pages(text: str) -> List[Dict]:
    """Split extracted text into per-page sections based on [[PAGE N]] markers."""
    matches = list(_PAGE_MARKER.finditer(text))
    if not matches:
        return [{"page_number": None, "text": text}]

    sections: List[Dict] = []
    for i, match in enumerate(matches):
        page_number = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        page_text = text[start:end].strip()
        if page_text:
            sections.append({"page_number": page_number, "text": page_text})
    return sections


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> List[Dict]:
    """Chunk text while preserving page numbers.

    Returns a list of dicts: {"text": str, "page_number": int | None, "chunk_index": int}
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
    )

    chunks: List[Dict] = []
    index = 0
    for section in _split_by_pages(text):
        for piece in splitter.split_text(section["text"]):
            cleaned = " ".join(piece.split()).strip()
            if len(cleaned) < 50:
                continue
            chunks.append(
                {
                    "text": cleaned,
                    "page_number": section["page_number"],
                    "chunk_index": index,
                }
            )
            index += 1
    return chunks
