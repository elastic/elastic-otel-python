# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from importlib import import_module
from inspect import CO_NESTED, CO_VARARGS, CO_VARKEYWORDS, getattr_static, unwrap
from logging import getLogger
from types import CodeType, FunctionType
from typing import cast

_LOGGER = getLogger(__name__)
_SUPPORTED_EVENTS = {"PY_START", "PY_RETURN"}


@dataclass(frozen=True)
class Target:
    name: str
    reference: str
    code: CodeType
    arguments: tuple[str, ...]
    events: frozenset[str]
    owner: type | None
    class_method: bool

    @property
    def capture_return(self) -> bool:
        return "PY_RETURN" in self.events


Targets = Mapping[int, tuple[Target, ...]]


@dataclass(frozen=True)
class _Resolved:
    name: str
    function: FunctionType
    owner: type | None
    class_method: bool


def _resolve_member(name: str, current: object, member: object) -> _Resolved | None:
    owner = current if isinstance(current, type) and type(member) is not staticmethod else None
    class_method = type(member) is classmethod
    if type(member) in (staticmethod, classmethod):
        member = getattr(member, "__func__", None)
    return _Resolved(name, member, owner, class_method) if isinstance(member, FunctionType) else None


def _resolve_functions(reference: str) -> list[_Resolved]:
    module, separator, path = reference.partition(":")
    *owners, member = path.split(".")
    wildcard = "*" in member
    if (
        not separator
        or not all(part.isidentifier() for part in [*module.split("."), *owners])
        or not member.replace("*", "_").isidentifier()
    ):
        raise ValueError("Expected a module:qualified_name target")

    current: object = import_module(module)
    for part in owners:
        current = getattr_static(current, part)
    if not wildcard:
        function = _resolve_member(reference, current, getattr_static(current, member))
        if function is not None:
            return [function]
        raise TypeError("Expected a Python function or method")

    if not owners or not isinstance(current, type):
        raise TypeError("Method patterns require a class")

    prefix = reference.rsplit(".", 1)[0]
    seen: set[str] = set()
    matches: list[_Resolved] = []
    # Walk the class dictionaries so lookup respects shadowing without invoking descriptors or __dir__.
    mro = cast(tuple[type, ...], type.__getattribute__(current, "__mro__"))
    for base in mro:
        members = cast(Mapping[str, object], type.__getattribute__(base, "__dict__"))
        for name, value in members.items():
            if name in seen or not fnmatchcase(name, member):
                continue
            seen.add(name)
            function = _resolve_member(f"{prefix}.{name}", current, value)
            if function is not None:
                matches.append(function)
    if not matches:
        raise ValueError("No Python methods match the target")
    return matches


def _string_list(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise TypeError("Expected a list of strings")
    strings: list[str] = []
    for item in cast(Sequence[object], value):
        if not isinstance(item, str):
            raise TypeError("Expected a list of strings")
        strings.append(item)
    return tuple(strings)


def _parameter_names(code: CodeType) -> tuple[str, ...]:
    count = code.co_argcount + code.co_kwonlyargcount
    count += bool(code.co_flags & CO_VARARGS)
    count += bool(code.co_flags & CO_VARKEYWORDS)
    return code.co_varnames[:count]


def _target_options(settings: object) -> tuple[frozenset[str], tuple[str, ...]]:
    if not isinstance(settings, Mapping):
        raise TypeError("Expected a mapping for a target")
    options = cast(Mapping[object, object], settings)
    if options.keys() - {"events", "capture_args"}:
        raise ValueError("Expected events and capture_args settings")

    events = frozenset(_string_list(options.get("events", ())))
    if events - _SUPPORTED_EVENTS:
        raise ValueError("Expected PY_START or PY_RETURN events")

    if "PY_START" not in events:
        return events, ()

    arguments = _string_list(options.get("capture_args", ()))
    if "*" in arguments and arguments != ("*",):
        raise ValueError("Use '*' on its own to capture all arguments")
    return events, arguments


def _parse_targets(reference: str, settings: object) -> list[Target]:
    events, arguments = _target_options(settings)
    if not events:
        return []
    capture_all = arguments == ("*",)
    targets: list[Target] = []
    for resolved in _resolve_functions(reference):
        name = resolved.name
        # sys.monitoring identifies code, so a decorator's wrapper can match every
        # function it decorates. Resolve the original before selecting parameters.
        try:
            original = unwrap(resolved.function, stop=lambda obj: not isinstance(obj, FunctionType))
        except ValueError:
            _LOGGER.warning("Skipping dynamic instrumentation target %s with a wrapper loop", name)
            continue
        if not isinstance(original, FunctionType):
            _LOGGER.warning("Skipping dynamic instrumentation target %s without a Python function", name)
            continue
        code = original.__code__
        # Factory calls reuse nested code even when they bind different defaults
        # instead of capturing variables in a closure.
        if code.co_flags & CO_NESTED:
            _LOGGER.warning("Skipping nested dynamic instrumentation target %s because its code can be shared", name)
            continue
        parameters = _parameter_names(code)
        selected = parameters if capture_all else tuple(arg for arg in arguments if arg in parameters)
        if name == reference and not capture_all and selected != arguments:
            raise ValueError("Unknown argument name")
        targets.append(Target(name, reference, code, selected, events, resolved.owner, resolved.class_method))
    return targets


def select_remote_targets(approved: Targets, configured: object) -> dict[int, tuple[Target, ...]]:
    if not isinstance(configured, Mapping):
        raise TypeError("Expected a mapping of dynamic instrumentation targets")

    by_reference: dict[str, list[tuple[int, Target]]] = {}
    for code_id, group in approved.items():
        for target in group:
            by_reference.setdefault(target.reference, []).append((code_id, target))

    selected: dict[int, tuple[Target, ...]] = {}
    for reference, settings in cast(Mapping[object, object], configured).items():
        if not isinstance(reference, str) or reference not in by_reference:
            raise ValueError(f"dynamic instrumentation target {reference!r} is not locally approved")
        matches = by_reference[reference]
        events, arguments = _target_options(settings)
        if not events:
            continue
        if events - matches[0][1].events:
            raise ValueError(f"dynamic instrumentation events for {reference!r} are not locally approved")
        capture_all = arguments == ("*",)
        allowed = {argument for _, target in matches for argument in target.arguments}
        if not capture_all and set(arguments) - allowed:
            raise ValueError(f"dynamic instrumentation arguments for {reference!r} are not locally approved")

        for code_id, target in matches:
            capture = target.arguments if capture_all else tuple(arg for arg in arguments if arg in target.arguments)
            selected[code_id] = (*selected.get(code_id, ()), replace(target, arguments=capture, events=events))
    return selected


def load_targets(configured: Mapping[str, object] | None) -> dict[int, tuple[Target, ...]]:
    if configured is None:
        return {}

    if not isinstance(configured, Mapping):
        _LOGGER.warning("Dynamic instrumentation targets must be a mapping")
        return {}

    targets: dict[int, tuple[Target, ...]] = {}
    for reference, settings in configured.items():
        try:
            matches = _parse_targets(reference, settings)
        except (Exception, SystemExit):  # noqa: BLE001 - target imports run application code
            _LOGGER.warning("Could not configure dynamic instrumentation target %r", reference)
            continue
        for target in matches:
            code_id = id(target.code)
            group = targets.get(code_id, ())
            if any(other.owner is target.owner for other in group):
                _LOGGER.warning("Ignoring duplicate dynamic instrumentation target %s", target.name)
                continue
            targets[code_id] = (*group, target)
    return targets
