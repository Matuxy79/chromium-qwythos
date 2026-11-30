from base64 import b64encode

from fastapi import FastAPI
from qwythos.env import (
    ENABLE_OTEL_METRICS,
    ENABLE_OTEL_TRACES,
    OTEL_BASIC_AUTH_PASSWORD,
    OTEL_BASIC_AUTH_USERNAME,
    OTEL_EXPORTER_OTLP_ENDPOINT,
    OTEL_EXPORTER_OTLP_INSECURE,
    OTEL_OTLP_SPAN_EXPORTER,
    OTEL_SERVICE_NAME,
    LANGFUSE_BASE_URL,
    LANGFUSE_PUBLIC_KEY,
    LANGFUSE_SECRET_KEY,
)
from qwythos.utils.telemetry.instrumentors import Instrumentor
from qwythos.utils.telemetry.metrics import setup_metrics
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter as HttpOTLPSpanExporter,
)
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sqlalchemy import Engine


def setup(app: FastAPI, db_engine: Engine):
    # set up trace
    resource = Resource.create(attributes={SERVICE_NAME: OTEL_SERVICE_NAME})
    if ENABLE_OTEL_TRACES:
        trace.set_tracer_provider(TracerProvider(resource=resource))

        # Add basic auth header only if both username and password are not empty
        headers = []
        if OTEL_BASIC_AUTH_USERNAME and OTEL_BASIC_AUTH_PASSWORD:
            auth_string = f'{OTEL_BASIC_AUTH_USERNAME}:{OTEL_BASIC_AUTH_PASSWORD}'
            auth_header = b64encode(auth_string.encode()).decode()
            headers = [('authorization', f'Basic {auth_header}')]

        # Use Langfuse as the trace exporter if keys are provided
        if LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY:
            langfuse_auth = b64encode(f'{LANGFUSE_PUBLIC_KEY}:{LANGFUSE_SECRET_KEY}'.encode()).decode()
            exporter = HttpOTLPSpanExporter(
                endpoint=f"{LANGFUSE_BASE_URL.rstrip('/')}/api/public/otel/v1/traces",
                headers={
                    'Authorization': f'Basic {langfuse_auth}',
                    'x-langfuse-ingestion-version': '4',
                },
            )
        else:
            # Fallback to OTLP export
            if OTEL_OTLP_SPAN_EXPORTER == 'http':
                exporter = HttpOTLPSpanExporter(
                    endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
                    headers=headers,
                )
            else:
                exporter = OTLPSpanExporter(
                    endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
                    insecure=OTEL_EXPORTER_OTLP_INSECURE,
                    headers=headers,
                )
        trace.get_tracer_provider().add_span_processor(BatchSpanProcessor(exporter))
        Instrumentor(app=app, db_engine=db_engine).instrument()

    # set up metrics only if enabled
    if ENABLE_OTEL_METRICS:
        setup_metrics(app, resource, db_engine)
