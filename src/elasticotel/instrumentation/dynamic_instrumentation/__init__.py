# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Configuration-driven instrumentation."""

from __future__ import annotations

import sys
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from logging import getLogger
from threading import Lock
from types import CodeType, FrameType, MappingProxyType
from typing import Any, TypeGuard, cast

from opentelemetry import trace
from opentelemetry.instrumentation.instrumentor import BaseInstrumentor
from opentelemetry.instrumentation.utils import is_instrumentation_enabled
from opentelemetry.util.types import AnyValue, Attributes

from elasticotel.distro.version import __version__
from elasticotel.instrumentation.dynamic_instrumentation._config import Target, load_targets, select_remote_targets

_LOGGER = getLogger(__name__)
_TOOL_IDS = (3, 4)
_ARGUMENT_PREFIX = "dynamic_instrumentation.argument."
_RETURN_VALUE = "dynamic_instrumentation.return_value"
_MISSING = object()

if sys.version_info >= (3, 12):
    monitoring = sys.monitoring
else:
    monitoring = None


@dataclass(frozen=True)
class _Invocation:
    span: trace.Span
    target: Target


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


class DynamicInstrumentationInstrumentor(BaseInstrumentor):
    """Instrumentor for configuration-driven function wrapping."""

    _lock: Lock = Lock()
    _local_targets: Mapping[int, Target] = MappingProxyType({})
    _targets: Mapping[int, Target] = _local_targets
    _spans: dict[int, dict[FrameType, _Invocation]]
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
        if monitoring is None:
            _LOGGER.debug("Dynamic instrumentation requires Python 3.12 or newer")
            return

        configured = load_targets(targets)
        if not configured:
            return

        tracer = trace.get_tracer(__name__, __version__, tracer_provider)
        for tool_id in _TOOL_IDS:
            try:
                monitoring.use_tool_id(tool_id, "opentelemetry-dynamic-instrumentation")
            except ValueError:
                continue
            break
        else:
            _LOGGER.warning("No sys.monitoring tool ID available for dynamic instrumentation")
            return

        events = monitoring.events
        try:
            with self._lock:
                self._tracer = tracer
                self._tool_id = tool_id
                self._local_targets = self._targets = configured
                self._spans = {}
                monitoring.register_callback(tool_id, events.PY_START, self._on_start)
                monitoring.register_callback(tool_id, events.PY_RETURN, self._on_return)
                monitoring.register_callback(tool_id, events.PY_UNWIND, self._on_unwind)
                # PY_UNWIND cannot be enabled per code object on Python 3.12–3.14.
                monitoring.set_events(tool_id, events.PY_UNWIND)
                for target in configured.values():
                    monitoring.set_local_events(tool_id, target.code, events.PY_START | events.PY_RETURN)
        except Exception:  # noqa: BLE001
            self._uninstrument()
            _LOGGER.warning("Could not enable dynamic instrumentation monitoring")

    def update_targets(self, configured: object = None) -> dict[str, dict[str, list[str]]]:
        """Apply remote targets, or restore the local targets when omitted."""
        with self._lock:
            selected = (
                self._local_targets if configured is None else select_remote_targets(self._local_targets, configured)
            )
            changed = self._targets.keys() ^ selected.keys()
            if changed:
                self._update_monitoring_masks(selected, changed)
            self._targets = selected
            return {
                target.name: {"events": sorted(target.events), "capture_args": list(target.arguments)}
                for target in selected.values()
            }

    def _update_monitoring_masks(self, selected: Mapping[int, Target], changed: set[int]) -> None:
        tool_id = self._tool_id
        if tool_id is None or monitoring is None:
            raise RuntimeError("Dynamic instrumentation monitoring is unavailable")

        events = monitoring.events
        both = events.PY_START | events.PY_RETURN
        rollback: list[tuple[CodeType, int]] = []
        try:
            for code_id in changed:
                code = self._local_targets[code_id].code
                pending_mask = events.PY_RETURN if code_id in self._spans else events.NO_EVENTS
                old_mask = both if code_id in self._targets else pending_mask
                new_mask = both if code_id in selected else pending_mask
                rollback.append((code, old_mask))
                monitoring.set_local_events(tool_id, code, new_mask)
        except Exception as exc:
            for code, mask in reversed(rollback):
                try:
                    monitoring.set_local_events(tool_id, code, mask)
                except Exception:  # noqa: BLE001
                    _LOGGER.warning("Could not restore a dynamic instrumentation monitoring mask")
            raise RuntimeError("Could not update dynamic instrumentation monitoring") from exc

    def _uninstrument(self, **kwargs: Any) -> None:
        with self._lock:
            tool_id = self._tool_id
            if tool_id is None or monitoring is None:
                return
            self._tool_id = None
            targets, self._local_targets = self._local_targets, {}
            self._targets = {}
            spans, self._spans = self._spans, {}

        events = monitoring.events
        for target in targets.values():
            monitoring.set_local_events(tool_id, target.code, events.NO_EVENTS)
        monitoring.set_events(tool_id, events.NO_EVENTS)
        for event in (events.PY_START, events.PY_RETURN, events.PY_UNWIND):
            monitoring.register_callback(tool_id, event, None)
        monitoring.free_tool_id(tool_id)
        for invocations in spans.values():
            for invocation in invocations.values():
                try:
                    invocation.span.end()
                except Exception:  # noqa: BLE001
                    _LOGGER.debug("Dynamic instrumentation failed to end a span")

    # Monitoring callbacks run in application frames and must contain SDK failures.
    def _on_start(self, code: CodeType, _offset: int) -> None:
        code_id = id(code)
        with self._lock:
            target = self._targets.get(code_id)
            if target is None:
                return
            spans = self._spans
            tracer = self._tracer
        try:
            if not is_instrumentation_enabled():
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
            span = tracer.start_span(target.name, kind=trace.SpanKind.INTERNAL, attributes=attributes)
            if not span.is_recording():
                return
            if self._track_invocation(code_id, frame, spans, _Invocation(span, target)) and attributes:
                # EDOT's default sampler omits the input attributes from its sampling result.
                span.set_attributes(attributes)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Dynamic instrumentation failed to start a span")

    def _track_invocation(
        self,
        code_id: int,
        frame: FrameType,
        spans: dict[int, dict[FrameType, _Invocation]],
        invocation: _Invocation,
    ) -> bool:
        tracked = False
        try:
            with self._lock:
                if self._spans is not spans:
                    return False
                if code_id not in self._targets and code_id not in spans:
                    # A remote update removed this target while start_span was running.
                    if monitoring is None:
                        return False
                    monitoring.set_local_events(self._tool_id, frame.f_code, monitoring.events.PY_RETURN)
                spans.setdefault(code_id, {})[frame] = invocation
                tracked = True
                return True
        finally:
            if not tracked:
                invocation.span.end()

    def _on_return(self, code: CodeType, _offset: int, value: object) -> None:
        try:
            self._finish(sys._getframe(1), code, value)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Dynamic instrumentation failed to finish a span")

    def _on_unwind(self, code: CodeType, _offset: int, _error: BaseException) -> None:
        # PY_UNWIND fires only when an exception escapes this frame.
        if id(code) in self._spans:
            try:
                self._finish(sys._getframe(1), code)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Dynamic instrumentation failed to finish a span")

    def _finish(self, frame: FrameType, code: CodeType, value: object = _MISSING) -> None:
        if monitoring is None:
            _LOGGER.debug("_finish got called but monitoring is None")
            return
        if frame.f_code is not code:
            return
        code_id = id(code)
        with self._lock:
            invocations = self._spans.get(code_id)
            if invocations is None or (invocation := invocations.pop(frame, None)) is None:
                return
            if not invocations:
                del self._spans[code_id]
                if code_id not in self._targets:
                    try:
                        monitoring.set_local_events(self._tool_id, code, monitoring.events.NO_EVENTS)
                    except Exception:  # noqa: BLE001
                        _LOGGER.debug("Could not clear the dynamic instrumentation return event")
        try:
            if invocation.target.capture_return and _is_attribute_value(value):
                invocation.span.set_attribute(_RETURN_VALUE, value)
        finally:
            invocation.span.end()
