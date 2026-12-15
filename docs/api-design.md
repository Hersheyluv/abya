# API Design

All endpoints are under `/api/`, require authentication (session or token; see
`REST_FRAMEWORK` in `backend/config/settings.py`), and return JSON. Current
implementation status: routed and importable (`backend/wardrobe/urls.py`,
`backend/planning/urls.py`) with `501 Not Implemented` placeholder bodies;
real logic lands per `docs/roadmap.md`.

## Profile

### `GET /api/profile`
Returns the current user's `StyleProfile`.
```json
{
  "preferred_colour_families": ["navy", "earth-tones"],
  "preferred_style_tags": ["minimalist", "smart-casual"],
  "min_formality": 1,
  "max_formality": 4,
  "default_max_reuse_per_garment": 2
}
```

### `PUT /api/profile`
Request body: same shape as the GET response. Returns `200` with the updated
profile, or `400` with field-level validation errors.

## Wardrobe

### `GET /api/wardrobe`
Query params: `category`, `is_available`, `colour_family` (all optional
filters). Returns a list of `WardrobeItem`s.

### `POST /api/wardrobe`
Request body:
```json
{
  "name": "Navy Oxford Shirt",
  "category": "top",
  "colour": "navy blue",
  "colour_family": "navy",
  "pattern": "solid",
  "style_tags": ["formal", "minimalist"],
  "formality": 4,
  "season": "all",
  "weather_suitability": ["mild-cloudy", "cold-sunny"],
  "warmth_rating": 2,
  "is_available": true
}
```
Returns `201` with the created item (including its `id`), or `400` with
validation errors.

### `GET /api/wardrobe/{id}` / `PUT /api/wardrobe/{id}` / `DELETE /api/wardrobe/{id}`
Standard retrieve/update/delete of a single `WardrobeItem`, scoped to the
authenticated user. `DELETE` on an item referenced by a historical `OutfitItem`
returns `409 Conflict` (see `docs/data-model.md`'s note on `on_delete=PROTECT`).

## Plans

### `GET /api/plans` / `POST /api/plans`
`POST` body:
```json
{
  "name": "This work week",
  "start_date": "2026-12-21",
  "end_date": "2026-12-25",
  "days": [
    {"date": "2026-12-21", "occasion": "office", "weather_condition": "cold-cloudy", "required_categories": ["top", "bottom", "footwear"]},
    {"date": "2026-12-22", "occasion": "office", "weather_condition": "cold-rainy", "required_categories": ["top", "bottom", "footwear", "outerwear"]}
  ]
}
```
Creates an `OutfitPlan` + its `PlanDay`s in `draft` status (not yet solved).

### `GET /api/plans/{id}`
Returns the plan, its days, and (if solved) its `Outfit`/`OutfitItem`s with
`score_breakdown` per item.

### `POST /api/plans/{id}/generate`
Triggers `optimization.cpsat_model.solve_two_stage(...)` (see
`docs/architecture.md` §2). Response varies by solver status
(`docs/math-formulation.md` §6):

- `200` + plan body, `status: "optimal"` or `"feasible"`.
- `422` `{"status": "infeasible", "reason": "..."}` — human-readable conflicting
  constraint, from the solver's precheck or the `INFEASIBLE` CP-SAT status.
- `500` `{"status": "error", "reason": "..."}` — e.g. solver returned `UNKNOWN`.

### `POST /api/plans/{id}/lock`
Request body:
```json
{"day": "2026-12-22", "category": "footwear", "garment_id": 42}
```
Marks that slot locked; future `regenerate` calls fix
`x[d,c,g]=1` for it (constraint C6).

### `POST /api/plans/{id}/regenerate`
Same as `generate`, but seeds all currently-locked `OutfitItem`s as fixed
constraints before re-solving (see `backend/planning/views.py:PlanRegenerateView`).

## Analytics & Optimization Lab

### `GET /api/analytics/wardrobe`
Returns utilization counts per garment, colour/style tag distribution, and
category gaps (categories with few/no available garments), computed from
historical `OutfitItem` rows.

### `POST /api/optimizer/benchmark`
Request body: a wardrobe + day-list instance (optionally reusing an existing
plan's data via `plan_id`), delegated to `optimization.benchmark.run_comparison(...)`.
Response:
```json
{
  "wardrobe_size": 30,
  "num_days": 5,
  "backtracking": {"status": "optimal_for_search_space", "time_seconds": 1.82, "states_explored": 184032, "distinct_garments": 9, "score": 4.1},
  "cpsat": {"status": "optimal", "time_seconds": 0.09, "distinct_garments": 9, "score": 4.4}
}
```
Used directly by the Optimization Lab screen's comparison charts.
