# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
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


def _target_code(function: Callable[..., object]) -> CodeType:
    # sys.monitoring identifies code, so a decorator's wrapper can match every
    # function it decorates. Resolve the original before selecting parameters.
    original = unwrap(function, stop=lambda obj: not isinstance(obj, FunctionType))
    if not isinstance(original, FunctionType):
        raise TypeError("Expected a Python function")
    # Factory calls reuse nested code even when they bind different defaults
    # instead of capturing variables in a closure.
    if original.__code__.co_flags & CO_NESTED:
        raise ValueError("Nested functions can share code")
    return original.__code__


def _parse_targets(reference: str, settings: object, errors: list[str]) -> list[Target]:
    events, arguments = _target_options(settings)
    if not events:
        return []
    capture_all = arguments == ("*",)
    targets: list[Target] = []
    for resolved in _resolve_functions(reference):
        name = resolved.name
        try:
            code = _target_code(resolved.function)
        except (TypeError, ValueError) as exc:
            errors.append(f"Skipping dynamic instrumentation target {name}: {exc}")
            continue
        parameters = _parameter_names(code)
        selected = parameters if capture_all else tuple(arg for arg in arguments if arg in parameters)
        if name == reference and not capture_all and selected != arguments:
            raise ValueError("Unknown argument name")
        targets.append(Target(name, code, selected, events, resolved.owner, resolved.class_method))
    return targets


def load_targets(configured: object) -> tuple[Targets, list[str]]:
    """Resolve targets and report errors without deciding which entries to apply."""
    if configured is None:
        return {}, []
    if not isinstance(configured, Mapping):
        return {}, ["Expected a mapping of dynamic instrumentation targets"]

    errors: list[str] = []
    targets: dict[int, tuple[Target, ...]] = {}
    for reference, settings in cast(Mapping[object, object], configured).items():
        if not isinstance(reference, str):
            errors.append("Expected a string target reference")
            continue
        try:
            matches = _parse_targets(reference, settings, errors)
        except (Exception, SystemExit):  # noqa: BLE001 - target imports run application code
            errors.append(f"Could not configure dynamic instrumentation target {reference!r}")
            continue
        for target in matches:
            code_id = id(target.code)
            group = targets.get(code_id, ())
            if any(other.owner is target.owner for other in group):
                _LOGGER.warning("Ignoring duplicate dynamic instrumentation target %s", target.name)
                continue
            targets[code_id] = (*group, target)
    return targets, errors
