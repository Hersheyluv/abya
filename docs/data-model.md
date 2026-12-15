# Data Model

Real Django ORM classes live in `backend/wardrobe/models.py` and
`backend/planning/models.py`. This document is the ER-diagram companion.

## Entity-relationship diagram

```mermaid
erDiagram
    USER ||--o{ WARDROBE_ITEM : owns
    USER ||--|| STYLE_PROFILE : has
    USER ||--o{ OUTFIT_PLAN : creates

    STYLE_PROFILE {
        int id PK
        int user_id FK
        json preferred_colour_families
        json preferred_style_tags
        int min_formality
        int max_formality
        int default_max_reuse_per_garment
    }

    WARDROBE_ITEM {
        int id PK
        int user_id FK
        string name
        string category
        string colour
        string colour_family
        string pattern
        json style_tags
        int formality
        string season
        json weather_suitability
        int warmth_rating
        bool is_available
        int max_reuse_override
        string image
    }

    OUTFIT_PLAN ||--o{ PLAN_DAY : contains
    OUTFIT_PLAN {
        int id PK
        int user_id FK
        string name
        date start_date
        date end_date
        string status
        string solver_used
        int distinct_garments_used
        float total_compatibility_score
        float solve_time_seconds
    }

    PLAN_DAY ||--|| OUTFIT : produces
    PLAN_DAY {
        int id PK
        int plan_id FK
        date date
        string occasion
        string weather_condition
        json required_categories
    }

    OUTFIT ||--o{ OUTFIT_ITEM : contains
    OUTFIT {
        int id PK
        int plan_day_id FK
        float compatibility_score
        bool is_locked
    }

    OUTFIT_ITEM }o--|| WARDROBE_ITEM : references
    OUTFIT_ITEM {
        int id PK
        int outfit_id FK
        string category
        int garment_id FK
        bool is_locked
        json score_breakdown
    }

    WARDROBE_ITEM ||--o{ OUTFIT_ITEM : "appears in"
```

## Notes

- `StyleProfile` is one-to-one with `User` (Django's `AUTH_USER_MODEL`).
- `WardrobeItem.category` is restricted to the `Category` choices enum (`top`,
  `bottom`, `dress`, `outerwear`, `footwear`, `accessory`) — this is exactly the
  set `C` from `docs/math-formulation.md`.
- `PlanDay.required_categories` is the per-day template `R_d` from the math
  model, stored as JSON so different days in the same plan can use different
  templates (e.g. a "wedding" day needing `{dress, footwear, accessory}` vs. an
  "office" day needing `{top, bottom, footwear}`).
- `Outfit` and `OutfitItem` are populated only after a successful solve
  (`PlanGenerateView` / Phase 6); an `OutfitPlan` in `draft`/`solving`/
  `infeasible`/`error` status may have no `Outfit` rows yet.
- `OutfitItem.garment` uses `on_delete=PROTECT` so a user cannot delete a
  `WardrobeItem` that is referenced by a persisted historical plan without
  first handling that reference explicitly.
- `OutfitItem.score_breakdown` stores the six sub-scores from
  `docs/scoring-model.md` individually, feeding the Outfit Board's
  "why was this picked" UI.
