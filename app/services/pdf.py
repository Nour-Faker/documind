import io
import os
from typing import List, Tuple

from fastapi import UploadFile

# Minimum characters per page to consider native extraction "good enough".
MIN_CHARS_PER_PAGE = 40
# If total extracted chars are below this, try OCR fallback.
MIN_TOTAL_CHARS = 120


def _extract_native_pages(content: bytes) -> Tuple[List[str], int]:
    """Extract text per page using pypdf. Returns (page_texts, page_count)."""
    try:
        import pypdf
    except Exception as e:
        raise ValueError(
            "PDF support dependency missing (pypdf). Install it with: pip install pypdf"
        ) from e
    try:
        pdf = pypdf.PdfReader(io.BytesIO(content))
    except Exception as e:
        raise ValueError(f"Could not read PDF: {e}") from e

    page_texts: List[str] = []
    for page in pdf.pages:
        text = (page.extract_text() or "").strip()
        page_texts.append(text)
    return page_texts, len(pdf.pages)


def _ocr_pdf(content: bytes) -> List[str]:
    """Render PDF pages to images and OCR them.

    Uses pypdfium2 for rendering and rapidocr-onnxruntime for OCR.
    Returns a list of text per page.
    """
    try:
        import pypdfium2 as pdfium  # type: ignore
    except Exception as e:
        raise ValueError(
            "This PDF appears to be scanned/image-only, but OCR dependencies are missing "
            "(pypdfium2). Install them with: pip install pypdfium2 rapidocr-onnxruntime"
        ) from e

    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore
    except Exception as e:
        raise ValueError(
            "This PDF appears to be scanned/image-only, but OCR dependencies are missing "
            "(rapidocr-onnxruntime). Install them with: pip install pypdfium2 rapidocr-onnxruntime"
        ) from e

    ocr = RapidOCR()
    pdf = pdfium.PdfDocument(content)
    texts: List[str] = []

    for i in range(len(pdf)):
        page = pdf[i]
        # Render at 2x scale for better OCR accuracy.
        bitmap = page.render(scale=2)
        pil_image = bitmap.to_pil()
        page.close()

        result, _ = ocr(pil_image)
        lines: List[str] = []
        if result:
            for item in result:
                # item shape: [box, text, score]
                if len(item) >= 2 and item[1]:
                    lines.append(str(item[1]).strip())
        texts.append("\n".join(lines).strip())

    pdf.close()
    return texts


def _needs_ocr(page_texts: List[str]) -> bool:
    total = sum(len(t) for t in page_texts)
    if total < MIN_TOTAL_CHARS:
        return True
    # If most pages are empty/very small, likely scanned.
    nonempty = sum(1 for t in page_texts if len(t) >= MIN_CHARS_PER_PAGE)
    return nonempty == 0


def extract_text_from_bytes(content: bytes, filename: str = "document.pdf") -> Tuple[str, int, bool]:
    """Extract text from PDF bytes, preserving page boundaries.

    Tries native text extraction first (fast, accurate for text PDFs).
    Falls back to OCR for scanned/image-only PDFs.

    Returns (full_text, page_count, ocr_used).
    """
    if not content:
        raise ValueError("The uploaded file is empty.")

    native_pages, page_count = _extract_native_pages(content)
    used_ocr = False

    ocr_enabled = os.getenv("OCR_ENABLED", "true").lower() not in ("0", "false", "no", "off")

    if ocr_enabled and _needs_ocr(native_pages):
        try:
            ocr_pages = _ocr_pdf(content)
            # Use OCR per page when native page is weak; keep native when it's good.
            merged: List[str] = []
            any_ocr = False
            for i in range(page_count):
                native = native_pages[i] if i < len(native_pages) else ""
                ocr_text = ocr_pages[i] if i < len(ocr_pages) else ""
                if len(native) >= MIN_CHARS_PER_PAGE:
                    merged.append(native)
                elif ocr_text:
                    merged.append(ocr_text)
                    any_ocr = True
                else:
                    merged.append(native)
            native_pages = merged
            used_ocr = any_ocr
        except ValueError:
            # If OCR deps missing but we had *some* native text, keep it.
            total = sum(len(t) for t in native_pages)
            if total < MIN_TOTAL_CHARS:
                raise
            # else fall through with native text

    page_blocks: List[str] = []
    for page_num, text in enumerate(native_pages, start=1):
        text = (text or "").strip()
        if text:
            # Marker used by chunker to keep page provenance.
            page_blocks.append(f"[[PAGE {page_num}]]\n{text}")

    if not page_blocks:
        raise ValueError(
            "Could not extract text from this PDF. It may be scanned/image-only. "
            "OCR was attempted but produced no text. Try a clearer scan or an OCR'd PDF."
        )

    if used_ocr:
        print(f"[pdf] OCR fallback used for {filename}")

    return "\n\n".join(page_blocks), page_count, used_ocr


async def extract_text(file: UploadFile) -> Tuple[str, int, bool]:
    """Backward-compatible UploadFile wrapper."""
    content = await file.read()
    return extract_text_from_bytes(content, filename=file.filename or "document.pdf")
