"""Logging configuration dataclass for type-safe setup.

This module provides a structured, validated configuration for logging setup,
following the Builder pattern for flexible construction.
"""

import logging
import os
import sys
import warnings
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Literal, cast

from .levels import TRACE_LEVEL_NUM

RotateSchedule = Literal["hour", "day", "week", "month"]
VALID_ROTATE_SCHEDULES: frozenset[str] = frozenset({"hour", "day", "week", "month"})
SyslogFormat = Literal["text", "json"]
VALID_SYSLOG_FORMATS: frozenset[str] = frozenset({"text", "json"})
PathPosition = Literal["right", "above", "below"]
VALID_PATH_POSITIONS: frozenset[str] = frozenset({"right", "above", "below"})
PathStyle = Literal["relative", "filename"]
VALID_PATH_STYLES: frozenset[str] = frozenset({"relative", "filename"})

_TRUE_ENV_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
_FALSE_ENV_VALUES: frozenset[str] = frozenset({"0", "false", "no", "off"})
_ARLOGI_PACKAGE_PREFIX = os.path.dirname(__file__) + os.sep


def validate_path_position(value: Any) -> PathPosition:
    """Validate and narrow a path_position value to PathPosition."""
    if not isinstance(value, str) or value not in VALID_PATH_POSITIONS:
        valid = ", ".join(sorted(VALID_PATH_POSITIONS))
        raise ValueError(f"Invalid path_position: {value!r}. Valid values: {valid}")
    return cast("PathPosition", value)


def validate_path_style(value: Any) -> PathStyle:
    """Validate and narrow a path_style value to PathStyle."""
    if not isinstance(value, str) or value not in VALID_PATH_STYLES:
        valid = ", ".join(sorted(VALID_PATH_STYLES))
        raise ValueError(f"Invalid path_style: {value!r}. Valid values: {valid}")
    return cast("PathStyle", value)


def _normalize_single_strip_prefix(item: Any) -> str:
    """Validate and normalize one literal console path strip prefix."""
    if not isinstance(item, str):
        raise ValueError(f"path_strip_prefixes items must be str, got {type(item).__name__}")
    if not item.strip() or "\x00" in item:
        raise ValueError(f"Invalid path_strip_prefixes item: {item!r}. Must be non-empty and free of NUL bytes.")
    normalized = item.replace("\\", "/").rstrip("/")
    if not normalized:
        raise ValueError(f"Invalid path_strip_prefixes item: {item!r}. Slash-only prefixes are not allowed.")
    return normalized + "/"


def validate_path_strip_prefixes(value: Any) -> tuple[str, ...]:
    """Validate and normalize literal console path strip prefixes.

    Accepts ``None`` (normalized to ``()``) or a ``Sequence[str]`` (excluding
    ``str`` and ``bytes``). Each item has backslashes replaced with ``/``,
    trailing slashes stripped, and a single trailing ``/`` appended so prefix
    matching always occurs on a path-segment boundary.
    """
    if value is None:
        return ()
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"path_strip_prefixes must be a sequence of str or None, got {type(value).__name__}")
    return tuple(_normalize_single_strip_prefix(item) for item in value)


def validate_syslog_format(value: Any) -> SyslogFormat:
    """Validate and narrow a syslog_format value to SyslogFormat."""
    if not isinstance(value, str) or value not in VALID_SYSLOG_FORMATS:
        valid = ", ".join(sorted(VALID_SYSLOG_FORMATS))
        raise ValueError(f"Invalid syslog_format: {value!r}. Valid values: {valid}")
    return cast("SyslogFormat", value)


def validate_json_file_name(value: Any) -> str:
    """Validate a non-None JSON log file name."""
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError("json_file_name must be a non-empty string when provided")
    return value


def validate_base_dir(value: Any) -> str | Path:
    """Validate a non-None base_dir containment path."""
    if isinstance(value, bool) or not isinstance(value, (str, Path)):
        raise ValueError("base_dir must be a non-empty path when provided")
    text = str(value)
    if not text.strip() or "\x00" in text:
        raise ValueError("base_dir must be a non-empty path when provided")
    return value


def validate_rotate_schedule(value: Any) -> RotateSchedule:
    """Validate a non-None rotation schedule."""
    if not isinstance(value, str) or value not in VALID_ROTATE_SCHEDULES:
        valid = ", ".join(sorted(VALID_ROTATE_SCHEDULES))
        raise ValueError(f"Invalid rotate_schedule: {value!r}. Valid values: {valid}")
    return cast("RotateSchedule", value)


def validate_rotate_retention_count(value: Any) -> int:
    """Validate a non-None rotation retention count."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("rotate_retention_count must be >= 1 when provided")
    return value


@dataclass(frozen=True)
class LoggingConfig:
    """Immutable configuration for arlogi logging setup.

    Attributes:
        level: Global root log level (int or string like "INFO")
        module_levels: Per-module level overrides (e.g., {"app.db": "DEBUG"})
        json_file_name: Path to JSON log file (None for no JSON file logging)
        json_file_base_dir: Optional base directory that the JSON log file must stay within (None = no containment)
        json_file_only: If True, only output to JSON (no console)
        use_syslog: Enable syslog output
        syslog_address: Syslog server address (default: "/dev/log")
        syslog_format: Syslog output format ("text" or "json", default: "text")
        rotate_schedule: Optional time-window schedule for file rotation
        rotate_retention_count: Optional retention count for rotated files
        show_time: Show timestamps in console output
        show_level: Show log levels in console output
        show_path: Show file paths in console output
        path_position: Console path placement ("right", "above", or "below", default: "right")
        path_style: Console path formatting ("relative" or "filename", default: "relative")
        path_strip_prefixes: Literal directory prefixes stripped from relative console paths
    """

    level: int | str = logging.INFO
    module_levels: dict[str, str | int] | None = None
    json_file_name: str | None = None
    json_file_base_dir: str | None = None
    json_file_only: bool = False
    use_syslog: bool = False
    syslog_address: str | tuple[str, int] = "/dev/log"
    syslog_format: SyslogFormat = "text"
    rotate_schedule: RotateSchedule | None = None
    rotate_retention_count: int | None = None
    show_time: bool = False
    show_level: bool = True
    show_path: bool = True
    path_position: PathPosition = "right"
    path_style: PathStyle = "relative"
    path_strip_prefixes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate configuration after initialization."""
        # Validate level
        self._validate_level(self.level)

        # Validate syslog format and console path layout eagerly
        validate_syslog_format(self.syslog_format)
        validate_path_position(self.path_position)
        validate_path_style(self.path_style)
        object.__setattr__(self, "path_strip_prefixes", validate_path_strip_prefixes(self.path_strip_prefixes))

        # Validate module levels if provided
        if self.module_levels:
            for name, m_level in self.module_levels.items():
                if not isinstance(name, str) or not name:
                    raise ValueError(f"Invalid module name: {name!r}")
                self._validate_level(m_level)

        # Snapshot validated caller-owned inputs so post-construction mutation
        # of the caller's dict cannot alter this frozen configuration. The
        # runtime type stays ``dict`` (annotated type is unchanged); the
        # frozen dataclass requires ``object.__setattr__`` for the rewrite.
        if self.module_levels is not None:
            object.__setattr__(self, "module_levels", dict(self.module_levels))

        # Normalize a mutable list ``syslog_address`` to a tuple so the
        # frozen instance never aliases a caller-owned list (and stays hashable).
        if isinstance(self.syslog_address, list):
            object.__setattr__(self, "syslog_address", tuple(self.syslog_address))

        # Validate JSON file name
        if self.json_file_name is not None:
            validate_json_file_name(self.json_file_name)

        # Validate JSON base directory
        if self.json_file_base_dir is not None:
            validate_base_dir(self.json_file_base_dir)

        # Validate rotation schedule
        if self.rotate_schedule is not None:
            validate_rotate_schedule(self.rotate_schedule)

        # Validate rotation retention count
        if self.rotate_retention_count is not None:
            validate_rotate_retention_count(self.rotate_retention_count)

    @staticmethod
    def _parse_level(level: int | str) -> int:
        """Parse and validate a log level value into an integer.

        Args:
            level: Log level as int (excluding bool) or str

        Returns:
            The resolved log level as an integer

        Raises:
            ValueError: If level is invalid
        """
        if isinstance(level, bool):
            raise ValueError(f"Log level must be int or str, got {type(level).__name__}")
        if isinstance(level, int):
            return level
        if isinstance(level, str):
            upper_level = level.upper()
            if upper_level == "TRACE":
                return TRACE_LEVEL_NUM
            level_map = {
                name: val
                for name, val in logging.getLevelNamesMapping().items()
                if name != "NOTSET" and isinstance(val, int) and not isinstance(val, bool)
            }
            if upper_level in level_map:
                return level_map[upper_level]
            valid = ", ".join(sorted(level_map))
            raise ValueError(f"Invalid log level: {level!r}. Valid levels: TRACE, {valid}")
        raise ValueError(f"Log level must be int or str, got {type(level).__name__}")

    @staticmethod
    def _validate_level(level: int | str) -> None:
        """Validate a log level value.

        Args:
            level: Log level as int or str

        Raises:
            ValueError: If level is invalid
        """
        LoggingConfig._parse_level(level)

    @property
    def resolved_level(self) -> int:
        """Get the global level as an integer.

        Returns:
            The resolved log level as an integer
        """
        return self._parse_level(self.level)

    @property
    def show_console(self) -> bool:
        """Determine if console output should be shown.

        Returns:
            True if console output should be displayed
        """
        return not self.json_file_only

    @property
    def has_json_output(self) -> bool:
        """Determine if JSON output is configured.

        Returns:
            True if JSON file or JSON-only output is enabled
        """
        return self.json_file_name is not None or self.json_file_only

    def resolve_module_level(self, name: str, level: str | int) -> int:
        """Resolve a module level to an integer.

        Args:
            name: Module name (for error messages)
            level: Level as string or int

        Returns:
            The level as an integer
        """
        return self._parse_level(level)

    def to_dict(self) -> dict[str, Any]:
        """Convert configuration to a dictionary.

        The returned ``module_levels`` value is a shallow copy, so mutating
        the returned dictionary cannot alter this configuration.

        Returns:
            Dictionary representation of the configuration
        """
        data: dict[str, Any] = {f.name: getattr(self, f.name) for f in fields(self)}
        if data["module_levels"] is not None:
            data["module_levels"] = dict(data["module_levels"])
        return data

    @classmethod
    def from_kwargs(cls, **kwargs: Any) -> "LoggingConfig":
        """Create LoggingConfig from keyword arguments.

        This factory method provides backward compatibility with the
        legacy setup_logging() function signature.

        Args:
            **kwargs: Configuration keyword arguments

        Returns:
            A new LoggingConfig instance

        Raises:
            TypeError: If unknown keyword arguments are provided

        Example:
            >>> config = LoggingConfig.from_kwargs(
            ...     level="INFO", module_levels={"app.db": "DEBUG"}, json_file_name="logs/app.jsonl"
            ... )
        """
        valid_keys = {f.name for f in fields(cls)}

        # Check for unknown keys to catch typos early
        unknown = set(kwargs.keys()) - valid_keys
        if unknown:
            raise TypeError(
                f"LoggingConfig() got unknown keyword argument(s): {', '.join(sorted(unknown))}. "
                f"Valid arguments: {', '.join(sorted(valid_keys))}"
            )

        return cls(**kwargs)


def resolve_logger_level(level: int | str) -> int:
    """Resolve a per-logger level override, accepting case-insensitive 'NOTSET'."""
    if isinstance(level, str) and level.upper() == "NOTSET":
        return logging.NOTSET
    return LoggingConfig._parse_level(level)


def is_test_mode() -> bool:
    """Detect if running under a test runner.

    Checks solely whether ``pytest`` or ``unittest`` is loaded in
    ``sys.modules``. Environment variables such as ``PYTEST_CURRENT_TEST``
    are intentionally ignored because they are externally controllable and
    spoofable in production processes.

    Returns:
        True if running in a test environment
    """
    return "pytest" in sys.modules or "unittest" in sys.modules


_BOOL_ENV_SPECS: tuple[tuple[str, str, bool], ...] = (
    ("show_time", "ARLOGI_SHOW_TIME", False),
    ("show_level", "ARLOGI_SHOW_LEVEL", True),
    ("show_path", "ARLOGI_SHOW_PATH", True),
)
_CHOICE_ENV_SPECS: tuple[tuple[str, str, frozenset[str], str], ...] = (
    ("path_position", "ARLOGI_PATH_POSITION", VALID_PATH_POSITIONS, "right"),
    ("path_style", "ARLOGI_PATH_STYLE", VALID_PATH_STYLES, "relative"),
)


def _parse_env_level(default_desc: str = "INFO") -> int | None:
    """Parse ARLOGI_LEVEL from os.environ, warning and falling back on invalid values."""
    raw = os.environ.get("ARLOGI_LEVEL")
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    if stripped.isascii() and stripped.isdigit():
        return int(stripped)
    try:
        return LoggingConfig._parse_level(stripped)
    except ValueError:
        warnings.warn(
            f"Invalid ARLOGI_LEVEL={raw!r}; expected level name "
            "(TRACE, DEBUG, INFO, WARNING, ERROR, CRITICAL) or non-negative integer; "
            f"falling back to {default_desc}.",
            UserWarning,
            skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,),
        )
        return None


def _parse_env_bool(env_var: str, default: bool) -> bool | None:
    """Parse a boolean ARLOGI_* env var, warning and falling back on invalid values."""
    raw = os.environ.get(env_var)
    if raw is None:
        return None
    normalized = raw.strip().lower()
    if not normalized:
        return None
    if normalized in _TRUE_ENV_VALUES:
        return True
    if normalized in _FALSE_ENV_VALUES:
        return False
    warnings.warn(
        f"Invalid {env_var}={raw!r}; expected boolean (true/false, 1/0, yes/no, on/off); falling back to {default}.",
        UserWarning,
        skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,),
    )
    return None


def _parse_env_choice(env_var: str, valid_values: frozenset[str], default: str) -> str | None:
    """Parse a case-insensitive enum ARLOGI_* env var, warning on invalid values."""
    raw = os.environ.get(env_var)
    if raw is None:
        return None
    normalized = raw.strip().lower()
    if not normalized:
        return None
    if normalized in valid_values:
        return normalized
    valid = ", ".join(sorted(valid_values))
    warnings.warn(
        f"Invalid {env_var}={raw!r}; valid values: {valid}; falling back to {default!r}.",
        UserWarning,
        skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,),
    )
    return None


def _parse_env_path_strip_prefixes() -> tuple[str, ...] | None:
    """Parse comma-separated ARLOGI_PATH_STRIP_PREFIXES, warning and falling back on invalid values."""
    raw = os.environ.get("ARLOGI_PATH_STRIP_PREFIXES")
    if raw is None or not raw.strip():
        return None
    parts = [segment.strip() for segment in raw.split(",") if segment.strip()]
    if not parts:
        warnings.warn(
            f"Invalid ARLOGI_PATH_STRIP_PREFIXES={raw!r}; no valid prefixes found; falling back to ().",
            UserWarning,
            skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,),
        )
        return None
    try:
        return validate_path_strip_prefixes(parts)
    except ValueError as exc:
        warnings.warn(
            f"Invalid ARLOGI_PATH_STRIP_PREFIXES={raw!r}; {exc}; falling back to ().",
            UserWarning,
            skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,),
        )
        return None


def _resolve_scalar_env_overrides(excluded: set[str]) -> dict[str, Any]:
    """Read boolean and choice ARLOGI_* overrides for fields not in excluded."""
    overrides: dict[str, Any] = {}
    for field_name, env_var, default in _BOOL_ENV_SPECS:
        if field_name not in excluded:
            parsed_bool = _parse_env_bool(env_var, default)
            if parsed_bool is not None:
                overrides[field_name] = parsed_bool
    for field_name, env_var, valid_values, default_choice in _CHOICE_ENV_SPECS:
        if field_name not in excluded:
            parsed_choice = _parse_env_choice(env_var, valid_values, default_choice)
            if parsed_choice is not None:
                overrides[field_name] = parsed_choice
    return overrides


def resolve_env_overrides(exclude: Iterable[str] = ()) -> dict[str, Any]:
    """Read ARLOGI_* overrides from os.environ for fields not in exclude."""
    excluded = set(exclude)
    overrides = _resolve_scalar_env_overrides(excluded)

    if "level" not in excluded:
        parsed_level = _parse_env_level()
        if parsed_level is not None:
            overrides["level"] = parsed_level

    if "path_strip_prefixes" not in excluded:
        parsed_prefixes = _parse_env_path_strip_prefixes()
        if parsed_prefixes is not None:
            overrides["path_strip_prefixes"] = parsed_prefixes

    return overrides


def get_default_level() -> int:
    """Get the default log level based on ARLOGI_LEVEL or the current environment.

    Checks ``ARLOGI_LEVEL`` first; when unset or invalid, returns
    ``logging.DEBUG`` in test mode for better test visibility,
    otherwise ``logging.INFO``.

    Returns:
        Resolved integer log level
    """
    mode_default = logging.DEBUG if is_test_mode() else logging.INFO
    default_name = "DEBUG" if mode_default == logging.DEBUG else "INFO"
    env_level = _parse_env_level(default_desc=default_name)
    return env_level if env_level is not None else mode_default
