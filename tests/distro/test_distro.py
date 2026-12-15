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

import importlib
import json
import logging
import os
import sys
from unittest import TestCase, mock, skipIf

from opentelemetry import trace
from opentelemetry._opamp.proto import opamp_pb2
from opentelemetry.environment_variables import (
    OTEL_LOGS_EXPORTER,
    OTEL_METRICS_EXPORTER,
    OTEL_TRACES_EXPORTER,
)
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter as HTTPOTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter as HTTPOTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter as HTTPOTLPSpanExporter

from elasticotel.distro import ElasticOpenTelemetryConfigurator, ElasticOpenTelemetryDistro
from elasticotel.distro import logger as distro_logger
from elasticotel.distro.config import Config, EDOTOpAMPCallbacks
from elasticotel.distro.config import logger as config_logger
from elasticotel.distro.environment_variables import (
    ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS,
    ELASTIC_OTEL_OPAMP_CERTIFICATE,
    ELASTIC_OTEL_OPAMP_CLIENT_CERTIFICATE,
    ELASTIC_OTEL_OPAMP_CLIENT_KEY,
    ELASTIC_OTEL_OPAMP_ENDPOINT,
    ELASTIC_OTEL_SYSTEM_METRICS_ENABLED,
    ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME,
)
from elasticotel.sdk.sampler import DefaultSampler
from elasticotel.sdk.trace.span_name import SpanNamingSpanProcessor, span_name_settings
from elasticotel.sdk.trace.tracer_configurator import (
    _updatable_tracer_configurator,
    _UpdatableRuleBasedTracerConfigurator,
)

try:
    from opentelemetry.instrumentation.logging.handler import LoggingHandler
except ImportError:
    LoggingHandler = None
from opentelemetry.sdk._configuration import _initialize_components, _OTelSDKConfigurator
from opentelemetry.sdk._logs import LoggingHandler as SDKLoggingHandler
from opentelemetry.sdk.environment_variables import (
    OTEL_CONFIG_FILE,
    OTEL_EXPERIMENTAL_RESOURCE_DETECTORS,
    OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE,
    OTEL_EXPORTER_OTLP_PROTOCOL,
    OTEL_METRICS_EXEMPLAR_FILTER,
    OTEL_PYTHON_TRACER_CONFIGURATOR,
    OTEL_TRACES_SAMPLER,
    OTEL_TRACES_SAMPLER_ARG,
)
from opentelemetry.sdk.trace import TracerProvider, _TracerConfig, sampling
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
from opentelemetry.sdk.util.instrumentation import _scope_name_matches_glob
from opentelemetry.util._once import Once


class TestDistribution(TestCase):
    def setUp(self):
        # Hackily reset global trace provider to allow tests to initialize it.
        trace._TRACER_PROVIDER = None
        trace._TRACER_PROVIDER_SET_ONCE = Once()

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_default_configuration(self):
        distro = ElasticOpenTelemetryDistro()
        distro.configure()
        self.assertEqual("otlp", os.environ.get(OTEL_TRACES_EXPORTER))
        self.assertEqual("otlp", os.environ.get(OTEL_METRICS_EXPORTER))
        self.assertEqual("otlp", os.environ.get(OTEL_LOGS_EXPORTER))
        self.assertEqual("grpc", os.environ.get(OTEL_EXPORTER_OTLP_PROTOCOL))
        self.assertEqual(
            "process_runtime,os,telemetry_distro,service_instance,containerid,gcp_resource_detector,aws_ec2,aws_ecs,aws_elastic_beanstalk,azure_app_service,azure_vm,otel",
            os.environ.get(OTEL_EXPERIMENTAL_RESOURCE_DETECTORS),
        )
        self.assertEqual("always_off", os.environ.get(OTEL_METRICS_EXEMPLAR_FILTER))
        self.assertEqual("delta", os.environ.get(OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE))
        self.assertEqual("experimental_composite_parentbased_traceidratio", os.environ.get(OTEL_TRACES_SAMPLER))
        self.assertEqual("1.0", os.environ.get(OTEL_TRACES_SAMPLER_ARG))
        self.assertEqual("updatable_tracer_configurator", os.environ.get(OTEL_PYTHON_TRACER_CONFIGURATOR))

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_sampler_configuration(self):
        ElasticOpenTelemetryDistro()._configure()
        ElasticOpenTelemetryConfigurator()._configure()
        sampler = getattr(trace.get_tracer_provider(), "sampler", None)
        self.assertTrue(isinstance(sampler, DefaultSampler))
        self.assertIn(
            "ComposableParentThreshold{root=ComposableTraceIDRatioBased{threshold=0, ratio=1.0}}",
            sampler.get_description(),
        )

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_sampler_configuration_sampler_arg(self):
        os.environ[OTEL_TRACES_SAMPLER_ARG] = "0.0"
        ElasticOpenTelemetryDistro()._configure()
        ElasticOpenTelemetryConfigurator()._configure()
        sampler = getattr(trace.get_tracer_provider(), "sampler", None)
        self.assertTrue(isinstance(sampler, DefaultSampler))
        self.assertIn(
            "ComposableParentThreshold{root=ComposableTraceIDRatioBased{threshold=max, ratio=0.0}}",
            sampler.get_description(),
        )

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_sampler_configuration_user_configured(self):
        os.environ[OTEL_TRACES_SAMPLER] = "always_on"
        ElasticOpenTelemetryDistro()._configure()
        ElasticOpenTelemetryConfigurator()._configure()
        sampler = getattr(trace.get_tracer_provider(), "sampler", None)
        self.assertTrue(isinstance(sampler, sampling._AlwaysOn))

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_tracer_configurator_configuration(self):
        ElasticOpenTelemetryDistro()._configure()
        ElasticOpenTelemetryConfigurator()._configure()
        tracer_configurator = getattr(trace.get_tracer_provider(), "_tracer_configurator", None)
        self.assertEqual(tracer_configurator, _updatable_tracer_configurator)

    @mock.patch.dict(
        "os.environ",
        {
            OTEL_TRACES_EXPORTER: "console",
            OTEL_METRICS_EXPORTER: "none",
            OTEL_LOGS_EXPORTER: "none",
            ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*",
        },
        clear=True,
    )
    def test_configurator_renames_exported_spans(self):
        self.addCleanup(span_name_settings.set_entry_span_name_groups, None, "test")
        with mock.patch("opentelemetry.sdk.trace.export.ConsoleSpanExporter.export") as export_mock:
            ElasticOpenTelemetryDistro()._configure()
            ElasticOpenTelemetryConfigurator()._configure(export_span_processor=SimpleSpanProcessor)
            trace.get_tracer("test").start_span("GET /users/42").end()

        export_mock.assert_called_once()
        self.assertEqual([span.name for span in export_mock.call_args.args[0]], ["GET /users/*"])

    @mock.patch.dict(
        "os.environ",
        {OTEL_TRACES_EXPORTER: "console", OTEL_METRICS_EXPORTER: "none", OTEL_LOGS_EXPORTER: "none"},
        clear=True,
    )
    def test_configurator_installs_span_naming_processor_once(self):
        span_processor = mock.Mock()

        ElasticOpenTelemetryDistro()._configure()
        ElasticOpenTelemetryConfigurator()._configure(span_processors=[span_processor])

        span_processors = trace.get_tracer_provider()._active_span_processor._span_processors
        self.assertIs(span_processors[0], span_processor)
        self.assertEqual(
            [type(processor) for processor in span_processors[1:]], [SpanNamingSpanProcessor, BatchSpanProcessor]
        )

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_load_instrumentor_call_with_default_kwargs_for_SystemMetricsInstrumentor(self):
        distro = ElasticOpenTelemetryDistro()
        instrumentor_mock = mock.Mock()
        instrumentor_mock.__eq__ = lambda self, other: True
        entryPoint_mock = mock.Mock()
        entryPoint_mock.load.return_value = instrumentor_mock

        distro.load_instrumentor(entryPoint_mock)

        instrumentor_mock.assert_called_once_with(
            config={
                "process.runtime.memory": ["rss", "vms"],
                "process.runtime.cpu.time": ["user", "system"],
                "process.runtime.gc_count": None,
                "cpython.gc.collections": None,
                "cpython.gc.collected_objects": None,
                "cpython.gc.uncollectable_objects": None,
                "process.runtime.thread_count": None,
                "process.runtime.cpu.utilization": None,
                "process.runtime.context_switches": ["involuntary", "voluntary"],
            }
        )

    @mock.patch.dict("os.environ", {ELASTIC_OTEL_SYSTEM_METRICS_ENABLED: "true"}, clear=True)
    def test_load_instrumentor_call_with_system_metrics_configuration_enabled(self):
        distro = ElasticOpenTelemetryDistro()
        instrumentor_mock = mock.Mock()
        instrumentor_mock.__eq__ = lambda self, other: True
        entryPoint_mock = mock.Mock()
        entryPoint_mock.load.return_value = instrumentor_mock

        distro.load_instrumentor(entryPoint_mock)

        instrumentor_mock.assert_called_once_with()

    def test_load_instrumentor_default_kwargs_for_instrumentors(self):
        distro = ElasticOpenTelemetryDistro()
        instrumentor_mock = mock.Mock()
        entryPoint_mock = mock.Mock()
        entryPoint_mock.load.return_value = instrumentor_mock

        distro.load_instrumentor(entryPoint_mock)

        instrumentor_mock.assert_called_once_with()

    def test_configurator_omits_sdk_kwargs_when_otel_config_file_is_nonempty(self):
        for config_file in ("otel-config.yaml", " "):
            with (
                self.subTest(config_file=config_file),
                mock.patch.dict(os.environ, {OTEL_CONFIG_FILE: config_file}, clear=True),
                mock.patch.object(_OTelSDKConfigurator, "_configure") as sdk_configure,
            ):
                ElasticOpenTelemetryConfigurator().configure(auto_instrumentation_version="test-version")

                sdk_configure.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            ELASTIC_OTEL_OPAMP_ENDPOINT: "http://localhost:4320/v1/opamp",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service,deployment.environment.name=dev",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_sets_up_opamp_with_http_endpoint(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="http://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service", "deployment.environment.name": "dev"},
            headers=None,
            tls_certificate=True,
            tls_client_certificate=None,
            tls_client_key=None,
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            ELASTIC_OTEL_OPAMP_ENDPOINT: "https://localhost:4320/v1/opamp",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service,deployment.environment.name=dev",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_sets_up_opamp_with_https_endpoint(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="https://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service", "deployment.environment.name": "dev"},
            headers=None,
            tls_certificate=True,
            tls_client_certificate=None,
            tls_client_key=None,
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            "ELASTIC_OTEL_OPAMP_ENDPOINT": "http://localhost:4320/v1/opamp",
            "ELASTIC_OTEL_OPAMP_HEADERS": "Authorization=ApiKey foobar===",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service,deployment.environment.name=dev",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_sets_up_opamp_with_headers_from_environment_variable(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="http://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service", "deployment.environment.name": "dev"},
            headers={"authorization": "ApiKey foobar==="},
            tls_certificate=True,
            tls_client_certificate=None,
            tls_client_key=None,
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            ELASTIC_OTEL_OPAMP_ENDPOINT: "https://localhost:4320",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service,deployment.environment.name=dev",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_adds_path_to_opamp_endpoint_if_missing(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="https://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service", "deployment.environment.name": "dev"},
            headers=None,
            tls_certificate=True,
            tls_client_certificate=None,
            tls_client_key=None,
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            ELASTIC_OTEL_OPAMP_ENDPOINT: "https://localhost:4320/v1/opamp",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_sets_up_opamp_without_deployment_environment_name(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="https://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service"},
            headers=None,
            tls_certificate=True,
            tls_client_certificate=None,
            tls_client_key=None,
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict(
        "os.environ",
        {
            ELASTIC_OTEL_OPAMP_ENDPOINT: "https://localhost:4320/v1/opamp",
            ELASTIC_OTEL_OPAMP_CERTIFICATE: "server.pem",
            ELASTIC_OTEL_OPAMP_CLIENT_CERTIFICATE: "client.pem",
            ELASTIC_OTEL_OPAMP_CLIENT_KEY: "client.key",
            "OTEL_RESOURCE_ATTRIBUTES": "service.name=service",
        },
        clear=True,
    )
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_sets_up_opamp_with_mTLS_variables(self, client_mock, agent_mock):
        client_mock.return_value = client_mock
        agent_mock.return_value = agent_mock

        ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_called_once_with(
            endpoint="https://localhost:4320/v1/opamp",
            agent_identifying_attributes={"service.name": "service"},
            headers=None,
            tls_certificate="server.pem",
            tls_client_certificate="client.pem",
            tls_client_key="client.key",
        )
        agent_mock.assert_called_once_with(interval=30, callbacks=mock.ANY, client=client_mock)
        agent_mock.start.assert_called_once_with()

    @mock.patch.dict("os.environ", {ELASTIC_OTEL_OPAMP_ENDPOINT: "localhost:4320/v1/opamp"}, clear=True)
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_ignores_invalid_url(self, client_mock, agent_mock):
        with self.assertLogs(distro_logger, logging.WARNING):
            ElasticOpenTelemetryConfigurator()._configure()

        client_mock.assert_not_called()
        agent_mock.assert_not_called()

    @mock.patch.dict("os.environ", {ELASTIC_OTEL_OPAMP_ENDPOINT: "ws://localhost:4320/v1/opamp"}, clear=True)
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_ignores_ws_url(self, client_mock, agent_mock):
        with self.assertLogs(distro_logger, logging.WARNING):
            ElasticOpenTelemetryConfigurator()._configure()
        client_mock.assert_not_called()
        agent_mock.assert_not_called()

    @mock.patch.dict("os.environ", {}, clear=True)
    @mock.patch("elasticotel.distro.OpAMPAgent")
    @mock.patch("elasticotel.distro.OpAMPClient")
    def test_configurator_ignores_opamp_without_endpoint(self, client_mock, agent_mock):
        ElasticOpenTelemetryConfigurator()._configure()
        client_mock.assert_not_called()
        agent_mock.assert_not_called()

    @mock.patch.dict("os.environ", {"OTEL_LOG_LEVEL": "debug"}, clear=True)
    @mock.patch("elasticotel.distro.config.logger")
    def test_configurator_applies_elastic_otel_log_level(self, logger_mock):
        ElasticOpenTelemetryConfigurator()._configure()

        logger_mock.error.assert_not_called()

        self.assertEqual(logging.getLogger("opentelemetry").getEffectiveLevel(), logging.DEBUG)
        self.assertEqual(logging.getLogger("elasticotel").getEffectiveLevel(), logging.DEBUG)

    @mock.patch.dict("os.environ", {}, clear=True)
    @mock.patch("elasticotel.distro.config.logger")
    def test_configurator_handles_elastic_otel_log_level_not_set(self, logger_mock):
        ElasticOpenTelemetryConfigurator()._configure()

        logger_mock.error.assert_not_called()

        self.assertEqual(logging.getLogger("opentelemetry").getEffectiveLevel(), logging.WARNING)
        self.assertEqual(logging.getLogger("elasticotel").getEffectiveLevel(), logging.WARNING)

    @mock.patch.dict("os.environ", {"OTEL_LOG_LEVEL": "invalid"}, clear=True)
    def test_configurator_handles_invalid_elastic_otel_log_level(self):
        with self.assertLogs("elasticotel", level="ERROR") as cm:
            ElasticOpenTelemetryConfigurator()._configure()

        self.assertEqual(
            cm.output,
            [
                "ERROR:elasticotel.distro.config:Logging level not handled: invalid",
            ],
        )

        self.assertEqual(logging.getLogger("opentelemetry").getEffectiveLevel(), logging.WARNING)
        self.assertEqual(logging.getLogger("elasticotel").getEffectiveLevel(), logging.WARNING)

    @mock.patch.dict(
        "os.environ",
        {
            "OTEL_LOG_LEVEL": "info",
            "ELASTIC_OTEL_SOMETHING": "elastic",
            "ELASTIC_OTEL_HEADERS": "api-key=secret",
            "UNRELATED": "ignored",
        },
        clear=True,
    )
    def test_configurator_log_otel_env_vars_at_info_level(self):
        with self.assertLogs("elasticotel", level="INFO") as cm:
            ElasticOpenTelemetryConfigurator()._configure()

        self.assertEqual(
            cm.output,
            [
                "INFO:elasticotel.distro.config:EDOT Configuration",
                "INFO:elasticotel.distro.config:ELASTIC_OTEL_HEADERS: api-key=[REDACTED]",
                "INFO:elasticotel.distro.config:ELASTIC_OTEL_SOMETHING: elastic",
                "INFO:elasticotel.distro.config:OTEL_LOG_LEVEL: info",
            ],
        )

    @mock.patch.dict("os.environ", {"ELASTIC_OTEL_VAR": "elastic"}, clear=True)
    @mock.patch("elasticotel.distro.config.logger")
    def test_configurator_does_not_log_otel_env_vars_by_default(self, logger_mock):
        ElasticOpenTelemetryConfigurator()._configure()

        logger_mock.assert_not_called()

    @mock.patch.dict("os.environ", {OTEL_EXPORTER_OTLP_PROTOCOL: "http/protobuf"}, clear=True)
    def test_configurator_works_without_grpc(self):
        # The k8s operator injects the distro from its own image into the application container, so the bundled
        # grpcio may not be built for the application's Python version (e.g. cp312 wheels on Python 3.13) and
        # grpc fails to import. The operator exports via http/protobuf so we must still configure the SDK.
        import elasticotel.distro as distro_module

        grpc_modules = {
            name: None
            for name in [*sys.modules, "grpc"]
            if name.split(".")[0] == "grpc" or name.startswith("opentelemetry.exporter.otlp.proto.grpc")
        }
        self.addCleanup(importlib.reload, distro_module)
        with (
            mock.patch.dict(sys.modules, grpc_modules),
            mock.patch(
                "opentelemetry.sdk._configuration._initialize_components", wraps=_initialize_components
            ) as initialize_components_mock,
        ):
            importlib.reload(distro_module)
            distro_module.ElasticOpenTelemetryDistro()._configure()
            distro_module.ElasticOpenTelemetryConfigurator()._configure()

        self.assertIsInstance(trace.get_tracer_provider(), TracerProvider)
        exporter_args_map = initialize_components_mock.call_args.kwargs["exporter_args_map"]
        self.assertEqual(set(exporter_args_map), {HTTPOTLPLogExporter, HTTPOTLPMetricExporter, HTTPOTLPSpanExporter})
        for exporter_args in exporter_args_map.values():
            self.assertTrue(
                exporter_args["headers"]["User-Agent"].startswith(distro_module.EDOT_HTTP_USER_AGENT_HEADER_VALUE)
            )


class TestConfig(TestCase):
    def tearDown(self):
        for _logger in Config._get_loggers():
            for handler in _logger.handlers:
                _logger.removeHandler(handler)
            _logger.propagate = True

    def test_constructor(self):
        config = Config()

        self.assertEqual(config.sampling_rate.value, "1.0")
        self.assertEqual(config.logging_level.value, "warn")

    def test_logging_setup_add_handlers_only_once(self):
        config = Config()

        self.assertTrue(logging.root.handlers)

        config._setup_logging()

        for _logger in config._get_loggers():
            with self.subTest(logger=_logger):
                self.assertEqual(len(_logger.handlers), 1)
                self.assertFalse(_logger.propagate)

        config._setup_logging()

        for _logger in config._get_loggers():
            with self.subTest(logger=_logger):
                self.assertEqual(len(_logger.handlers), 1)
                self.assertFalse(_logger.propagate)

                # cleanup
                _logger.removeHandler(_logger.handlers[0])

    def test_logging_setup_set_propagate_true_if_sdk_logging_handler_found(self):
        root_logger = logging.getLogger()
        handler = SDKLoggingHandler(logger_provider=mock.Mock())
        root_logger.addHandler(handler)

        config = Config()

        config._setup_logging()

        for _logger in config._get_loggers():
            with self.subTest(logger=_logger):
                self.assertEqual(len(_logger.handlers), 1)
                self.assertTrue(_logger.propagate)

                # cleanup
                _logger.removeHandler(_logger.handlers[0])
                _logger.propagate = True

        root_logger.removeHandler(handler)

    @skipIf(LoggingHandler is None, "opentelemetry-instrumentation-logging not installed")
    def test_logging_setup_set_propagate_true_if_logging_instrumentation_handler_found(self):
        root_logger = logging.getLogger()
        handler = LoggingHandler(logger_provider=mock.Mock())
        root_logger.addHandler(handler)

        config = Config()

        config._setup_logging()

        for _logger in config._get_loggers():
            with self.subTest(logger=_logger):
                self.assertEqual(len(_logger.handlers), 1)
                self.assertTrue(_logger.propagate)

                # cleanup
                _logger.removeHandler(_logger.handlers[0])
                _logger.propagate = True

        root_logger.removeHandler(handler)

    @mock.patch.dict(os.environ, {"OTEL_ENV": "otel", "ELASTIC_OTEL_ENV": "elastic_otel", "FOO": "foo"})
    def test_log_env_vars_logs_configuration(self):
        config = Config()
        with self.assertLogs("elasticotel.distro.config", level="INFO") as cm:
            config.log_env_vars()
        self.assertEqual(
            cm.output,
            [
                "INFO:elasticotel.distro.config:EDOT Configuration",
                "INFO:elasticotel.distro.config:ELASTIC_OTEL_ENV: elastic_otel",
                "INFO:elasticotel.distro.config:OTEL_ENV: otel",
            ],
        )

    def test_to_dict(self):
        config = Config()
        self.assertEqual(
            config.to_dict(),
            {
                "logging_level": "warn",
                "sampling_rate": "1.0",
                "deactivate_instrumentations": "",
                "use_path_as_entry_span_name": "false",
                "entry_span_name_groups": "",
            },
        )

    @mock.patch.object(logging, "getLogger")
    def test_update_loggers(self, get_logger_mock):
        config = Config()

        config.update_loggers(logging.WARNING)

        get_logger_mock.assert_has_calls(
            [
                mock.call("opentelemetry"),
                mock.call("elasticotel"),
                mock.call().setLevel(logging.WARNING),
                mock.call().setLevel(logging.WARNING),
            ]
        )


class TestEDOTOpAMPCallbacks(TestCase):
    def tearDown(self):
        for _logger in Config._get_loggers():
            for handler in _logger.handlers:
                _logger.removeHandler(handler)
            _logger.propagate = True

    @mock.patch.object(logging, "getLogger")
    def test_does_nothing_without_remote_config(self, get_logger_mock):
        message = opamp_pb2.ServerToAgent()
        agent = mock.Mock()
        client = mock.Mock()

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        get_logger_mock.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    def test_ignores_non_elastic_filename(self, get_config_mock):
        config = Config()
        config.update_loggers = mock.Mock()
        get_config_mock.return_value = config
        agent = mock.Mock()
        client = mock.Mock()
        agent_config = opamp_pb2.AgentConfigMap()
        agent_config.config_map["non-elastic"].body = json.dumps({"logging_level": "trace"}).encode()
        agent_config.config_map["non-elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=agent_config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        config.update_loggers.assert_not_called()

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("elasticotel.distro.config.logger")
    def test_fails_if_cannot_decode_elastic_config_json(self, logger_mock, get_config_mock):
        get_config_mock.return_value = Config()
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = b"{"
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        error_message = "Failed to decode elastic with content type application/json: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"
        logger_mock.error.assert_called_once_with(error_message)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_FAILED, error_message=error_message
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("elasticotel.distro.config.logger")
    def test_fails_if_elastic_config_is_not_json(self, logger_mock, get_config_mock):
        get_config_mock.return_value = Config()
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = b"not-json"
        config.config_map["elastic"].content_type = "not/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        error_message = "Cannot parse elastic with content type not/json"
        logger_mock.error.assert_called_once_with(error_message)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_FAILED, error_message=error_message
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    def test_sets_matching_logging_level(self, get_config_mock):
        config = Config()
        config.update_loggers = mock.Mock()
        get_config_mock.return_value = config
        agent = mock.Mock()
        client = mock.Mock()
        agent_config = opamp_pb2.AgentConfigMap()
        agent_config.config_map["elastic"].body = json.dumps({"logging_level": "trace"}).encode()
        agent_config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=agent_config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        config.update_loggers.assert_called_once_with(5)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "trace",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    def test_sets_logging_to_default_info_without_logging_level_entry_in_config(self, get_config_mock):
        config = Config()
        config.update_loggers = mock.Mock()
        get_config_mock.return_value = config
        agent = mock.Mock()
        client = mock.Mock()
        agent_config = opamp_pb2.AgentConfigMap()
        agent_config.config_map["elastic"].body = json.dumps({}).encode()
        agent_config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=agent_config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        config.update_loggers.assert_called_once_with(logging.WARNING)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch.object(logging, "getLogger")
    def test_warns_if_logging_level_does_not_match_our_map(self, get_logger_mock, get_config_mock):
        get_config_mock.return_value = Config()
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"logging_level": "unexpected"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        with self.assertLogs(config_logger, logging.ERROR) as cm:
            callbacks.on_message(agent, client, message)
        self.assertEqual(cm.output, ["ERROR:elasticotel.distro.config:Logging level not handled: unexpected"])

        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_sets_matching_sampling_rate(self, get_tracer_provider_mock, get_config_mock):
        get_config_mock.return_value = Config()
        sampler = DefaultSampler(1.0)
        get_tracer_provider_mock.return_value.sampler = sampler
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"sampling_rate": "0.5"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        self.assertIn(
            "ComposableParentThreshold{root=ComposableTraceIDRatioBased{threshold=8, ratio=0.5}}",
            sampler.get_description(),
        )

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "0.5",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_sets_sampling_rate_to_default_info_without_sampling_rate_entry_in_config(
        self, get_tracer_provider_mock, get_config_mock
    ):
        get_config_mock.return_value = Config()
        sampler = sampling.ParentBasedTraceIdRatio(rate=1.0)
        get_tracer_provider_mock.return_value.sampler = sampler
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        self.assertEqual(sampler._root.rate, 1.0)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_warns_if_sampling_rate_value_is_invalid(self, get_tracer_provider_mock, get_config_mock):
        get_config_mock.return_value = Config()
        sampler = sampling.ParentBasedTraceIdRatio(rate=1.0)
        get_tracer_provider_mock.return_value.sampler = sampler
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"sampling_rate": "unexpected"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        with self.assertLogs(config_logger, logging.ERROR) as cm:
            callbacks.on_message(agent, client, message)
        self.assertEqual(
            cm.output, ["ERROR:elasticotel.distro.config:Invalid `sampling_rate` from config `unexpected`"]
        )

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234",
            status=opamp_pb2.RemoteConfigStatuses_FAILED,
            error_message="Invalid sampling_rate unexpected",
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_warns_if_sampler_is_not_what_we_expect(self, get_tracer_provider_mock, get_config_mock):
        get_config_mock.return_value = Config()
        get_tracer_provider_mock.return_value.sampler = 5
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"sampling_rate": "1.0"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        with self.assertLogs(config_logger, logging.WARNING) as cm:
            callbacks.on_message(agent, client, message)
        self.assertEqual(
            cm.output,
            ["WARNING:elasticotel.distro.config:Sampler <class 'int'> is not supported, not applying sampling_rate."],
        )

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_ignores_tracer_provider_without_a_sampler(self, get_tracer_provider_mock, get_config_mock):
        get_config_mock.return_value = Config()
        get_tracer_provider_mock.return_value.sampler = None
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"sampling_rate": "1.0"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        with self.assertLogs(config_logger, logging.DEBUG) as cm:
            callbacks.on_message(agent, client, message)
        self.assertIn("DEBUG:elasticotel.distro.config:Cannot get sampler from tracer provider.", cm.output)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("elasticotel.sdk.trace.tracer_configurator._get_tracer_configurator")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_sets_deactivate_instrumentations(
        self, get_tracer_provider_mock, get_tracer_configurator_mock, get_config_mock
    ):
        get_config_mock.return_value = Config()
        rule_based_tracer_configurator = _UpdatableRuleBasedTracerConfigurator(
            rules=[], default_config=_TracerConfig(is_enabled=True)
        )
        get_tracer_configurator_mock.return_value = rule_based_tracer_configurator
        self.assertEqual(len(rule_based_tracer_configurator.rules), 0)
        get_tracer_provider_mock.return_value._set_tracer_configurator = mock.Mock()
        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"deactivate_instrumentations": "*"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "*",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()
        get_tracer_provider_mock.return_value._set_tracer_configurator.assert_called_once()
        self.assertEqual(len(rule_based_tracer_configurator.rules), 1)

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("elasticotel.sdk.trace.tracer_configurator._get_tracer_configurator")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_sets_deactivate_instrumentations_with_same_rules(
        self, get_tracer_provider_mock, get_tracer_configurator_mock, get_config_mock
    ):
        config = Config()
        config.deactivate_instrumentations.update(value="*")
        get_config_mock.return_value = config
        tracer_off_config = _TracerConfig(is_enabled=False)
        rule_based_tracer_configurator = _UpdatableRuleBasedTracerConfigurator(
            rules=[(_scope_name_matches_glob("*"), tracer_off_config)],
            default_config=_TracerConfig(is_enabled=True),
        )
        get_tracer_configurator_mock.return_value = rule_based_tracer_configurator

        self.assertEqual(len(rule_based_tracer_configurator.rules), 1)

        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"deactivate_instrumentations": "*"}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "*",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()
        get_tracer_provider_mock.return_value._set_tracer_configurator.assert_not_called()
        self.assertEqual(len(rule_based_tracer_configurator.rules), 1)

    @mock.patch("elasticotel.distro.config._get_config")
    @mock.patch("elasticotel.sdk.trace.tracer_configurator._get_tracer_configurator")
    @mock.patch("opentelemetry.trace.get_tracer_provider")
    def test_sets_deactivate_instrumentations_handles_unexpected_tracer_provider(
        self, get_tracer_provider_mock, get_tracer_configurator_mock, get_config_mock
    ):
        config = Config()
        get_config_mock.return_value = config
        get_tracer_provider_mock.return_value = None

        agent = mock.Mock()
        client = mock.Mock()
        config = opamp_pb2.AgentConfigMap()
        config.config_map["elastic"].body = json.dumps({"deactivate_instrumentations": ""}).encode()
        config.config_map["elastic"].content_type = "application/json"
        remote_config = opamp_pb2.AgentRemoteConfig(config=config, config_hash=b"1234")
        message = opamp_pb2.ServerToAgent(remote_config=remote_config)

        callbacks = EDOTOpAMPCallbacks()
        callbacks.on_message(agent, client, message)

        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            {
                "elastic": {
                    "logging_level": "warn",
                    "sampling_rate": "1.0",
                    "deactivate_instrumentations": "",
                    "use_path_as_entry_span_name": "false",
                    "entry_span_name_groups": "",
                }
            },
            content_type="application/json",
        )
        client.build_remote_config_status_response_message.assert_called_once_with(client.update_remote_config_status())
        agent.send.assert_called_once_with(payload=mock.ANY)
        client.build_full_state_message.assert_not_called()
        get_tracer_configurator_mock.assert_not_called()


class TestSpanNameConfig(TestCase):
    def setUp(self):
        self.addCleanup(span_name_settings.set_use_path_as_entry_span_name, False)
        self.addCleanup(span_name_settings.set_entry_span_name_groups, None, "test")

    def tearDown(self):
        for _logger in Config._get_loggers():
            for handler in _logger.handlers:
                _logger.removeHandler(handler)
            _logger.propagate = True

    @staticmethod
    def span_name_config():
        config = span_name_settings._get()
        return config.use_path, list(config.groups)

    @staticmethod
    def on_message(remote_config: dict, config: Config):
        agent = mock.Mock()
        client = mock.Mock()
        config_map = opamp_pb2.AgentConfigMap()
        config_map.config_map["elastic"].body = json.dumps(remote_config).encode()
        config_map.config_map["elastic"].content_type = "application/json"
        message = opamp_pb2.ServerToAgent(
            remote_config=opamp_pb2.AgentRemoteConfig(config=config_map, config_hash=b"1234")
        )
        with mock.patch("elasticotel.distro.config._get_config", return_value=config):
            EDOTOpAMPCallbacks().on_message(agent, client, message)
        return client

    @staticmethod
    def effective_config(use_path_as_entry_span_name: str, entry_span_name_groups: str):
        return {
            "elastic": {
                "logging_level": "warn",
                "sampling_rate": "1.0",
                "deactivate_instrumentations": "",
                "use_path_as_entry_span_name": use_path_as_entry_span_name,
                "entry_span_name_groups": entry_span_name_groups,
            }
        }

    @mock.patch.dict(os.environ, {}, clear=True)
    def test_defaults(self):
        config = Config()

        self.assertEqual(config.use_path_as_entry_span_name.value, "false")
        self.assertEqual(config.entry_span_name_groups.value, "")
        self.assertEqual(self.span_name_config(), (False, []))

    @mock.patch.dict(
        os.environ,
        {
            ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME: "TRUE",
            ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*, GET /orders/?",
        },
        clear=True,
    )
    def test_from_environment_variables(self):
        config = Config()

        self.assertEqual(config.use_path_as_entry_span_name.value, "true")
        self.assertEqual(config.entry_span_name_groups.value, "GET /users/*, GET /orders/?")
        self.assertEqual(self.span_name_config(), (True, ["GET /users/*", "GET /orders/?"]))

    @mock.patch.dict(os.environ, {ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME: "yes"}, clear=True)
    def test_invalid_use_path_as_entry_span_name_environment_variable(self):
        with self.assertLogs(config_logger, logging.WARNING) as cm:
            config = Config()

        self.assertEqual(
            cm.output,
            [
                (
                    "WARNING:elasticotel.distro.config:Invalid value for "
                    "ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME: yes, using false"
                )
            ],
        )
        self.assertEqual(config.use_path_as_entry_span_name.value, "false")
        self.assertEqual(self.span_name_config(), (False, []))

    @mock.patch.dict(os.environ, {}, clear=True)
    def test_central_config_sets_values_without_local_values(self):
        config = Config()

        client = self.on_message(
            {"use_path_as_entry_span_name": "true", "entry_span_name_groups": "GET /users/*"}, config
        )

        self.assertEqual(self.span_name_config(), (True, ["GET /users/*"]))
        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        client.update_effective_config.assert_called_once_with(
            self.effective_config("true", "GET /users/*"), content_type="application/json"
        )

    @mock.patch.dict(os.environ, {ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*, GET /orders/*"}, clear=True)
    def test_central_config_replaces_local_entry_span_name_groups(self):
        config = Config()

        client = self.on_message({"entry_span_name_groups": "GET /carts/*"}, config)

        self.assertEqual(self.span_name_config(), (False, ["GET /carts/*"]))
        client.update_effective_config.assert_called_once_with(
            self.effective_config("false", "GET /carts/*"), content_type="application/json"
        )

    @mock.patch.dict(os.environ, {ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*"}, clear=True)
    def test_central_config_empty_list_turns_off_entry_span_name_groups(self):
        config = Config()

        client = self.on_message({"entry_span_name_groups": ","}, config)

        self.assertEqual(self.span_name_config(), (False, []))
        client.update_effective_config.assert_called_once_with(
            self.effective_config("false", ","), content_type="application/json"
        )

    @mock.patch.dict(os.environ, {ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: ","}, clear=True)
    def test_local_empty_list_turns_off_entry_span_name_groups(self):
        Config()

        self.assertEqual(self.span_name_config(), (False, []))

    @mock.patch.dict(
        os.environ,
        {ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME: "true", ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*"},
        clear=True,
    )
    def test_central_config_removed_values(self):
        config = Config()
        self.on_message({"use_path_as_entry_span_name": "true", "entry_span_name_groups": "GET /carts/*"}, config)
        self.assertEqual(self.span_name_config(), (True, ["GET /carts/*"]))

        client = self.on_message({}, config)

        # use_path_as_entry_span_name resets to its default, entry_span_name_groups restores the local value
        self.assertEqual(self.span_name_config(), (False, ["GET /users/*"]))
        self.assertEqual(config.use_path_as_entry_span_name.value, "false")
        self.assertEqual(config.entry_span_name_groups.value, "GET /users/*")
        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )

    @mock.patch.dict(os.environ, {ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*"}, clear=True)
    def test_central_config_blank_entry_span_name_groups_restores_local_value(self):
        config = Config()
        self.on_message({"entry_span_name_groups": "GET /carts/*"}, config)

        self.on_message({"entry_span_name_groups": " "}, config)

        self.assertEqual(self.span_name_config(), (False, ["GET /users/*"]))
        self.assertEqual(config.entry_span_name_groups.value, "GET /users/*")

    @mock.patch.dict(os.environ, {}, clear=True)
    def test_central_config_removed_entry_span_name_groups_without_local_value(self):
        config = Config()
        self.on_message({"entry_span_name_groups": "GET /carts/*"}, config)

        self.on_message({}, config)

        self.assertEqual(self.span_name_config(), (False, []))
        self.assertEqual(config.entry_span_name_groups.value, "")

    @mock.patch.dict(
        os.environ,
        {ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME: "true", ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS: "GET /users/*"},
        clear=True,
    )
    def test_central_config_invalid_values_keep_current_values(self):
        config = Config()

        with self.assertLogs(config_logger, logging.ERROR) as cm:
            client = self.on_message({"use_path_as_entry_span_name": "bogus", "entry_span_name_groups": 42}, config)

        self.assertEqual(
            cm.output,
            [
                "ERROR:elasticotel.distro.config:Invalid `use_path_as_entry_span_name` from config `bogus`",
                "ERROR:elasticotel.distro.config:Invalid `entry_span_name_groups` from config `42`",
            ],
        )
        self.assertEqual(self.span_name_config(), (True, ["GET /users/*"]))
        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"1234",
            status=opamp_pb2.RemoteConfigStatuses_FAILED,
            error_message="Invalid use_path_as_entry_span_name bogus\nInvalid entry_span_name_groups 42",
        )
        client.update_effective_config.assert_called_once_with(
            self.effective_config("true", "GET /users/*"), content_type="application/json"
        )
