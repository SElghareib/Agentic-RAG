import asyncio

from app.services.ingestion.chunker import TextChunker


def run(coro):
    return asyncio.run(coro)


def test_paragraph_text_is_chunked_and_indexed_without_gaps():
    text = ("A paragraph about hybrid search and retrieval. " * 12 + "\n\n") * 8
    chunks = run(TextChunker(512, 50).chunk(text, "f.txt"))
    assert len(chunks) > 1
    assert [c.metadata["chunk_index"] for c in chunks] == list(range(len(chunks)))
    assert all(c.metadata["filename"] == "f.txt" for c in chunks)


def test_fixed_size_fallback_terminates_and_does_not_repeat_the_tail():
    chunks = run(TextChunker(512, 50).chunk("word " * 1200, "f"))
    assert len(chunks) > 1
    assert len(chunks[-1].content) >= 50  # no tiny duplicate tail chunk


def test_short_complete_document_is_retained():
    chunks = run(TextChunker(512, 50, min_chunk_size=50).chunk("tiny", "f"))
    assert len(chunks) == 1
    assert chunks[0].content == "tiny"


def test_markdown_headers_split_sections():
    text = "# One\n" + "alpha " * 30 + "\n\n# Two\n" + "beta " * 30
    chunks = run(TextChunker(512, 50).chunk(text, "f.md"))
    assert len(chunks) == 2
    assert chunks[0].content.startswith("# One")


def test_short_complete_document_is_not_discarded():
    chunker = TextChunker(min_chunk_size=50)
    chunks = asyncio.run(chunker.chunk("Project Atlas uses PostgreSQL.", "short.txt"))
    assert len(chunks) == 1
    assert chunks[0].content == "Project Atlas uses PostgreSQL."
