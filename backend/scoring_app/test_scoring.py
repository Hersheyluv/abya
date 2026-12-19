"""
Tests for backend/scoring_app/scoring.py.

Pure-function module (no Django ORM involved), so these run without a
database. Each sub-score has at least one explicit, hand-computed example
(arithmetic spelled out in a comment) plus property-based tests asserting the
[0,1] range and the additive weighting of compat_score.
"""
import math

from scoring_app.scoring import (
    DEFAULT_WEIGHTS,
    GarmentLike,
    StyleProfileLike,
    colour_harmony,
    compat_score,
    is_suitable,
    occasion_fit,
    pattern_compat,
    preference_match,
    style_match,
    weather_fit,
)

try:
    from hypothesis import given, strategies as st

    HAVE_HYPOTHESIS = True
except ImportError:  # pragma: no cover - exercised only without hypothesis installed
    HAVE_HYPOTHESIS = False


def make_garment(**overrides) -> GarmentLike:
    defaults = dict(
        id=1,
        category="top",
        colour_family="red",
        pattern="solid",
        style_tags=["minimalist"],
        formality=3,
        weather_suitability=["mild-cloudy"],
        warmth_rating=3,
        season="all",
    )
    defaults.update(overrides)
    return GarmentLike(**defaults)


# --------------------------------------------------------------------------
# colour_harmony — hand-computed examples (docs/scoring-model.md §4.1)
# --------------------------------------------------------------------------

def test_colour_harmony_empty_outfit_is_neutral():
    g = make_garment(colour_family="red")
    assert colour_harmony(g, []) == 1.0


def test_colour_harmony_same_family_is_monochrome():
    # red vs red: same family -> table says 1.0 exactly.
    g = make_garment(colour_family="red")
    other = make_garment(colour_family="red")
    assert colour_harmony(g, [other]) == 1.0


def test_colour_harmony_neutral_pairing():
    # grey paired with anything -> 0.9, regardless of wheel distance.
    g = make_garment(colour_family="grey")
    other = make_garment(colour_family="red")
    assert colour_harmony(g, [other]) == 0.9


def test_colour_harmony_analogous():
    # Wheel order: red=0, orange=1 -> wheel distance = |0-1| = 1 -> analogous -> 0.8.
    g = make_garment(colour_family="red")
    other = make_garment(colour_family="orange")
    assert colour_harmony(g, [other]) == 0.8


def test_colour_harmony_complementary():
    # red=0, navy=6 -> distance = min(|0-6|, 12-|0-6|) = min(6, 6) = 6 -> complementary -> 0.7.
    g = make_garment(colour_family="red")
    other = make_garment(colour_family="navy")
    assert colour_harmony(g, [other]) == 0.7


def test_colour_harmony_triadic():
    # red=0, teal=4 -> distance = min(4, 8) = 4 -> triadic -> 0.6.
    g = make_garment(colour_family="red")
    other = make_garment(colour_family="teal")
    assert colour_harmony(g, [other]) == 0.6


def test_colour_harmony_everything_else():
    # red=0, purple=7 -> distance = min(7, 5) = 5 -> none of the named buckets -> 0.3.
    g = make_garment(colour_family="red")
    other = make_garment(colour_family="purple")
    assert colour_harmony(g, [other]) == 0.3


def test_colour_harmony_is_mean_of_pairwise_scores():
    # red vs [red (1.0), navy (0.7)] -> mean = (1.0 + 0.7) / 2 = 0.85.
    g = make_garment(colour_family="red")
    others = [make_garment(colour_family="red"), make_garment(colour_family="navy")]
    assert colour_harmony(g, others) == 0.85


# --------------------------------------------------------------------------
# style_match — hand-computed Jaccard examples (docs/scoring-model.md §4.2)
# --------------------------------------------------------------------------

def test_style_match_empty_outfit_is_neutral():
    g = make_garment(style_tags=["minimalist"])
    assert style_match(g, []) == 1.0


def test_style_match_identical_tags_is_one():
    # {"minimalist", "formal"} ∩ {"minimalist", "formal"} = 2 tags;
    # union = 2 tags -> Jaccard = 2 / 2 = 1.0.
    g = make_garment(style_tags=["minimalist", "formal"])
    other = make_garment(style_tags=["minimalist", "formal"])
    assert style_match(g, [other]) == 1.0


def test_style_match_disjoint_tags_is_zero():
    # {"minimalist"} ∩ {"edgy"} = 0; union = 2 -> Jaccard = 0 / 2 = 0.0.
    g = make_garment(style_tags=["minimalist"])
    other = make_garment(style_tags=["edgy"])
    assert style_match(g, [other]) == 0.0


def test_style_match_partial_overlap_worked_example():
    # g tags = {"minimalist", "formal"}; outfit_so_far tags = {"formal", "smart-casual"}.
    # intersection = {"formal"} -> size 1.
    # union = {"minimalist", "formal", "smart-casual"} -> size 3.
    # Jaccard = 1 / 3.
    g = make_garment(style_tags=["minimalist", "formal"])
    other = make_garment(style_tags=["formal", "smart-casual"])
    assert style_match(g, [other]) == 1 / 3


# --------------------------------------------------------------------------
# occasion_fit — hand-computed examples (docs/scoring-model.md §4.3)
# --------------------------------------------------------------------------

def test_occasion_fit_exact_match_is_one():
    # office ideal formality = 4; garment formality = 4 -> gap 0 -> fit = 1 - 0/4 = 1.0.
    g = make_garment(formality=4)
    assert occasion_fit(g, "office") == 1.0


def test_occasion_fit_worked_gap_example():
    # office ideal = 4; garment formality = 1 (e.g. gym wear) -> gap = 3.
    # fit = 1 - 3/4 = 0.25.
    g = make_garment(formality=1)
    assert occasion_fit(g, "office") == 0.25


def test_occasion_fit_max_gap_is_zero():
    # wedding ideal = 5; garment formality = 1 -> gap = 4 (max possible) -> fit = 0.0.
    g = make_garment(formality=1)
    assert occasion_fit(g, "wedding") == 0.0


# --------------------------------------------------------------------------
# weather_fit — hand-computed boundary examples (docs/scoring-model.md §4.4)
# --------------------------------------------------------------------------

def test_weather_fit_perfect_match():
    # cold -> ideal_warmth 5; garment warmth_rating = 5 -> warmth_match = 1 - 0/4 = 1.0.
    # "cold-rainy" is in weather_suitability -> condition_match = 1.0.
    # weather_fit = 0.6*1.0 + 0.4*1.0 = 1.0.
    g = make_garment(warmth_rating=5, weather_suitability=["cold-rainy"])
    assert weather_fit(g, "cold-rainy") == 1.0


def test_weather_fit_worked_partial_example():
    # cold -> ideal_warmth 5; garment warmth_rating = 3 -> gap 2 -> warmth_match = 1 - 2/4 = 0.5.
    # "cold-rainy" NOT in weather_suitability -> condition_match = 0.5.
    # weather_fit = 0.6*0.5 + 0.4*0.5 = 0.3 + 0.2 = 0.5.
    g = make_garment(warmth_rating=3, weather_suitability=["mild-cloudy"])
    assert weather_fit(g, "cold-rainy") == 0.5


def test_weather_fit_worst_case_is_zero():
    # hot -> ideal_warmth 1; garment warmth_rating = 5 -> gap 4 (max) -> warmth_match = 0.
    # condition not suited -> condition_match = 0.5.
    # weather_fit = 0.6*0 + 0.4*0.5 = 0.2.
    g = make_garment(warmth_rating=5, weather_suitability=[])
    assert weather_fit(g, "hot-sunny") == 0.2


# --------------------------------------------------------------------------
# pattern_compat (docs/scoring-model.md §4.5)
# --------------------------------------------------------------------------

def test_pattern_compat_solid_is_always_safe():
    g = make_garment(pattern="solid")
    other = make_garment(pattern="printed")
    assert pattern_compat(g, [other]) == 1.0


def test_pattern_compat_only_patterned_garment():
    g = make_garment(pattern="striped")
    assert pattern_compat(g, []) == 0.9
    solid_other = make_garment(pattern="solid")
    assert pattern_compat(g, [solid_other]) == 0.9


def test_pattern_compat_one_other_differing_pattern():
    g = make_garment(pattern="striped")
    other = make_garment(pattern="checked")
    assert pattern_compat(g, [other]) == 0.5


def test_pattern_compat_two_clashing_patterns():
    g = make_garment(pattern="striped")
    other_a = make_garment(pattern="checked")
    other_b = make_garment(pattern="printed")
    assert pattern_compat(g, [other_a, other_b]) == 0.2


# --------------------------------------------------------------------------
# preference_match — hand-computed example (docs/scoring-model.md §4.6)
# --------------------------------------------------------------------------

def test_preference_match_worked_example():
    # colour_family "navy" is in preferred_colour_families -> colour_pref = 1.0.
    # g.style_tags = {"minimalist", "edgy"}; preferred_style_tags = {"minimalist", "classic"}.
    # overlap = {"minimalist"} -> size 1; denom = max(1, 2) = 2 -> style_pref = 0.5.
    # preference_match = 0.5*1.0 + 0.5*0.5 = 0.75.
    g = make_garment(colour_family="navy", style_tags=["minimalist", "edgy"])
    profile = StyleProfileLike(
        preferred_colour_families=["navy"], preferred_style_tags=["minimalist", "classic"]
    )
    assert preference_match(g, profile) == 0.75


def test_preference_match_no_preferences_set():
    # No preferred tags at all -> denom = max(1, 0) = 1; overlap = 0 -> style_pref = 0.0.
    # colour_family not in (empty) preferred list -> colour_pref = 0.4.
    # preference_match = 0.5*0.4 + 0.5*0.0 = 0.2.
    g = make_garment(colour_family="navy", style_tags=["minimalist"])
    profile = StyleProfileLike(preferred_colour_families=[], preferred_style_tags=[])
    assert preference_match(g, profile) == 0.2


# --------------------------------------------------------------------------
# compat_score additivity in the declared weights (docs/scoring-model.md §2)
# --------------------------------------------------------------------------

def test_compat_score_is_weighted_sum_of_breakdown():
    g = make_garment(colour_family="red", formality=4, warmth_rating=3, pattern="striped")
    other = make_garment(colour_family="navy", pattern="checked")
    profile = StyleProfileLike(preferred_colour_families=["red"], preferred_style_tags=["minimalist"])
    total, breakdown = compat_score(g, [other], "office", "mild-cloudy", profile)
    expected = sum(DEFAULT_WEIGHTS[k] * v for k, v in breakdown.as_dict().items())
    assert math.isclose(total, expected, rel_tol=1e-9)
    assert math.isclose(sum(DEFAULT_WEIGHTS.values()), 1.0, rel_tol=1e-9)


# --------------------------------------------------------------------------
# is_suitable — hard mask boundary cases (docs/scoring-model.md §1)
# --------------------------------------------------------------------------

def test_is_suitable_true_when_everything_within_band():
    g = make_garment(formality=4, warmth_rating=5, weather_suitability=["cold-rainy"])
    assert is_suitable(g, "office", "cold-rainy") is True


def test_is_suitable_false_when_formality_too_far_from_ideal():
    # office ideal = 4; garment formality = 1 -> gap 3 > tolerance 1 -> unsuitable.
    g = make_garment(formality=1, warmth_rating=5, weather_suitability=["cold-rainy"])
    assert is_suitable(g, "office", "cold-rainy") is False


def test_is_suitable_false_when_warmth_inadequate():
    # cold ideal_warmth = 5; garment warmth_rating = 1 -> gap 4 > tolerance 1 -> unsuitable.
    g = make_garment(formality=4, warmth_rating=1, weather_suitability=["cold-rainy"])
    assert is_suitable(g, "office", "cold-rainy") is False


def test_is_suitable_true_for_all_season_garment_without_tag_match():
    g = make_garment(formality=4, warmth_rating=5, weather_suitability=[], season="all")
    assert is_suitable(g, "office", "cold-rainy") is True


def test_is_suitable_false_without_tag_match_and_non_all_season():
    g = make_garment(formality=4, warmth_rating=5, weather_suitability=[], season="summer")
    assert is_suitable(g, "office", "cold-rainy") is False


# --------------------------------------------------------------------------
# Property-based tests: every sub-score stays in [0, 1]; compat_score
# additivity holds across randomized valid inputs.
# --------------------------------------------------------------------------

COLOUR_FAMILIES = [
    "red", "orange", "yellow", "green", "teal", "blue",
    "navy", "purple", "pink", "brown", "grey", "neutral",
]
PATTERNS = ["solid", "striped", "checked", "printed", "textured"]
OCCASIONS = ["office", "wedding", "gym", "casual", "date", "travel"]
WEATHER_CONDITIONS = [
    f"{band}-{cond}"
    for band in ("cold", "mild", "hot")
    for cond in ("sunny", "cloudy", "rainy", "snowy")
]

if HAVE_HYPOTHESIS:
    garment_strategy = st.builds(
        GarmentLike,
        id=st.integers(min_value=1, max_value=1000),
        category=st.just("top"),
        colour_family=st.sampled_from(COLOUR_FAMILIES),
        pattern=st.sampled_from(PATTERNS),
        style_tags=st.lists(st.sampled_from(["minimalist", "formal", "edgy", "classic", "sporty"]), max_size=4),
        formality=st.integers(min_value=1, max_value=5),
        weather_suitability=st.lists(st.sampled_from(WEATHER_CONDITIONS), max_size=4),
        warmth_rating=st.integers(min_value=1, max_value=5),
        season=st.sampled_from(["all", "summer", "winter", "monsoon"]),
    )
    profile_strategy = st.builds(
        StyleProfileLike,
        preferred_colour_families=st.lists(st.sampled_from(COLOUR_FAMILIES), max_size=4),
        preferred_style_tags=st.lists(st.sampled_from(["minimalist", "formal", "edgy", "classic", "sporty"]), max_size=4),
    )

    @given(
        g=garment_strategy,
        outfit=st.lists(garment_strategy, max_size=4),
        occasion=st.sampled_from(OCCASIONS),
        weather=st.sampled_from(WEATHER_CONDITIONS),
        profile=profile_strategy,
    )
    def test_property_all_subscores_in_unit_interval(g, outfit, occasion, weather, profile):
        total, breakdown = compat_score(g, outfit, occasion, weather, profile)
        for value in breakdown.as_dict().values():
            assert -1e-9 <= value <= 1 + 1e-9
        assert -1e-9 <= total <= 1 + 1e-9

    @given(
        g=garment_strategy,
        outfit=st.lists(garment_strategy, max_size=4),
        occasion=st.sampled_from(OCCASIONS),
        weather=st.sampled_from(WEATHER_CONDITIONS),
        profile=profile_strategy,
    )
    def test_property_compat_score_is_additive_in_weights(g, outfit, occasion, weather, profile):
        total, breakdown = compat_score(g, outfit, occasion, weather, profile)
        expected = sum(DEFAULT_WEIGHTS[k] * v for k, v in breakdown.as_dict().items())
        assert math.isclose(total, expected, rel_tol=1e-9, abs_tol=1e-12)

else:  # pragma: no cover - fallback when hypothesis is unavailable

    import itertools
    import random

    def test_property_all_subscores_in_unit_interval_fallback():
        rng = random.Random(0)
        profile = StyleProfileLike(preferred_colour_families=["red"], preferred_style_tags=["minimalist"])
        for _ in range(200):
            g = make_garment(
                colour_family=rng.choice(COLOUR_FAMILIES),
                pattern=rng.choice(PATTERNS),
                style_tags=rng.sample(["minimalist", "formal", "edgy"], k=rng.randint(0, 3)),
                formality=rng.randint(1, 5),
                weather_suitability=rng.sample(WEATHER_CONDITIONS, k=rng.randint(0, 3)),
                warmth_rating=rng.randint(1, 5),
            )
            outfit = [g]
            occasion = rng.choice(OCCASIONS)
            weather = rng.choice(WEATHER_CONDITIONS)
            total, breakdown = compat_score(g, outfit, occasion, weather, profile)
            for value in breakdown.as_dict().values():
                assert 0 - 1e-9 <= value <= 1 + 1e-9
            assert 0 - 1e-9 <= total <= 1 + 1e-9

    def test_property_compat_score_is_additive_in_weights_fallback():
        rng = random.Random(1)
        profile = StyleProfileLike(preferred_colour_families=["navy"], preferred_style_tags=["classic"])
        for _ in range(200):
            g = make_garment(
                colour_family=rng.choice(COLOUR_FAMILIES),
                pattern=rng.choice(PATTERNS),
                formality=rng.randint(1, 5),
                warmth_rating=rng.randint(1, 5),
            )
            total, breakdown = compat_score(g, [], rng.choice(OCCASIONS), rng.choice(WEATHER_CONDITIONS), profile)
            expected = sum(DEFAULT_WEIGHTS[k] * v for k, v in breakdown.as_dict().items())
            assert math.isclose(total, expected, rel_tol=1e-9, abs_tol=1e-12)
