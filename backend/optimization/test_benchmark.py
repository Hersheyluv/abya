"""Smoke tests for backend/optimization/benchmark.py + instance_factory.py."""
from optimization import backtracking, benchmark, cpsat_model
from optimization.instance_factory import make_instance


def test_make_instance_is_reproducible_for_a_given_seed():
    a = make_instance(10, 3, seed=1)
    b = make_instance(10, 3, seed=1)
    assert [g.id for g in a[1]["top"]] == [g.id for g in b[1]["top"]]
    assert a[3] == b[3]  # max_reuse


def test_run_comparison_executes_both_solvers_on_a_random_instance():
    days, wardrobe, profile, max_reuse, locks = make_instance(10, 3, seed=42)
    result = benchmark.run_comparison(
        days,
        wardrobe,
        profile,
        max_reuse,
        locks,
        backtracking_config=backtracking.SolveConfig(max_states=100_000, time_limit_seconds=10.0),
        cpsat_config=cpsat_model.SolverConfig(stage1_time_limit_seconds=5.0, stage2_time_limit_seconds=5.0),
    )
    assert result.wardrobe_size > 0
    assert result.num_days == 3
    assert result.backtracking_status in ("optimal_for_search_space", "budget_exceeded", "infeasible")
    assert result.cpsat_status in ("optimal", "feasible", "infeasible", "error")
    if result.backtracking_status == "optimal_for_search_space" and result.cpsat_status == "optimal":
        # on a real instance, both solvers must agree on the minimal distinct-
        # garment count (Stage 1's objective is identical in both models,
        # unlike Stage 2's score which uses CP-SAT's approximation).
        assert result.backtracking_distinct_garments == result.cpsat_distinct_garments


def test_run_scaling_sweep_produces_one_row_per_grid_cell():
    rows = benchmark.run_scaling_sweep(
        wardrobe_sizes=[6, 12],
        day_counts=[2, 3],
        instance_factory=lambda size, ndays: make_instance(size, ndays, seed=7),
    )
    assert len(rows) == 4
    assert {(r.wardrobe_size > 0, r.num_days) for r in rows} == {(True, 2), (True, 3)}
