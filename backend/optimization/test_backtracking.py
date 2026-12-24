"""
Tests for backend/optimization/backtracking.py.

Pure-function module (no Django ORM), run against small, hand-constructed
wardrobes (<=10 garments, <=3 days) where the true optimum is verified either
by hand (arithmetic spelled out in comments) or against an independent brute-
force enumeration oracle (`_brute_force_optimum` below -- simple itertools
enumeration + constraint filtering, trivially correct by inspection, and
structurally unrelated to the pruning/search code under test). See
docs/backtracking-design.md.
"""
import itertools
from unittest import mock

from optimization.backtracking import DaySpec, SolveConfig, solve
from scoring_app.scoring import GarmentLike, StyleProfileLike, compat_score, is_suitable


def make_garment(**overrides) -> GarmentLike:
    defaults = dict(
        id=1,
        category="top",
        colour_family="neutral",
        pattern="solid",
        style_tags=[],
        formality=2,
        weather_suitability=["mild-dry"],
        warmth_rating=3,
    )
    defaults.update(overrides)
    return GarmentLike(**defaults)


PROFILE = StyleProfileLike(preferred_colour_families=[], preferred_style_tags=[])


def _brute_force_optimum(days, wardrobe_by_category, style_profile, max_reuse, locks):
    """Independent reference oracle: enumerate every valid full assignment by
    brute force and return the true (distinct_count, score) optimum.

    Only tractable for the tiny instances used in these tests, which is the
    point -- it is a second, structurally independent way of computing the
    same answer the backtracking search claims to find.
    """
    all_slots = [(day.day_index, c) for day in days for c in day.required_categories]
    days_by_index = {d.day_index: d for d in days}

    per_slot_candidates = []
    for day_index, category in all_slots:
        day = days_by_index[day_index]
        locked = locks.get((day_index, category))
        candidates = [
            g
            for g in wardrobe_by_category.get(category, [])
            if is_suitable(g, day.occasion, day.weather_condition) and (locked is None or g.id == locked)
        ]
        per_slot_candidates.append(candidates)
        if not candidates:
            return None  # infeasible

    best = None
    for combo in itertools.product(*per_slot_candidates):
        assignment = dict(zip(all_slots, combo))

        usage_count: dict[int, int] = {}
        for g in combo:
            usage_count[g.id] = usage_count.get(g.id, 0) + 1
        if any(count > max_reuse.get(g_id, 0) for g_id, count in usage_count.items()):
            continue

        outfits = []
        for day in days:
            outfit = tuple(assignment[(day.day_index, c)].id for c in day.required_categories)
            outfits.append(outfit)
        if len(outfits) != len(set(outfits)):
            continue  # duplicate outfit (C5)

        total_score = 0.0
        for day in days:
            outfit_so_far = []
            for c in day.required_categories:
                g = assignment[(day.day_index, c)]
                score, _ = compat_score(g, outfit_so_far, day.occasion, day.weather_condition, style_profile)
                total_score += score
                outfit_so_far.append(g)

        candidate = (len(usage_count), total_score)
        if best is None or candidate[0] < best[0] or (candidate[0] == best[0] and candidate[1] > best[1]):
            best = candidate
    return best


def test_single_day_single_category_picks_best_scoring_garment():
    """1 day, 1 category, 3 candidates -- the optimum is whichever garment's
    occasion/weather fit is best (no outfit-dependence since there's no other
    category to interact with)."""
    tops = [
        make_garment(id=1, formality=2, warmth_rating=3),  # exact match: casual(2)/mild(3)
        make_garment(id=2, formality=4, warmth_rating=1),  # poor match
        make_garment(id=3, formality=1, warmth_rating=5),  # poor match
    ]
    days = [DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"])]
    result = solve(
        days=days,
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 3, 2: 3, 3: 3},
        locks={},
    )
    assert result.status == "optimal_for_search_space"
    assert result.distinct_garments_used == 1
    assert result.assignment[(1, "top")].id == 1
    # hand-computed: occasion_fit=1 (formality 2 == ideal casual formality 2),
    # weather_fit=1 (warmth 3 == ideal mild warmth 3, condition tag matches),
    # colour_harmony/style_match/pattern_compat=1 (empty outfit_so_far),
    # preference_match=0.5*0.4 (colour not preferred) + 0.5*0 (no preferred tags) = 0.2
    # weighted_total = 0.25+0.20+0.20+0.15+0.10+0.10*0.2 = 0.92
    expected_score, _ = compat_score(tops[0], [], "casual", "mild-dry", PROFILE)
    assert result.total_compatibility_score == expected_score
    assert expected_score == 0.92


def test_reuse_cap_forces_the_true_minimum_distinct_garment_count():
    """2 days, 2 categories/day. The top can be freely reused (max_reuse=2),
    but one of the two bottoms is capped at max_reuse=1, so it can cover only
    one of the two days -- the other day is forced onto the second bottom.
    True optimum (verified by brute force): 1 distinct top + 2 distinct
    bottoms = 3 distinct garments; no assignment honoring every hard
    constraint can do better."""
    tops = [make_garment(id=1, category="top", formality=2, warmth_rating=3)]
    bottoms = [
        make_garment(id=2, category="bottom", formality=2, warmth_rating=3),
        make_garment(id=3, category="bottom", formality=2, warmth_rating=2),
    ]
    days = [
        DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"]),
        DaySpec(day_index=2, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"]),
    ]
    wardrobe = {"top": tops, "bottom": bottoms}
    max_reuse = {1: 2, 2: 1, 3: 2}

    expected = _brute_force_optimum(days, wardrobe, PROFILE, max_reuse, {})
    result = solve(days=days, wardrobe_by_category=wardrobe, style_profile=PROFILE, max_reuse=max_reuse, locks={})

    assert expected == (3, result.total_compatibility_score)
    assert result.distinct_garments_used == 3
    assert (result.distinct_garments_used, result.total_compatibility_score) == expected
    assert result.assignment[(1, "top")].id == result.assignment[(2, "top")].id == 1


def test_no_duplicate_outfit_across_days_forces_a_second_garment():
    """2 days, 2 categories/day (top+bottom), only 1 top and 1 bottom available
    with enough reuse budget -- using the SAME top+bottom pair on both days
    would be a duplicate outfit (C5), so the true optimum must introduce a
    second garment in one category to break the tie, even though that costs
    Stage 1 one extra distinct garment."""
    tops = [make_garment(id=1, category="top")]
    bottoms = [
        make_garment(id=2, category="bottom"),
        make_garment(id=3, category="bottom"),
    ]
    days = [
        DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"]),
        DaySpec(day_index=2, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"]),
    ]
    result = solve(
        days=days,
        wardrobe_by_category={"top": tops, "bottom": bottoms},
        style_profile=PROFILE,
        max_reuse={1: 2, 2: 2, 3: 2},
        locks={},
    )
    assert result.status == "optimal_for_search_space"
    outfit_day1 = (result.assignment[(1, "top")].id, result.assignment[(1, "bottom")].id)
    outfit_day2 = (result.assignment[(2, "top")].id, result.assignment[(2, "bottom")].id)
    assert outfit_day1 != outfit_day2
    # true optimum uses both top (reused) and both bottoms -> 3 distinct garments
    assert result.distinct_garments_used == 3
    expected = _brute_force_optimum(
        days, {"top": tops, "bottom": bottoms}, PROFILE, {1: 2, 2: 2, 3: 2}, {}
    )
    assert (result.distinct_garments_used, result.total_compatibility_score) == expected


def test_locked_slot_forces_the_locked_garment():
    tops = [
        make_garment(id=1, formality=2, warmth_rating=3),
        make_garment(id=2, formality=2, warmth_rating=3),
    ]
    days = [DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"])]
    result = solve(
        days=days,
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1, 2: 1},
        locks={(1, "top"): 2},
    )
    assert result.assignment[(1, "top")].id == 2


def test_infeasible_when_no_suitable_garment_exists():
    tops = [make_garment(id=1, formality=5, warmth_rating=5)]  # wrong occasion/weather entirely
    days = [DaySpec(day_index=1, occasion="gym", weather_condition="hot-dry", required_categories=["top"])]
    result = solve(
        days=days,
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1},
        locks={},
    )
    assert result.status == "infeasible"
    assert result.assignment is None
    assert result.distinct_garments_used is None


def test_pruning_reduces_explored_states_vs_unpruned_control():
    """Regression test: with bound-pruning disabled, the same instance must
    explore at least as many states as with pruning enabled, and strictly more
    on an instance with a long, dominated branch."""
    tops = [make_garment(id=i, formality=2, warmth_rating=3) for i in range(1, 7)]
    bottoms = [make_garment(id=i, category="bottom", formality=2, warmth_rating=3) for i in range(7, 13)]
    days = [
        DaySpec(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"])
        for d in range(1, 4)
    ]
    wardrobe = {"top": tops, "bottom": bottoms}
    max_reuse = {g.id: 3 for g in tops + bottoms}

    pruned = solve(days=days, wardrobe_by_category=wardrobe, style_profile=PROFILE, max_reuse=max_reuse, locks={})

    with mock.patch("optimization.backtracking._bound_prunes", return_value=False):
        unpruned = solve(
            days=days, wardrobe_by_category=wardrobe, style_profile=PROFILE, max_reuse=max_reuse, locks={}
        )

    assert pruned.states_explored < unpruned.states_explored
    # pruning must not change the optimum it finds
    assert pruned.distinct_garments_used == unpruned.distinct_garments_used
    assert pruned.total_compatibility_score == unpruned.total_compatibility_score


def test_budget_exceeded_reports_best_found_so_far():
    tops = [make_garment(id=i, formality=2, warmth_rating=3) for i in range(1, 9)]
    bottoms = [make_garment(id=i, category="bottom", formality=2, warmth_rating=3) for i in range(9, 17)]
    days = [
        DaySpec(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"])
        for d in range(1, 4)
    ]
    max_reuse = {g_id: 3 for g_id in range(1, 17)}
    result = solve(
        days=days,
        wardrobe_by_category={"top": tops, "bottom": bottoms},
        style_profile=PROFILE,
        max_reuse=max_reuse,
        locks={},
        config=SolveConfig(max_states=50, time_limit_seconds=15.0),
    )
    assert result.status == "budget_exceeded"
    assert result.assignment is not None
