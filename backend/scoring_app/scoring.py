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
    season: str = "all"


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


NEUTRAL_FAMILIES = frozenset({"grey", "neutral"})

_WHEEL_SIZE = len(COLOUR_WHEEL)
_WHEEL_INDEX: dict[str, int] = {name: i for i, name in enumerate(COLOUR_WHEEL)}


def _wheel_distance(family_a: str, family_b: str) -> int:
    """Shortest distance (0-6) between two colour families on the 12-point wheel."""
    ia, ib = _WHEEL_INDEX[family_a], _WHEEL_INDEX[family_b]
    diff = abs(ia - ib) % _WHEEL_SIZE
    return min(diff, _WHEEL_SIZE - diff)


def _pairwise_colour_score(family_a: str, family_b: str) -> float:
    """One pairwise lookup from the adjacency table in docs/scoring-model.md §4.1."""
    if family_a == family_b:
        return 1.0
    if family_a in NEUTRAL_FAMILIES or family_b in NEUTRAL_FAMILIES:
        return 0.9
    distance = _wheel_distance(family_a, family_b)
    if distance == 1:
        return 0.8
    if distance == 6:
        return 0.7
    if distance == 4:
        return 0.6
    return 0.3


def colour_harmony(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Mean pairwise colour-wheel-adjacency score vs. already-chosen garments.

    See docs/scoring-model.md §4.1 for the adjacency table.
    """
    if not outfit_so_far:
        return 1.0
    scores = [_pairwise_colour_score(garment.colour_family, other.colour_family) for other in outfit_so_far]
    return sum(scores) / len(scores)


def style_match(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Jaccard similarity of style_tags against already-chosen garments' tags."""
    if not outfit_so_far:
        return 1.0
    own_tags = set(garment.style_tags)
    other_tags: set[str] = set()
    for other in outfit_so_far:
        other_tags |= set(other.style_tags)
    union = own_tags | other_tags
    if not union:
        return 1.0
    intersection = own_tags & other_tags
    return min(1.0, max(0.0, len(intersection) / len(union)))


def occasion_fit(garment: GarmentLike, occasion: str) -> float:
    """1 - normalized gap between garment formality and the occasion's ideal."""
    ideal = OCCASION_IDEAL_FORMALITY[occasion]
    gap = abs(garment.formality - ideal)
    return min(1.0, max(0.0, 1 - gap / 4))


def weather_fit(garment: GarmentLike, weather_condition: str) -> float:
    """0.6 * warmth_match + 0.4 * condition_match, per docs/scoring-model.md §4.4.

    `weather_condition` is a composite "<temperature_band>-<condition_tag>" tag
    (e.g. "cold-rainy", matching docs/api-design.md's Day.weather_condition and
    WardrobeItem.weather_suitability entries). condition_match checks whether
    that same composite tag is one the garment is tagged suitable for.
    """
    temperature_band, _, _condition_tag = weather_condition.partition("-")
    ideal_warmth = TEMPERATURE_IDEAL_WARMTH[temperature_band]
    warmth_match = min(1.0, max(0.0, 1 - abs(garment.warmth_rating - ideal_warmth) / 4))
    condition_match = 1.0 if weather_condition in garment.weather_suitability else 0.5
    return 0.6 * warmth_match + 0.4 * condition_match


def pattern_compat(garment: GarmentLike, outfit_so_far: list[GarmentLike]) -> float:
    """Solids are safe; multiple clashing patterns are penalized.

    Literal branching per docs/scoring-model.md §4.5: zero other patterned
    garments -> 0.9; exactly one other patterned garment whose pattern
    *differs* from this one -> 0.5; every other case (two-plus other
    patterned garments, or exactly one other patterned garment with the
    *same* pattern) falls through to the 0.2 "clashing" branch.
    """
    if garment.pattern == "solid":
        return 1.0
    other_patterns = [other.pattern for other in outfit_so_far if other.pattern != "solid"]
    if not other_patterns:
        return 0.9
    if len(other_patterns) == 1 and other_patterns[0] != garment.pattern:
        return 0.5
    return 0.2


def preference_match(garment: GarmentLike, style_profile: StyleProfileLike) -> float:
    """0.5 * colour preference match + 0.5 * style-tag preference overlap."""
    colour_pref = 1.0 if garment.colour_family in style_profile.preferred_colour_families else 0.4
    preferred_tags = set(style_profile.preferred_style_tags)
    denominator = max(1, len(preferred_tags))
    overlap = len(set(garment.style_tags) & preferred_tags)
    style_pref = min(1.0, max(0.0, overlap / denominator))
    return 0.5 * colour_pref + 0.5 * style_pref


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


FORMALITY_BAND_TOLERANCE = 1
"""Hard formality band = ideal_formality +/- this, per docs/scoring-model.md §1's
"formality within the occasion's acceptable *range*" (wider than the "ideal"
value occasion_fit grades against -- see the "smart-casual top valid for
office but scores lower than a formal top" example in §2)."""

WARMTH_BAND_TOLERANCE = 1
"""Hard warmth band = ideal_warmth +/- this, matching §1's "warmth adequate
for the forecast temperature band" (adequate, not exact -- weather_fit grades
exactness as a soft gradient on top of this)."""


def is_suitable(garment: GarmentLike, occasion: str, weather_condition: str) -> bool:
    """Hard occasion/weather suitability mask: suitable[d,g] in docs/math-formulation.md §2.

    This is a HARD filter (pass/fail), distinct from occasion_fit/weather_fit,
    which grade *how well* an already-suitable garment fits (soft score).
    """
    ideal_formality = OCCASION_IDEAL_FORMALITY[occasion]
    if abs(garment.formality - ideal_formality) > FORMALITY_BAND_TOLERANCE:
        return False

    temperature_band, _, _condition_tag = weather_condition.partition("-")
    ideal_warmth = TEMPERATURE_IDEAL_WARMTH[temperature_band]
    if abs(garment.warmth_rating - ideal_warmth) > WARMTH_BAND_TOLERANCE:
        return False

    if weather_condition not in garment.weather_suitability and garment.season != "all":
        return False

    return True
