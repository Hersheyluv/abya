"""
Tests for backend/optimization/cpsat_model.py.

The central claim under test: on small instances, the CP-SAT two-stage model
reaches the exact same (distinct_garments_used, total_compatibility_score)
optimum as the independent backtracking oracle (backend/optimization/backtracking.py),
per docs/roadmap.md Phase 6's test plan. Test fixtures use garments with
identical colour_family/pattern/style_tags so the outfit-dependent sub-scores
(colour_harmony, style_match, pattern_compat) are constant regardless of which
other garment fills a sibling slot -- this removes the only source of
divergence between CP-SAT's precomputed category-pairwise *approximation* of
compat_score and the backtracking search's exact, sequential computation, so
an exact match is a meaningful, apples-to-apples assertion rather than an
artifact of the approximation. Because CP-SAT's Stage 2 objective is scaled to
integers internally (see `_compute_compat_scores`/`solve_two_stage`), the
score comparison allows for float rounding at the 1e-6 scale the model uses
internally; the distinct-garment-count comparison is an exact integer match.
"""
from optimization import backtracking, cpsat_model
from scoring_app.scoring import GarmentLike, StyleProfileLike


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


def _run_both_solvers(days_kwargs: list[dict], wardrobe_by_category, max_reuse, locks=None):
    locks = locks or {}
    bt_days = [backtracking.DaySpec(**kw) for kw in days_kwargs]
    cp_days = [cpsat_model.DaySpec(**kw) for kw in days_kwargs]

    bt_result = backtracking.solve(
        days=bt_days,
        wardrobe_by_category=wardrobe_by_category,
        style_profile=PROFILE,
        max_reuse=max_reuse,
        locks=locks,
    )
    cp_result = cpsat_model.solve_two_stage(
        days=cp_days,
        wardrobe_by_category=wardrobe_by_category,
        style_profile=PROFILE,
        max_reuse=max_reuse,
        locks=locks,
    )
    return bt_result, cp_result


def test_cpsat_matches_backtracking_oracle_single_category():
    tops = [
        make_garment(id=1, formality=2, warmth_rating=3),
        make_garment(id=2, formality=4, warmth_rating=1),
        make_garment(id=3, formality=1, warmth_rating=5),
    ]
    wardrobe = {"top": tops}
    max_reuse = {1: 3, 2: 3, 3: 3}
    days_kwargs = [
        dict(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"]),
    ]

    bt_result, cp_result = _run_both_solvers(days_kwargs, wardrobe, max_reuse)

    assert cp_result.plan_status == "optimal"
    assert cp_result.distinct_garments_used == bt_result.distinct_garments_used == 1
    assert round(cp_result.total_compatibility_score, 6) == round(bt_result.total_compatibility_score, 6)
    assert cp_result.assignment[(1, "top")].id == bt_result.assignment[(1, "top")].id == 1


def test_cpsat_matches_backtracking_oracle_reuse_cap_forces_three_garments():
    tops = [make_garment(id=1, category="top", formality=2, warmth_rating=3)]
    bottoms = [
        make_garment(id=2, category="bottom", formality=2, warmth_rating=3),
        make_garment(id=3, category="bottom", formality=2, warmth_rating=2),
    ]
    wardrobe = {"top": tops, "bottom": bottoms}
    max_reuse = {1: 2, 2: 1, 3: 2}
    days_kwargs = [
        dict(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"])
        for d in (1, 2)
    ]

    bt_result, cp_result = _run_both_solvers(days_kwargs, wardrobe, max_reuse)

    assert cp_result.plan_status == "optimal"
    assert cp_result.distinct_garments_used == bt_result.distinct_garments_used == 3
    assert round(cp_result.total_compatibility_score, 6) == round(bt_result.total_compatibility_score, 6)


def test_cpsat_matches_backtracking_oracle_no_duplicate_outfit():
    tops = [make_garment(id=1, category="top")]
    bottoms = [
        make_garment(id=2, category="bottom"),
        make_garment(id=3, category="bottom"),
    ]
    wardrobe = {"top": tops, "bottom": bottoms}
    max_reuse = {1: 2, 2: 2, 3: 2}
    days_kwargs = [
        dict(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"])
        for d in (1, 2)
    ]

    bt_result, cp_result = _run_both_solvers(days_kwargs, wardrobe, max_reuse)

    assert bt_result.distinct_garments_used == 3  # sanity: C5 forces a 3rd garment (see test_backtracking.py)
    assert cp_result.distinct_garments_used == bt_result.distinct_garments_used
    assert round(cp_result.total_compatibility_score, 6) == round(bt_result.total_compatibility_score, 6)
    outfit_day1 = (cp_result.assignment[(1, "top")].id, cp_result.assignment[(1, "bottom")].id)
    outfit_day2 = (cp_result.assignment[(2, "top")].id, cp_result.assignment[(2, "bottom")].id)
    assert outfit_day1 != outfit_day2


def test_cpsat_matches_backtracking_oracle_with_lock():
    tops = [
        make_garment(id=1, formality=2, warmth_rating=3),
        make_garment(id=2, formality=2, warmth_rating=3),
    ]
    wardrobe = {"top": tops}
    max_reuse = {1: 1, 2: 1}
    days_kwargs = [
        dict(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"]),
    ]
    locks = {(1, "top"): 2}

    bt_result, cp_result = _run_both_solvers(days_kwargs, wardrobe, max_reuse, locks=locks)

    assert cp_result.assignment[(1, "top")].id == bt_result.assignment[(1, "top")].id == 2


def test_status_optimal():
    tops = [make_garment(id=1)]
    result = cpsat_model.solve_two_stage(
        days=[cpsat_model.DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"])],
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1},
        locks={},
    )
    assert result.plan_status == "optimal"
    assert result.stage1.status == "OPTIMAL"
    assert result.stage2.status == "OPTIMAL"


def test_status_feasible_via_tiny_time_limit():
    # A large-enough instance (29 tops, 30 bottoms, 19 days) that a 0.1s time
    # limit finds a feasible solution but cannot prove it optimal -- verified
    # empirically to land Stage 1 on FEASIBLE (not OPTIMAL/UNKNOWN) for this
    # exact fixture.
    tops = [make_garment(id=i, formality=2, warmth_rating=3) for i in range(1, 30)]
    bottoms = [make_garment(id=i, category="bottom", formality=2, warmth_rating=3) for i in range(30, 60)]
    days = [
        cpsat_model.DaySpec(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top", "bottom"])
        for d in range(1, 20)
    ]
    max_reuse = {g_id: 5 for g_id in range(1, 60)}
    config = cpsat_model.SolverConfig(stage1_time_limit_seconds=0.1, stage2_time_limit_seconds=0.1)

    result = cpsat_model.solve_two_stage(
        days=days,
        wardrobe_by_category={"top": tops, "bottom": bottoms},
        style_profile=PROFILE,
        max_reuse=max_reuse,
        locks={},
        config=config,
    )

    assert result.stage1.status == "FEASIBLE"
    assert result.plan_status == "feasible"
    assert result.assignment is not None


def test_status_infeasible_contradictory_fixture():
    """A lock referencing a garment that is suitable for no day's hard
    occasion/weather mask makes the precheck (and the solver) report
    infeasible."""
    tops = [make_garment(id=1, formality=5, warmth_rating=5)]  # wrong for gym/hot-dry
    result = cpsat_model.solve_two_stage(
        days=[cpsat_model.DaySpec(day_index=1, occasion="gym", weather_condition="hot-dry", required_categories=["top"])],
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1},
        locks={},
    )
    assert result.plan_status == "infeasible"
    assert result.assignment is None
    assert result.infeasibility_reason is not None


def test_status_infeasible_reuse_limit_too_low():
    tops = [make_garment(id=1, formality=2, warmth_rating=3)]
    days = [
        cpsat_model.DaySpec(day_index=d, occasion="casual", weather_condition="mild-dry", required_categories=["top"])
        for d in (1, 2)
    ]
    result = cpsat_model.solve_two_stage(
        days=days,
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1},  # only 1 garment total, 2 days need it
        locks={},
    )
    assert result.plan_status == "infeasible"
    assert "reuse" in result.infeasibility_reason.lower()


def test_stage1_feasible_but_not_optimal_downgrades_overall_status(monkeypatch):
    """Per docs/math-formulation.md §6: if Stage 1 only reaches FEASIBLE, the
    overall plan status must be capped at "feasible" even if Stage 2 itself
    reaches OPTIMAL."""
    tops = [make_garment(id=1, formality=2, warmth_rating=3)]
    original_status_name = cpsat_model._status_name

    call_count = {"n": 0}

    def fake_status_name(status):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return "FEASIBLE"
        return original_status_name(status)

    monkeypatch.setattr(cpsat_model, "_status_name", fake_status_name)

    result = cpsat_model.solve_two_stage(
        days=[cpsat_model.DaySpec(day_index=1, occasion="casual", weather_condition="mild-dry", required_categories=["top"])],
        wardrobe_by_category={"top": tops},
        style_profile=PROFILE,
        max_reuse={1: 1},
        locks={},
    )
    assert result.plan_status == "feasible"
