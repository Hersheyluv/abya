# Roadmap

Phases 1 and 2 are complete as of this commit. This is the plan for the rest.

## Phase 1 — Requirements & scaffolding (done)
Problem formulation, functional scope, non-goals, repo/app/folder structure,
Django + Next.js skeletons, Dockerfile, README.

## Phase 2 — Mathematical modeling & architecture (done)
`docs/math-formulation.md`, `docs/backtracking-design.md`,
`docs/scoring-model.md`, `docs/architecture.md`, `docs/data-model.md` (+ real
Django models), real-shaped Python skeletons for
`scoring.py`/`backtracking.py`/`cpsat_model.py`/`benchmark.py`,
`docs/api-design.md`.

## Phase 3 — Wardrobe & profile APIs
- Implement DRF serializers for `StyleProfile`, `WardrobeItem`.
- Implement `WardrobeListCreateView`/`WardrobeDetailView`/`StyleProfileView` for
  real (currently `501` placeholders).
- Image upload handling (local storage dev, object storage prod).
- Postgres migrations; seed/fixture data for a demo wardrobe (~30-40 garments).
- Unit tests for serialization/validation.

## Phase 4 — Scoring engine
- Implement every `TODO` in `backend/scoring_app/scoring.py` per
  `docs/scoring-model.md`.
- Unit tests per sub-score with hand-computed expected values (colour wheel
  adjacency cases, Jaccard edge cases, occasion/weather boundary cases).
- Property tests: every sub-score stays in `[0,1]`; `compat_score` is additive
  in the declared weights.

## Phase 5 — Backtracking baseline
- Implement every `TODO` in `backend/optimization/backtracking.py`: candidate
  scoring/sorting, bound-pruning, leaf-score computation and best-candidate
  tracking.
- Unit tests on small hand-constructed wardrobes (≤ 10 garments, ≤ 3 days)
  with a manually verified true optimum.
- Confirm `states_explored` and pruning behave as documented in
  `docs/backtracking-design.md` §3 (regression-test the pruning actually
  reduces explored states vs. an unpruned control).

## Phase 6 — CP-SAT model
- Implement constraint C5 (no-duplicate-outfit) via `AddAllDifferent` on a
  per-day integer encoding, per `docs/math-formulation.md` §4.
- Populate `compat_scores` via `scoring_app.scoring.compat_score` using the
  category-pairwise approximation (`docs/scoring-model.md` §2).
- Implement the remaining infeasibility pre-checks in `_precheck_feasibility`.
- **Correctness tests:** run the same small instances from Phase 5 through
  `solve_two_stage` and assert the CP-SAT result's `(distinct_garments_used,
  total_compatibility_score)` matches the backtracking oracle's optimum
  exactly on every instance.
- Tests for each solver-status branch (`OPTIMAL`, `FEASIBLE` via an
  artificially tiny time limit, `INFEASIBLE` via a contradictory fixture,
  and the Stage-1-feasible-but-not-optimal downgrade rule).

## Phase 7 — Benchmarking
- Build `instance_factory` synthetic-data generators (random wardrobes at
  varying size, random day/occasion/weather sequences).
- Run `benchmark.run_scaling_sweep` across wardrobe sizes
  (e.g. 10/20/40/80/160) and day counts (e.g. 3/5/7/14); record time, states
  explored, feasibility, garment count, and score for both solvers.
- Produce the scaling-curve data backing the Optimization Lab charts and this
  project's headline "why CP-SAT" result.

## Phase 8 — Frontend integration
- Wire all seven screens (`frontend/app/*`) to the real API once Phases 3/6/7
  land: forms for closet/aesthetic/planner, the Outfit Board's per-garment
  score breakdown + lock/regenerate actions, and the Optimization Lab's
  comparison charts (reading Phase 7's benchmark data).
- Replace placeholder CSS Modules with real layout/visual design.

## Phase 9 — Integration & end-to-end testing
- Wardrobe Insights analytics endpoint + screen.
- End-to-end tests: create wardrobe -> create plan -> generate -> lock ->
  regenerate -> verify persisted `Outfit`/`OutfitItem` state matches solver
  output.
- Load/performance pass on `generate` for realistic wardrobe sizes.

## Phase 10 — Docs & deploy
- CI pipeline (lint + pytest + `next build`).
- Deploy backend (Docker image) + frontend (e.g. Vercel); configure CORS/env.
- Final pass on `README.md` and all `docs/` for accuracy against the shipped
  implementation.
