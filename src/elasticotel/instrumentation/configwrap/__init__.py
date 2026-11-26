# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Configuration-driven instrumentation."""

from __future__ import annotations

import sys
from collections.abc import Collection, Mapping, Sequence
from logging import getLogger
from threading import Lock
from types import CodeType, FrameType
from typing import Any, TypeGuard, cast

from opentelemetry import trace
from opentelemetry.instrumentation.instrumentor import BaseInstrumentor
from opentelemetry.instrumentation.utils import is_instrumentation_enabled
from opentelemetry.util.types import AnyValue, Attributes

from elasticotel.distro.version import __version__
from elasticotel.instrumentation.configwrap._config import Target, load_targets

_LOGGER = getLogger(__name__)
_TOOL_IDS = (3, 4)
_ARGUMENT_PREFIX = "configwrap.argument."
_RETURN_VALUE = "configwrap.return_value"
_MISSING = object()


def _is_attribute_value(value: object, ancestors: set[int] | None = None) -> TypeGuard[AnyValue]:
    if value is None or isinstance(value, (str, bool, int, float, bytes)):
        return True
    object_id = id(value)
    if not isinstance(value, (Sequence, Mapping)):
        return False

    if ancestors is None:
        ancestors = set()
    if object_id in ancestors:
        return False
    ancestors.add(object_id)
    try:
        if isinstance(value, Mapping):
            return all(
                isinstance(key, str) and _is_attribute_value(item, ancestors)
                for key, item in cast(Mapping[object, object], value).items()
            )
        return all(_is_attribute_value(item, ancestors) for item in cast(Sequence[object], value))
    except Exception:  # noqa: BLE001 - user-defined containers can raise during iteration
        return False
    finally:
        ancestors.remove(object_id)


class ConfigWrapInstrumentor(BaseInstrumentor):
    """Instrumentor for configuration-driven function wrapping."""

    _lock: Lock = Lock()
    _targets: dict[int, Target]
    _spans: dict[FrameType, trace.Span]
    _tool_id: int | None = None
    _tracer: trace.Tracer

    def instrumentation_dependencies(self) -> Collection[str]:
        return ()

    def _instrument(
        self,
        *,
        targets: Mapping[str, object] | None = None,
        tracer_provider: trace.TracerProvider | None = None,
        **kwargs: Any,
    ) -> None:
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None:
            _LOGGER.debug("ConfigWrap requires Python 3.12 or newer")
            return
        configured = load_targets(targets)
        if not configured:
            return

        self._tracer = trace.get_tracer(__name__, __version__, tracer_provider)
        for tool_id in _TOOL_IDS:
            try:
                monitoring.use_tool_id(tool_id, "opentelemetry-configwrap")
            except ValueError:
                continue
            self._tool_id = tool_id
            break
        else:
            _LOGGER.warning("No sys.monitoring tool ID available for ConfigWrap")
            return

        self._targets = configured
        self._spans = {}
        events = monitoring.events
        try:
            monitoring.register_callback(tool_id, events.PY_START, self._on_start)
            monitoring.register_callback(tool_id, events.PY_RETURN, self._on_return)
            monitoring.register_callback(tool_id, events.PY_UNWIND, self._on_unwind)
            # PY_UNWIND cannot be enabled per code object on Python 3.12–3.14.
            monitoring.set_events(tool_id, events.PY_UNWIND)
            for target in configured.values():
                monitoring.set_local_events(tool_id, target.code, events.PY_START | events.PY_RETURN)
        except Exception:  # noqa: BLE001
            self._uninstrument()
            _LOGGER.warning("Could not enable ConfigWrap monitoring")

    def _uninstrument(self, **kwargs: Any) -> None:
        tool_id = self._tool_id
        monitoring = getattr(sys, "monitoring", None)
        if tool_id is None or monitoring is None:
            return
        with self._lock:
            targets, self._targets = self._targets, {}
            spans, self._spans = self._spans, {}

        events = monitoring.events
        for target in targets.values():
            monitoring.set_local_events(tool_id, target.code, events.NO_EVENTS)
        monitoring.set_events(tool_id, events.NO_EVENTS)
        for event in (events.PY_START, events.PY_RETURN, events.PY_UNWIND):
            monitoring.register_callback(tool_id, event, None)
        monitoring.free_tool_id(tool_id)
        self._tool_id = None
        for span in spans.values():
            try:
                span.end()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("ConfigWrap failed to end a span")

    # Monitoring callbacks run in application frames and must contain SDK failures.
    def _on_start(self, code: CodeType, _offset: int) -> None:
        with self._lock:
            target = self._targets.get(id(code))
        try:
            if target is None or not is_instrumentation_enabled():
                return
            frame = sys._getframe(1)
            if frame.f_code is not code:
                return
            attributes: Attributes = None
            if target.arguments:
                local_values = frame.f_locals
                attributes = {
                    _ARGUMENT_PREFIX + name: value
                    for name in target.arguments
                    if _is_attribute_value(value := local_values.get(name, _MISSING))
                }
            span = self._tracer.start_span(target.name, kind=trace.SpanKind.INTERNAL, attributes=attributes)
            if not span.is_recording():
                return
            with self._lock:
                if self._targets.get(id(code)) is target:
                    self._spans[frame] = span
                else:
                    target = None
            if target is None:
                span.end()
            elif attributes:
                # EDOT's default sampler omits the input attributes from its sampling result.
                span.set_attributes(attributes)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("ConfigWrap failed to start a span")

    def _on_return(self, code: CodeType, _offset: int, value: object) -> None:
        try:
            self._finish(sys._getframe(1), code, value)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("ConfigWrap failed to finish a span")

    def _on_unwind(self, code: CodeType, _offset: int, _error: BaseException) -> None:
        # PY_UNWIND fires only when an exception escapes this frame.
        if id(code) in self._targets:
            try:
                self._finish(sys._getframe(1), code)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("ConfigWrap failed to finish a span")

    def _finish(self, frame: FrameType, code: CodeType, value: object = _MISSING) -> None:
        if frame.f_code is not code:
            return
        with self._lock:
            target = self._targets.get(id(code))
            span = self._spans.pop(frame, None)
        if span is None or target is None:
            return
        try:
            if target.capture_return and _is_attribute_value(value):
                span.set_attribute(_RETURN_VALUE, value)
        finally:
            span.end()
