"""JSON logging and OpenTelemetry tracing setup."""
import json
import logging
import os
import sys

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

EXTRA_FIELDS = ("method", "path", "status", "duration_ms", "task_id", "error")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"time": self.formatTime(record), "level": record.levelname,
                 "message": record.getMessage()}
        entry.update({k: getattr(record, k) for k in EXTRA_FIELDS if hasattr(record, k)})
        context = trace.get_current_span().get_span_context()
        if context.is_valid:
            entry["trace_id"] = format(context.trace_id, "032x")
            entry["span_id"] = format(context.span_id, "016x")
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


log = logging.getLogger("taskapi")
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
log.addHandler(handler)
log.setLevel(logging.INFO)


def setup_tracing():
    """Spans are exported only when OTEL_EXPORTER_OTLP_ENDPOINT is set (Jaeger)."""
    provider = TracerProvider(resource=Resource.create({"service.name": "taskapi"}))
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
