"""Lean AST + YAML validator for Class/Module Contracts v2 under openspec/contracts/."""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Any

import yaml

INVARIANT_ID_RE = re.compile(r"^INV-[A-Z0-9]+-\d{3}$")
REQUIRED_TOP_KEYS = (
    "component",
    "symbol",
    "intent",
    "boundaries",
    "lifecycle",
    "concurrency",
    "invariants",
    "public_contracts",
)


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _validate_invariants(data: dict[str, Any], label: str) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    declared: set[str] = set()
    invariants = data.get("invariants")
    if not isinstance(invariants, list) or not invariants:
        return [f"{label}: 'invariants' must be a non-empty list"], declared

    for idx, inv in enumerate(invariants):
        if not isinstance(inv, dict):
            errors.append(f"{label}: invariants[{idx}] must be a mapping")
            continue
        inv_id = inv.get("id")
        if not isinstance(inv_id, str) or not INVARIANT_ID_RE.fullmatch(inv_id):
            errors.append(f"{label}: invariants[{idx}].id must match {INVARIANT_ID_RE.pattern}")
        elif inv_id in declared:
            errors.append(f"{label}: duplicate invariant id '{inv_id}' within contract")
        else:
            declared.add(inv_id)
        if not _is_non_empty_str(inv.get("statement")):
            errors.append(f"{label}: invariants[{idx}].statement must be a non-empty string")
        if not _is_non_empty_str(inv.get("check_kind")):
            errors.append(f"{label}: invariants[{idx}].check_kind must be a non-empty string")
    return errors, declared


def _validate_public_contract_entry(entry: Any, idx: int, declared: set[str], label: str) -> list[str]:
    if not isinstance(entry, dict):
        return [f"{label}: public_contracts[{idx}] must be a mapping"]
    errors: list[str] = []
    if not _is_non_empty_str(entry.get("method")):
        errors.append(f"{label}: public_contracts[{idx}].method must be a non-empty string")
    if not _is_non_empty_str(entry.get("fail_mode")):
        errors.append(f"{label}: public_contracts[{idx}].fail_mode must be a non-empty string")
    for list_key in ("forbids", "guarantees", "enforces"):
        if not _is_str_list(entry.get(list_key)):
            errors.append(f"{label}: public_contracts[{idx}].{list_key} must be a list of strings")
    for inv_id in entry.get("enforces") if isinstance(entry.get("enforces"), list) else ():
        if isinstance(inv_id, str) and inv_id not in declared:
            errors.append(f"{label}: public_contracts[{idx}] enforces undeclared invariant '{inv_id}'")
    return errors


def _validate_public_contracts(data: dict[str, Any], declared: set[str], label: str) -> list[str]:
    contracts = data.get("public_contracts")
    if not isinstance(contracts, list) or not contracts:
        return [f"{label}: 'public_contracts' must be a non-empty list"]
    errors: list[str] = []
    for idx, entry in enumerate(contracts):
        errors.extend(_validate_public_contract_entry(entry, idx, declared, label))
    return errors


def _validate_schema(data: Any, label: str) -> tuple[list[str], set[str]]:
    if not isinstance(data, dict):
        return [f"{label}: contract root must be a YAML mapping"], set()

    errors: list[str] = []
    for key in REQUIRED_TOP_KEYS:
        if key not in data:
            errors.append(f"{label}: missing required top-level key '{key}'")
    for key in ("component", "symbol", "intent"):
        if key in data and not _is_non_empty_str(data[key]):
            errors.append(f"{label}: '{key}' must be a non-empty string")
    if "adr" in data and not isinstance(data["adr"], list):
        errors.append(f"{label}: 'adr' must be a list when present")

    boundaries = data.get("boundaries")
    if not isinstance(boundaries, dict) or not _is_str_list(boundaries.get("forbidden_imports")):
        errors.append(f"{label}: 'boundaries.forbidden_imports' must be a list of strings")

    lifecycle = data.get("lifecycle")
    if not isinstance(lifecycle, dict) or not (
        _is_str_list(lifecycle.get("states")) and _is_str_list(lifecycle.get("forbidden_transitions"))
    ):
        errors.append(f"{label}: 'lifecycle.states' and 'lifecycle.forbidden_transitions' must be lists of strings")

    concurrency = data.get("concurrency")
    if not isinstance(concurrency, dict) or not (
        _is_non_empty_str(concurrency.get("model")) and _is_non_empty_str(concurrency.get("cleanup"))
    ):
        errors.append(f"{label}: 'concurrency.model' and 'concurrency.cleanup' must be non-empty strings")

    inv_errors, declared = _validate_invariants(data, label)
    errors.extend(inv_errors)
    errors.extend(_validate_public_contracts(data, declared, label))
    return errors, declared


def _find_module_file(src_dir: Path, parts: list[str]) -> tuple[Path, bool] | None:
    file_path = src_dir.joinpath(*parts).with_suffix(".py")
    if file_path.is_file():
        return file_path, False
    init_path = src_dir.joinpath(*parts, "__init__.py")
    if init_path.is_file():
        return init_path, True
    return None


def _parse_python_file(path: Path) -> tuple[ast.Module | None, str | None]:
    try:
        return ast.parse(path.read_text(encoding="utf-8"), filename=str(path)), None
    except SyntaxError as exc:
        return None, f"{path}:{exc.lineno}: syntax error ({exc.msg})"


def _resolve_symbol(src_dir: Path, symbol: str) -> tuple[Path, list[str], bool, ast.Module, set[str]] | str:
    parts = symbol.split(".")
    mod_match = _find_module_file(src_dir, parts)
    if mod_match is not None:
        mod_path, is_pkg = mod_match
        tree, err = _parse_python_file(mod_path)
        if err is not None or tree is None:
            return err or f"cannot parse {mod_path}"
        methods = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        return mod_path, parts, is_pkg, tree, methods

    if len(parts) < 2:
        return f"cannot resolve symbol '{symbol}' under {src_dir}"

    parent_parts, class_name = parts[:-1], parts[-1]
    parent_match = _find_module_file(src_dir, parent_parts)
    if parent_match is None:
        return f"cannot resolve module for symbol '{symbol}' under {src_dir}"

    mod_path, is_pkg = parent_match
    tree, err = _parse_python_file(mod_path)
    if err is not None or tree is None:
        return err or f"cannot parse {mod_path}"
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            methods = {item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
            return mod_path, parent_parts, is_pkg, tree, methods
    return f"class '{class_name}' not found in {mod_path}"


def _resolve_import_from(node: ast.ImportFrom, module_parts: list[str], is_pkg: bool) -> list[str]:
    if node.level == 0:
        base = node.module or ""
    else:
        pkg_parts = module_parts if is_pkg else module_parts[:-1]
        drop = node.level - 1
        prefix = pkg_parts[: len(pkg_parts) - drop] if drop <= len(pkg_parts) else []
        base = ".".join(prefix + ([node.module] if node.module else []))

    resolved: list[str] = []
    if base:
        resolved.append(base)
    for alias in node.names:
        if alias.name == "*":
            continue
        resolved.append(f"{base}.{alias.name}" if base else alias.name)
    return resolved


def _collect_imports(tree: ast.Module, module_parts: list[str], is_pkg: bool) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            for imp in _resolve_import_from(node, module_parts, is_pkg):
                found.append((node.lineno, imp))
    return found


def _is_invariant_mark_call(node: ast.Call) -> bool:
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != "invariant":
        return False
    owner = func.value
    if isinstance(owner, ast.Attribute) and owner.attr == "mark":
        return True
    return isinstance(owner, ast.Name) and owner.id == "mark"


def _collect_test_invariants(tests_dir: Path) -> tuple[set[str], list[str]]:
    found: set[str] = set()
    errors: list[str] = []
    if not tests_dir.is_dir():
        return found, [f"tests directory does not exist: {tests_dir}"]

    for py_file in sorted(tests_dir.rglob("*.py")):
        tree, err = _parse_python_file(py_file)
        if err is not None or tree is None:
            errors.append(err or f"{py_file}: cannot parse")
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not _is_invariant_mark_call(node):
                continue
            str_args = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
            if not str_args:
                errors.append(f"{py_file}:{node.lineno}: invariant mark missing string literal ID")
            else:
                found.update(str_args)
    return found, errors


def _check_contract_ast(data: dict[str, Any], src_dir: Path, label: str) -> list[str]:
    symbol = data["symbol"]
    resolved = _resolve_symbol(src_dir, symbol)
    if isinstance(resolved, str):
        return [f"{label}: {resolved}"]

    mod_path, mod_parts, is_pkg, tree, available_methods = resolved
    errors: list[str] = []
    for entry in data["public_contracts"]:
        method_name = entry["method"]
        if method_name not in available_methods:
            errors.append(f"{label}: method '{method_name}' not found on '{symbol}' in {mod_path}")

    forbidden = data["boundaries"]["forbidden_imports"]
    for lineno, imp in _collect_imports(tree, mod_parts, is_pkg):
        for rule in forbidden:
            if imp == rule or imp.startswith(f"{rule}."):
                errors.append(f"{label}: forbidden import '{imp}' (matches '{rule}') at {mod_path}:{lineno}")
    return errors


def validate_contracts(contracts_dir: Path, src_dir: Path, tests_dir: Path) -> list[str]:
    """Validate all YAML contracts, AST symbols/imports, and bidirectional INV-* test links."""
    if not contracts_dir.is_dir():
        return [f"contracts directory does not exist: {contracts_dir}"]

    yaml_files = sorted(contracts_dir.glob("*.yaml"))
    if not yaml_files:
        return [f"no contract *.yaml files found in {contracts_dir}"]

    errors: list[str] = []
    all_declared: dict[str, str] = {}
    for yaml_file in yaml_files:
        label = yaml_file.name
        try:
            data = yaml.safe_load(yaml_file.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{label}: invalid YAML ({exc})")
            continue

        schema_errors, declared = _validate_schema(data, label)
        errors.extend(schema_errors)
        for inv_id in declared:
            if inv_id in all_declared:
                errors.append(f"{label}: duplicate invariant '{inv_id}' (already declared in {all_declared[inv_id]})")
            else:
                all_declared[inv_id] = label
        if not schema_errors:
            errors.extend(_check_contract_ast(data, src_dir, label))

    tested_invariants, test_errors = _collect_test_invariants(tests_dir)
    errors.extend(test_errors)
    for inv_id in sorted(set(all_declared) - tested_invariants):
        errors.append(f"untested invariant '{inv_id}' declared in {all_declared[inv_id]}")
    for inv_id in sorted(tested_invariants - set(all_declared)):
        errors.append(f"unknown invariant '{inv_id}' referenced in tests but not declared in contracts")
    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for contract verification."""
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Validate OpenSpec Class/Module Contracts v2.")
    parser.add_argument("--contracts-dir", type=Path, default=repo_root / "openspec" / "contracts")
    parser.add_argument("--src-dir", type=Path, default=repo_root / "src")
    parser.add_argument("--tests-dir", type=Path, default=repo_root / "tests")
    args = parser.parse_args(argv)

    errors = validate_contracts(args.contracts_dir, args.src_dir, args.tests_dir)
    if errors:
        for err in errors:
            print(f"CONTRACT ERROR: {err}", file=sys.stderr)
        return 1
    print(f"Contracts OK ({len(list(args.contracts_dir.glob('*.yaml')))} contracts verified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
