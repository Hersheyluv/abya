"""
Deterministic, rule-based compatibility scoring.

Implements the formula in docs/scoring-model.md. Shared by both
backend/optimization/backtracking.py and backend/optimization/cpsat_model.py
so the two solvers are compared on an identical objective (see
docs/architecture.md).

Numeric rule tables are TODO-stubbed in this skeleton; signatures and data
shapes are final and match docs/scoring-model.md exactly.
"""
from dataclasses import dataclass, field
from typing import Any

# --- Sub-score weights (docs/scoring-model.md §3) ---
DEFAULT_WEIGHTS: dict[str, float] = {
    "colour_harmony": 0.25,
    "style_match": 0.20,
    "occasion_fit": 0.20,
    "weather_fit": 0.15,
    "pattern_compat": 0.10,
    "preference_match": 0.10,
}

# 12-point colour wheel ordering used by colour_harmony (docs/scoring-model.md §4.1).
COLOUR_WHEEL: list[str] = [
    "red", "orange", "yellow", "green", "teal", "blue",
    "navy", "purple", "pink", "brown", "grey", "neutral",
]

# occasion -> ideal formality value, 1-5 (docs/scoring-model.md §4.3).
OCCASION_IDEAL_FORMALITY: dict[str, int] = {
    "office": 4,
    "wedding": 5,
    "gym": 1,
    "casual": 2,
    "date": 4,
    "travel": 2,
}

# temperature band -> ideal warmth rating, 1-5 (docs/scoring-model.md §4.4).
TEMPERATURE_IDEAL_WARMTH: dict[str, int] = {
    "cold": 5,
    "mild": 3,
    "hot": 1,
}


@dataclass
class GarmentLike:
    """Minimal structural shape scoring needs from a WardrobeItem.

    Decoupling from the Django model keeps scoring.py importable and testable
    without a database, and lets the backtracking/benchmark code construct
    lightweight in-memory fixtures.
    """

    id: int
    category: str
    colour_family: str
    pattern: str
    style_tags: list[str]
    formality: int
    weather_suitability: list[str]
    warmth_rating: int


@dataclass
class StyleProfileLike:
    preferred_colour_families: list[str] = field(default_factory=list)
    preferred_style_tags: list[str] = field(default_factory=list)


@dataclass
class ScoreBreakdown:
    colour_harmony: float
    style_match: float
    occasion_fit: float
    weather_fit: float
    pattern_compat: float
    preference_match: float

    def weighted_total(self, weights: dict[str, float] = DEFAULT_WEIGHTS) -> float:
        return (
            weights["colour_harmony"] * self.colour_harmony
            + weights["style_match"] * self.style_match
            + weights["occasion_fit"] * self.occasion_fit
            + weights["weather_fit"] * self.weather_fit
            + weights["pattern_compat"] * self.pattern_compat
            + weights["preference_match"] * self.preference_match
        )

    def as_dict(self) -> dict[str, float]:
        return {
            "colour_harmony": self.colour_harmony,
            "style_match": self.style_match,
            "occasion_fit": self.occasion_fit,
            "weather_fit": self.weather_fit,
            "pattern_compat": self.pattern_compat,
            "preference_match": self.preference_match,
        }


def colour_harmony(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Mean pairwise colour-wheel-adjacency score vs. already-chosen garments.

    See docs/scoring-model.md §4.1 for the adjacency table.
    """
    if not outfit_so_far:
        return 1.0
    # TODO: implement the wheel-distance lookup table from docs/scoring-model.md §4.1.
    raise NotImplementedError


def style_match(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Jaccard similarity of style_tags against already-chosen garments' tags."""
    if not outfit_so_far:
        return 1.0
    # TODO: implement Jaccard similarity per docs/scoring-model.md §4.2.
    raise NotImplementedError


def occasion_fit(garment: GarmentLike, occasion: str) -> float:
    """1 - normalized gap between garment formality and the occasion's ideal."""
    # TODO: implement per docs/scoring-model.md §4.3 using OCCASION_IDEAL_FORMALITY.
    raise NotImplementedError


def weather_fit(garment: GarmentLike, weather_condition: str) -> float:
    """0.6 * warmth_match + 0.4 * condition_match, per docs/scoring-model.md §4.4."""
    # TODO: parse weather_condition into (temperature_band, condition_tag) and
    # implement per docs/scoring-model.md §4.4 using TEMPERATURE_IDEAL_WARMTH.
    raise NotImplementedError


def pattern_compat(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Solids are safe; multiple clashing patterns are penalized."""
    # TODO: implement per docs/scoring-model.md §4.5.
    raise NotImplementedError


def preference_match(garment: GarmentLike, style_profile: StyleProfileLike) -> float:
    """0.5 * colour preference match + 0.5 * style-tag preference overlap."""
    # TODO: implement per docs/scoring-model.md §4.6.
    raise NotImplementedError


def compat_score(
    garment: GarmentLike,
    outfit_so_far: list[GarmentLike],
    occasion: str,
    weather_condition: str,
    style_profile: StyleProfileLike,
    weights: dict[str, float] = DEFAULT_WEIGHTS,
) -> tuple[float, ScoreBreakdown]:
    """compat_score[d,c,g] for one garment given the rest of that day's outfit.

    Returns (weighted_total, breakdown) so callers can persist the full
    per-sub-score breakdown on OutfitItem.score_breakdown (see
    backend/planning/models.py) for the Outfit Board's explainability UI.
    """
    breakdown = ScoreBreakdown(
        colour_harmony=colour_harmony(garment, outfit_so_far),
        style_match=style_match(garment, outfit_so_far),
        occasion_fit=occasion_fit(garment, occasion),
        weather_fit=weather_fit(garment, weather_condition),
        pattern_compat=pattern_compat(garment, outfit_so_far),
        preference_match=preference_match(garment, style_profile),
    )
    return breakdown.weighted_total(weights), breakdown


def is_suitable(garment: GarmentLike, occasion: str, weather_condition: str) -> bool:
    """Hard occasion/weather suitability mask: suitable[d,g] in docs/math-formulation.md §2.

    This is a HARD filter (pass/fail), distinct from occasion_fit/weather_fit,
    which grade *how well* an already-suitable garment fits (soft score).
    """
    # TODO: implement per docs/scoring-model.md §1 ("Hard" bullet list):
    # formality within the occasion's acceptable band, season/weather tag
    # match, warmth adequate for the forecast temperature band.
    raise NotImplementedError
