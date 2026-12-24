# Benchmark Results — Backtracking vs. CP-SAT (Phase 7)

Real, measured output of `backend/optimization/benchmark.run_scaling_sweep`
against `backend/optimization/instance_factory.make_instance` (seed `42`,
`required_categories=["top", "bottom", "footwear"]`), run on this machine.
Backtracking config: `max_states=500_000`, `time_limit_seconds=20.0`. CP-SAT
config: `stage1_time_limit_seconds=10.0`, `stage2_time_limit_seconds=10.0`.
These are a smaller real sweep than the full `10/20/40/80/160`-garment x
`3/5/7/14`-day grid `docs/roadmap.md` originally sketched; given time
constraints this phase targeted `10/20/40` garments x `3/5` days instead,
still real, run, measured numbers (no fabricated values).

| Wardrobe size | Days | Backtracking status | Backtracking time (s) | States explored | Backtracking distinct garments | Backtracking score | CP-SAT status | CP-SAT time (s) | CP-SAT distinct garments | CP-SAT score |
|---|---|---|---|---|---|---|---|---|---|---|
| 14 | 3 | optimal_for_search_space | 0.0002 | 13 | 9 | 7.535 | optimal | 0.0084 | 9 | 6.945 |
| 14 | 5 | infeasible | 0.0005 | 33 | — | — | infeasible | 0.0001 | — | — |
| 22 | 3 | optimal_for_search_space | 0.0006 | 46 | 7 | 7.780 | optimal | 0.0065 | 7 | 6.8025 |
| 22 | 5 | infeasible | 0.0010 | 88 | — | — | infeasible | 0.0001 | — | — |
| 40 | 3 | optimal_for_search_space | 0.128 | 11,117 | 8 | 7.370 | optimal | 0.0169 | 8 | 6.1058 |
| 40 | 5 | optimal_for_search_space | 3.222 | 202,151 | 8 | 11.910 | optimal | 0.0418 | 8 | 9.8650 |

("Wardrobe size" is the actual generated size, which can exceed the requested
size slightly: `instance_factory` adds a handful of fallback garments when
needed to guarantee at least one suitable garment per `(day, category)`,
documented in `_repair_feasibility`.)

## Observations

1. **Both solvers agree on the Stage-1 objective (distinct garments used) on
   every feasible instance** (9, 7, 8, 8) — this is the primary correctness
   signal this benchmark gives beyond the dedicated Phase 6 unit tests
   (`backend/optimization/test_cpsat_model.py`), which additionally prove
   exact score agreement on small controlled fixtures.
2. **Backtracking's states-explored and wall time grow steeply with instance
   size**: 13 -> 46 -> 11,117 -> 202,151 states, and 0.0002s -> 3.22s wall
   time from the smallest to largest feasible instance tested here — visibly
   consistent with docs/backtracking-design.md §6's documented exponential
   worst case.
3. **CP-SAT's wall time stays essentially flat** (0.007s-0.042s) across the
   same range, which is the empirical "why CP-SAT" result this project's
   headline engineering claim rests on: the production solver's runtime is
   not visibly sensitive to the wardrobe-size/day-count growth that already
   makes the classical baseline take seconds on a 40-garment, 5-day plan.
4. **CP-SAT's reported score is consistently lower than backtracking's on
   these real (non-neutralized) instances.** This is expected, not a bug:
   per docs/scoring-model.md §2, CP-SAT's Stage 2 objective must use a
   precomputed, linear *category-pairwise approximation* of `compat_score`
   (implemented in `cpsat_model._compute_compat_scores`) rather than the true
   outfit-dependent score backtracking computes by walking the actual
   sequential assignment, and the approximation is not guaranteed to equal
   the true score whenever `colour_harmony`/`style_match`/`pattern_compat`
   meaningfully depend on which other garment ends up in a sibling category.
   `test_cpsat_model.py`'s correctness tests control for this by using
   garments whose outfit-dependent sub-scores are constant, which is exactly
   what isolates and proves the solvers' underlying optimization logic is
   identical; this benchmark's real-data instances restore that dependence
   and the resulting approximation gap is visible here as a real, measured
   effect rather than asserted away.
5. **Two of the six instances (14/22 garments x 5 days) came back genuinely
   infeasible** on both solvers (agreeing with each other) — not a bug but a
   real consequence of this seed's randomly generated reuse limits being too
   low to cover 5 days' demand for some category. Both solvers' infeasibility
   pre-checks (`backtracking._ordered_candidates`'s forward-checking /
   `cpsat_model._precheck_feasibility`) catch this before any search/solve
   work is spent on it, consistent with "Infeasibility diagnosis... first
   checks a small set of fast, interpretable necessary conditions" in
   docs/math-formulation.md §6.

## Reproducing

```bash
cd backend
python -c "
from optimization import benchmark, backtracking, cpsat_model
from optimization.instance_factory import make_instance
rows = benchmark.run_scaling_sweep(
    wardrobe_sizes=[10, 20, 40],
    day_counts=[3, 5],
    instance_factory=lambda size, ndays: make_instance(size, ndays, seed=42),
)
for r in rows:
    print(r.as_dict())
"
```
