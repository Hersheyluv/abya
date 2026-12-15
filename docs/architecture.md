# System Architecture

## 1. Layering principle

DRF views are intentionally thin. They authenticate the request, load/validate
data, call a plain-Python **service module**, and serialize the result. No
optimization or scoring logic is ever written inline in a view — this keeps the
algorithmic core unit-testable in isolation (no Django test client / HTTP layer
needed) and keeps it reusable from the `optimizer/benchmark` endpoint, from
management commands, and from unit tests alike.

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js + TypeScript)"]
        UI1[Dashboard]
        UI2[My Closet]
        UI3[My Aesthetic]
        UI4[Outfit Planner]
        UI5[Outfit Board]
        UI6[Optimization Lab]
        UI7[Wardrobe Insights]
    end

    subgraph API["Django REST Framework — API views (thin)"]
        V1["wardrobe/views.py\n(profile, wardrobe CRUD)"]
        V2["planning/views.py\n(plans, generate, lock,\nregenerate, analytics, benchmark)"]
    end

    subgraph Services["Plain-Python service layer (no HTTP/ORM coupling beyond reads)"]
        S1["scoring_app/scoring.py\ncompat_score(d,c,g)"]
        S2["optimization/backtracking.py\nsearch(...) baseline solver"]
        S3["optimization/cpsat_model.py\nsolve_two_stage(...) CP-SAT solver"]
        S4["optimization/benchmark.py\nrun_comparison(...)"]
    end

    subgraph DB["PostgreSQL"]
        T1[(User / StyleProfile)]
        T2[(WardrobeItem)]
        T3[(OutfitPlan / PlanDay)]
        T4[(Outfit / OutfitItem)]
    end

    Client -- "fetch() JSON over HTTPS" --> API
    V1 --> DB
    V2 --> Services
    V2 --> DB
    S3 --> S1
    S2 --> S1
    S4 --> S2
    S4 --> S3
    Services --> DB
```

Key points this diagram encodes:
- `optimization/*` and `scoring_app/*` are **not** Django apps with their own
  URLs/views — they are imported by `planning/views.py` (see
  `backend/config/settings.py`'s comment on `INSTALLED_APPS`). This is the
  concrete enforcement of "optimization logic stays out of API views": the
  views call `solve_two_stage(...)` / `run_comparison(...)` as ordinary
  function calls and do nothing algorithmic themselves.
- `cpsat_model.py` and `backtracking.py` both depend on `scoring.py` for
  `compat_score`, so the score definition is defined exactly once and shared by
  both solvers — essential for the benchmark comparison in
  `docs/roadmap.md` Phase 7 to be apples-to-apples.
- `benchmark.py` depends on both solvers and is the only module that runs them
  side by side.

## 2. Request flow for the core use case (`POST /api/plans/{id}/generate`)

1. `planning/views.py:PlanGenerateView` loads the `OutfitPlan`, its `PlanDay`s,
   the user's available `WardrobeItem`s, and `StyleProfile`.
2. It calls `optimization.cpsat_model.solve_two_stage(plan_days, wardrobe, style_profile, locks)`.
3. That function calls `scoring_app.scoring.compat_score(...)` to precompute the
   `compat_score[d,c,g]` table, builds the Stage-1 model, solves it, builds the
   Stage-2 model with the frozen bound, solves it, and returns a structured
   result object (status, assignments, objective values, solve time).
4. The view persists `Outfit`/`OutfitItem` rows (with `score_breakdown` from
   scoring.py) and sets `OutfitPlan.status` per the status-mapping table in
   `docs/math-formulation.md` §6.
5. The view returns the serialized plan; the frontend's Outfit Board renders it.

## 3. Deployment shape

- `backend/Dockerfile` builds the Django/DRF + OR-Tools image; `gunicorn` serves
  it.
- PostgreSQL runs as a managed/separate service; connection params via
  `ABYA_DB_*` env vars.
- Frontend is a separate Next.js deployment (e.g. Vercel) talking to the backend
  over its public API origin (CORS configured via `django-cors-headers`).
- See `docs/roadmap.md` Phase 10 for CI/deploy specifics.
