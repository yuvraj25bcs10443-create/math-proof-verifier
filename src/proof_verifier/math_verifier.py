"""Symbolic step-level verifier for mathematical derivations using SymPy."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Iterable, Optional

import sympy as sp
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMATIONS = standard_transformations + (implicit_multiplication_application,)


@dataclass
class ProofStep:
    """Single atomic step in a mathematical chain-of-thought trace."""

    expression: str
    operation: str = "equivalence"
    variable: str = "x"
    note: str = ""


@dataclass
class StepCheck:
    """Verification outcome for one step transition."""

    step_index: int
    expression: str
    operation: str
    valid: bool
    error_type: Optional[str] = None
    reason: str = ""


@dataclass
class MathVerificationResult:
    """Overall verification result for a multi-step mathematical derivation."""

    all_steps_valid: bool
    final_answer_correct: bool
    right_answer_flawed_reasoning: bool
    first_error_step: Optional[int]
    step_checks: list[StepCheck] = field(default_factory=list)


def _safe_parse(text: str) -> sp.Basic:
    cleaned = text.strip().replace("^", "**")
    if "=" in cleaned:
        parts = cleaned.split("=")
        if len(parts) != 2:
            raise ValueError(f"Unsupported chained equality: {text}")
        lhs = parse_expr(parts[0], transformations=TRANSFORMATIONS)
        rhs = parse_expr(parts[1], transformations=TRANSFORMATIONS)
        return sp.Eq(lhs, rhs)
    return parse_expr(cleaned, transformations=TRANSFORMATIONS)


def _extract_solution_set(eq: sp.Eq, var: sp.Symbol) -> Optional[sp.Set]:
    try:
        sols = sp.solveset(eq, var, domain=sp.S.Reals)
        if isinstance(sols, sp.FiniteSet):
            return sols
        return None
    except Exception:
        return None


def _equations_equivalent(prev: sp.Eq, curr: sp.Eq, var: sp.Symbol) -> tuple[bool, Optional[str], str]:
    # Check direct symbolic proportionality / difference of (lhs - rhs)
    prev_diff = sp.simplify(prev.lhs - prev.rhs)
    curr_diff = sp.simplify(curr.lhs - curr.rhs)

    prev_sols = _extract_solution_set(prev, var)
    curr_sols = _extract_solution_set(curr, var)

    if prev_sols is not None and curr_sols is not None:
        if prev_sols == curr_sols:
            return True, None, "Solution sets over R match."
        if curr_sols.is_subset(prev_sols) and prev_sols != curr_sols:
            missing = prev_sols - curr_sols
            return False, "dropped_root", f"Dropped valid root(s): {missing}."
        if prev_sols.is_subset(curr_sols) and prev_sols != curr_sols:
            extra = curr_sols - prev_sols
            return False, "extraneous_root", f"Introduced extraneous root(s): {extra}."
        return False, "equation_mismatch", f"Solution set changed from {prev_sols} to {curr_sols}."

    if sp.simplify(prev_diff - curr_diff) == 0 or sp.simplify(prev_diff + curr_diff) == 0:
        return True, None, "Algebraic forms are equivalent."

    return False, "equation_mismatch", "Equations are not algebraically equivalent."


def _expressions_equivalent(prev: sp.Expr, curr: sp.Expr) -> tuple[bool, Optional[str], str]:
    try:
        diff = sp.simplify(prev - curr)
        if diff == 0:
            return True, None, "Expressions are algebraically identical."
        # Fallback numeric probe if symbolic simplify did not cancel radicals
        free = sorted(prev.free_symbols | curr.free_symbols, key=lambda s: s.name)
        if free:
            subs = {s: sp.Rational(3 + idx, 5) for idx, s in enumerate(free)}
            p_val = complex(prev.subs(subs).evalf())
            c_val = complex(curr.subs(subs).evalf())
            if abs(p_val - c_val) > 1e-7:
                return False, "algebraic_leap", f"Expressions differ numerically at probe point ({p_val} != {c_val})."
        return False, "algebraic_leap", f"Non-zero symbolic difference: {diff}."
    except Exception as exc:
        return False, "evaluation_error", f"Could not compare expressions: {exc}"


def _check_transition(prev: sp.Basic, curr: sp.Basic, operation: str, var_name: str) -> tuple[bool, Optional[str], str]:
    var = sp.Symbol(var_name)
    op = operation.lower().strip()

    if op in {"diff", "differentiate", "derivative"}:
        if isinstance(prev, sp.Expr) and isinstance(curr, sp.Expr):
            expected = sp.diff(prev, var)
            if sp.simplify(expected - curr) == 0:
                return True, None, f"Derivative wrt {var_name} verified."
            return False, "calculus_error", f"Expected derivative {expected}, got {curr}."
        return False, "calculus_error", "Derivative step requires scalar expressions."

    if op in {"integrate", "antiderivative"}:
        if isinstance(prev, sp.Expr) and isinstance(curr, sp.Expr):
            if sp.simplify(sp.diff(curr, var) - prev) == 0:
                return True, None, f"Antiderivative wrt {var_name} verified via differentiation."
            return False, "calculus_error", f"d/d{var_name}({curr}) != {prev}."
        return False, "calculus_error", "Integration step requires scalar expressions."

    if op in {"substitute", "eval"}:
        # Substitution allowed if numeric/final value matches or previous simplifies cleanly
        if isinstance(prev, sp.Expr) and isinstance(curr, sp.Expr):
            if prev.free_symbols and not curr.free_symbols:
                return True, None, "Value substitution applied."
            return _expressions_equivalent(prev, curr)

    # Default: equivalence / simplification / solve / factor / expand
    if isinstance(prev, sp.Eq) and isinstance(curr, sp.Eq):
        return _equations_equivalent(prev, curr, var)
    if isinstance(prev, sp.Expr) and isinstance(curr, sp.Expr):
        return _expressions_equivalent(prev, curr)

    # Equation -> explicit root expression (e.g., "x = 3" parsed as Eq vs "3")
    if isinstance(prev, sp.Eq) and not isinstance(curr, sp.Eq):
        sols = _extract_solution_set(prev, var)
        if sols is not None and sp.FiniteSet(curr) == sols:
            return True, None, "Extracted exact root from equation."
        return False, "root_extraction_error", f"Expression {curr} does not match full solution set {sols}."

    return False, "type_mismatch", f"Incompatible step types: {type(prev).__name__} -> {type(curr).__name__}."


def _check_final_answer(final_expr: str, ground_truth: str, var_name: str = "x") -> bool:
    try:
        pred = _safe_parse(final_expr)
        gt = _safe_parse(ground_truth)
        var = sp.Symbol(var_name)
        if isinstance(pred, sp.Eq) and isinstance(gt, sp.Eq):
            ok, _, _ = _equations_equivalent(pred, gt, var)
            return ok
        if isinstance(pred, sp.Expr) and isinstance(gt, sp.Expr):
            return sp.simplify(pred - gt) == 0
        if isinstance(pred, sp.Eq) and isinstance(gt, sp.Expr):
            sols = _extract_solution_set(pred, var)
            return sols is not None and sols == sp.FiniteSet(gt)
        if isinstance(gt, sp.Eq) and isinstance(pred, sp.Expr):
            sols = _extract_solution_set(gt, var)
            return sols is not None and sols == sp.FiniteSet(pred)
    except Exception:
        pass
    return re.sub(r"\s+", "", final_expr) == re.sub(r"\s+", "", ground_truth)


def verify_math_proof(
    steps: Iterable[ProofStep | dict],
    ground_truth: str,
    variable: str = "x",
) -> MathVerificationResult:
    """Verify each reasoning step in a mathematical derivation and compare against ground truth."""
    parsed_steps: list[ProofStep] = [
        s if isinstance(s, ProofStep) else ProofStep(**s) for s in steps
    ]
    if not parsed_steps:
        return MathVerificationResult(
            all_steps_valid=False,
            final_answer_correct=False,
            right_answer_flawed_reasoning=False,
            first_error_step=0,
            step_checks=[StepCheck(0, "", "init", False, "empty_trace", "No steps supplied.")],
        )

    checks: list[StepCheck] = []
    parsed_nodes: list[Optional[sp.Basic]] = []

    for idx, step in enumerate(parsed_steps):
        try:
            node = _safe_parse(step.expression)
            parsed_nodes.append(node)
        except Exception as exc:
            parsed_nodes.append(None)
            checks.append(
                StepCheck(
                    step_index=idx,
                    expression=step.expression,
                    operation=step.operation,
                    valid=False,
                    error_type="parse_error",
                    reason=f"Failed to parse expression: {exc}",
                )
            )
            continue

        if idx == 0:
            checks.append(
                StepCheck(
                    step_index=0,
                    expression=step.expression,
                    operation=step.operation,
                    valid=True,
                    reason="Initial problem statement parsed.",
                )
            )
            continue

        prev_node = parsed_nodes[idx - 1]
        if prev_node is None:
            checks.append(
                StepCheck(
                    step_index=idx,
                    expression=step.expression,
                    operation=step.operation,
                    valid=False,
                    error_type="upstream_parse_error",
                    reason="Cannot verify transition because previous step failed to parse.",
                )
            )
            continue

        valid, err_type, reason = _check_transition(
            prev_node, node, step.operation, step.variable or variable
        )
        checks.append(
            StepCheck(
                step_index=idx,
                expression=step.expression,
                operation=step.operation,
                valid=valid,
                error_type=err_type,
                reason=reason,
            )
        )

    first_error = next((c.step_index for c in checks if not c.valid), None)
    all_valid = first_error is None
    final_ok = _check_final_answer(parsed_steps[-1].expression, ground_truth, variable)
    rfar = final_ok and not all_valid

    return MathVerificationResult(
        all_steps_valid=all_valid,
        final_answer_correct=final_ok,
        right_answer_flawed_reasoning=rfar,
        first_error_step=first_error,
        step_checks=checks,
    )
