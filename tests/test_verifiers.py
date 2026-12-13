"""Unit and benchmark tests for step-level math and code verifiers."""

from proof_verifier.benchmark import run_benchmark
from proof_verifier.code_verifier import verify_python_solution
from proof_verifier.math_verifier import verify_math_proof


def test_valid_algebraic_derivation():
    steps = [
        {"expression": "2*x + 6 = 14", "operation": "init"},
        {"expression": "2*x = 8", "operation": "equivalence"},
        {"expression": "x = 4", "operation": "equivalence"},
    ]
    res = verify_math_proof(steps, ground_truth="x = 4")
    assert res.all_steps_valid is True
    assert res.final_answer_correct is True
    assert res.right_answer_flawed_reasoning is False
    assert res.first_error_step is None


def test_detects_right_answer_flawed_intermediate_math_step():
    # Double error that accidentally reaches correct final expression
    steps = [
        {"expression": "(x + 3)**2", "operation": "init"},
        {"expression": "x**2 - 6*x + 9", "operation": "equivalence"},
        {"expression": "x**2 + 6*x + 9", "operation": "equivalence"},
    ]
    res = verify_math_proof(steps, ground_truth="x**2 + 6*x + 9")
    assert res.all_steps_valid is False
    assert res.final_answer_correct is True
    assert res.right_answer_flawed_reasoning is True
    assert res.first_error_step == 1


def test_detects_dropped_root_when_dividing_by_variable_factor():
    steps = [
        {"expression": "x*(x - 5) = 0", "operation": "init"},
        {"expression": "x - 5 = 0", "operation": "equivalence"},
    ]
    res = verify_math_proof(steps, ground_truth="x = 5")
    assert res.all_steps_valid is False
    assert res.step_checks[1].error_type == "dropped_root"


def test_calculus_derivative_and_integral_steps():
    diff_res = verify_math_proof(
        [
            {"expression": "3*x**3 + 2*x", "operation": "init"},
            {"expression": "9*x**2 + 2", "operation": "diff"},
        ],
        ground_truth="9*x**2 + 2",
    )
    assert diff_res.all_steps_valid is True

    int_res = verify_math_proof(
        [
            {"expression": "6*x**2 + 4*x", "operation": "init"},
            {"expression": "2*x**3 + 2*x**2", "operation": "integrate"},
        ],
        ground_truth="2*x**3 + 2*x**2",
    )
    assert int_res.all_steps_valid is True


def test_code_verifier_flags_smoke_only_and_forbidden_ast():
    forbidden = "import os\ndef solve(x):\n    return x\n"
    res_bad = verify_python_solution(forbidden, "solve", [{"args": [1], "expected": 1}], [])
    assert res_bad.ast_clean is False
    assert "forbidden_import:os" in res_bad.ast_issues

    shortcut = "def two_sum(a):\n    if a == [1, 2]: return 3\n    if a == [2, 3]: return 5\n    if a == [0, 0]: return 0\n    return -1\n"
    res_shortcut = verify_python_solution(
        shortcut,
        "two_sum",
        [{"args": [[1, 2]], "expected": 3}],
        [{"args": [[4, 5]], "expected": 9}],
    )
    assert res_shortcut.right_answer_flawed_reasoning is True
    assert "lookup_table_shortcut_without_algorithm" in res_shortcut.ast_issues


def test_full_160_trace_benchmark():
    metrics = run_benchmark()
    assert metrics["total_traces"] == 160
    assert metrics["exact_classification_accuracy"] == 1.0
    assert metrics["rfar_detected_count"] == metrics["rfar_expected_count"] == 40
    assert metrics["flaw_f1"] == 1.0
