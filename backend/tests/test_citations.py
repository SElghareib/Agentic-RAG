import types
import uuid

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")
pytest.importorskip("tenacity")
pytest.importorskip("sentence_transformers")

from app.services.generation.rag_service import RAGService  # noqa: E402


def _item(i):
    chunk = types.SimpleNamespace(
        id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        content=f"content {i}",
        chunk_index=i,
        meta={"filename": f"f{i}.md"},
    )
    return {"chunk": chunk, "hybrid_score": 0.1 * i}


def _service():
    return object.__new__(RAGService)  # extract_citations needs no dependencies


def test_markers_map_to_chunks_and_deduplicate():
    retrieved = [_item(1), _item(2), _item(3)]
    cites = _service().extract_citations("A [Source 2]. B [Source 2] and [Source 1].", retrieved)
    assert [c.rank for c in cites] == [2, 1]
    assert cites[0].chunk_id == retrieved[1]["chunk"].id
    assert cites[0].filename == "f2.md"


def test_out_of_range_markers_are_dropped():
    assert _service().extract_citations("x [Source 9] [Source 0]", [_item(1)]) == []


def test_no_markers_no_citations():
    assert _service().extract_citations("plain answer", [_item(1)]) == []
