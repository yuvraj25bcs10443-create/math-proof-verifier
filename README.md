# Step-Level Mathematical Proof & Code Verifier

![CI](https://github.com/yuvraj25bcs10443-create/math-proof-verifier/actions/workflows/ci.yml/badge.svg)

Automated process-supervision pipeline that decomposes mathematical derivations and Python algorithmic solutions into atomic checks, flagging dropped roots, algebraic leaps, AST shortcuts, and **"right final answer, flawed intermediate reasoning" (RFAR)** failures.

## Verified Benchmark (`160` Traces: `80` Math + `80` Python)
| Metric | Result |
| :--- | :--- |
| Exact Classification Accuracy | `100.0%` (`1.0`) |
| Flaw-Detection Precision / Recall / F1 | `1.0` / `1.0` / `1.0` |
| RFAR Cases Detected | `40 / 40` (`25.0%` of benchmark, `100%` recall) |

## Quickstart
```bash
pip install -r requirements.txt
pytest -v
PYTHONPATH=src python -m proof_verifier.benchmark
```
