"""
Synthetic-data generators for benchmark.py's scaling sweep (docs/roadmap.md
Phase 7). Produces random-but-reproducible (seeded) wardrobes and day
sequences shaped like `cpsat_model.solve_two_stage`'s/`backtracking.solve`'s
inputs.
"""
import random

from scoring_app.scoring import (
    OCCASION_IDEAL_FORMALITY,
    TEMPERATURE_IDEAL_WARMTH,
    GarmentLike,
    StyleProfileLike,
    is_suitable,
)

from . import cpsat_model

CATEGORIES = ["top", "bottom", "footwear"]
COLOUR_FAMILIES = ["red", "orange", "yellow", "green", "teal", "blue", "navy", "purple", "pink", "brown", "grey", "neutral"]
PATTERNS = ["solid", "striped", "floral", "checked"]
STYLE_TAGS_POOL = ["minimalist", "streetwear", "formal", "sporty", "bohemian"]
OCCASIONS = ["office", "casual", "date", "travel"]
WEATHER_CONDITIONS = ["mild-dry", "cold-rainy", "hot-dry", "mild-rainy"]


def make_instance(
    wardrobe_size: int,
    num_days: int,
    seed: int = 0,
    required_categories: list[str] = ("top", "bottom", "footwear"),
) -> tuple[
    list[cpsat_model.DaySpec],
    dict[str, list[GarmentLike]],
    StyleProfileLike,
    dict[int, int],
    dict[tuple[int, str], int],
]:
    """Builds a random instance with roughly `wardrobe_size` total garments
    spread evenly across `required_categories`, and `num_days` of random
    occasion/weather, all requiring the same category template (so the
    scaling sweep's instances are directly comparable and C5's AddAllDifferent
    grouping applies uniformly).
    """
    rng = random.Random(seed)
    required_categories = list(required_categories)
    garments_per_category = max(1, wardrobe_size // len(required_categories))

    wardrobe_by_category: dict[str, list[GarmentLike]] = {c: [] for c in required_categories}
    next_id = 1
    max_reuse: dict[int, int] = {}
    for category in required_categories:
        for _ in range(garments_per_category):
            g = GarmentLike(
                id=next_id,
                category=category,
                colour_family=rng.choice(COLOUR_FAMILIES),
                pattern=rng.choice(PATTERNS),
                style_tags=rng.sample(STYLE_TAGS_POOL, k=rng.randint(0, 2)),
                formality=rng.randint(1, 5),
                weather_suitability=rng.sample(WEATHER_CONDITIONS, k=rng.randint(1, len(WEATHER_CONDITIONS))),
                warmth_rating=rng.randint(1, 5),
            )
            wardrobe_by_category[category].append(g)
            max_reuse[next_id] = rng.randint(max(1, num_days // 3), max(1, num_days))
            next_id += 1

    days = [
        cpsat_model.DaySpec(
            day_index=d,
            occasion=rng.choice(OCCASIONS),
            weather_condition=rng.choice(WEATHER_CONDITIONS),
            required_categories=required_categories,
        )
        for d in range(1, num_days + 1)
    ]

    style_profile = StyleProfileLike(
        preferred_colour_families=rng.sample(COLOUR_FAMILIES, k=2),
        preferred_style_tags=rng.sample(STYLE_TAGS_POOL, k=2),
    )

    next_id = _repair_feasibility(days, wardrobe_by_category, max_reuse, next_id, num_days)

    return days, wardrobe_by_category, style_profile, max_reuse, {}


def _repair_feasibility(
    days: list[cpsat_model.DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    max_reuse: dict[int, int],
    next_id: int,
    num_days: int,
) -> int:
    """Guarantees at least one suitable garment per (day, category) by adding a
    small number of fallback garments (exactly matching the day's ideal
    formality/warmth) wherever random generation happened to leave a category
    uncovered, rather than mutating existing garments (which could silently
    break suitability some *other* day already relied on).

    One fallback garment is added per distinct (category, ideal_formality,
    ideal_warmth) combination actually needed, and reused across every day
    sharing that combination, so this adds only a handful of extra garments
    regardless of plan length.
    """
    fallback_by_key: dict[tuple[str, int, int], int] = {}
    for day in days:
        ideal_formality = OCCASION_IDEAL_FORMALITY[day.occasion]
        temperature_band, _, _ = day.weather_condition.partition("-")
        ideal_warmth = TEMPERATURE_IDEAL_WARMTH[temperature_band]
        for category in day.required_categories:
            candidates = wardrobe_by_category.setdefault(category, [])
            if any(is_suitable(g, day.occasion, day.weather_condition) for g in candidates):
                continue
            key = (category, ideal_formality, ideal_warmth)
            if key not in fallback_by_key:
                fallback = GarmentLike(
                    id=next_id,
                    category=category,
                    colour_family="neutral",
                    pattern="solid",
                    style_tags=[],
                    formality=ideal_formality,
                    weather_suitability=list(WEATHER_CONDITIONS),
                    warmth_rating=ideal_warmth,
                )
                candidates.append(fallback)
                max_reuse[next_id] = num_days
                fallback_by_key[key] = next_id
                next_id += 1
    return next_id
