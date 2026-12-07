"""Guard the evaluation dataset's advertised shape."""

import json
from pathlib import Path


def test_golden_dataset_has_50_questions_and_five_no_answer_cases():
    path = Path(__file__).parents[1] / "app" / "evals" / "dataset.json"
    dataset = json.loads(path.read_text(encoding="utf-8"))
    assert len(dataset) == 50
    assert len({item["id"] for item in dataset}) == 50
    assert sum(item["category"] == "no_answer" for item in dataset) == 5
    assert all(item["relevant_phrases"] for item in dataset if item["category"] != "no_answer")


def test_evaluation_corpus_has_eight_documents():
    corpus = Path(__file__).parents[1] / "evals" / "corpus"
    assert len(list(corpus.glob("*.md"))) == 8
