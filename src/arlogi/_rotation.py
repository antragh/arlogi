"""Shared stdlib-only archive pruning helpers for rotating log and telemetry writers."""

import os
import re
from collections.abc import Iterable


def _entry_sort_key(
    entry: os.DirEntry[str],
    pattern: re.Pattern[str],
    active_reals: frozenset[str],
) -> tuple[int, str, int, str] | None:
    """Build a sort key tuple for a matching regular archive file, or None to skip."""
    match = pattern.match(entry.name)
    if match is None:
        return None
    try:
        if not entry.is_file(follow_symlinks=False):
            return None
    except OSError:
        return None

    if active_reals:
        try:
            if os.path.realpath(entry.path) in active_reals:
                return None
        except OSError:
            pass

    try:
        mtime_ns = entry.stat(follow_symlinks=False).st_mtime_ns
    except OSError:
        return None

    groups = match.groupdict()
    stamp = groups.get("stamp") or ""
    suffix_raw = groups.get("suffix")
    suffix = int(suffix_raw) if suffix_raw else 0
    return (mtime_ns, stamp, suffix, entry.path)


def _resolve_active_reals(
    active_path: str | os.PathLike[str] | None,
    active_paths: Iterable[str | os.PathLike[str]] | None,
) -> frozenset[str]:
    """Resolve active-path exclusions to realpaths, tolerating an OSError per path."""
    candidates: list[str | os.PathLike[str]] = []
    if active_path is not None:
        candidates.append(active_path)
    if active_paths is not None:
        candidates.extend(active_paths)
    reals: set[str] = set()
    for path in candidates:
        try:
            reals.add(os.path.realpath(path))
        except OSError:
            continue
    return frozenset(reals)


def prune_archives(
    directory: str | os.PathLike[str],
    pattern: re.Pattern[str],
    keep: int,
    active_path: str | os.PathLike[str] | None = None,
    active_paths: Iterable[str | os.PathLike[str]] | None = None,
) -> None:
    """Prune rotated archive files matching ``pattern``, keeping the newest ``keep`` files.

    Only regular files (evaluated without following symlinks) are counted and eligible
    for deletion. Archives are ordered newest-first by ``(st_mtime_ns, stamp, suffix)``.
    Files resolving to ``active_path`` or to any entry of ``active_paths`` are excluded
    from deletion; an unresolvable exclusion only skips that one path.
    All filesystem errors are handled non-fatally.
    """
    keep_count = max(0, keep)
    active_reals = _resolve_active_reals(active_path, active_paths)

    try:
        with os.scandir(directory) as entries:
            candidates = [
                item for entry in entries if (item := _entry_sort_key(entry, pattern, active_reals)) is not None
            ]
    except OSError:
        return

    if len(candidates) <= keep_count:
        return

    candidates.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    for _, _, _, old_path in candidates[keep_count:]:
        try:
            os.unlink(old_path)
        except OSError:
            continue
