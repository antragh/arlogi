"""Unit tests for scripts/check_contracts.py (Class/Module Contract v2 AST validator)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "check_contracts.py"

if not SCRIPT_PATH.is_file():
    pytest.skip("scripts/check_contracts.py absent (sdist-only run)", allow_module_level=True)


def _load_validator() -> Any:
    spec = importlib.util.spec_from_file_location("check_contracts", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = _load_validator()


def _write_minimal_fixture(
    tmp_path: Path,
    *,
    contract_yaml: str | None = None,
    src_code: str | None = None,
    test_code: str | None = None,
) -> tuple[Path, Path, Path]:
    contracts_dir = tmp_path / "contracts"
    src_dir = tmp_path / "src"
    tests_dir = tmp_path / "tests"
    contracts_dir.mkdir()
    (src_dir / "pkg").mkdir(parents=True)
    tests_dir.mkdir()

    (src_dir / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (src_dir / "pkg" / "widget.py").write_text(
        src_code if src_code is not None else ("class Widget:\n    def run(self) -> None:\n        pass\n"),
        encoding="utf-8",
    )
    (contracts_dir / "Widget.yaml").write_text(
        contract_yaml
        if contract_yaml is not None
        else (
            "component: Widget\n"
            "symbol: pkg.widget.Widget\n"
            "intent: Minimal fixture contract.\n"
            "adr: []\n"
            "boundaries:\n"
            "  forbidden_imports:\n"
            "    - forbidden_mod\n"
            "    - pkg.secret\n"
            "lifecycle:\n"
            "  states: [ready]\n"
            "  forbidden_transitions: [none]\n"
            "concurrency:\n"
            "  model: single-threaded\n"
            "  cleanup: none\n"
            "invariants:\n"
            "  - id: INV-WID-001\n"
            "    statement: Widget runs cleanly.\n"
            "    check_kind: unit\n"
            "public_contracts:\n"
            "  - method: run\n"
            "    forbids: [crashing]\n"
            "    guarantees: [returns None]\n"
            "    enforces: [INV-WID-001]\n"
            "    fail_mode: fail-fast\n"
        ),
        encoding="utf-8",
    )
    (tests_dir / "test_widget.py").write_text(
        test_code
        if test_code is not None
        else ('import pytest\n@pytest.mark.invariant("INV-WID-001")\ndef test_ok():\n    pass\n'),
        encoding="utf-8",
    )
    return contracts_dir, src_dir, tests_dir


def test_real_repository_contracts_pass():
    errors = validator.validate_contracts(
        REPO_ROOT / "openspec" / "contracts",
        REPO_ROOT / "src",
        REPO_ROOT / "tests",
    )
    assert errors == []
    assert validator.main([]) == 0


def test_pytestmark_and_pytest_param_invariant_recognition(tmp_path: Path):
    test_code = (
        "import pytest\n"
        'pytestmark = [pytest.mark.invariant("INV-WID-001")]\n'
        '@pytest.mark.parametrize("x", [pytest.param(1, marks=pytest.mark.invariant("INV-WID-001"))])\n'
        "def test_param(x):\n"
        "    assert x == 1\n"
    )
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, test_code=test_code)
    assert validator.validate_contracts(c_dir, s_dir, t_dir) == []


def test_missing_symbol_fails_closed(tmp_path: Path):
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, src_code="class Other:\n    pass\n")
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("Widget" in err for err in errors)
    assert validator.main(["--contracts-dir", str(c_dir), "--src-dir", str(s_dir), "--tests-dir", str(t_dir)]) == 1


def test_missing_method_fails_closed(tmp_path: Path):
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, src_code="class Widget:\n    pass\n")
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("method 'run' not found" in err for err in errors)


def test_forbidden_absolute_and_relative_imports_fail_closed(tmp_path: Path):
    src_code = (
        "import forbidden_mod.sub\n"
        "class Widget:\n"
        "    def run(self) -> None:\n"
        "        from . import secret\n"
        "        _ = secret\n"
    )
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, src_code=src_code)
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("forbidden_mod.sub" in err for err in errors)
    assert any("pkg.secret" in err for err in errors)


def test_duplicate_invariant_id_across_contracts_fails_closed(tmp_path: Path):
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path)
    (c_dir / "WidgetCopy.yaml").write_text((c_dir / "Widget.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("duplicate invariant 'INV-WID-001'" in err for err in errors)


def test_untested_invariant_fails_closed(tmp_path: Path):
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, test_code="def test_plain():\n    pass\n")
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("untested invariant 'INV-WID-001'" in err for err in errors)


def test_unknown_test_invariant_fails_closed(tmp_path: Path):
    test_code = (
        "import pytest\n"
        '@pytest.mark.invariant("INV-WID-001")\n'
        '@pytest.mark.invariant("INV-UNKNOWN-999")\n'
        "def test_extra():\n"
        "    pass\n"
    )
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, test_code=test_code)
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("unknown invariant 'INV-UNKNOWN-999'" in err for err in errors)


def test_invalid_schema_fails_closed(tmp_path: Path):
    bad_yaml = "component: Widget\nsymbol: pkg.widget.Widget\ninvariants:\n  - id: BAD-ID\n    statement: ''\n"
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, contract_yaml=bad_yaml)
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("missing required top-level key" in err for err in errors)
    assert any("invariants[0].id" in err for err in errors)


def test_syntax_error_in_test_file_fails_closed_cleanly(tmp_path: Path):
    c_dir, s_dir, t_dir = _write_minimal_fixture(tmp_path, test_code="def broken(:\n")
    errors = validator.validate_contracts(c_dir, s_dir, t_dir)
    assert any("syntax error" in err for err in errors)
    assert validator.main(["--contracts-dir", str(c_dir), "--src-dir", str(s_dir), "--tests-dir", str(t_dir)]) == 1
