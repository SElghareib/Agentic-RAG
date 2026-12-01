import pytest

pytest.importorskip("pydantic_settings")

import asyncio

from app.services.retrieval.reranker import Reranker  # noqa: E402


class FakeModel:
    def predict(self, pairs):
        return [len(text) for _, text in pairs]  # longer text scores higher


def test_rerank_orders_by_score_and_truncates():
    items = [{"content": "a"}, {"content": "aaa"}, {"content": "aa"}]
    out = asyncio.run(Reranker(FakeModel()).rerank("q", items, 2))
    assert [i["content"] for i in out] == ["aaa", "aa"]
    assert out[0]["rerank_score"] == 3.0


def test_model_failure_keeps_original_order():
    class Broken:
        def predict(self, pairs):
            raise RuntimeError("boom")

    items = [{"content": "x"}, {"content": "y"}, {"content": "z"}]
    out = asyncio.run(Reranker(Broken()).rerank("q", items, 2))
    assert [i["content"] for i in out] == ["x", "y"]


def test_empty_input():
    assert asyncio.run(Reranker(FakeModel()).rerank("q", [], 3)) == []
