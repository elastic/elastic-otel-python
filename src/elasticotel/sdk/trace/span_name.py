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

"""Renaming of spans when they end.

Supports:
- ``ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME`` / ``use_path_as_entry_span_name``
- ``ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS`` / ``entry_span_name_groups``
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace

from opentelemetry.sdk.trace import ReadableSpan, Span, SpanProcessor
from opentelemetry.semconv.attributes.http_attributes import (
    HTTP_REQUEST_METHOD,
    HTTP_REQUEST_METHOD_ORIGINAL,
)
from opentelemetry.semconv.attributes.url_attributes import URL_PATH
from opentelemetry.trace import SpanKind

logger = logging.getLogger(__name__)

# Attributes from the old HTTP semantic conventions, which Python instrumentations emit unless
# OTEL_SEMCONV_STABILITY_OPT_IN is set to http or http/dup.
_HTTP_METHOD = "http.method"
_HTTP_TARGET = "http.target"

# The span name used by HTTP server instrumentations when the request method is not a known one.
_UNKNOWN_METHOD_SPAN_NAME = "HTTP"

# The characters removed from the start and end of each entry of a comma-separated list.
_TRIM_CHARACTERS = " \t\r\n"


def wildcard_matches(pattern: str, name: str) -> bool:
    """Returns whether the pattern matches the whole name.

    ``*`` matches zero or more characters and ``?`` matches exactly one character. Every other character matches only
    itself, case-sensitively. A character is one code point.
    """
    pattern_index = 0
    name_index = 0
    star_index = -1
    star_name_index = 0
    while name_index < len(name):
        if pattern_index < len(pattern) and pattern[pattern_index] == "*":
            star_index = pattern_index
            star_name_index = name_index
            pattern_index += 1
        elif pattern_index < len(pattern) and pattern[pattern_index] in ("?", name[name_index]):
            pattern_index += 1
            name_index += 1
        elif star_index >= 0:
            # let the most recent * match one more character and retry the rest of the pattern after it
            star_name_index += 1
            name_index = star_name_index
            pattern_index = star_index + 1
        else:
            return False
    while pattern_index < len(pattern) and pattern[pattern_index] == "*":
        pattern_index += 1
    return pattern_index == len(pattern)


def parse_entry_span_name_groups(value: str | None) -> list[str] | None:
    """Parses a comma-separated list of patterns.

    Returns None when the value is not set. Otherwise returns the trimmed,
    non-empty entries in order, which is an empty list for a value such as ``,``.
    """
    if value is None or not value.strip(_TRIM_CHARACTERS):
        return None
    return [entry for entry in (entry.strip(_TRIM_CHARACTERS) for entry in value.split(",")) if entry]


@dataclass(frozen=True)
class _SpanNameConfig:
    use_path: bool = False
    groups: tuple[str, ...] = ()


class SpanNameSettings:
    """Holds the current span naming configuration.

    Updates replace an immutable snapshot so that a span ending on another thread always sees a consistent pair of
    values.
    """

    def __init__(self):
        self._config = _SpanNameConfig()
        self._groups_source: str | None = None

    def set_use_path_as_entry_span_name(self, use_path: bool):
        self._config = replace(self._config, use_path=use_path)

    def set_entry_span_name_groups(self, patterns: Sequence[str] | None, source: str):
        if patterns is None:
            source = "default"
        groups = tuple(patterns) if patterns is not None else ()
        if source != self._groups_source or groups != self._config.groups:
            logger.info("Using %d entry span name groups from %s", len(groups), source)
            self._groups_source = source
        if groups != self._config.groups:
            for pattern in groups:
                if pattern.startswith(("(?i)", "(?-i)")):
                    logger.warning(
                        "Entry span name group %r starts with %s, which is matched literally. Patterns are always "
                        "case-sensitive.",
                        pattern,
                        pattern[: pattern.index(")") + 1],
                    )
                elif pattern == "*":
                    logger.warning("Entry span name group '*' matches every entry span name.")
        self._config = replace(self._config, groups=groups)

    def _get(self) -> _SpanNameConfig:
        return self._config


span_name_settings = SpanNameSettings()


def _name_with_path(span: ReadableSpan) -> str | None:
    if span.kind != SpanKind.SERVER:
        return None
    attributes = span.attributes or {}
    method = attributes.get(HTTP_REQUEST_METHOD, attributes.get(_HTTP_METHOD))
    path = attributes.get(URL_PATH)
    if path is None:
        target = attributes.get(_HTTP_TARGET)
        if isinstance(target, str):
            path = target.split("?", 1)[0]
    if not isinstance(method, str) or not isinstance(path, str) or not path:
        return None
    # Without a route, HTTP server instrumentations name the span with just the method, with the method as received
    # or with HTTP for unknown methods.
    name = span.name
    if name != method and name != _UNKNOWN_METHOD_SPAN_NAME and name != attributes.get(HTTP_REQUEST_METHOD_ORIGINAL):
        return None
    return f"{name} {path}"


def _is_entry_span(span: ReadableSpan) -> bool:
    parent = span.parent
    return parent is None or parent.is_remote


def _span_name(span: ReadableSpan, config: _SpanNameConfig) -> str | None:
    """Returns the new name of the span, or None if it is unchanged."""
    name = span.name
    changed = False
    if _is_entry_span(span):
        if config.use_path:
            name_with_path = _name_with_path(span)
            if name_with_path is not None:
                name = name_with_path
                changed = True
        if config.groups:
            for pattern in config.groups:
                if wildcard_matches(pattern, name):
                    name = pattern
                    changed = True
                    break
    return name if changed else None


class SpanNamingSpanProcessor(SpanProcessor):
    """A SpanProcessor that renames spans according to SpanNameSettings when they end."""

    def __init__(self, settings: SpanNameSettings | None = None):
        self._settings = settings if settings is not None else span_name_settings
        self._failed_config: _SpanNameConfig | None = None

    def _on_ending(self, span: Span) -> None:
        config = self._settings._get()
        if not config.use_path and not config.groups:
            return
        try:
            name = _span_name(span, config)
            if name is not None:
                span._name = name
        except Exception:  # pylint: disable=broad-exception-caught
            # renaming must never fail the application or the export of the span, which keeps its name
            if config is not self._failed_config:
                self._failed_config = config
                logger.exception("Failed to rename span %r", span.name)
