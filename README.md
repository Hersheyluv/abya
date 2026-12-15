# ABYA — All 'Bout Your Aesthetics

A personalized wardrobe-intelligence platform that turns "what should I wear this
week?" into a genuine combinatorial optimization problem: given your digitized
wardrobe, your style preferences, and your upcoming occasions/weather, ABYA computes
a multi-day outfit plan that is valid, minimizes the number of distinct garments you
need to use, and — among all such minimal plans — maximizes an explainable
compatibility score.

This is not a shopping app and not an ML-trained stylist. Every recommendation is
traceable to an explicit rule or weight (see `docs/scoring-model.md`), and every plan
is produced by an exact solver (Google OR-Tools CP-SAT), benchmarked against a
hand-written backtracking baseline (see `docs/math-formulation.md` and
`docs/backtracking-design.md`).

## Problem statement (short version)

> Given a wardrobe, a style profile, and an n-day calendar of occasions/weather,
> assign one garment per required category per day such that every hard constraint
> (availability, occasion/weather suitability, reuse limits, no duplicate full
> outfits, user locks) is satisfied, first minimizing the number of distinct
> garments used across the whole plan, and then — subject to that minimum —
> maximizing total compatibility score.

See `docs/requirements.md` for the full formal statement, functional scope, and
explicit non-goals.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router) + TypeScript + CSS Modules |
| Backend | Python + Django + Django REST Framework |
| Database | PostgreSQL |
| Optimization | Google OR-Tools CP-SAT, plus a from-scratch backtracking baseline |

## Repository layout

```
abya/
├── backend/        Django project (apps: core, wardrobe, planning, optimization, scoring_app)
│   ├── config/      settings/urls/wsgi
│   ├── wardrobe/    WardrobeItem, StyleProfile models + API
│   ├── planning/    OutfitPlan/PlanDay/Outfit/OutfitItem models + API
│   ├── optimization/  backtracking.py, cpsat_model.py, benchmark.py (NOT exposed as views directly)
│   └── scoring_app/   scoring.py service module used by optimization + API serializers
├── frontend/       Next.js App Router skeleton (dashboard, closet, aesthetic, planner, board,
│                   optimization-lab, insights)
└── docs/           requirements, math formulation, scoring model, architecture, data model,
                    API design, roadmap
```

## Architecture & math model — quick links

- **Problem formulation & scope:** `docs/requirements.md`
- **CP-SAT mathematical model** (decision variables, constraints, two-stage objective,
  solver-status handling): `docs/math-formulation.md`
- **Backtracking baseline design** (pruning, complexity, when it's useful):
  `docs/backtracking-design.md`
- **Compatibility scoring model** (sub-scores, rule tables, default weights):
  `docs/scoring-model.md`
- **System architecture** (layered services, Mermaid diagram): `docs/architecture.md`
- **Data model** (Django models + ER diagram): `docs/data-model.md`
- **API design**: `docs/api-design.md`
- **Roadmap** (phases 3–10): `docs/roadmap.md`

In one sentence: the optimizer is modeled as a **constraint-satisfaction problem with
a lexicographic (strictly prioritized, two-stage) objective** — first minimize
distinct garments used, then maximize compatibility score subject to that minimum —
solved via two sequential CP-SAT solves, with a backtracking search used as an
independent correctness oracle on small instances and as the baseline in the
Optimization Lab's time/states-explored comparison.

## Quickstart

### Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
# configure Postgres via ABYA_DB_* env vars (see config/settings.py), then:
python manage.py migrate
python manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Status

Phase 1 (requirements, scaffolding) and Phase 2 (mathematical modeling, schema,
architecture, service skeletons) are complete. See `docs/roadmap.md` for Phases
3–10 (API implementation, scoring engine, backtracking, CP-SAT, benchmarking,
frontend integration, deployment).
