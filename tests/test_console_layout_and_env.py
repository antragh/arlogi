"""Unit tests for console path layout and ARLOGI_* environment variable overrides."""

import io
import logging
import os
import subprocess
import sys
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from rich.console import Console, Group
from rich.text import Text

from arlogi import (
    TRACE,
    HandlerFactory,
    LoggerFactory,
    LoggingConfig,
    LoggingConfigBuilder,
    get_default_level,
    get_logger,
    is_test_mode,
    setup_logging,
)
from arlogi.handlers import ColoredConsoleHandler

ARLOGI_ENV_VARS = (
    "ARLOGI_LEVEL",
    "ARLOGI_SHOW_TIME",
    "ARLOGI_SHOW_LEVEL",
    "ARLOGI_SHOW_PATH",
    "ARLOGI_PATH_POSITION",
    "ARLOGI_PATH_STYLE",
    "ARLOGI_PATH_STRIP_PREFIXES",
)


@pytest.fixture(autouse=True)
def _clean_arlogi_env(monkeypatch):
    """Ensure ambient ARLOGI_* environment variables do not leak across tests."""
    for var in ARLOGI_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def _render_record(
    *,
    pathname: str = "/repo/src/arodonata/adapters/checkpoint/session_cleaner.py",
    lineno: int = 165,
    msg: str = "Checkpoint session cleaned",
    width: int = 80,
    project_root: str = "/repo",
    show_time: bool = False,
    show_level: bool = True,
    show_path: bool = True,
    path_position: str = "right",
    path_style: str = "relative",
    exc_info: tuple | None = None,
) -> tuple[ColoredConsoleHandler, str, object]:
    buf = io.StringIO()
    console = Console(file=buf, width=width, force_terminal=False, color_system=None)
    handler = ColoredConsoleHandler(
        show_time=show_time,
        show_level=show_level,
        show_path=show_path,
        project_root=project_root,
        path_position=path_position,  # type: ignore[arg-type]
        path_style=path_style,  # type: ignore[arg-type]
        console=console,
    )
    record = logging.LogRecord(
        name="app.checkpoint",
        level=logging.INFO,
        pathname=pathname,
        lineno=lineno,
        msg=msg,
        args=(),
        exc_info=exc_info,
    )
    handler.emit(record)

    traceback = None
    if exc_info is not None:
        from rich.traceback import Traceback

        exc_type, exc_value, exc_tb = exc_info
        traceback = Traceback.from_exception(exc_type, exc_value, exc_tb)
    renderable = handler.render(
        record=record,
        traceback=traceback,
        message_renderable=handler.render_message(record, record.getMessage()),
    )
    return handler, buf.getvalue(), renderable


class TestConsolePathLayoutConfig:
    """Validate LoggingConfig and LoggingConfigBuilder path_position and path_style."""

    def test_defaults_and_builder_parity(self):
        cfg = LoggingConfig()
        built = LoggingConfigBuilder().build()

        assert cfg.path_position == "right"
        assert cfg.path_style == "relative"
        assert built == cfg
        as_dict = cfg.to_dict()
        assert as_dict["path_position"] == "right"
        assert as_dict["path_style"] == "relative"

    def test_builder_and_from_kwargs(self):
        built = (
            LoggingConfigBuilder()
            .with_console_format(
                show_time=True,
                show_level=False,
                show_path=True,
                path_position="above",
                path_style="filename",
            )
            .build()
        )
        assert built.show_time is True
        assert built.show_level is False
        assert built.show_path is True
        assert built.path_position == "above"
        assert built.path_style == "filename"

        kw_cfg = LoggingConfig.from_kwargs(path_position="below", path_style="filename")
        assert kw_cfg.path_position == "below"
        assert kw_cfg.path_style == "filename"

    @pytest.mark.parametrize("bad_pos", ["top", "ABOVE", "", None, True, 123, ["above"]])
    def test_invalid_path_position_rejected_eagerly(self, bad_pos):
        with pytest.raises(ValueError, match="Invalid path_position"):
            LoggingConfig(path_position=bad_pos, show_path=False, json_file_only=True)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_style", ["basename", "FILENAME", "", None, False, 42, {"style": "relative"}])
    def test_invalid_path_style_rejected_eagerly(self, bad_style):
        with pytest.raises(ValueError, match="Invalid path_style"):
            LoggingConfig(path_style=bad_style, show_path=False, json_file_only=True)  # type: ignore[arg-type]


class TestColoredConsoleHandlerPathLayout:
    """Verify ColoredConsoleHandler rendering, full width, style, and thread safety."""

    def test_right_default_uses_right_column(self):
        handler, output, renderable = _render_record(
            msg="Short msg",
            width=100,
            path_position="right",
            path_style="relative",
        )
        assert handler._log_render.show_path is True
        assert not isinstance(renderable, Group)
        lines = [line for line in output.splitlines() if line.strip()]
        assert len(lines) == 1
        assert "Short msg" in lines[0]
        assert "src/arodonata/adapters/checkpoint/session_cleaner.py:165" in lines[0]

    @pytest.mark.parametrize("position", ["above", "below"])
    def test_above_and_below_give_message_full_terminal_width(self, position):
        long_msg = "M" * 60
        _, right_output, _ = _render_record(msg=long_msg, width=80, path_position="right")
        # Under default right column, 55-char path squeezes 60-char message across multiple lines
        assert long_msg not in right_output

        handler, output, renderable = _render_record(msg=long_msg, width=80, path_position=position)
        assert handler._log_render.show_path is False
        assert isinstance(renderable, Group)

        # Verify path text carries Rich's "log.path" style
        path_index = 0 if position == "above" else 1
        path_renderable = renderable.renderables[path_index]
        assert isinstance(path_renderable, Text)
        assert path_renderable.style == "log.path"
        assert path_renderable.plain == "src/arodonata/adapters/checkpoint/session_cleaner.py:165"

        lines = [line.rstrip() for line in output.splitlines() if line.strip()]
        assert len(lines) == 2
        if position == "above":
            assert lines[0] == "src/arodonata/adapters/checkpoint/session_cleaner.py:165"
            assert long_msg in lines[1]
        else:
            assert long_msg in lines[0]
            assert lines[1] == "src/arodonata/adapters/checkpoint/session_cleaner.py:165"

    @pytest.mark.parametrize("position", ["right", "above", "below"])
    def test_filename_style_across_positions(self, position):
        _, output, _ = _render_record(
            msg="Check file style",
            width=80,
            path_position=position,
            path_style="filename",
        )
        assert "session_cleaner.py:165" in output
        assert "src/arodonata" not in output

    @pytest.mark.parametrize("position", ["above", "below"])
    def test_preserves_time_level_multiline_and_rich_tracebacks(self, position):
        try:
            raise RuntimeError("boom")
        except RuntimeError:
            exc_info = sys.exc_info()

        _, output, _ = _render_record(
            msg="Line one\nLine two",
            width=100,
            show_time=True,
            show_level=True,
            path_position=position,
            path_style="filename",
            exc_info=exc_info,
        )
        assert "I " in output
        assert "Line one" in output
        assert "Line two" in output
        assert "RuntimeError: boom" in output
        assert "session_cleaner.py:165" in output

    @pytest.mark.parametrize("position", ["right", "above", "below"])
    def test_show_path_false_suppresses_path(self, position):
        handler, output, renderable = _render_record(
            msg="Hidden path message",
            show_path=False,
            path_position=position,
        )
        assert handler._log_render.show_path is False
        assert not isinstance(renderable, Group)
        assert "session_cleaner.py" not in output
        assert "Hidden path message" in output

    def test_falsy_lineno_omits_colon_and_brackets_render_literally(self):
        _, output, renderable = _render_record(
            pathname="/repo/svc[v2]/worker.py",
            lineno=0,
            msg="Bracket path",
            path_position="above",
            path_style="relative",
        )
        assert isinstance(renderable, Group)
        path_renderable = renderable.renderables[0]
        assert isinstance(path_renderable, Text)
        assert path_renderable.plain == "svc[v2]/worker.py"
        assert "svc[v2]/worker.py\n" in output

    def test_handler_init_rejects_invalid_layout_eagerly_and_factory_forwards(self):
        with pytest.raises(ValueError, match="Invalid path_position"):
            ColoredConsoleHandler(path_position="top")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="Invalid path_style"):
            ColoredConsoleHandler(path_style="basename")  # type: ignore[arg-type]

        cfg = LoggingConfig(path_position="below", path_style="filename")
        handler = HandlerFactory.create_console(cfg)
        assert handler.path_position == "below"
        assert handler.path_style == "filename"
        assert handler._log_render.show_path is False

    def test_relative_path_falls_back_to_filename_on_relpath_error(self, monkeypatch):
        def _raise_value_error(_path: str, _start: str) -> str:
            raise ValueError("paths are on different mounts")

        monkeypatch.setattr(os.path, "relpath", _raise_value_error)
        _, output, _ = _render_record(
            pathname="/other_mount/pkg/session_cleaner.py",
            lineno=165,
            msg="Fallback path",
            path_position="above",
            path_style="relative",
        )
        assert "session_cleaner.py:165\n" in output

    def test_concurrent_render_does_not_mutate_log_render_show_path(self):
        buf = io.StringIO()
        console = Console(file=buf, width=100, force_terminal=False, color_system=None)
        handler = ColoredConsoleHandler(
            show_time=False,
            show_level=True,
            show_path=True,
            project_root="/repo",
            path_position="above",
            path_style="filename",
            console=console,
        )

        def _emit_many(worker_id: int) -> None:
            for idx in range(25):
                rec = logging.LogRecord(
                    name="app.concurrent",
                    level=logging.INFO,
                    pathname="/repo/pkg/worker.py",
                    lineno=10 + idx,
                    msg=f"worker-{worker_id}-msg-{idx}",
                    args=(),
                    exc_info=None,
                )
                handler.emit(rec)
                assert handler._log_render.show_path is False

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(_emit_many, wid) for wid in range(4)]
            for fut in futures:
                fut.result()

        text = buf.getvalue()
        assert text.count("worker.py:") == 100
        assert "worker-3-msg-24" in text


class TestArlogiEnvironmentOverrides:
    """Verify ARLOGI_* env overrides, precedence, warnings, and auto-init."""

    def test_setup_applies_all_arlogi_env_vars(self, monkeypatch):
        captured: list[LoggingConfig] = []

        def _capture_apply(cls, cfg: LoggingConfig) -> None:
            captured.append(cfg)

        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(_capture_apply))
        monkeypatch.setenv("ARLOGI_LEVEL", "DEBUG")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "true")
        monkeypatch.setenv("ARLOGI_SHOW_LEVEL", "off")
        monkeypatch.setenv("ARLOGI_SHOW_PATH", "0")
        monkeypatch.setenv("ARLOGI_PATH_POSITION", "  ABOVE ")
        monkeypatch.setenv("ARLOGI_PATH_STYLE", " Filename ")

        setup_logging()
        assert len(captured) == 1
        cfg = captured[0]
        assert cfg.resolved_level == logging.DEBUG
        assert cfg.show_time is True
        assert cfg.show_level is False
        assert cfg.show_path is False
        assert cfg.path_position == "above"
        assert cfg.path_style == "filename"

    @pytest.mark.parametrize(
        ("env_level", "expected"),
        [("5", 5), ("trace", TRACE), ("TRACE", TRACE), ("warning", logging.WARNING), ("30", 30)],
    )
    def test_env_level_formats(self, monkeypatch, env_level, expected):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_LEVEL", env_level)

        setup_logging()
        assert captured[0].resolved_level == expected

    @pytest.mark.parametrize("raw", ["1", "true", "TRUE", " yes ", "on"])
    def test_env_bool_truthy_variants(self, monkeypatch, raw):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_SHOW_TIME", raw)

        setup_logging()
        assert captured[0].show_time is True

    @pytest.mark.parametrize("raw", ["0", "false", "FALSE", " no ", "off"])
    def test_env_bool_falsy_variants(self, monkeypatch, raw):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_SHOW_PATH", raw)

        setup_logging()
        assert captured[0].show_path is False

    def test_explicit_arguments_including_default_equal_beat_env_vars(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_LEVEL", "ERROR")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "true")
        monkeypatch.setenv("ARLOGI_SHOW_LEVEL", "false")
        monkeypatch.setenv("ARLOGI_SHOW_PATH", "false")
        monkeypatch.setenv("ARLOGI_PATH_POSITION", "below")
        monkeypatch.setenv("ARLOGI_PATH_STYLE", "filename")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            setup_logging(
                level="INFO",
                show_time=False,
                show_level=True,
                show_path=True,
                path_position="right",
                path_style="relative",
            )
        assert not caught
        cfg = captured[0]
        assert cfg.resolved_level == logging.INFO
        assert cfg.show_time is False
        assert cfg.show_level is True
        assert cfg.show_path is True
        assert cfg.path_position == "right"
        assert cfg.path_style == "relative"

    def test_explicit_false_beats_truthy_env_and_skips_unused_warning(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_LEVEL", "BOGUS")
        monkeypatch.setenv("ARLOGI_SHOW_PATH", "true")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            setup_logging(level="WARNING", show_path=False)

        assert not caught
        assert captured[0].resolved_level == logging.WARNING
        assert captured[0].show_path is False

    def test_empty_and_whitespace_env_vars_are_silently_ignored(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        for var in ARLOGI_ENV_VARS:
            monkeypatch.setenv(var, "   ")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            setup_logging()

        assert not caught
        assert captured[0] == LoggingConfig()

    def test_invalid_env_vars_warn_and_fallback_without_blocking_valid_siblings(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_LEVEL", "NOTSET")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "maybe")
        monkeypatch.setenv("ARLOGI_PATH_POSITION", "top")
        monkeypatch.setenv("ARLOGI_PATH_STYLE", "basename")
        monkeypatch.setenv("ARLOGI_SHOW_PATH", "false")

        with pytest.warns(UserWarning) as record:
            setup_logging()

        messages = [str(w.message) for w in record]
        assert any("ARLOGI_LEVEL" in m and "NOTSET" in m for m in messages)
        assert any("ARLOGI_SHOW_TIME" in m and "maybe" in m for m in messages)
        assert any("ARLOGI_PATH_POSITION" in m and "top" in m for m in messages)
        assert any("ARLOGI_PATH_STYLE" in m and "basename" in m for m in messages)

        cfg = captured[0]
        assert cfg.resolved_level == logging.INFO
        assert cfg.show_time is False
        assert cfg.path_position == "right"
        assert cfg.path_style == "relative"
        assert cfg.show_path is False

    def test_unicode_digit_env_level_warns_and_falls_back(self, monkeypatch):
        monkeypatch.setenv("ARLOGI_LEVEL", "²")
        with pytest.warns(UserWarning, match="ARLOGI_LEVEL"):
            assert get_default_level() == logging.DEBUG

    def test_config_and_builder_ignore_arlogi_env_vars(self, monkeypatch):
        monkeypatch.setenv("ARLOGI_LEVEL", "ERROR")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "true")
        monkeypatch.setenv("ARLOGI_SHOW_PATH", "false")
        monkeypatch.setenv("ARLOGI_PATH_POSITION", "above")
        monkeypatch.setenv("ARLOGI_PATH_STYLE", "filename")

        cfg = LoggingConfig()
        built = LoggingConfigBuilder().build()
        assert cfg.resolved_level == logging.INFO
        assert cfg.show_time is False
        assert cfg.show_path is True
        assert cfg.path_position == "right"
        assert cfg.path_style == "relative"
        assert built == cfg

        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, c: captured.append(c)))
        setup_logging(config=cfg)
        LoggerFactory.apply_config(cfg)
        assert captured == [cfg, cfg]

    @pytest.mark.invariant("INV-FACTORY-003")
    def test_get_default_level_honors_env_and_preserves_is_test_mode(self, monkeypatch):
        assert is_test_mode() is True
        assert get_default_level() == logging.DEBUG

        monkeypatch.setenv("ARLOGI_LEVEL", "WARNING")
        assert get_default_level() == logging.WARNING

    def test_test_mode_auto_init_honors_arlogi_level_without_duplicate_warning(self, monkeypatch):
        orig_init = LoggerFactory._initialized
        orig_level = logging.getLogger().level
        try:
            monkeypatch.setattr(LoggerFactory, "_initialized", False)
            monkeypatch.setenv("ARLOGI_LEVEL", "ERROR")
            logger = get_logger("test.auto_init_env")
            assert logger.getEffectiveLevel() == logging.ERROR
            assert logging.getLogger().level == logging.ERROR

            monkeypatch.setattr(LoggerFactory, "_initialized", False)
            monkeypatch.setenv("ARLOGI_LEVEL", "INVALID")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                get_logger("test.auto_init_bad_env")
            level_warnings = [w for w in caught if "ARLOGI_LEVEL" in str(w.message)]
            assert len(level_warnings) == 1
            assert logging.getLogger().level == logging.DEBUG
        finally:
            LoggerFactory._initialized = orig_init
            logging.getLogger().setLevel(orig_level)

    def test_fresh_process_auto_init_and_setup_in_non_test_mode(self):
        env = {k: v for k, v in os.environ.items() if k not in ARLOGI_ENV_VARS}
        env.update(
            {
                "PYTEST_CURRENT_TEST": "spoofed::test",
                "ARLOGI_LEVEL": "WARNING",
                "ARLOGI_SHOW_TIME": "true",
                "ARLOGI_SHOW_LEVEL": "false",
                "ARLOGI_PATH_POSITION": "above",
                "ARLOGI_PATH_STYLE": "filename",
            }
        )
        code = (
            "import logging; "
            "from arlogi import get_default_level, get_logger, is_test_mode; "
            "from arlogi.handlers import ColoredConsoleHandler; "
            "assert is_test_mode() is False; "
            "assert get_default_level() == logging.WARNING; "
            "logger = get_logger('prod.app'); "
            "root = logging.getLogger(); "
            "assert root.level == logging.WARNING; "
            "handlers = [h for h in root.handlers if isinstance(h, ColoredConsoleHandler)]; "
            "assert len(handlers) == 1; "
            "h = handlers[0]; "
            "assert h.show_path is True; "
            "assert h.path_position == 'above'; "
            "assert h.path_style == 'filename'; "
            "assert h._log_render.show_time is True; "
            "assert h._log_render.show_level is False; "
            "assert h._log_render.show_path is False; "
            "assert logger.getEffectiveLevel() == logging.WARNING"
        )
        repo_root = str(Path(__file__).resolve().parents[1])
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=repo_root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

    def test_env_warnings_do_not_hold_init_lock(self, monkeypatch):
        """Verify _init_lock is not held when UserWarning fires during auto-init or setup."""
        orig_init = LoggerFactory._initialized
        orig_level = logging.getLogger().level
        lock_free_observations: list[bool] = []
        orig_showwarning = warnings.showwarning

        def _probe_lock_in_warning(message, category, filename, lineno, file=None, line=None):
            acquired_result: list[bool] = []

            def _probe() -> None:
                acquired = LoggerFactory._init_lock.acquire(blocking=False)
                if acquired:
                    LoggerFactory._init_lock.release()
                acquired_result.append(acquired)

            t = threading.Thread(target=_probe)
            t.start()
            t.join(timeout=2.0)
            lock_free_observations.append(acquired_result == [True])
            orig_showwarning(message, category, filename, lineno, file=file, line=line)

        monkeypatch.setattr(warnings, "showwarning", _probe_lock_in_warning)
        monkeypatch.setenv("ARLOGI_LEVEL", "INVALID")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "maybe")

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("always")
                monkeypatch.setattr(LoggerFactory, "_initialized", False)
                get_logger("test.lock_free_auto_init")
                setup_logging()
        finally:
            LoggerFactory._initialized = orig_init
            logging.getLogger().setLevel(orig_level)

        assert len(lock_free_observations) == 4
        assert all(lock_free_observations)

    def test_env_warnings_attribute_caller_file_not_arlogi_internals(self, monkeypatch):
        """Verify UserWarning points to user call site rather than src/arlogi/ internals."""
        orig_init = LoggerFactory._initialized
        orig_level = logging.getLogger().level
        monkeypatch.setenv("ARLOGI_LEVEL", "INVALID")
        monkeypatch.setenv("ARLOGI_SHOW_TIME", "maybe")
        monkeypatch.setenv("ARLOGI_PATH_POSITION", "top")

        try:
            with warnings.catch_warnings(record=True) as setup_warnings:
                warnings.simplefilter("always")
                setup_logging()
            assert len(setup_warnings) == 3
            assert all(w.filename == __file__ for w in setup_warnings)

            monkeypatch.setattr(LoggerFactory, "_initialized", False)
            with warnings.catch_warnings(record=True) as auto_warnings:
                warnings.simplefilter("always")
                get_logger("test.caller_attribution_warnings")
            assert len(auto_warnings) == 3
            assert all(w.filename == __file__ for w in auto_warnings)
        finally:
            LoggerFactory._initialized = orig_init
            logging.getLogger().setLevel(orig_level)


class TestConsolePathStripPrefixes:
    """Verify literal console path prefix stripping across config, env, API, and handler."""

    def test_defaults_and_builder_parity(self):
        cfg = LoggingConfig()
        built = LoggingConfigBuilder().build()

        assert cfg.path_strip_prefixes == ()
        assert built == cfg
        assert cfg.to_dict()["path_strip_prefixes"] == ()

    @pytest.mark.invariant("INV-FACTORY-003")
    def test_defensive_tuple_snapshot_in_config_and_builder(self):
        raw_list = ["src/app", r"pkg\sub\\"]
        cfg = LoggingConfig(path_strip_prefixes=raw_list)  # type: ignore[arg-type]
        raw_list.append("mutated/")
        assert cfg.path_strip_prefixes == ("src/app/", "pkg/sub/")
        assert isinstance(cfg.path_strip_prefixes, tuple)

        builder_list = [".venv/lib/python3.13/"]
        builder = LoggingConfigBuilder().with_console_format(path_strip_prefixes=builder_list)
        builder_list.clear()
        built = builder.build()
        assert built.path_strip_prefixes == (".venv/lib/python3.13/",)

        kw_cfg = LoggingConfig.from_kwargs(path_strip_prefixes=["src/escalaitor"])
        assert kw_cfg.path_strip_prefixes == ("src/escalaitor/",)

    @pytest.mark.parametrize(
        "bad_value",
        [
            "src/app",
            b"src/app",
            True,
            123,
            {"a": "b"},
            {"src/app"},
            [""],
            ["   "],
            ["/"],
            ["///"],
            [r"\\"],
            ["src/\x00app"],
            [123],
            ["ok", ""],
        ],
    )
    def test_invalid_prefixes_raise_value_error_eagerly(self, bad_value):
        with pytest.raises(ValueError):
            LoggingConfig(path_strip_prefixes=bad_value)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            LoggingConfigBuilder().with_console_format(path_strip_prefixes=bad_value)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            ColoredConsoleHandler(path_strip_prefixes=bad_value)  # type: ignore[arg-type]

    def test_handler_factory_forwards_prefixes(self):
        cfg = LoggingConfig(path_strip_prefixes=("src/app",))
        handler = HandlerFactory.create_console(cfg)
        assert handler.path_strip_prefixes == ("src/app/",)

    def test_segment_boundary_and_first_match_single_pass(self):
        handler = ColoredConsoleHandler(
            project_root="/repo",
            path_style="relative",
            path_strip_prefixes=("src/app/", "src/"),
        )

        def _resolve(pathname: str) -> str:
            rec = logging.LogRecord("app", logging.INFO, pathname, 10, "msg", (), None)
            return handler._resolve_path(rec)

        assert _resolve("/repo/src/app/server.py") == "server.py"
        assert _resolve("/repo/src/app_v2/main.py") == "app_v2/main.py"
        assert _resolve("/repo/src/app/src/util.py") == "src/util.py"
        assert _resolve("/repo/other/mod.py") == "other/mod.py"

    def test_empty_result_falls_back_to_filename(self, monkeypatch):
        handler = ColoredConsoleHandler(
            project_root="/repo",
            path_style="relative",
            path_strip_prefixes=("src/app/",),
        )
        monkeypatch.setattr(os.path, "relpath", lambda _p, _s: "src/app/")
        rec = logging.LogRecord("app", logging.INFO, "/repo/src/app/main.py", 10, "msg", (), None)
        assert handler._resolve_path(rec) == "main.py"

    def test_windows_backslash_normalization(self, monkeypatch):
        handler = ColoredConsoleHandler(
            project_root="/repo",
            path_style="relative",
            path_strip_prefixes=(r"src\escalaitor",),
        )
        monkeypatch.setattr(os.path, "relpath", lambda _p, _s: r"src\escalaitor\server\middleware.py")
        rec = logging.LogRecord("app", logging.INFO, "/repo/src/escalaitor/server/middleware.py", 99, "msg", (), None)
        assert handler._resolve_path(rec) == "server/middleware.py"

    def test_filename_style_ignores_strip_prefixes(self):
        handler = ColoredConsoleHandler(
            project_root="/repo",
            path_style="filename",
            path_strip_prefixes=("src/app/",),
        )
        rec = logging.LogRecord("app", logging.INFO, "/repo/src/app/server.py", 10, "msg", (), None)
        assert handler._resolve_path(rec) == "server.py"

    def test_env_var_parsing_precedence_and_isolation(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_PATH_STRIP_PREFIXES", " .venv/lib/python3.13/ , src/escalaitor , ")

        setup_logging()
        assert captured[-1].path_strip_prefixes == (".venv/lib/python3.13/", "src/escalaitor/")

        setup_logging(path_strip_prefixes=())
        assert captured[-1].path_strip_prefixes == ()

        setup_logging(path_strip_prefixes=None)
        assert captured[-1].path_strip_prefixes == ()

        assert LoggingConfig().path_strip_prefixes == ()
        assert LoggingConfigBuilder().build().path_strip_prefixes == ()

        cfg = LoggingConfig(path_strip_prefixes=("custom/",))
        setup_logging(config=cfg)
        LoggerFactory.apply_config(cfg)
        assert captured[-2] is cfg
        assert captured[-1] is cfg

    @pytest.mark.parametrize("raw_env", [",", ",  ,", "/"])
    def test_env_var_invalid_values_warn_and_fallback(self, monkeypatch, raw_env):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_PATH_STRIP_PREFIXES", raw_env)

        with pytest.warns(UserWarning, match="ARLOGI_PATH_STRIP_PREFIXES"):
            setup_logging()
        assert captured[-1].path_strip_prefixes == ()

    def test_env_var_nul_byte_warns_and_falls_back(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        orig_get = os.environ.get

        def _fake_get(key: str, default=None):
            if key == "ARLOGI_PATH_STRIP_PREFIXES":
                return "src/app,src/\x00bad"
            return orig_get(key, default)

        monkeypatch.setattr(os.environ, "get", _fake_get)
        with pytest.warns(UserWarning, match="ARLOGI_PATH_STRIP_PREFIXES"):
            setup_logging()
        assert captured[-1].path_strip_prefixes == ()

    def test_env_var_whitespace_ignored_silently(self, monkeypatch):
        captured: list[LoggingConfig] = []
        monkeypatch.setattr(LoggerFactory, "_apply_configuration", classmethod(lambda cls, cfg: captured.append(cfg)))
        monkeypatch.setenv("ARLOGI_PATH_STRIP_PREFIXES", "   ")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            setup_logging()
        assert not caught
        assert captured[-1].path_strip_prefixes == ()

    def test_config_conflict_rejects_path_strip_prefixes(self):
        cfg = LoggingConfig()
        with pytest.raises(ValueError, match="path_strip_prefixes"):
            setup_logging(config=cfg, path_strip_prefixes=())
        with pytest.raises(ValueError, match="path_strip_prefixes"):
            LoggerFactory.setup(config=cfg, path_strip_prefixes=None)
