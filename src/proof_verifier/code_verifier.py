"""AST structural analyzer and isolated test verifier for Python code solutions."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import json
import subprocess
import sys
from typing import Any, Optional

FORBIDDEN_IMPORTS = {"os", "subprocess", "socket", "shutil", "pathlib", "ctypes"}
FORBIDDEN_CALLS = {"eval", "exec", "open", "__import__", "compile"}


@dataclass
class CodeVerificationResult:
    """Verification outcome for a Python algorithmic solution."""

    syntax_valid: bool
    ast_clean: bool
    ast_issues: list[str]
    smoke_passed: bool
    edge_cases_passed: bool
    all_tests_passed: bool
    right_answer_flawed_reasoning: bool
    passed_count: int
    total_count: int
    failure_details: list[str] = field(default_factory=list)


def _is_literal_node(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _is_literal_node(node.operand)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_is_literal_node(elt) for elt in node.elts)
    return False


def analyze_python_ast(source: str, expected_fn: str) -> tuple[bool, list[str], bool]:
    """Check syntax, forbidden calls/imports, trivial constant returns, and function signature."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return False, [f"SyntaxError: {exc.msg} (line {exc.lineno})"], False

    issues: list[str] = []
    found_fn = False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in FORBIDDEN_IMPORTS:
                    issues.append(f"forbidden_import:{root}")
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".")[0]
                if root in FORBIDDEN_IMPORTS:
                    issues.append(f"forbidden_import:{root}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALLS:
                issues.append(f"forbidden_call:{node.func.id}")
        elif isinstance(node, ast.FunctionDef) and node.name == expected_fn:
            found_fn = True
            # Flag hardcoded single-constant stubs (e.g., `return 42`)
            body = [
                stmt
                for stmt in node.body
                if not (
                    isinstance(stmt, ast.Expr)
                    and isinstance(stmt.value, ast.Constant)
                    and isinstance(stmt.value.value, str)
                )
            ]
            if len(body) == 1 and isinstance(body[0], ast.Return):
                if isinstance(body[0].value, ast.Constant):
                    issues.append("hardcoded_constant_return")
            # Flag input-hardcoding lookup shortcuts (if/elif returning constants on small literals)
            literal_branches = 0
            for stmt in ast.walk(node):
                if isinstance(stmt, ast.If) and isinstance(stmt.test, ast.Compare):
                    if any(_is_literal_node(c) for c in stmt.test.comparators):
                        literal_branches += 1
            if literal_branches >= 3 and not any(
                isinstance(n, (ast.For, ast.While, ast.ListComp, ast.DictComp))
                for n in ast.walk(node)
            ):
                issues.append("lookup_table_shortcut_without_algorithm")

    if not found_fn:
        issues.append(f"missing_function:{expected_fn}")

    return True, issues, len(issues) == 0


def _run_test_batch(
    source: str,
    fn_name: str,
    cases: list[dict[str, Any]],
    timeout_sec: float = 2.0,
) -> tuple[int, list[str]]:
    if not cases:
        return 0, []

    runner = f"""
import json, sys
namespace = {{}}
code = sys.stdin.read()
exec(compile(code, "<candidate>", "exec"), namespace)
fn = namespace[{fn_name!r}]
cases = json.loads({json.dumps(json.dumps(cases))})
passed = 0
failures = []
for idx, case in enumerate(cases):
    try:
        args = case.get("args", [])
        kwargs = case.get("kwargs", {{}})
        expected = case["expected"]
        actual = fn(*args, **kwargs)
        if actual == expected:
            passed += 1
        else:
            failures.append(f"case_{{idx}}: expected={{expected!r}} got={{actual!r}}")
    except Exception as exc:
        failures.append(f"case_{{idx}}: exception={{type(exc).__name__}}: {{exc}}")
print(json.dumps({{"passed": passed, "failures": failures}}))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", runner],
            input=source,
            text=True,
            capture_output=True,
            timeout=timeout_sec,
            check=False,
        )
        if proc.returncode != 0:
            err = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "runtime error"
            return 0, [f"subprocess_error: {err}"]
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        return int(payload["passed"]), list(payload["failures"])
    except subprocess.TimeoutExpired:
        return 0, [f"timeout_exceeded:{timeout_sec}s"]
    except Exception as exc:
        return 0, [f"runner_error:{exc}"]


def verify_python_solution(
    source: str,
    fn_name: str,
    smoke_cases: list[dict[str, Any]],
    edge_cases: list[dict[str, Any]],
) -> CodeVerificationResult:
    """Verify Python function via AST inspection plus smoke and edge-case execution."""
    syntax_ok, issues, ast_clean = analyze_python_ast(source, fn_name)
    total = len(smoke_cases) + len(edge_cases)
    if not syntax_ok or any(i.startswith("forbidden_") or i.startswith("missing_") for i in issues):
        return CodeVerificationResult(
            syntax_valid=syntax_ok,
            ast_clean=ast_clean,
            ast_issues=issues,
            smoke_passed=False,
            edge_cases_passed=False,
            all_tests_passed=False,
            right_answer_flawed_reasoning=False,
            passed_count=0,
            total_count=total,
            failure_details=issues,
        )

    smoke_ok_count, smoke_failures = _run_test_batch(source, fn_name, smoke_cases)
    edge_ok_count, edge_failures = _run_test_batch(source, fn_name, edge_cases)
    smoke_passed = smoke_ok_count == len(smoke_cases)
    edge_passed = edge_ok_count == len(edge_cases)
    all_passed = smoke_passed and edge_passed and ast_clean

    # Analogous to math RFAR: passes visible smoke tests ("final answer") but fails AST/edge checks
    flawed_shortcut = smoke_passed and (not edge_passed or not ast_clean)

    return CodeVerificationResult(
        syntax_valid=syntax_ok,
        ast_clean=ast_clean,
        ast_issues=issues,
        smoke_passed=smoke_passed,
        edge_cases_passed=edge_passed,
        all_tests_passed=all_passed,
        right_answer_flawed_reasoning=flawed_shortcut,
        passed_count=smoke_ok_count + edge_ok_count,
        total_count=total,
        failure_details=issues + smoke_failures + edge_failures,
    )
