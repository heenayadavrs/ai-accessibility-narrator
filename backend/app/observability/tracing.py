from __future__ import annotations

from contextlib import contextmanager

from app.config import get_settings
from app.logging_setup import get_logger

log = get_logger("otel")


def setup_tracing(app=None) -> None:
    settings = get_settings()
    if not settings.otel_enabled:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

        provider = TracerProvider()
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        if app is not None:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(app)
        log.info("otel_enabled")
    except Exception as exc:  # noqa: BLE001
        log.info("otel_skip", error=type(exc).__name__)


@contextmanager
def span(name: str, **attrs):
    settings = get_settings()
    if not settings.otel_enabled:
        yield None
        return
    try:
        from opentelemetry import trace

        tracer = trace.get_tracer("narrator")
        with tracer.start_as_current_span(name) as s:
            for k, v in attrs.items():
                s.set_attribute(k, v)
            yield s
    except Exception:  # noqa: BLE001
        yield None
