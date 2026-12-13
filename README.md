# Step-Level Mathematical Proof & Code Verifier

Automated verification pipeline that decomposes mathematical derivations and Python algorithmic solutions into atomic checks, flagging flawed intermediate steps, dropped roots, AST shortcuts, and **"right final answer, flawed intermediate reasoning" (RFAR)** failures.

## Features
- **Symbolic Step Verification (`SymPy`):** Verifies algebraic equivalence, equation solution-set preservation (detecting dropped and extraneous roots), derivatives, and antiderivatives step by step.
- **Python AST & Isolated Execution (`ast` + `subprocess -I`):** Blocks unsafe imports/calls (`os`, `subprocess`, `eval`, `exec`), flags hardcoded/lookup-table shortcuts, and separates smoke tests from edge-case assertions.
- **160-Trace Evaluation Benchmark:** Evaluates 80 math reasoning traces and 80 algorithmic Python traces across valid, flawed, and RFAR failure modes.

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -v
PYTHONPATH=src python -m proof_verifier.benchmark
```
