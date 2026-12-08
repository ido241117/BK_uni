# Benchmark instances

Realistic instances without a hand answer, shared by `evaluation/asp_speed_study` (speed of the
ASP versions) and `evaluation/solver_comparison` (optimized ASP vs CP-SAT).

| File | Role |
|---|---|
| `realistic.py` | `instances()`: R1 toy, R2 HCMUT demo student, R3 five synthetic students; `benchmark()`: those plus the 40 synthetic B cases |
| `describe.py` | prints the frozen benchmark's case mix and, per instance, the open elective candidates and the S2 lower bounds |
| `build.py` | builds `synthetic.json` from the synthetic records: records cut after k terms, kept when CP-SAT and the optimized ASP prove the same optimum |
| `synthetic.json` | the frozen synthetic cases (committed) |

```
cd pipeline
python -m evaluation.benchmark.build          # ~1 min, rewrites synthetic.json
python -m evaluation.benchmark.describe       # seconds, reads it
```

`evaluation/partial_record_testset/build.py` reuses the solve-and-filter step of `build.py`.
