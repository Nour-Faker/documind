import io
from typing import List, Tuple

import pypdf
from fastapi import UploadFile


async def extract_text(file: UploadFile) -> Tuple[str, int]:
    """Extract text from a PDF, preserving page boundaries.

    Returns (full_text, page_count). Page markers are embedded so the chunker/retriever
    can attribute answers back to pages.
    """
    content = await file.read()
    if not content:
        raise ValueError("The uploaded file is empty.")

    try:
        pdf = pypdf.PdfReader(io.BytesIO(content))
    except Exception as e:
        raise ValueError(f"Could not read PDF: {e}") from e

    page_blocks: List[str] = []
    for page_num, page in enumerate(pdf.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            # Marker used by chunker to keep page provenance.
            page_blocks.append(f"[[PAGE {page_num}]]\n{text}")

    if not page_blocks:
        raise ValueError(
            "Could not extract text from this PDF. It may be scanned/image-only. "
            "Try an OCR'd PDF or a text-based PDF."
        )

    return "\n\n".join(page_blocks), len(pdf.pages)
