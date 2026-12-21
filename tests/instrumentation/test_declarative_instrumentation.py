# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Callable
from functools import wraps
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import Mock, patch

from opentelemetry import trace
from opentelemetry._opamp.proto import opamp_pb2
from opentelemetry.instrumentation.utils import suppress_instrumentation
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

from elasticotel.distro.config import Config, EDOTOpAMPCallbacks
from elasticotel.instrumentation.declarative_instrumentation import (
    DeclarativeInstrumentationInstrumentor,
    TargetUpdateError,
)
from elasticotel.sdk.sampler import DefaultSampler


class Service:
    def echo(self, value: str) -> str:
        return value

    @staticmethod
    def calculate(value: int, *, factor: float = 2.5, secret: str = "") -> float:
        return value * factor

    @classmethod
    def enabled(cls, flag: bool) -> bool:
        return flag


class RaisingDescriptor:
    def __get__(self, instance: object, owner: type | None = None) -> object:
        raise AssertionError("Method discovery must not invoke descriptors")


class BaseService:
    def dispatch(self, value: str) -> str:
        return value

    @classmethod
    def describe(cls, value: str) -> str:
        return value

    def delegate(*args: object) -> object:
        return args[1]

    @staticmethod
    def foo_inherited(flag: bool) -> bool:
        return flag


class SiblingService(BaseService):
    pass


class WildcardService(BaseService):
    foo_descriptor = RaisingDescriptor()

    def foo(self, value: int, /, *, label: str = "ready") -> int:
        return value

    @classmethod
    def foo2(cls, count: int) -> int:
        return count

    def unrelated(self) -> None:
        pass


def decorated(fn: Callable[[str], str]) -> Callable[[str], str]:
    @wraps(fn)
    def wrapper(value: str) -> str:
        return fn(value)

    return wrapper


@decorated
def checkout(value: str) -> str:
    return value.upper()


@decorated
def login(value: str) -> str:
    return value


def make_handler(prefix: str) -> Callable[[str], str]:
    def handler(value: str) -> str:
        return prefix + value

    return handler


first_handler = make_handler("first")
second_handler = make_handler("second")


def identity(value: object) -> object:
    return value


def fail(error: Exception) -> None:
    raise error


async def wait_for_release(value: str, release: asyncio.Event) -> str:
    await release.wait()
    return value


def make_provider() -> tuple[TracerProvider, InMemorySpanExporter]:
    provider = TracerProvider(sampler=DefaultSampler("1.0"))
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


class TestDeclarativeInstrumentationInstrumentor(TestCase):
    def test_instrumentation_lifecycle(self) -> None:
        instrumentor = DeclarativeInstrumentationInstrumentor()
        instrumentor.instrument()
        try:
            self.assertTrue(instrumentor.is_instrumented_by_opentelemetry)
        finally:
            instrumentor.uninstrument()
        self.assertFalse(instrumentor.is_instrumented_by_opentelemetry)


@skipUnless(hasattr(sys, "monitoring"), "Requires sys.monitoring")
class TestDeclarativeInstrumentationSpans(TestCase):
    def setUp(self) -> None:
        self.provider, self.exporter = make_provider()
        self.instrumentor = DeclarativeInstrumentationInstrumentor()
        self.addCleanup(self.provider.shutdown)

    def instrument(self, targets: dict[str, object] | None = None) -> None:
        self.instrumentor.instrument(targets=targets, tracer_provider=self.provider)
        self.addCleanup(self.instrumentor.uninstrument)

    def test_suppression_skips_span_creation_until_context_exits(self) -> None:
        reference = f"{__name__}:Service.echo"
        self.instrument({reference: {"events": ["CALL", "RETURN"], "capture_args": ["value"]}})
        service = Service()
        with suppress_instrumentation():
            self.assertEqual(service.echo("private"), "private")
        self.assertEqual(self.exporter.get_finished_spans(), ())

        self.assertEqual(service.echo("public"), "public")
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.name, reference)
        self.assertEqual(
            span.attributes,
            {
                "declarative_instrumentation.argument.value": "public",
                "declarative_instrumentation.return_value": "public",
            },
        )

    def test_shared_decorator_only_traces_the_selected_function(self) -> None:
        reference = f"{__name__}:checkout"
        self.instrument({reference: {"events": ["CALL", "RETURN"], "capture_args": ["value"]}})
        self.assertEqual(login("private"), "private")
        self.assertEqual(checkout("order"), "ORDER")

        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.name, reference)
        self.assertEqual(
            span.attributes,
            {
                "declarative_instrumentation.argument.value": "order",
                "declarative_instrumentation.return_value": "ORDER",
            },
        )

    def test_skips_factory_functions_with_shared_code(self) -> None:
        reference = f"{__name__}:first_handler"
        with self.assertLogs("elasticotel.instrumentation.declarative_instrumentation", "WARNING") as logs:
            self.instrument(
                {
                    reference: {"events": ["CALL"], "capture_args": ["value"]},
                    f"{__name__}:identity": {"events": ["CALL"]},
                }
            )
        self.assertIn(reference, logs.output[0])
        first_handler("one")
        second_handler("private")
        identity("ok")
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.name, f"{__name__}:identity")

    def test_entry_and_return_update_one_internal_span(self) -> None:
        reference = f"{__name__}:Service.calculate"
        self.instrument(
            {
                reference: {
                    "events": ["CALL", "RETURN"],
                    "capture_args": ["value", "factor"],
                }
            }
        )
        tracer = self.provider.get_tracer(__name__)
        with tracer.start_as_current_span("parent") as parent:
            self.assertEqual(Service.calculate(4, secret="hidden"), 10.0)

        child, _ = self.exporter.get_finished_spans()
        self.assertEqual(child.name, reference)
        self.assertIs(child.kind, trace.SpanKind.INTERNAL)
        self.assertEqual(child.parent, parent.get_span_context())
        expected = {
            "declarative_instrumentation.argument.value": 4,
            "declarative_instrumentation.argument.factor": 2.5,
            "declarative_instrumentation.return_value": 10.0,
        }
        self.assertEqual(child.attributes, expected)
        self.assertEqual(
            {key: type(value) for key, value in (child.attributes or {}).items()},
            {key: type(value) for key, value in expected.items()},
        )

    def test_missing_and_empty_events_disable_targets(self) -> None:
        reference = f"{__name__}:identity"
        with self.assertNoLogs("elasticotel.instrumentation.declarative_instrumentation", "WARNING"):
            self.instrument(
                {
                    reference: {"capture_args": ["value"]},
                    f"{__name__}:Service.echo": {"events": [], "capture_args": ["*"]},
                }
            )
        identity("private")
        Service().echo("private")
        self.assertEqual(self.exporter.get_finished_spans(), ())

    def test_remote_missing_and_empty_events_disable_only_that_target(self) -> None:
        reference = f"{__name__}:identity"
        other = f"{__name__}:Service.echo"
        enabled = {"events": ["CALL"]}
        self.instrument({reference: enabled, other: enabled})
        for settings in ({}, {"events": [], "capture_args": ["unknown"]}):
            with self.subTest(settings=settings):
                selected = self.instrumentor.update_targets({reference: settings, other: enabled})
                self.assertEqual(set(selected), {other})
                identity("private")
                Service().echo("public")
                self.instrumentor.update_targets()
        self.assertEqual([span.name for span in self.exporter.get_finished_spans()], [other, other])

    def test_return_only_ignores_argument_selection(self) -> None:
        reference = f"{__name__}:identity"
        self.instrument({reference: {"events": ["RETURN"], "capture_args": ["unknown"]}})
        identity("local")
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes, {"declarative_instrumentation.return_value": "local"})

        for arguments in (["value"], ["*"], ["unknown"], ["*", "value"]):
            with self.subTest(arguments=arguments):
                self.exporter.clear()
                effective = self.instrumentor.update_targets(
                    {reference: {"events": ["RETURN"], "capture_args": arguments}}
                )
                self.assertEqual(effective, {reference: {"events": ["RETURN"], "capture_args": []}})
                identity("remote")
                (span,) = self.exporter.get_finished_spans()
                self.assertEqual(span.attributes, {"declarative_instrumentation.return_value": "remote"})

    def test_return_only_and_unsupported_values(self) -> None:
        self.instrument({f"{__name__}:identity": {"events": ["RETURN"]}})
        value: list[object] = []
        value.append(value)
        self.assertIs(identity(value), value)
        self.assertEqual(identity(1 << 63), 1 << 63)
        self.assertEqual(identity("result"), "result")
        first, second, third = self.exporter.get_finished_spans()
        self.assertEqual(first.attributes, {})
        self.assertEqual(second.attributes, {})
        self.assertEqual(third.attributes, {"declarative_instrumentation.return_value": "result"})

    def test_integer_bounds_on_entry_and_return(self) -> None:
        self.instrument({f"{__name__}:identity": {"events": ["CALL", "RETURN"], "capture_args": ["value"]}})
        minimum, maximum = -(1 << 63), (1 << 63) - 1
        for value in (minimum, maximum):
            with self.subTest(value=value):
                self.exporter.clear()
                self.assertIs(identity(value), value)
                (span,) = self.exporter.get_finished_spans()
                self.assertEqual(
                    span.attributes,
                    {
                        "declarative_instrumentation.argument.value": value,
                        "declarative_instrumentation.return_value": value,
                    },
                )

        for invalid in (minimum - 1, maximum + 1, [0, minimum - 1], {"nested": [maximum + 1]}):
            with self.subTest(value=invalid):
                self.exporter.clear()
                self.assertIs(identity(invalid), invalid)
                (span,) = self.exporter.get_finished_spans()
                self.assertEqual(span.attributes, {})

    def test_sequence_is_exported_on_entry_and_return(self) -> None:
        self.instrument(
            {
                f"{__name__}:identity": {
                    "events": ["CALL", "RETURN"],
                    "capture_args": ["value"],
                }
            }
        )
        value = [1, 2]
        self.assertIs(identity(value), value)
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(
            span.attributes,
            {
                "declarative_instrumentation.argument.value": (1, 2),
                "declarative_instrumentation.return_value": (1, 2),
            },
        )

    def test_nested_any_value_is_passed_to_the_sdk(self) -> None:
        reference = f"{__name__}:identity"
        with patch.object(self.provider, "get_tracer") as get_tracer:
            self.instrument(
                {
                    reference: {
                        "events": ["CALL", "RETURN"],
                        "capture_args": ["value"],
                    }
                }
            )
            value = [1, {"nested": (b"bytes", None, True)}]
            self.assertIs(identity(value), value)

        tracer = get_tracer.return_value
        tracer.start_span.assert_called_once_with(
            reference,
            kind=trace.SpanKind.INTERNAL,
            attributes={"declarative_instrumentation.argument.value": value},
        )
        span = tracer.start_span.return_value
        span.set_attribute.assert_called_once_with("declarative_instrumentation.return_value", value)
        span.end.assert_called_once_with()

    def test_instance_method_with_start_only(self) -> None:
        self.instrument({f"{__name__}:Service.echo": {"events": ["CALL"], "capture_args": ["value"]}})
        self.assertEqual(Service().echo("hello"), "hello")
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes, {"declarative_instrumentation.argument.value": "hello"})

    def test_inherited_pattern_filters_instance_and_class_receivers(self) -> None:
        owner = f"{__name__}:WildcardService"
        self.instrument({f"{owner}.d*": {"events": ["CALL", "RETURN"], "capture_args": ["value"]}})
        for service in (BaseService(), SiblingService(), WildcardService()):
            service.dispatch("item")
            service.describe("item")
            service.delegate("item")

        spans = self.exporter.get_finished_spans()
        self.assertEqual(
            [span.name for span in spans], [f"{owner}.{name}" for name in ("dispatch", "describe", "delegate")]
        )
        for span in spans:
            self.assertEqual(span.attributes["declarative_instrumentation.return_value"], "item")

    def test_shared_method_selects_closest_owner_and_tracks_remote_changes(self) -> None:
        base, left, right = (
            f"{__name__}:{cls}.dispatch" for cls in ("BaseService", "WildcardService", "SiblingService")
        )
        self.instrument(
            {
                base: {"events": ["CALL"]},
                left: {"events": ["CALL"], "capture_args": ["value"]},
                right: {"events": ["RETURN"]},
            }
        )
        WildcardService().dispatch("left")
        SiblingService().dispatch("right")
        self.assertEqual(set(self.instrumentor.update_targets({left: {"events": ["CALL"]}})), {left})
        SiblingService().dispatch("private")
        WildcardService().dispatch("narrowed")
        self.assertEqual(set(self.instrumentor.update_targets()), {base, left, right})
        BaseService().dispatch("base")

        spans = self.exporter.get_finished_spans()
        self.assertEqual([span.name for span in spans], [left, right, left, base])
        self.assertEqual(spans[0].attributes, {"declarative_instrumentation.argument.value": "left"})
        self.assertEqual(spans[1].attributes, {"declarative_instrumentation.return_value": "right"})
        self.assertEqual(spans[2].attributes, {})

    def test_method_pattern_discovers_each_signature(self) -> None:
        reference = f"{__name__}:WildcardService"
        self.instrument({f"{reference}.foo*": {"events": ["CALL"], "capture_args": ["*"]}})
        service = WildcardService()
        self.assertEqual(service.foo(3), 3)
        self.assertEqual(service.foo2(5), 5)
        self.assertIs(service.foo_inherited(True), True)
        service.unrelated()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(
            {span.name: span.attributes for span in spans},
            {
                f"{reference}.foo": {
                    "declarative_instrumentation.argument.value": 3,
                    "declarative_instrumentation.argument.label": "ready",
                },
                f"{reference}.foo2": {"declarative_instrumentation.argument.count": 5},
                f"{reference}.foo_inherited": {"declarative_instrumentation.argument.flag": True},
            },
        )
        self.assertEqual(len(spans), 3)

    def test_method_pattern_captures_named_arguments_where_present(self) -> None:
        reference = f"{__name__}:WildcardService"
        self.instrument({f"{reference}.foo*": {"events": ["CALL"], "capture_args": ["count"]}})
        service = WildcardService()
        service.foo(3)
        service.foo2(5)

        first, second = self.exporter.get_finished_spans()
        self.assertEqual(first.attributes, {})
        self.assertEqual(second.attributes, {"declarative_instrumentation.argument.count": 5})

    def test_method_pattern_without_matches_is_logged(self) -> None:
        reference = f"{__name__}:WildcardService.missing*"
        with self.assertLogs("elasticotel.instrumentation.declarative_instrumentation", "WARNING") as logs:
            self.instrument({reference: {"events": ["CALL"]}})
        self.assertIn(reference, logs.output[0])

    def test_escaping_exception_ends_span_and_preserves_exception(self) -> None:
        self.instrument({f"{__name__}:fail": {"events": ["CALL", "RETURN"]}})
        error = ValueError("failure")
        with self.assertRaises(ValueError) as caught:
            fail(error)
        self.assertIs(caught.exception, error)
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes, {})
        self.assertIsNotNone(span.end_time)

    def test_opamp_override_reports_effective_config_and_restores_local_targets(self) -> None:
        reference = f"{__name__}:Service.calculate"
        local = {"events": ["CALL"], "capture_args": ["factor"]}
        self.instrument({reference: local})
        config = Config()
        agent = Mock()
        client = Mock()
        callbacks = EDOTOpAMPCallbacks()

        def send(settings: dict[str, object], config_hash: bytes) -> None:
            config_map = opamp_pb2.AgentConfigMap()
            config_map.config_map["elastic"].body = json.dumps(settings).encode()
            config_map.config_map["elastic"].content_type = "application/json"
            remote = opamp_pb2.AgentRemoteConfig(config=config_map, config_hash=config_hash)
            callbacks.on_message(agent, client, opamp_pb2.ServerToAgent(remote_config=remote))

        override = {"events": ["CALL", "RETURN"], "capture_args": ["value"]}
        effective = {reference: override}
        with patch("elasticotel.distro.config._get_config", return_value=config):
            send({"declarative_instrumentation": json.dumps(effective)}, b"replace")
            client.update_remote_config_status.assert_called_with(
                remote_config_hash=b"replace", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
            )
            client.update_effective_config.assert_called_with(
                {"elastic": {**config.to_dict(), "declarative_instrumentation": effective}},
                content_type="application/json",
            )

            previous = config.to_dict()
            for invalid in (None, "null", "{", [], {reference: {"events": ["unknown"]}}):
                with self.subTest(invalid=invalid):
                    send({"declarative_instrumentation": invalid}, b"invalid")
                    self.assertEqual(
                        client.update_remote_config_status.call_args.kwargs["status"],
                        opamp_pb2.RemoteConfigStatuses_FAILED,
                    )
                    self.assertEqual(config.to_dict(), previous)
            send(
                {
                    "logging_level": "debug",
                    "declarative_instrumentation": {reference: {"events": ["CALL"], "capture_args": ["missing"]}},
                },
                b"reject",
            )
            self.assertEqual(config.to_dict(), {**previous, "logging_level": "debug"})
            client.update_remote_config_status.assert_called_with(
                remote_config_hash=b"reject",
                status=opamp_pb2.RemoteConfigStatuses_FAILED,
                error_message=f"declarative_instrumentation: Could not configure declarative instrumentation target {reference!r}",
            )
            client.update_effective_config.assert_called_with(
                {"elastic": {**config.to_dict(), "declarative_instrumentation": effective}},
                content_type="application/json",
            )
            self.assertEqual(Service.calculate(4, secret="hidden"), 10.0)

            send({"logging_level": "invalid", "declarative_instrumentation": "{"}, b"both-invalid")
            client.update_remote_config_status.assert_called_with(
                remote_config_hash=b"both-invalid",
                status=opamp_pb2.RemoteConfigStatuses_FAILED,
                error_message="Logging level not handled: invalid\ndeclarative_instrumentation: Invalid JSON",
            )

            send({"declarative_instrumentation": {}}, b"disable")
            self.assertEqual(config.to_dict()["declarative_instrumentation"], {})
            self.assertEqual(Service.calculate(5), 12.5)

            send({}, b"restore")
            self.assertEqual(
                config.to_dict()["declarative_instrumentation"],
                {reference: {**local, "events": sorted(local["events"])}},
            )
            self.assertEqual(Service.calculate(6), 15.0)

        remote_span, restored_span = self.exporter.get_finished_spans()
        self.assertEqual(
            remote_span.attributes,
            {"declarative_instrumentation.argument.value": 4, "declarative_instrumentation.return_value": 10.0},
        )
        self.assertEqual(restored_span.attributes, {"declarative_instrumentation.argument.factor": 2.5})

    def test_remote_activation_before_cli_instrumentation(self) -> None:
        reference = f"{__name__}:WildcardService.foo*"
        settings = {reference: {"events": ["RETURN"]}}
        remote = opamp_pb2.AgentRemoteConfig(config_hash=b"activate")
        entry = remote.config.config_map["elastic"]
        entry.body = json.dumps({"declarative_instrumentation": settings}).encode()
        entry.content_type = "application/json"
        client = Mock()
        self.addCleanup(self.instrumentor.uninstrument)
        with (
            patch("opentelemetry.trace.get_tracer_provider", return_value=self.provider),
            patch("elasticotel.distro.config._get_config", return_value=Config()),
        ):
            EDOTOpAMPCallbacks().on_message(Mock(), client, opamp_pb2.ServerToAgent(remote_config=remote))
        client.update_remote_config_status.assert_called_once_with(
            remote_config_hash=b"activate", status=opamp_pb2.RemoteConfigStatuses_APPLIED, error_message=""
        )
        WildcardService().foo(3)
        WildcardService.foo2(4)
        self.assertEqual(self.instrumentor.update_targets(), {})
        WildcardService().foo(5)
        first, second = self.exporter.get_finished_spans()
        self.assertEqual(first.attributes, {"declarative_instrumentation.return_value": 3})
        self.assertEqual(second.attributes, {"declarative_instrumentation.return_value": 4})

    def test_remote_activation_without_local_targets_retries_after_failure(self) -> None:
        self.instrument()
        reference = f"{__name__}:identity"
        targets = {reference: {"events": ["CALL"], "capture_args": ["value"]}}
        monitoring = getattr(sys, "monitoring", None)
        with patch.object(monitoring, "set_local_events", side_effect=ValueError("test failure")):
            self.assertIsInstance(self.instrumentor.update_targets(targets), TargetUpdateError)
        self.assertIsNone(self.instrumentor._tool_id)
        self.assertEqual(self.instrumentor.update_targets(targets), targets)
        identity("enabled")
        self.assertEqual(self.instrumentor.update_targets({}), {})
        identity("disabled")
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes, {"declarative_instrumentation.argument.value": "enabled"})

    def test_remote_map_replaces_local_targets_and_rejects_partial_updates(self) -> None:
        local = f"{__name__}:Service.echo"
        remote = f"{__name__}:identity"
        self.instrument({local: {"events": ["CALL"]}})
        self.instrumentor.update_targets({remote: {"events": ["RETURN"]}})
        Service().echo("omitted")
        for invalid in ("missing", "first_handler", "WildcardService.missing*"):
            with self.subTest(invalid=invalid):
                result = self.instrumentor.update_targets(
                    {local: {"events": ["CALL"]}, f"{__name__}:{invalid}": {"events": ["CALL"]}}
                )
                self.assertIsInstance(result, TargetUpdateError)
        Service().echo("still omitted")
        identity("still enabled")
        self.instrumentor.update_targets()
        identity("removed")
        Service().echo("restored")
        self.assertEqual([span.name for span in self.exporter.get_finished_spans()], [remote, local])

    def test_remote_update_rolls_back_monitoring_masks_on_failure(self) -> None:
        self.instrument(
            {f"{__name__}:Service.echo": {"events": ["CALL"]}, f"{__name__}:identity": {"events": ["CALL"]}}
        )
        monitoring = getattr(sys, "monitoring", None)
        set_local_events = monitoring.set_local_events
        calls = 0

        def fail_second_mask(tool_id: int, code: object, events: int) -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ValueError("test failure")
            set_local_events(tool_id, code, events)

        with patch.object(monitoring, "set_local_events", side_effect=fail_second_mask):
            result = self.instrumentor.update_targets({f"{__name__}:checkout": {"events": ["CALL"]}})
        self.assertIsInstance(result, TargetUpdateError)
        checkout("omitted")
        self.assertEqual(Service().echo("hello"), "hello")
        self.assertEqual(identity(3), 3)
        self.assertEqual(len(self.exporter.get_finished_spans()), 2)

    def test_removal_during_span_creation_keeps_return_event(self) -> None:
        self.instrument({f"{__name__}:identity": {"events": ["RETURN"]}})
        processor = Mock()
        processor.on_start.side_effect = lambda *_args, **_kwargs: self.instrumentor.update_targets({})
        self.provider.add_span_processor(processor)

        self.assertEqual(identity(3), 3)
        self.assertEqual(identity(4), 4)
        (span,) = self.exporter.get_finished_spans()
        self.assertEqual(span.attributes, {"declarative_instrumentation.return_value": 3})


@skipUnless(hasattr(sys, "monitoring"), "Requires sys.monitoring")
class TestDeclarativeInstrumentationAsyncSpans(IsolatedAsyncioTestCase):
    async def test_remote_replacement_preserves_in_flight_capture_settings(self) -> None:
        provider, exporter = make_provider()
        self.addCleanup(provider.shutdown)
        instrumentor = DeclarativeInstrumentationInstrumentor()
        instrumentor.instrument(tracer_provider=provider)
        self.addCleanup(instrumentor.uninstrument)
        reference = f"{__name__}:wait_for_release"
        instrumentor.update_targets({reference: {"events": ["RETURN"]}})
        release = asyncio.Event()
        task = asyncio.create_task(wait_for_release("original", release))
        await asyncio.sleep(0)
        instrumentor.update_targets({reference: {"events": ["CALL"], "capture_args": ["value"]}})
        release.set()
        await wait_for_release("replacement", release)
        await task

        new, old = exporter.get_finished_spans()
        self.assertEqual(new.attributes, {"declarative_instrumentation.argument.value": "replacement"})
        self.assertEqual(old.attributes, {"declarative_instrumentation.return_value": "original"})

    async def test_suppression_is_local_to_the_async_task(self) -> None:
        provider, exporter = make_provider()
        self.addCleanup(provider.shutdown)
        instrumentor = DeclarativeInstrumentationInstrumentor()
        reference = f"{__name__}:wait_for_release"
        instrumentor.instrument(tracer_provider=provider, targets={reference: {"events": ["RETURN"]}})
        self.addCleanup(instrumentor.uninstrument)

        release = asyncio.Event()
        with suppress_instrumentation():
            suppressed = asyncio.create_task(wait_for_release("private", release))
        traced = asyncio.create_task(wait_for_release("public", release))
        await asyncio.sleep(0)
        release.set()
        self.assertEqual(await asyncio.gather(suppressed, traced), ["private", "public"])

        (span,) = exporter.get_finished_spans()
        self.assertEqual(span.name, reference)
        self.assertEqual(span.attributes, {"declarative_instrumentation.return_value": "public"})

    async def test_removed_target_finishes_its_suspended_span(self) -> None:
        provider, exporter = make_provider()
        self.addCleanup(provider.shutdown)
        instrumentor = DeclarativeInstrumentationInstrumentor()
        reference = f"{__name__}:wait_for_release"
        instrumentor.instrument(
            tracer_provider=provider,
            targets={reference: {"events": ["CALL", "RETURN"], "capture_args": ["value"]}},
        )
        self.addCleanup(instrumentor.uninstrument)
        release = asyncio.Event()
        task = asyncio.create_task(wait_for_release("in flight", release))
        await asyncio.sleep(0)

        self.assertEqual(instrumentor.update_targets({}), {})
        monitoring = getattr(sys, "monitoring", None)
        tool_id = instrumentor._tool_id
        code = wait_for_release.__code__
        self.assertEqual(monitoring.get_local_events(tool_id, code), monitoring.events.PY_RETURN)
        ready = asyncio.Event()
        ready.set()
        self.assertEqual(await wait_for_release("new call", ready), "new call")
        self.assertEqual(exporter.get_finished_spans(), ())
        release.set()
        self.assertEqual(await task, "in flight")

        (span,) = exporter.get_finished_spans()
        self.assertEqual(monitoring.get_local_events(tool_id, code), monitoring.events.NO_EVENTS)
        self.assertEqual(
            span.attributes,
            {
                "declarative_instrumentation.argument.value": "in flight",
                "declarative_instrumentation.return_value": "in flight",
            },
        )
        self.assertIn(reference, instrumentor.update_targets())
        self.assertEqual(await wait_for_release("restored", ready), "restored")
        self.assertEqual(len(exporter.get_finished_spans()), 2)

    async def test_concurrent_calls_keep_their_own_parent_and_return(self) -> None:
        provider, exporter = make_provider()
        self.addCleanup(provider.shutdown)
        instrumentor = DeclarativeInstrumentationInstrumentor()
        instrumentor.instrument(
            tracer_provider=provider,
            targets={
                f"{__name__}:wait_for_release": {
                    "events": ["CALL", "RETURN"],
                    "capture_args": ["value"],
                }
            },
        )
        self.addCleanup(instrumentor.uninstrument)
        tracer = provider.get_tracer(__name__)
        release = asyncio.Event()
        parents: dict[str, trace.SpanContext] = {}

        async def run(value: str) -> str:
            with tracer.start_as_current_span(value) as parent:
                parents[value] = parent.get_span_context()
                return await wait_for_release(value, release)

        tasks = [asyncio.create_task(run(value)) for value in ("first", "second")]
        await asyncio.sleep(0)
        self.assertEqual(exporter.get_finished_spans(), ())
        release.set()
        self.assertEqual(await asyncio.gather(*tasks), ["first", "second"])

        children = [span for span in exporter.get_finished_spans() if span.name.endswith(":wait_for_release")]
        self.assertEqual(len(children), 2)
        for span in children:
            attributes = span.attributes or {}
            value = attributes["declarative_instrumentation.argument.value"]
            self.assertIsInstance(value, str)
            self.assertEqual(attributes["declarative_instrumentation.return_value"], value)
            self.assertEqual(span.parent, parents[str(value)])

    async def test_cancellation_ends_span(self) -> None:
        provider, exporter = make_provider()
        self.addCleanup(provider.shutdown)
        instrumentor = DeclarativeInstrumentationInstrumentor()
        instrumentor.instrument(
            tracer_provider=provider,
            targets={f"{__name__}:wait_for_release": {"events": ["RETURN"]}},
        )
        self.addCleanup(instrumentor.uninstrument)

        task = asyncio.create_task(wait_for_release("cancelled", asyncio.Event()))
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

        (span,) = exporter.get_finished_spans()
        self.assertEqual(span.attributes, {})
        self.assertIsNotNone(span.end_time)
