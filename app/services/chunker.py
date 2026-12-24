import re
from typing import Dict, List

from langchain_text_splitters import RecursiveCharacterTextSplitter

_PAGE_MARKER = re.compile(r"\[\[PAGE (\d+)\]\]")
_MD_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")
_ALL_CAPS_HEADING = re.compile(r"^[A-Z0-9][A-Z0-9 ,\-:/()&']{2,60}$")
_LABEL_HEADING = re.compile(r"^[A-Za-z][A-Za-z0-9 ,\-:/()&']{2,55}:$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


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


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or _LIST_ITEM.match(stripped):
        return False
    if _MD_HEADING.match(stripped):
        return True
    if _ALL_CAPS_HEADING.match(stripped):
        return True
    if _LABEL_HEADING.match(stripped):
        return True
    return False


def _heading_title(line: str) -> str:
    stripped = line.strip()
    md = _MD_HEADING.match(stripped)
    if md:
        return md.group(1).strip()
    return stripped.rstrip(":").strip()


def _split_sections_by_heading(page_text: str) -> List[Dict]:
    """Split one page into (heading, body) sections, keeping preamble as heading=None."""
    sections: List[Dict] = []
    heading = None
    lines: List[str] = []

    def flush():
        body = "\n".join(lines).strip()
        if body:
            sections.append({"heading": heading, "text": body})
        lines.clear()

    for line in page_text.splitlines():
        if _is_heading(line):
            flush()
            heading = _heading_title(line)
        else:
            lines.append(line)
    flush()
    if not sections and heading:
        sections.append({"heading": heading, "text": heading})
    return sections


def _clean(piece: str) -> str:
    return " ".join(piece.split()).strip()


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 80,
    strategy: str = "recursive",
) -> List[Dict]:
    """Chunk text while preserving page numbers.

    Strategies:
      - ``recursive`` (default): split each page with RecursiveCharacterTextSplitter.
      - ``headings``: split each page on Markdown / ALL-CAPS / label headings first,
        then split long sections. Each chunk is prefixed with its heading so that
        retrieval sees the section context.

    Returns a list of dicts: {"text": str, "page_number": int | None, "chunk_index": int}
    (heading-aware chunks also include a "heading" field).
    """
    if strategy not in ("recursive", "headings"):
        raise ValueError(f"Unknown chunk strategy: {strategy!r}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
    )

    chunks: List[Dict] = []
    index = 0
    for section in _split_by_pages(text):
        page_number = section["page_number"]
        if strategy == "recursive":
            pieces = [{"heading": None, "text": section["text"]}]
        else:
            pieces = _split_sections_by_heading(section["text"])

        for piece in pieces:
            heading = piece.get("heading")
            prefix = f"{heading}: " if heading else ""
            budget = max(120, chunk_size - len(prefix))
            part_splitter = splitter if budget == chunk_size else RecursiveCharacterTextSplitter(
                chunk_size=budget,
                chunk_overlap=min(overlap, max(0, budget // 4)),
                separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
            )
            for part in part_splitter.split_text(piece["text"]):
                cleaned = _clean(prefix + part)
                if len(cleaned) < 50:
                    continue
                chunk = {
                    "text": cleaned,
                    "page_number": page_number,
                    "chunk_index": index,
                }
                if heading:
                    chunk["heading"] = heading
                chunks.append(chunk)
                index += 1
    return chunks
