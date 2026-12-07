import pytest

pytest.importorskip("pydantic_settings")

from app.services.ingestion.storage import storage_path_for  # noqa: E402


def test_filename_never_becomes_a_path_component():
    path = storage_path_for("org", "doc", "../../etc/passwd.pdf")
    assert ".." not in path and path.endswith("/org/doc.pdf")


def test_unsafe_suffix_is_dropped():
    assert storage_path_for("o", "d", "x.p/d f").endswith("/o/d")
    assert storage_path_for("o", "d", "noext").endswith("/o/d")


def test_same_inputs_same_path():
    assert storage_path_for("o", "d", "a.md") == storage_path_for("o", "d", "a.md")
