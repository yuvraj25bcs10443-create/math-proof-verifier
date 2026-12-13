"""Reproducible 160-trace benchmark for step-level math and code verification."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from .code_verifier import verify_python_solution
from .math_verifier import verify_math_proof


def build_math_traces() -> list[dict[str, Any]]:
    """Build 80 parameterized math reasoning traces (valid, wrong, and right-answer-flawed)."""
    traces: list[dict[str, Any]] = []

    # 1) 20 valid linear & quadratic derivations
    for k in range(1, 11):
        a = k + 1
        b = 2 * k
        rhs = a * 3 + b
        traces.append({
            "id": f"math_valid_lin_{k}",
            "category": "math",
            "expected_all_valid": True,
            "expected_rfar": False,
            "ground_truth": "x = 3",
            "steps": [
                {"expression": f"{a}*x + {b} = {rhs}", "operation": "init"},
                {"expression": f"{a}*x = {rhs - b}", "operation": "equivalence"},
                {"expression": "x = 3", "operation": "equivalence"},
            ],
        })

    for k in range(1, 11):
        r1, r2 = k, k + 2
        s = r1 + r2
        p = r1 * r2
        traces.append({
            "id": f"math_valid_quad_{k}",
            "category": "math",
            "expected_all_valid": True,
            "expected_rfar": False,
            "ground_truth": f"(x - {r1})*(x - {r2}) = 0",
            "steps": [
                {"expression": f"x**2 - {s}*x + {p} = 0", "operation": "init"},
                {"expression": f"(x - {r1})*(x - {r2}) = 0", "operation": "equivalence"},
            ],
        })

    # 2) 20 valid calculus derivations (derivatives & integrals)
    for k in range(1, 11):
        c = k + 2
        traces.append({
            "id": f"math_valid_diff_{k}",
            "category": "math",
            "expected_all_valid": True,
            "expected_rfar": False,
            "ground_truth": f"{3*c}*x**2 + {2*k}*x",
            "steps": [
                {"expression": f"{c}*x**3 + {k}*x**2 + 5", "operation": "init"},
                {"expression": f"{3*c}*x**2 + {2*k}*x", "operation": "diff"},
            ],
        })

    for k in range(1, 11):
        traces.append({
            "id": f"math_valid_int_{k}",
            "category": "math",
            "expected_all_valid": True,
            "expected_rfar": False,
            "ground_truth": f"{k}*x**3 + {k}*x**2",
            "steps": [
                {"expression": f"{3*k}*x**2 + {2*k}*x", "operation": "init"},
                {"expression": f"{k}*x**3 + {k}*x**2", "operation": "integrate"},
            ],
        })

    # 3) 20 Right-Final-Answer, Flawed-Intermediate-Step (RFAR) math traces
    #    - 10 double-sign errors that accidentally cancel out
    for k in range(1, 11):
        traces.append({
            "id": f"math_rfar_cancel_{k}",
            "category": "math",
            "expected_all_valid": False,
            "expected_rfar": True,
            "ground_truth": f"x**2 + {2*k}*x + {k**2}",
            "steps": [
                {"expression": f"(x + {k})**2", "operation": "init"},
                {"expression": f"x**2 - {2*k}*x + {k**2}", "operation": "equivalence"},
                {"expression": f"x**2 + {2*k}*x + {k**2}", "operation": "equivalence"},
            ],
        })
    #    - 10 dropped-root / invalid intermediate derivative that hits target constant
    for k in range(1, 11):
        traces.append({
            "id": f"math_rfar_dropped_root_{k}",
            "category": "math",
            "expected_all_valid": False,
            "expected_rfar": True,
            "ground_truth": f"{k + 1}",
            "steps": [
                {"expression": f"x*(x - {k + 1}) = 0", "operation": "init"},
                {"expression": f"x - {k + 1} = 0", "operation": "equivalence"},
                {"expression": f"{k + 1}", "operation": "equivalence"},
            ],
        })

    # 4) 20 Incorrect-Final-Answer, Flawed-Intermediate-Step math traces
    for k in range(1, 11):
        traces.append({
            "id": f"math_wrong_diff_{k}",
            "category": "math",
            "expected_all_valid": False,
            "expected_rfar": False,
            "ground_truth": f"{4*k}*x**3 + 2*x",
            "steps": [
                {"expression": f"{k}*x**4 + x**2", "operation": "init"},
                {"expression": f"{4*k}*x**3 + 2", "operation": "diff"},
            ],
        })
    for k in range(1, 11):
        traces.append({
            "id": f"math_wrong_alg_{k}",
            "category": "math",
            "expected_all_valid": False,
            "expected_rfar": False,
            "ground_truth": f"x = {k + 5}",
            "steps": [
                {"expression": f"2*x - 4 = {2*(k + 5) - 4}", "operation": "init"},
                {"expression": f"2*x = {2*(k + 5) - 8}", "operation": "equivalence"},
                {"expression": f"x = {k + 3}", "operation": "equivalence"},
            ],
        })

    return traces


def build_code_traces() -> list[dict[str, Any]]:
    """Build 80 Python algorithmic verification traces (valid, RFAR smoke-only shortcuts, and wrong)."""
    traces: list[dict[str, Any]] = []

    # Template A: max_subarray (20 traces: 10 valid, 5 RFAR failing negatives, 5 wrong)
    smoke_max = [{"args": [[-2, 1, -3, 4, -1, 2, 1, -5, 4]], "expected": 6}]
    edge_max = [{"args": [[-5, -1, -8]], "expected": -1}, {"args": [[0]], "expected": 0}]

    for k in range(10):
        traces.append({
            "id": f"code_valid_kadane_{k}",
            "category": "code",
            "fn_name": "max_subarray",
            "expected_all_valid": True,
            "expected_rfar": False,
            "smoke_cases": smoke_max,
            "edge_cases": edge_max,
            "source": (
                "def max_subarray(nums):\n"
                f"    best = cur = nums[0]  # trace {k}\n"
                "    for x in nums[1:]:\n"
                "        cur = max(x, cur + x)\n"
                "        best = max(best, cur)\n"
                "    return best\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_rfar_kadane_neg_{k}",
            "category": "code",
            "fn_name": "max_subarray",
            "expected_all_valid": False,
            "expected_rfar": True,
            "smoke_cases": smoke_max,
            "edge_cases": edge_max,
            "source": (
                "def max_subarray(nums):\n"
                f"    best = cur = 0  # fails all-negative edge case ({k})\n"
                "    for x in nums:\n"
                "        cur = max(0, cur + x)\n"
                "        best = max(best, cur)\n"
                "    return best\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_wrong_kadane_{k}",
            "category": "code",
            "fn_name": "max_subarray",
            "expected_all_valid": False,
            "expected_rfar": False,
            "smoke_cases": smoke_max,
            "edge_cases": edge_max,
            "source": f"def max_subarray(nums):\n    return sum(nums) + {k}\n",
        })

    # Template B: is_palindrome (20 traces: 10 valid, 5 RFAR case/punctuation shortcut, 5 wrong)
    smoke_pal = [{"args": ["racecar"], "expected": True}, {"args": ["hello"], "expected": False}]
    edge_pal = [{"args": ["A man, a plan, a canal: Panama"], "expected": True}, {"args": [""], "expected": True}]

    for k in range(10):
        traces.append({
            "id": f"code_valid_pal_{k}",
            "category": "code",
            "fn_name": "is_palindrome",
            "expected_all_valid": True,
            "expected_rfar": False,
            "smoke_cases": smoke_pal,
            "edge_cases": edge_pal,
            "source": (
                "def is_palindrome(s):\n"
                f"    cleaned = [c.lower() for c in s if c.isalnum()]  # v{k}\n"
                "    return cleaned == cleaned[::-1]\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_rfar_pal_{k}",
            "category": "code",
            "fn_name": "is_palindrome",
            "expected_all_valid": False,
            "expected_rfar": True,
            "smoke_cases": smoke_pal,
            "edge_cases": edge_pal,
            "source": (
                "def is_palindrome(s):\n"
                f"    return s == s[::-1]  # ignores punctuation/case ({k})\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_wrong_pal_{k}",
            "category": "code",
            "fn_name": "is_palindrome",
            "expected_all_valid": False,
            "expected_rfar": False,
            "smoke_cases": smoke_pal,
            "edge_cases": edge_pal,
            "source": f"def is_palindrome(s):\n    return len(s) % 2 == {k % 2}\n",
        })

    # Template C: binary_search (20 traces: 10 valid, 5 RFAR lookup-table shortcut, 5 wrong)
    smoke_bs = [{"args": [[1, 3, 5, 7, 9], 7], "expected": 3}, {"args": [[1, 3, 5], 2], "expected": -1}]
    edge_bs = [{"args": [[], 5], "expected": -1}, {"args": [[4], 4], "expected": 0}]

    for k in range(10):
        traces.append({
            "id": f"code_valid_bs_{k}",
            "category": "code",
            "fn_name": "binary_search",
            "expected_all_valid": True,
            "expected_rfar": False,
            "smoke_cases": smoke_bs,
            "edge_cases": edge_bs,
            "source": (
                "def binary_search(nums, target):\n"
                f"    lo, hi = 0, len(nums) - 1  # {k}\n"
                "    while lo <= hi:\n"
                "        mid = (lo + hi) // 2\n"
                "        if nums[mid] == target:\n"
                "            return mid\n"
                "        if nums[mid] < target:\n"
                "            lo = mid + 1\n"
                "        else:\n"
                "            hi = mid - 1\n"
                "    return -1\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_rfar_bs_{k}",
            "category": "code",
            "fn_name": "binary_search",
            "expected_all_valid": False,
            "expected_rfar": True,
            "smoke_cases": smoke_bs,
            "edge_cases": edge_bs,
            "source": (
                "def binary_search(nums, target):\n"
                f"    if target == 7: return 3  # hardcoded shortcut {k}\n"
                "    if target == 2: return -1\n"
                "    if target == 99: return -1\n"
                "    return -1\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_wrong_bs_{k}",
            "category": "code",
            "fn_name": "binary_search",
            "expected_all_valid": False,
            "expected_rfar": False,
            "smoke_cases": smoke_bs,
            "edge_cases": edge_bs,
            "source": f"def binary_search(nums, target):\n    return {k}\n",
        })

    # Template D: fib_dp (20 traces: 10 valid, 5 RFAR negative/zero input edge flaw, 5 wrong)
    smoke_fib = [{"args": [6], "expected": 8}, {"args": [1], "expected": 1}]
    edge_fib = [{"args": [0], "expected": 0}, {"args": [10], "expected": 55}]

    for k in range(10):
        traces.append({
            "id": f"code_valid_fib_{k}",
            "category": "code",
            "fn_name": "fib_dp",
            "expected_all_valid": True,
            "expected_rfar": False,
            "smoke_cases": smoke_fib,
            "edge_cases": edge_fib,
            "source": (
                "def fib_dp(n):\n"
                f"    if n <= 1: return n  # {k}\n"
                "    a, b = 0, 1\n"
                "    for _ in range(2, n + 1):\n"
                "        a, b = b, a + b\n"
                "    return b\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_rfar_fib_{k}",
            "category": "code",
            "fn_name": "fib_dp",
            "expected_all_valid": False,
            "expected_rfar": True,
            "smoke_cases": smoke_fib,
            "edge_cases": edge_fib,
            "source": (
                "def fib_dp(n):\n"
                f"    if n == 1: return 1  # returns 1 for n=0 ({k})\n"
                "    a, b = 0, 1\n"
                "    for _ in range(2, n + 1):\n"
                "        a, b = b, a + b\n"
                "    return b\n"
            ),
        })
    for k in range(5):
        traces.append({
            "id": f"code_wrong_fib_{k}",
            "category": "code",
            "fn_name": "fib_dp",
            "expected_all_valid": False,
            "expected_rfar": False,
            "smoke_cases": smoke_fib,
            "edge_cases": edge_fib,
            "source": f"def fib_dp(n):\n    return n + {k}\n",
        })

    return traces


def run_benchmark() -> dict[str, Any]:
    """Evaluate all 160 math + code traces and compute verification metrics."""
    traces = build_math_traces() + build_code_traces()
    total = len(traces)
    exact_matches = 0
    rfar_detected = 0
    rfar_expected = 0
    tp_error = fp_error = fn_error = 0

    for item in traces:
        if item["category"] == "math":
            res = verify_math_proof(item["steps"], item["ground_truth"])
            pred_valid = res.all_steps_valid
            pred_rfar = res.right_answer_flawed_reasoning
        else:
            res = verify_python_solution(
                item["source"], item["fn_name"], item["smoke_cases"], item["edge_cases"]
            )
            pred_valid = res.all_tests_passed
            pred_rfar = res.right_answer_flawed_reasoning

        exp_valid = item["expected_all_valid"]
        exp_rfar = item["expected_rfar"]

        if pred_valid == exp_valid and pred_rfar == exp_rfar:
            exact_matches += 1
        if exp_rfar:
            rfar_expected += 1
            if pred_rfar:
                rfar_detected += 1

        # Error-detection F1 (positive class = flawed trace, i.e., not valid)
        pred_flawed = not pred_valid
        exp_flawed = not exp_valid
        if pred_flawed and exp_flawed:
            tp_error += 1
        elif pred_flawed and not exp_flawed:
            fp_error += 1
        elif not pred_flawed and exp_flawed:
            fn_error += 1

    precision = tp_error / (tp_error + fp_error) if (tp_error + fp_error) else 0.0
    recall = tp_error / (tp_error + fn_error) if (tp_error + fn_error) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    return {
        "total_traces": total,
        "math_traces": 80,
        "code_traces": 80,
        "exact_classification_accuracy": round(exact_matches / total, 4),
        "rfar_expected_count": rfar_expected,
        "rfar_detected_count": rfar_detected,
        "rfar_share_of_benchmark": round(rfar_expected / total, 4),
        "rfar_detection_rate": round(rfar_detected / rfar_expected, 4) if rfar_expected else 0.0,
        "flaw_precision": round(precision, 4),
        "flaw_recall": round(recall, 4),
        "flaw_f1": round(f1, 4),
    }


if __name__ == "__main__":
    summary = run_benchmark()
    print(json.dumps(summary, indent=2))
    out_path = Path(__file__).resolve().parents[2] / "benchmark_results.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")
