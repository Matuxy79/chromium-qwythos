import ast
import base64
import types
import unittest
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[1]
source = (root / 'backend/qwythos/utils/telemetry/setup.py').read_text(encoding='utf-8')
tree = ast.parse(source)
setup_node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'setup')
setup_node.returns = None
for arg in setup_node.args.args:
    arg.annotation = None


def make_setup(public='', secret='', enabled=True, exporter_type='grpc'):
    calls = {}
    def http_exporter(**kwargs):
        calls['http'] = kwargs
        return 'http-exporter'
    def grpc_exporter(**kwargs):
        calls['grpc'] = kwargs
        return 'grpc-exporter'
    provider = Mock()
    namespace = {
        'b64encode': base64.b64encode,
        'Resource': types.SimpleNamespace(create=lambda **kwargs: 'resource'),
        'SERVICE_NAME': 'service.name', 'OTEL_SERVICE_NAME': 'qwythos',
        'ENABLE_OTEL_TRACES': enabled, 'ENABLE_OTEL_METRICS': False,
        'OTEL_BASIC_AUTH_USERNAME': '', 'OTEL_BASIC_AUTH_PASSWORD': '',
        'OTEL_EXPORTER_OTLP_ENDPOINT': 'http://collector:4317',
        'OTEL_EXPORTER_OTLP_INSECURE': True, 'OTEL_OTLP_SPAN_EXPORTER': exporter_type,
        'LANGFUSE_BASE_URL': 'https://traces.example/', 'LANGFUSE_PUBLIC_KEY': public,
        'LANGFUSE_SECRET_KEY': secret, 'HttpOTLPSpanExporter': http_exporter,
        'OTLPSpanExporter': grpc_exporter, 'TracerProvider': lambda **kwargs: provider,
        'BatchSpanProcessor': lambda exporter: exporter,
        'trace': types.SimpleNamespace(set_tracer_provider=lambda value: None, get_tracer_provider=lambda: provider),
        'Instrumentor': lambda **kwargs: types.SimpleNamespace(instrument=lambda: None),
    }
    exec(compile(ast.Module(body=[setup_node], type_ignores=[]), str(root / 'setup.py'), 'exec'), namespace)
    namespace['setup'](None, None)
    return calls


class TestTelemetrySetup(unittest.TestCase):
    def test_langfuse_uses_authenticated_http_otlp(self):
        calls = make_setup(public='public', secret='secret')
        self.assertEqual(calls['http']['endpoint'], 'https://traces.example/api/public/otel/v1/traces')
        self.assertEqual(calls['http']['headers']['Authorization'], 'Basic cHVibGljOnNlY3JldA==')
        self.assertEqual(calls['http']['headers']['x-langfuse-ingestion-version'], '4')
        self.assertNotIn('grpc', calls)

    def test_without_langfuse_keys_uses_configured_otlp(self):
        self.assertIn('grpc', make_setup())
        self.assertIn('http', make_setup(exporter_type='http'))

    def test_disabled_tracing_creates_no_exporter(self):
        self.assertEqual(make_setup(public='public', secret='secret', enabled=False), {})

    def test_startup_does_not_register_duplicate_search_tool(self):
        main_tree = ast.parse((root / 'backend/qwythos/main.py').read_text(encoding='utf-8'))
        lifespan = next(n for n in main_tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'lifespan')
        self.assertFalse(any(isinstance(n, ast.ImportFrom) and n.module == 'qwythos.tools.web_search' for n in ast.walk(lifespan)))


if __name__ == '__main__':
    unittest.main()
