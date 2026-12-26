import logging
import os
import subprocess
import sys

import pytest

from arlogi import TRACE, LoggerProtocol, get_logger


def test_trace_level_registered():
    logger = get_logger("test_trace")
    assert hasattr(logger, "trace")
    assert logging.getLevelName(TRACE) == "TRACE"


def test_protocol_compliance():
    logger = get_logger("test_protocol")
    assert isinstance(logger, LoggerProtocol)


def test_test_mode_detection():
    from arlogi.factory import LoggerFactory

    assert LoggerFactory.is_test_mode() is True


def test_test_mode_ignores_spoofed_pytest_current_test_in_fresh_process():
    env = dict(os.environ)
    env["PYTEST_CURRENT_TEST"] = "spoofed_test::test_fn"
    code = (
        "import sys; "
        "assert 'pytest' not in sys.modules and 'unittest' not in sys.modules; "
        "from arlogi import is_test_mode, setup_logging; "
        "import logging; "
        "assert is_test_mode() is False; "
        "setup_logging(level='INFO'); "
        "assert len(logging.getLogger().handlers) >= 1"
    )
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_public_exports_and_apply_config():
    import pytest

    import arlogi
    from arlogi import LoggerFactory, LoggingConfigBuilder, setup_logging

    assert "LoggingConfigBuilder" in arlogi.__all__
    cfg = LoggingConfigBuilder().with_level("WARNING").build()
    setup_logging(config=cfg)
    assert logging.getLogger().level == logging.WARNING

    cfg2 = LoggingConfigBuilder().with_level("ERROR").build()
    LoggerFactory.apply_config(cfg2)
    assert logging.getLogger().level == logging.ERROR

    with pytest.raises(ValueError, match="Cannot combine 'config'"):
        setup_logging(config=cfg, level="DEBUG")

    with pytest.raises(ValueError, match="Cannot combine 'config'"):
        LoggerFactory.setup(config=cfg, use_syslog=True)


def test_setup_logging_preserves_positional_args_and_rejects_base_dir_without_file(tmp_path):
    from arlogi import get_json_logger, setup_logging

    log_path = tmp_path / "pos.jsonl"
    setup_logging("INFO", None, str(log_path), True)

    with pytest.raises(ValueError, match="base_dir cannot be specified"):
        get_json_logger("no_file", base_dir=str(tmp_path))


def test_logging_calls(caplog):
    caplog.set_level(TRACE)
    logger = get_logger("test_calls")
    logger.trace("trace message")
    logger.debug("debug message")
    logger.info("info message")

    messages = [record.message for record in caplog.records]
    assert "trace message" in messages
    assert "debug message" in messages
    assert "info message" in messages


def test_preexisting_logging_trace_still_completes_registration_and_supports_msg_kwarg():
    code = (
        "import logging; "
        "logging.TRACE = 5; "
        "pre_existing = logging.getLogger('app.worker'); "
        "from arlogi import LoggerProtocol, get_logger; "
        "logger = get_logger('app.worker'); "
        "assert logging.getLevelName(5) == 'TRACE'; "
        "assert hasattr(logger, 'trace'); "
        "assert isinstance(logger, LoggerProtocol); "
        "assert hasattr(pre_existing, 'trace')"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr

    kw_code = (
        "import io, logging; "
        "pre_existing = logging.getLogger('app.kwarg_worker'); "
        "from arlogi import TRACE; "
        "from arlogi.levels import register_trace_level; "
        "register_trace_level(); "
        "buf = io.StringIO(); "
        "h = logging.StreamHandler(buf); "
        "pre_existing.addHandler(h); "
        "pre_existing.setLevel(TRACE); "
        "pre_existing.propagate = False; "
        "pre_existing.trace(msg='kwarg'); "
        "assert 'kwarg' in buf.getvalue()"
    )
    proc2 = subprocess.run([sys.executable, "-c", kw_code], capture_output=True, text=True, check=False)
    assert proc2.returncode == 0, proc2.stderr


@pytest.mark.parametrize(
    "override_kwargs",
    [
        {"level": logging.INFO},
        {"use_syslog": False},
        {"json_file_name": None},
        {"json_file_only": False},
        {"show_time": False},
        {"show_level": True},
        {"show_path": True},
        {"path_position": "right"},
        {"path_style": "relative"},
        {"path_strip_prefixes": ()},
        {"path_strip_prefixes": None},
        {"syslog_address": "/dev/log"},
        {"syslog_format": "text"},
        {"rotate_schedule": None},
        {"rotate_retention_count": None},
        {"module_levels": None},
        {"json_file_base_dir": None},
    ],
)
def test_setup_rejects_default_equal_explicit_overrides_with_config(override_kwargs):
    from arlogi import LoggerFactory, LoggingConfigBuilder, setup_logging

    cfg = (
        LoggingConfigBuilder().with_level("DEBUG").with_syslog().with_json_file("app.jsonl", console_also=False).build()
    )
    setup_logging(config=cfg)
    assert logging.getLogger().level == logging.DEBUG

    key = next(iter(override_kwargs))
    with pytest.raises(ValueError, match=key):
        setup_logging(config=cfg, **override_kwargs)
    assert logging.getLogger().level == logging.DEBUG

    with pytest.raises(ValueError, match=key):
        LoggerFactory.setup(config=cfg, **override_kwargs)
    assert logging.getLogger().level == logging.DEBUG

    # Keyword-only defaults without config still apply default INFO level
    setup_logging()
    assert logging.getLogger().level == logging.INFO


def test_get_logger_resolves_case_insensitive_levels_and_rejects_booleans():
    logger_trace = get_logger("test.get_logger_trace", level="trace")
    assert logging.getLogger("test.get_logger_trace").level == TRACE
    assert logger_trace is logging.getLogger("test.get_logger_trace")

    get_logger("test.get_logger_debug", level="debug")
    assert logging.getLogger("test.get_logger_debug").level == logging.DEBUG

    get_logger("test.get_logger_notset_str", level="NOTSET")
    assert logging.getLogger("test.get_logger_notset_str").level == logging.NOTSET

    get_logger("test.get_logger_notset_int", level=logging.NOTSET)
    assert logging.getLogger("test.get_logger_notset_int").level == logging.NOTSET

    target = get_logger("test.get_logger_bool_reject", level="WARNING")
    for bad in (True, False):
        with pytest.raises(ValueError):
            get_logger("test.get_logger_bool_reject", level=bad)
        assert logging.getLogger("test.get_logger_bool_reject").level == logging.WARNING
    assert target is logging.getLogger("test.get_logger_bool_reject")


@pytest.mark.invariant("INV-FACTORY-003")
def test_config_snapshots_caller_module_levels_against_post_construction_mutation():
    from arlogi import LoggingConfig, setup_logging

    source = {"cfg_snapshot.db": "DEBUG"}
    cfg = LoggingConfig(module_levels=source)

    # Mutate the caller-owned dict after validation: flip a level to an
    # invalid value and add a new key. Neither may reach the config.
    source["cfg_snapshot.db"] = "BOGUS"
    source["cfg_snapshot.late"] = "TRACE"

    assert cfg.module_levels == {"cfg_snapshot.db": "DEBUG"}
    assert type(cfg.module_levels) is dict

    setup_logging(config=cfg)
    assert logging.getLogger("cfg_snapshot.db").level == logging.DEBUG
    assert "cfg_snapshot.late" not in logging.Logger.manager.loggerDict

    # from_kwargs() funnels through __post_init__ and inherits the snapshot.
    source2 = {"cfg_snapshot.kwargs": "WARNING"}
    cfg2 = LoggingConfig.from_kwargs(module_levels=source2)
    source2["cfg_snapshot.kwargs"] = "BOGUS"
    assert cfg2.module_levels == {"cfg_snapshot.kwargs": "WARNING"}


@pytest.mark.invariant("INV-FACTORY-003")
def test_to_dict_module_levels_copy_cannot_mutate_configuration():
    from arlogi import LoggingConfig

    cfg = LoggingConfig(module_levels={"cfg_todict.db": "DEBUG"})
    data = cfg.to_dict()
    assert data["module_levels"] is not cfg.module_levels

    data["module_levels"]["cfg_todict.db"] = "ERROR"
    data["module_levels"]["cfg_todict.extra"] = "BOGUS"
    data["unexpected_key"] = True

    assert cfg.module_levels == {"cfg_todict.db": "DEBUG"}
    assert cfg == LoggingConfig(module_levels={"cfg_todict.db": "DEBUG"})


@pytest.mark.invariant("INV-FACTORY-003")
def test_list_syslog_address_normalized_to_tuple_preserving_equality_and_hash():
    from arlogi import LoggingConfig

    source = ["192.168.1.1", 514]
    cfg = LoggingConfig(syslog_address=source)  # type: ignore[arg-type]
    source.append(9999)

    assert cfg.syslog_address == ("192.168.1.1", 514)
    assert type(cfg.syslog_address) is tuple
    assert cfg == LoggingConfig(syslog_address=("192.168.1.1", 514))
    assert hash(cfg) == hash(LoggingConfig(syslog_address=("192.168.1.1", 514)))


@pytest.mark.invariant("INV-FACTORY-003")
def test_builder_with_module_levels_copies_caller_dict():
    from arlogi import LoggingConfig, LoggingConfigBuilder

    assert LoggingConfigBuilder().build() == LoggingConfig()

    levels = {"cfg_builder.db": "DEBUG"}
    cfg = LoggingConfigBuilder().with_module_levels(levels).build()
    levels["cfg_builder.db"] = "BOGUS"
    levels["cfg_builder.late"] = "TRACE"

    assert cfg.module_levels == {"cfg_builder.db": "DEBUG"}


@pytest.mark.invariant("INV-FACTORY-002")
def test_invalid_module_level_fails_before_handler_swap_in_non_test_process():
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARLOGI_")}
    code = """
import sys
assert "pytest" not in sys.modules and "unittest" not in sys.modules
import logging
from arlogi import LoggingConfig, setup_logging

class _Sentinel(logging.StreamHandler):
    close_calls = 0
    def close(self):
        type(self).close_calls += 1
        super().close()

sentinel = _Sentinel()
root = logging.getLogger()
root.addHandler(sentinel)

def _boom(self, name, level):
    raise ValueError("post-construction invalid module level")

LoggingConfig.resolve_module_level = _boom
cfg = LoggingConfig(level="INFO", module_levels={"app.db": "DEBUG"})
try:
    setup_logging(config=cfg)
except ValueError as exc:
    assert "post-construction invalid" in str(exc)
else:
    raise AssertionError("expected ValueError from module-level resolution")
assert sentinel in root.handlers, "sentinel handler was detached"
assert sentinel.close_calls == 0, "sentinel handler was closed"
"""
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_arlogi_env_is_trusted_while_test_mode_stays_sys_modules_only():
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARLOGI_")}
    env["ARLOGI_LEVEL"] = "DEBUG"
    env["PYTEST_CURRENT_TEST"] = "fake::test_fn"
    code = (
        "import sys; "
        "assert 'pytest' not in sys.modules and 'unittest' not in sys.modules; "
        "import logging; "
        "from arlogi import is_test_mode, setup_logging; "
        "assert is_test_mode() is False; "
        "setup_logging(); "
        "assert logging.getLogger().level == logging.DEBUG; "
        "assert len(logging.getLogger().handlers) >= 1"
    )
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_setup_surface_parity_with_logging_config_fields():
    import dataclasses
    import inspect

    from arlogi import LoggerFactory, LoggingConfig, setup_logging

    field_names = {f.name for f in dataclasses.fields(LoggingConfig)}
    setup_params = {p for p in inspect.signature(LoggerFactory.setup).parameters if p != "config"}
    setup_logging_params = {p for p in inspect.signature(setup_logging).parameters if p != "config"}
    assert setup_params == field_names, "LoggerFactory.setup() drifted from LoggingConfig fields"
    assert setup_logging_params == field_names, "setup_logging() drifted from LoggingConfig fields"

    # Every field must appear in the raw-params conflict check: passing any
    # field alongside config= must raise ValueError naming that field. A knob
    # omitted from raw_params would silently pass and fail this assertion.
    cfg = LoggingConfig(level="WARNING")
    for field in dataclasses.fields(LoggingConfig):
        with pytest.raises(ValueError, match=field.name):
            setup_logging(config=cfg, **{field.name: getattr(cfg, field.name)})
