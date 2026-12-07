"""Small phase-level tracing helpers around the RAG pipeline."""

from contextlib import contextmanager
from typing import Iterator

from opentelemetry import trace

tracer = trace.get_tracer(__name__)


@contextmanager
def phase(name: str, **attributes: object) -> Iterator[None]:
    """Create a span when telemetry is configured; remain a no-op otherwise."""
    with tracer.start_as_current_span(name, attributes=attributes) as span:
        yield span
