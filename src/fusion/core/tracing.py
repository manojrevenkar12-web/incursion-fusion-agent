"""OpenTelemetry tracing for model calls and tool execution. Spans use the GenAI semantic conventions, so the same
traces land in Langfuse (via its OTLP endpoint), Jaeger or any collector. Sentry is wired in when SENTRY_DSN is set."""

from __future__ import annotations

import base64
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult


class MemoryExporter(SpanExporter):
    def __init__(self) -> None:
        self.spans: list[ReadableSpan] = []

    def export(self, spans: Any) -> SpanExportResult:
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None


_PROVIDER: TracerProvider | None = None
MEMORY = MemoryExporter()


def setup() -> TracerProvider:
    """Idempotent. Always records to memory (for tests and the lab); adds Langfuse when its keys are in the environment."""
    global _PROVIDER
    if _PROVIDER is not None:
        return _PROVIDER
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(MEMORY))
    pk, sk = os.environ.get("LANGFUSE_PUBLIC_KEY"), os.environ.get("LANGFUSE_SECRET_KEY")
    if pk and sk:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        host = os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
        auth = base64.b64encode(f"{pk}:{sk}".encode()).decode()
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{host}/api/public/otel/v1/traces", headers={"Authorization": f"Basic {auth}"})))
    if dsn := os.environ.get("SENTRY_DSN"):
        import sentry_sdk

        sentry_sdk.init(dsn=dsn, traces_sample_rate=0.0)
    trace.set_tracer_provider(provider)
    _PROVIDER = provider
    return provider


def tracer() -> trace.Tracer:
    setup()
    return trace.get_tracer("fusion")


@contextmanager
def span(name: str, **attrs: Any) -> Iterator[trace.Span]:
    with tracer().start_as_current_span(name) as s:
        for k, v in attrs.items():
            if v is not None:
                s.set_attribute(k, v if isinstance(v, str | int | float | bool) else str(v))
        yield s
