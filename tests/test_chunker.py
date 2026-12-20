from app.services.chunker import chunk_text


def test_chunk_text_preserves_page_numbers_and_indexes():
    text = "[[PAGE 1]]\n" + ("This is page one content. " * 20) + "\n\n[[PAGE 2]]\n" + ("This is page two content. " * 20)
    chunks = chunk_text(text, chunk_size=120, overlap=20)

    assert chunks
    assert all("text" in c and "page_number" in c and "chunk_index" in c for c in chunks)
    assert chunks[0]["chunk_index"] == 0
    assert any(c["page_number"] == 1 for c in chunks)
    assert any(c["page_number"] == 2 for c in chunks)
    # indexes should be sequential
    assert [c["chunk_index"] for c in chunks] == list(range(len(chunks)))
