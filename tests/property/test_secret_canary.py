"""Secret-hygiene canary tests for OTLP endpoint redaction, env headers, and config dataclasses."""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import logging
import pkgutil
import re
import threading
from dataclasses import dataclass, field
from typing import Any

import pytest

import arlogi
from arlogi.config import LoggingConfig
from arlogi.handlers import JSONFormatter

SECRET_FIELD_RE = re.compile(
    r"(secret|token|password|passwd|api_key|apikey|auth|credential|private_key)",
    re.IGNORECASE,
)

ADVERSARIAL_ENDPOINTS: list[tuple[str, tuple[str, ...]]] = [
    ("https://alice:S3CR3T@collector:4318?token=TOK#frag", ("alice", "S3CR3T", "TOK", "frag")),
    ("http://alice:S3;CRET@collector:4318", ("alice", "S3;CRET", "CRET")),
    ("http://u:pa ss@collector:4318", ("pa ss",)),
    ("http://u:pa/ss@collector:4318", ("pa/ss",)),
    ("http://u:p?w@collector:4318", ("p?w",)),
    ("http://u:p#w@collector:4318", ("p#w",)),
    ("http://u:PASS\u2100@collector:4318", ("PASS",)),
    ("http://u:PASS@collector:4318\x9b31m", ("PASS", "31m")),
    ("ftp://admin:PASS@collector:4318", ("admin", "PASS")),
    ("http://u:PASS@collector:99999", ("PASS",)),
    ("http://u:PASS@collector:4318\r\nAuthorization: Bearer TOK", ("PASS", "Authorization", "TOK")),
    ("http://u:PASS@[::1", ("PASS",)),
]


class _SecretObj:
    def __repr__(self) -> str:
        return "RAW_SECRET_OBJ"


def _find_exposed_secret_fields(cls: type[Any]) -> list[str]:
    exposed: list[str] = []
    for f in dataclasses.fields(cls):
        if SECRET_FIELD_RE.search(f.name) and f.repr:
            exposed.append(f"{cls.__module__}.{cls.__qualname__}.{f.name}")
    return exposed


@pytest.mark.invariant("INV-OTEL-002")
@pytest.mark.parametrize(("bad_endpoint", "secrets"), ADVERSARIAL_ENDPOINTS)
def test_otlp_endpoint_errors_redact_secrets_without_thread_leaks(
    tmp_path,
    reset_otel_globals,
    bad_endpoint: str,
    secrets: tuple[str, ...],
) -> None:
    pytest.importorskip("opentelemetry")
    from arlogi.otel import setup_metrics, setup_tracing

    before_threads = {t.ident for t in threading.enumerate()}
    for fn in (setup_tracing, setup_metrics):
        with pytest.raises(ValueError, match="Invalid OTLP endpoint") as exc_info:
            fn("svc", file_dir=tmp_path, otlp_endpoint=bad_endpoint)
        exc = exc_info.value
        assert exc.__cause__ is None
        rendered = f"{exc} {exc!r}"
        for secret in secrets:
            assert secret not in rendered

    after_threads = {t.ident for t in threading.enumerate()}
    assert after_threads <= before_threads


@pytest.mark.invariant("INV-OTEL-002")
@pytest.mark.parametrize(
    ("bad_value", "expected_type"),
    [(0, "<int>"), (False, "<bool>"), (_SecretObj(), "<_SecretObj>")],
)
def test_otlp_non_string_endpoint_omits_raw_repr(bad_value: Any, expected_type: str) -> None:
    pytest.importorskip("opentelemetry")
    from arlogi.otel.bootstrap import _validate_otlp_endpoint

    with pytest.raises(ValueError, match="Invalid OTLP endpoint") as exc_info:
        _validate_otlp_endpoint(bad_value)
    msg = str(exc_info.value)
    assert expected_type in msg
    assert "RAW_SECRET_OBJ" not in msg


@pytest.mark.invariant("INV-OTEL-002")
def test_otlp_endpoint_hypothesis_secret_redaction() -> None:
    pytest.importorskip("opentelemetry")
    hypothesis = pytest.importorskip("hypothesis")
    from hypothesis import strategies as st

    from arlogi.otel.bootstrap import _validate_otlp_endpoint

    @hypothesis.given(
        secret=st.text(
            alphabet=st.characters(whitelist_categories=("Lu", "Nd")),
            min_size=8,
            max_size=20,
        )
    )
    def _check(secret: str) -> None:
        url = f"https://user:{secret}@collector:4318?k={secret}#{secret}"
        with pytest.raises(ValueError, match="Invalid OTLP endpoint") as exc_info:
            _validate_otlp_endpoint(url)
        assert exc_info.value.__cause__ is None
        assert secret not in str(exc_info.value)

    _check()


@pytest.mark.invariant("INV-OTEL-002")
def test_otel_exporter_otlp_headers_never_leak(tmp_path, monkeypatch, reset_otel_globals) -> None:
    secret = "TOP_SECRET_HDR_999"
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_HEADERS", f"authorization=Bearer {secret}")

    cfg = LoggingConfig()
    assert secret not in repr(cfg)
    assert secret not in str(cfg)

    record = logging.LogRecord("arlogi.canary", logging.INFO, "c.py", 1, "hello", (), None)
    assert secret not in JSONFormatter().format(record)

    pytest.importorskip("opentelemetry")
    from opentelemetry import trace

    from arlogi.otel import setup_tracing, shutdown_tracing

    provider = setup_tracing("svc", file_dir=tmp_path, file_prefix="canary")
    assert secret not in str(provider.resource.attributes)
    with trace.get_tracer("canary").start_as_current_span("op"):
        pass
    provider.force_flush()
    shutdown_tracing()

    for path in tmp_path.glob("canary-*.jsonl"):
        assert secret not in path.read_text(encoding="utf-8")


def test_pkgutil_dataclass_secret_field_canary() -> None:
    # Self-check that the detector catches repr=True and passes repr=False
    @dataclass
    class _BadCfg:
        api_token: str = "x"

    @dataclass
    class _GoodCfg:
        api_token: str = field(default="x", repr=False)

    assert len(_find_exposed_secret_fields(_BadCfg)) == 1
    assert _find_exposed_secret_fields(_GoodCfg) == []

    discovered: set[type[Any]] = set()
    for mod_info in pkgutil.walk_packages(arlogi.__path__, prefix="arlogi."):
        name = mod_info.name
        try:
            mod = importlib.import_module(name)
        except ImportError:
            if name == "arlogi.otel" or name.startswith("arlogi.otel."):
                continue
            raise
        for _, obj in inspect.getmembers(mod, inspect.isclass):
            if dataclasses.is_dataclass(obj) and obj.__module__.startswith("arlogi."):
                discovered.add(obj)

    assert LoggingConfig in discovered
    violations = [v for cls in discovered for v in _find_exposed_secret_fields(cls)]
    assert violations == []
