"""Hypothesis property tests for formatters, console rendering, path containment, and extra isolation."""

from __future__ import annotations

import importlib.util
import io
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

import pytest

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import given  # noqa: E402
from hypothesis import strategies as st  # noqa: E402
from rich.console import Console  # noqa: E402

from arlogi.factory import TraceLogger  # noqa: E402
from arlogi.handlers import ColoredConsoleHandler, JSONFileHandler, JSONFormatter, SyslogJSONFormatter  # noqa: E402

SAFE_UNICODE = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=80)
EXTRA_KEYS = st.one_of(
    st.sampled_from(
        [
            "timestamp",
            "level",
            "logger_name",
            "message",
            "module",
            "function",
            "line_number",
            "exception",
            "extra",
            "facility",
            "severity",
            "hostname",
            "app_name",
            "pid",
            "custom_key",
        ]
    ),
    st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=1, max_size=24),
)


class _ExplodingValue:
    def __str__(self) -> str:
        raise RuntimeError("boom str")

    def __repr__(self) -> str:
        raise RuntimeError("boom repr")


def _make_record(msg: str, extra: dict[str, Any]) -> logging.LogRecord:
    record = logging.LogRecord(
        name="arlogi.prop",
        level=logging.INFO,
        pathname="prop.py",
        lineno=42,
        msg=msg,
        args=(),
        exc_info=None,
    )
    for k, v in extra.items():
        if k not in record.__dict__:
            record.__dict__[k] = v
    return record


@pytest.mark.invariant("INV-JSON-001")
@given(
    msg=SAFE_UNICODE,
    extra_key=EXTRA_KEYS,
    extra_val=st.one_of(SAFE_UNICODE, st.integers(), st.booleans(), st.none()),
    inject_cycle=st.booleans(),
    inject_exploding=st.booleans(),
)
def test_json_formatter_single_line_and_envelope_protection(
    msg: str,
    extra_key: str,
    extra_val: Any,
    inject_cycle: bool,
    inject_exploding: bool,
) -> None:
    extra: dict[str, Any] = {extra_key: extra_val}
    if inject_cycle:
        cyc: dict[str, Any] = {}
        cyc["self"] = cyc
        extra["cyclic"] = cyc
    if inject_exploding:
        extra["exploding"] = _ExplodingValue()

    record = _make_record(msg, extra)
    formatted = JSONFormatter().format(record)
    assert "\n" not in formatted
    assert "\r" not in formatted
    parsed = json.loads(formatted)
    assert isinstance(parsed, dict)
    assert parsed["level"] == "INFO"
    assert parsed["logger_name"] == "arlogi.prop"
    assert isinstance(parsed["timestamp"], str) and parsed["timestamp"]
    assert parsed["module"] == "prop"
    assert parsed["line_number"] == 42
    assert parsed["message"] == msg
    routable_protected = JSONFormatter._PROTECTED_ENVELOPE_KEYS - JSONFormatter._STANDARD_RECORD_ATTRS
    if extra_key in routable_protected and not inject_cycle and not inject_exploding:
        assert parsed["extra"][extra_key] == extra_val


@pytest.mark.invariant("INV-JSON-001")
@given(
    msg=SAFE_UNICODE,
    extra_key=EXTRA_KEYS,
    extra_val=st.one_of(SAFE_UNICODE, st.integers(), st.none()),
)
def test_syslog_json_formatter_single_line_and_envelope_protection(
    msg: str,
    extra_key: str,
    extra_val: Any,
) -> None:
    record = _make_record(msg, {extra_key: extra_val})
    formatted = SyslogJSONFormatter().format(record)
    assert "\n" not in formatted
    assert "\r" not in formatted
    json_part = formatted.split(": ", 1)[1] if ": " in formatted else formatted
    parsed = json.loads(json_part)
    assert isinstance(parsed, dict)
    assert parsed["level"] == "INFO"
    assert parsed["message"] == msg


@pytest.mark.invariant("INV-JSON-001")
@given(
    tag=st.sampled_from(["bold red", "italic", "/bold", "link=http://x", "not-a-tag"]),
    body=SAFE_UNICODE,
)
def test_colored_console_handler_markup_false_never_crashes(tag: str, body: str) -> None:
    buf = io.StringIO()
    console = Console(file=buf, force_terminal=False, color_system=None, width=200)
    handler = ColoredConsoleHandler(console=console)
    assert handler.markup is False
    payload = f"[{tag}]{body}[/{tag}]"
    record = _make_record(payload, {})
    handler.emit(record)
    output = buf.getvalue()
    assert f"[{tag}]" in output


@pytest.mark.invariant("INV-JSON-002")
@given(
    segment=st.text(
        alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="_-."),
        min_size=1,
        max_size=24,
    )
)
def test_resolve_within_base_enforces_containment(segment: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        candidate = f"{segment}.jsonl"
        if ".." in Path(candidate).parts:
            return
        resolved = JSONFileHandler._resolve_within_base(candidate, base)
        assert Path(resolved).is_relative_to(base)

        with pytest.raises(ValueError):
            JSONFileHandler._resolve_within_base(f"../escape_{segment}.jsonl", base)


@pytest.mark.skipif(importlib.util.find_spec("opentelemetry") is None, reason="opentelemetry not installed")
@pytest.mark.invariant("INV-JSON-002")
@given(
    bad_sep=st.sampled_from(["/", "\\", "..", "\x00", "*", "?", "[", "]"]),
    stem=st.text(alphabet=st.characters(whitelist_categories=("Ll", "Nd")), min_size=1, max_size=12),
)
def test_validate_prefix_rejects_traversal_and_glob_chars(bad_sep: str, stem: str) -> None:
    from arlogi.otel._files import _validate_prefix

    with pytest.raises(ValueError):
        _validate_prefix(f"{stem}{bad_sep}{stem}")
    assert _validate_prefix(f"{stem}_ok-1") == f"{stem}_ok-1"


@pytest.mark.invariant("INV-FACTORY-003")
@given(
    keys=st.lists(
        st.text(alphabet=st.characters(whitelist_categories=("Ll",)), min_size=1, max_size=10),
        max_size=5,
        unique=True,
    ),
    depth=st.integers(min_value=0, max_value=3),
)
def test_trace_logger_process_params_never_mutates_caller_extra(keys: list[str], depth: int) -> None:
    trace_logger = TraceLogger("arlogi.prop.trace")
    original_extra = {k: f"val_{k}" for k in keys}
    snapshot = dict(original_extra)
    kwargs: dict[str, Any] = {"extra": original_extra, "caller_depth": depth}
    trace_logger._process_params("hello", kwargs)
    assert original_extra == snapshot


UNDERSCORE_EXTRA_KEYS = st.lists(
    st.one_of(
        st.just("_arlogi_attribution"),
        st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=0, max_size=16).map(lambda s: f"_{s}"),
    ),
    min_size=1,
    max_size=4,
    unique=True,
)


@pytest.mark.invariant("INV-JSON-001")
@given(
    underscore_keys=UNDERSCORE_EXTRA_KEYS,
    visible_key=EXTRA_KEYS.filter(lambda k: not k.startswith("_")),
    visible_val=st.one_of(SAFE_UNICODE, st.integers(), st.none()),
)
def test_underscore_prefixed_record_attributes_are_reserved_and_never_emitted(
    underscore_keys: list[str],
    visible_key: str,
    visible_val: Any,
) -> None:
    """Keys starting with "_" are internal; they never reach output at any nesting."""
    extra: dict[str, Any] = {key: f"reserved_{index}" for index, key in enumerate(underscore_keys)}
    extra.setdefault("_arlogi_attribution", {"module": "hidden.caller", "line": 1})
    if visible_key in extra:
        return
    extra[visible_key] = visible_val

    record = _make_record("reserved keys", extra)

    parsed = json.loads(JSONFormatter().format(record))
    assert visible_key in parsed or visible_key in (parsed.get("extra") or {})
    assert not any(key.startswith("_") for key in parsed)
    assert not any(key.startswith("_") for key in (parsed.get("extra") or {}))

    formatted_syslog = SyslogJSONFormatter().format(record)
    json_part = formatted_syslog.split(": ", 1)[1] if ": " in formatted_syslog else formatted_syslog
    parsed_syslog = json.loads(json_part)
    assert not any(key.startswith("_") for key in parsed_syslog)
    assert not any(key.startswith("_") for key in (parsed_syslog.get("extra") or {}))


_PATH_SEGMENT = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="_-."),
    min_size=1,
    max_size=12,
).filter(lambda s: s not in (".", ".."))


@given(
    prefix_segments=st.lists(
        st.lists(_PATH_SEGMENT, min_size=1, max_size=3).map(lambda parts: "/".join(parts)),
        max_size=4,
    ),
    rel_parts=st.lists(_PATH_SEGMENT, min_size=1, max_size=4),
    style=st.sampled_from(["relative", "filename"]),
)
def test_colored_console_handler_strip_prefixes_never_crashes_or_empties(
    prefix_segments: list[str],
    rel_parts: list[str],
    style: str,
) -> None:
    handler = ColoredConsoleHandler(
        project_root="/repo",
        path_style=style,  # type: ignore[arg-type]
        path_strip_prefixes=prefix_segments,
    )
    pathname = "/repo/" + "/".join(rel_parts)
    record = logging.LogRecord("arlogi.prop", logging.INFO, pathname, 1, "msg", (), None)
    resolved = handler._resolve_path(record)
    assert isinstance(resolved, str)
    assert resolved != ""
