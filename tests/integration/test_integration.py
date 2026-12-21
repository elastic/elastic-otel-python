# Copyright Elasticsearch B.V. and/or licensed to Elasticsearch B.V. under one
# or more contributor license agreements. See the NOTICE file distributed with
# this work for additional information regarding copyright
# ownership. Elasticsearch B.V. licenses this file to you under
# the Apache License, Version 2.0 (the "License"); you may
# not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os.path
import sys
from pathlib import Path

import pytest
from opentelemetry.resource.detector.containerid import (
    ContainerResourceDetector,
)
from oteltest.telemetry import stack_traces

from elasticotel.distro import version

from .utils import (
    OTEL_INSTRUMENTATION_VERSION,
    ROOT_DIR,
    ElasticIntegrationGRPCTestCase,
    ElasticIntegrationHTTPTestCase,
)


@pytest.mark.integration
class GRPCIntegrationTestCase(ElasticIntegrationGRPCTestCase):
    @classmethod
    def requirements(cls):
        requirements = super().requirements()
        return requirements + [
            f"opentelemetry-instrumentation-sqlite3=={OTEL_INSTRUMENTATION_VERSION}",
            f"opentelemetry-instrumentation-requests=={OTEL_INSTRUMENTATION_VERSION}",
        ]

    def script(self):
        import sqlite3

        connection = sqlite3.connect(":memory:")
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE movie(title, year, score)")

    def test_traces_default_resource_attributes(self):
        _, _, _ = self.run_script(self.script, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (span,) = telemetry["traces"]
        resource = span["resource"]
        self.assertTrue(resource["process.runtime.description"])
        self.assertTrue(resource["process.runtime.name"])
        self.assertTrue(resource["process.runtime.version"])
        self.assertTrue(resource["service.instance.id"])
        self.assertTrue(resource["os.type"])
        self.assertTrue(resource["os.version"])
        self.assertEqual(resource["telemetry.distro.name"], "elastic")
        self.assertTrue(resource["telemetry.distro.version"])

        container_id = ContainerResourceDetector().detect().attributes.get("container.id")
        if container_id:
            self.assertEqual(resource["container.id"], container_id)

    def test_traces_sets_resource_attributes_from_env(self):
        env = {"OTEL_RESOURCE_ATTRIBUTES": "service.name=my-service"}
        _, _, _ = self.run_script(self.script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (span,) = telemetry["traces"]
        resource = span["resource"]
        self.assertEqual(resource["service.name"], "my-service")

    def test_traces_can_override_resource_attributes_from_env(self):
        env = {"OTEL_RESOURCE_ATTRIBUTES": "telemetry.distro.name=custom-distro"}
        _, _, _ = self.run_script(self.script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (span,) = telemetry["traces"]
        resource = span["resource"]
        self.assertEqual(resource["telemetry.distro.name"], "custom-distro")

    def empty_script(self):
        pass

    def test_metrics_default_does_not_contain_system_metrics(self):
        _, _, _ = self.run_script(self.empty_script, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics,) = telemetry["metrics"]
        (metrics_item,) = metrics["resourceMetrics"]
        metrics_names = [
            metric["name"] for scope_metrics in metrics_item["scopeMetrics"] for metric in scope_metrics["metrics"]
        ]
        self.assertCountEqual(
            metrics_names,
            [
                "process.runtime.cpython.memory",
                "process.runtime.cpython.cpu_time",
                "process.runtime.cpython.gc_count",
                "cpython.gc.collections",
                "cpython.gc.collected_objects",
                "cpython.gc.uncollectable_objects",
                "process.runtime.cpython.thread_count",
                "process.runtime.cpython.cpu.utilization",
                "process.runtime.cpython.context_switches",
            ],
        )

    def test_metrics_with_system_metrics(self):
        env = {"ELASTIC_OTEL_SYSTEM_METRICS_ENABLED": "true"}
        self.run_script(self.empty_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics,) = telemetry["metrics"]
        (metrics_item,) = metrics["resourceMetrics"]
        metrics_names = [
            metric["name"] for scope_metrics in metrics_item["scopeMetrics"] for metric in scope_metrics["metrics"]
        ]
        self.maxDiff = None
        self.assertCountEqual(
            metrics_names,
            [
                "system.cpu.time",
                "system.cpu.utilization",
                "system.memory.usage",
                "system.memory.utilization",
                "system.swap.usage",
                "system.swap.utilization",
                "system.disk.io",
                "system.disk.operations",
                "system.disk.time",
                "system.network.dropped_packets",
                "system.network.packets",
                "system.network.errors",
                "system.network.io",
                "system.network.connections",
                "system.thread_count",
                "process.cpu.time",
                "process.cpu.utilization",
                "process.context_switches",
                "process.memory.usage",
                "process.memory.virtual",
                "process.open_file_descriptor.count",
                "process.thread.count",
                "process.disk.io",
                "process.runtime.cpython.memory",
                "process.runtime.cpython.cpu_time",
                "process.runtime.cpython.gc_count",
                "cpython.gc.collections",
                "cpython.gc.collected_objects",
                "cpython.gc.uncollectable_objects",
                "process.runtime.cpython.thread_count",
                "process.runtime.cpython.cpu.utilization",
                "process.runtime.cpython.context_switches",
            ],
        )

    def test_metrics_with_sdk_metrics(self):
        def emit_span():
            from opentelemetry import trace

            with trace.get_tracer(__name__).start_as_current_span("test"):
                pass

        env = {"OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED": "true"}
        _, _, _ = self.run_script(emit_span, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics,) = telemetry["metrics"]
        (metrics_item,) = metrics["resourceMetrics"]
        metrics_names = [
            metric["name"] for scope_metrics in metrics_item["scopeMetrics"] for metric in scope_metrics["metrics"]
        ]
        self.maxDiff = None
        self.assertCountEqual(
            metrics_names,
            [
                "otel.sdk.processor.log.queue.capacity",
                "otel.sdk.span.started",
                "otel.sdk.span.live",
                "otel.sdk.processor.span.queue.size",
                "otel.sdk.processor.log.queue.size",
                "process.runtime.cpython.memory",
                "process.runtime.cpython.cpu_time",
                "process.runtime.cpython.gc_count",
                "cpython.gc.collections",
                "cpython.gc.collected_objects",
                "cpython.gc.uncollectable_objects",
                "process.runtime.cpython.thread_count",
                "process.runtime.cpython.cpu.utilization",
                "process.runtime.cpython.context_switches",
            ],
        )

    def test_edot_user_agent_is_used_in_otlp_grpc_exporter(self):
        def test_script():
            import sqlite3

            from opentelemetry.logs import LogRecord, get_logger

            connection = sqlite3.connect(":memory:")
            cursor = connection.cursor()
            cursor.execute("CREATE TABLE movie(title, year, score)")

            log_record = LogRecord(body={"key": "value"})
            logger = get_logger(__name__)
            logger.emit(log_record)

        _, _, _ = self.run_script(test_script, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics_headers, logs_headers, traces_headers) = (
            telemetry["metrics_headers"],
            telemetry["logs_headers"],
            telemetry["traces_headers"],
        )

        assert metrics_headers
        assert traces_headers
        assert logs_headers

        edot_user_agent = "elastic-otlp-grpc-python/" + version.__version__
        self.assertIn(edot_user_agent, metrics_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, traces_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, logs_headers[0]["user-agent"])

    def test_opamp_client_requests_are_not_instrumented(self):
        def test_script():
            from opentelemetry.logs import LogRecord, get_logger

            log_record = LogRecord(body={"key": "value"})
            logger = get_logger(__name__)
            logger.emit(log_record)

        env = {"ELASTIC_OTEL_OPAMP_ENDPOINT": "https://httpbin.org/"}
        _, _, _ = self.run_script(test_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        self.assertFalse(telemetry["traces"])
        self.assertTrue(telemetry["logs"])

    def test_configuration_dump_at_startup_with_info_level(self):
        def test_script():
            pass

        env = {"OTEL_LOG_LEVEL": "info", "OTEL_ENV_VAR": "value"}
        _, stderr, _ = self.run_script(
            test_script, environment_variables=env, wrapper_script="opentelemetry-instrument"
        )

        assert "EDOT Configuration" in stderr
        assert "OTEL_LOG_LEVEL: info" in stderr
        assert "OTEL_ENV_VAR: value" in stderr


@pytest.mark.integration
class HTTPIntegrationTestCase(ElasticIntegrationHTTPTestCase):
    @classmethod
    def requirements(cls):
        requirements = super().requirements()
        return requirements + [f"opentelemetry-instrumentation-sqlite3=={OTEL_INSTRUMENTATION_VERSION}"]

    def test_edot_user_agent_is_used_in_otlp_http_exporter(self):
        def test_script():
            import sqlite3

            from opentelemetry.logs import LogRecord, get_logger

            connection = sqlite3.connect(":memory:")
            cursor = connection.cursor()
            cursor.execute("CREATE TABLE movie(title, year, score)")

            log_record = LogRecord(body={"key": "value"})
            logger = get_logger(__name__)
            logger.emit(log_record)

        _, _, _ = self.run_script(test_script, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics_headers, logs_headers, traces_headers) = (
            telemetry["metrics_headers"],
            telemetry["logs_headers"],
            telemetry["traces_headers"],
        )

        assert metrics_headers
        assert traces_headers
        assert logs_headers

        edot_user_agent = "elastic-otlp-http-python/" + version.__version__
        self.assertIn(edot_user_agent, metrics_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, traces_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, logs_headers[0]["user-agent"])

    def test_otel_exporter_otlp_headers_are_preserved(self):
        def test_script():
            import sqlite3

            from opentelemetry.logs import LogRecord, get_logger

            connection = sqlite3.connect(":memory:")
            cursor = connection.cursor()
            cursor.execute("CREATE TABLE movie(title, year, score)")

            log_record = LogRecord(body={"key": "value"})
            logger = get_logger(__name__)
            logger.emit(log_record)

        env = {
            "OTEL_EXPORTER_OTLP_ENDPOINT": f"http://localhost:{self.get_http_port()}",
            "OTEL_EXPORTER_OTLP_HEADERS": "Authorization=Bearer token",
            "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
        }
        _, _, _ = self.run_script(test_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics_headers, logs_headers, traces_headers) = (
            telemetry["metrics_headers"],
            telemetry["logs_headers"],
            telemetry["traces_headers"],
        )

        assert metrics_headers
        assert traces_headers
        assert logs_headers

        edot_user_agent = "elastic-otlp-http-python/" + version.__version__
        self.assertIn(edot_user_agent, metrics_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, traces_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, logs_headers[0]["user-agent"])
        self.assertEqual("Bearer token", metrics_headers[0]["authorization"])
        self.assertEqual("Bearer token", traces_headers[0]["authorization"])
        self.assertEqual("Bearer token", logs_headers[0]["authorization"])

    def test_signal_specific_headers_are_preserved(self):
        def test_script():
            import sqlite3

            from opentelemetry.logs import LogRecord, get_logger

            connection = sqlite3.connect(":memory:")
            cursor = connection.cursor()
            cursor.execute("CREATE TABLE movie(title, year, score)")

            log_record = LogRecord(body={"key": "value"})
            logger = get_logger(__name__)
            logger.emit(log_record)

        env = {
            "OTEL_EXPORTER_OTLP_ENDPOINT": f"http://localhost:{self.get_http_port()}",
            "OTEL_EXPORTER_OTLP_LOGS_HEADERS": "Authorization=Bearer logs",
            "OTEL_EXPORTER_OTLP_METRICS_HEADERS": "Authorization=Bearer metrics",
            "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
            "OTEL_EXPORTER_OTLP_TRACES_HEADERS": "Authorization=Bearer traces",
        }
        _, _, _ = self.run_script(test_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (metrics_headers, logs_headers, traces_headers) = (
            telemetry["metrics_headers"],
            telemetry["logs_headers"],
            telemetry["traces_headers"],
        )

        assert metrics_headers
        assert traces_headers
        assert logs_headers

        edot_user_agent = "elastic-otlp-http-python/" + version.__version__
        self.assertIn(edot_user_agent, metrics_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, traces_headers[0]["user-agent"])
        self.assertIn(edot_user_agent, logs_headers[0]["user-agent"])
        self.assertEqual("Bearer metrics", metrics_headers[0]["authorization"])
        self.assertEqual("Bearer traces", traces_headers[0]["authorization"])
        self.assertEqual("Bearer logs", logs_headers[0]["authorization"])


@pytest.mark.integration
class OperatorTestCase(ElasticIntegrationHTTPTestCase):
    @staticmethod
    def _read_operator_requirements():
        requirements = []
        with open(os.path.join(ROOT_DIR, "operator", "requirements.txt")) as reqf:
            for line in reqf:
                req = line.strip()
                if req:
                    requirements.append(req)
        return requirements

    @classmethod
    def requirements(cls):
        requirements = super().requirements()
        return requirements + cls._read_operator_requirements()

    def script(self):
        import sqlite3

        connection = sqlite3.connect(":memory:")
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE movie(title, year, score)")

    def test_auto_instrumentation_works(self):
        _, _, returncode = self.run_script(self.script, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        (span,) = telemetry["traces"]
        self.assertTrue(span)

        self.assertEqual(returncode, 0)


@pytest.mark.integration
class SpanNameIntegrationTestCase(ElasticIntegrationGRPCTestCase):
    @classmethod
    def requirements(cls):
        requirements = super().requirements()
        return requirements + [
            f"opentelemetry-instrumentation-wsgi=={OTEL_INSTRUMENTATION_VERSION}",
        ]

    def test_entry_span_name_groups_rename_wsgi_spans(self):
        def test_script():
            from wsgiref.util import setup_testing_defaults

            from opentelemetry.instrumentation.wsgi import OpenTelemetryMiddleware

            def app(environ, start_response):
                start_response("200 OK", [])
                return [b"ok"]

            for path in ("/users/42", "/users/73", "/orders/1"):
                environ = {"PATH_INFO": path}
                setup_testing_defaults(environ)
                for _ in OpenTelemetryMiddleware(app)(environ, lambda status, headers: None):
                    pass

        env = {"ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS": "GET /users/*"}
        _, _, _ = self.run_script(test_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        self.assertEqual(
            [span["name"] for span in telemetry["traces"]], ["GET /users/*", "GET /users/*", "GET /orders/1"]
        )
        # attributes set at span start are kept by the default sampler
        self.assertEqual([span["attributes"].get("http.method") for span in telemetry["traces"]], ["GET", "GET", "GET"])

    def test_use_path_as_entry_span_name(self):
        def test_script():
            from opentelemetry import trace

            tracer = trace.get_tracer("test")
            tracer.start_span(
                "GET", kind=trace.SpanKind.SERVER, attributes={"http.method": "GET", "http.target": "/users/42?id=1"}
            ).end()

        env = {"ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME": "true"}
        _, _, _ = self.run_script(test_script, environment_variables=env, wrapper_script="opentelemetry-instrument")

        telemetry = self.get_telemetry()
        self.assertEqual([span["name"] for span in telemetry["traces"]], ["GET /users/42"])


@pytest.mark.integration
@pytest.mark.skipif(not hasattr(sys, "monitoring"), reason="Requires sys.monitoring")
class DynamicInstrumentationIntegrationTestCase(ElasticIntegrationGRPCTestCase):
    @classmethod
    def requirements(cls):
        return [f"{ROOT_DIR}[config]"]

    def run_with_config(self, script):
        fixtures = Path(__file__).parent / "fixtures"
        _, stderr, returncode = self.run_script(
            script,
            environment_variables={
                "PYTHONPATH": str(fixtures),
                "OTEL_CONFIG_FILE": str(fixtures / "dynamic_instrumentation.yaml"),
                "OTEL_PYTHON_DISABLED_INSTRUMENTATIONS": "dynamic_instrumentation",
            },
            wrapper_script="opentelemetry-instrument",
        )
        self.assertEqual(returncode, 0, stderr)
        self.assertNotIn("Attempting to instrument while already instrumented", stderr)
        return stack_traces(self.handler.telemetry), stderr

    def test_wildcard_methods_export_one_child_per_call_after_invalid_target(self):
        def test_script():
            from opentelemetry import trace
            from orders import OrderService

            with trace.get_tracer(__name__).start_as_current_span("parent"):
                service = OrderService()
                service.checkout_total(3, 1999)
                service.checkout_status("private")
                service.cancel("private")

        spans, stderr = self.run_with_config(test_script)
        self.assertIn("orders:missing", stderr)
        total = "orders:OrderService.checkout_total"
        status = "orders:OrderService.checkout_status"
        self.assertCountEqual([span.name for span in spans], ["parent", total, status])
        by_name = {span.name: span for span in spans}
        parent = by_name["parent"]
        for child in (by_name[total], by_name[status]):
            self.assertEqual(child.kind, child.SPAN_KIND_INTERNAL)
            self.assertEqual(child.trace_id, parent.trace_id)
            self.assertEqual(child.parent_span_id, parent.span_id)

        attributes = {attr.key: attr.value.int_value for attr in by_name[total].attributes}
        self.assertEqual(
            attributes, {"dynamic_instrumentation.argument.item_count": 3, "dynamic_instrumentation.return_value": 5997}
        )
        self.assertEqual(
            {attr.key: attr.value.string_value for attr in by_name[status].attributes},
            {"dynamic_instrumentation.return_value": "ready"},
        )

    def test_return_only_function_exports_one_root_without_arguments(self):
        def test_script():
            from orders import receipt

            receipt(42)

        spans, stderr = self.run_with_config(test_script)
        self.assertEqual([span.name for span in spans], ["orders:receipt"], stderr)
        span = spans[0]
        self.assertEqual(span.kind, span.SPAN_KIND_INTERNAL)
        self.assertFalse(span.parent_span_id)
        self.assertEqual(
            {attr.key: attr.value.string_value for attr in span.attributes},
            {"dynamic_instrumentation.return_value": "receipt-42"},
        )
