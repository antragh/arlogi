"""Shared pytest fixtures. OTEL fixtures are inert when the [otel] extra is absent."""

import logging

import pytest

try:
    from hypothesis import settings as _hypothesis_settings

    _hypothesis_settings.register_profile(
        "arlogi",
        max_examples=50,
        deadline=None,
        derandomize=True,
        database=None,
    )
    _hypothesis_settings.load_profile("arlogi")
except ImportError:
    pass


@pytest.fixture
def reset_otel_globals():
    """Reset OpenTelemetry global provider state after a test that sets it."""
    orig_factory = logging.getLogRecordFactory()
    yield
    try:
        from arlogi.otel import set_trace_modules, shutdown_metrics, shutdown_tracing
        from arlogi.otel.bootstrap import _reset_global_provider_slots
    except ImportError:
        return  # [otel] extra absent (partial install); nothing to reset

    try:
        set_trace_modules(None)
        shutdown_tracing()
        shutdown_metrics()
        _reset_global_provider_slots()
    finally:
        logging.setLogRecordFactory(orig_factory)
