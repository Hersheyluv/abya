"""
Benchmark harness: runs the backtracking baseline and the CP-SAT model on the
same instance and compares them, powering POST /api/optimizer/benchmark and
the Optimization Lab screen.

See docs/roadmap.md Phase 7 for the planned scaling-curve experiments (varying
wardrobe size and plan length) this module is designed to support.
"""
import time
from dataclasses import asdict, dataclass
from typing import Optional

from scoring_app.scoring import GarmentLike, StyleProfileLike

from . import backtracking, cpsat_model


@dataclass
class ComparisonResult:
    """One row of the backtracking-vs-CP-SAT comparison table."""

    wardrobe_size: int
    num_days: int

    backtracking_status: str
    backtracking_time_seconds: float
    backtracking_states_explored: int
    backtracking_distinct_garments: Optional[int]
    backtracking_score: Optional[float]

    cpsat_status: str
    cpsat_time_seconds: float
    cpsat_distinct_garments: Optional[int]
    cpsat_score: Optional[float]

    def as_dict(self) -> dict:
        return asdict(self)


def run_comparison(
    days: list[cpsat_model.DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    max_reuse: dict[int, int],
    locks: dict[tuple[int, str], int],
    backtracking_config: backtracking.SolveConfig = backtracking.SolveConfig(),
    cpsat_config: cpsat_model.SolverConfig = cpsat_model.SolverConfig(),
) -> ComparisonResult:
    """Runs both solvers on an identical instance and returns a comparison row.

    Both solvers consume the same `days`/`wardrobe_by_category`/`style_profile`
    /`max_reuse`/`locks` inputs and the same scoring_app.scoring.compat_score
    function internally, so the comparison is apples-to-apples (see
    docs/architecture.md §1).
    """
    wardrobe_size = sum(len(garments) for garments in wardrobe_by_category.values())

    bt_days = [
        backtracking.DaySpec(
            day_index=d.day_index,
            occasion=d.occasion,
            weather_condition=d.weather_condition,
            required_categories=d.required_categories,
        )
        for d in days
    ]

    bt_start = time.monotonic()
    bt_result = backtracking.solve(
        bt_days, wardrobe_by_category, style_profile, max_reuse, locks, backtracking_config
    )
    bt_wall_time = time.monotonic() - bt_start

    cp_result = cpsat_model.solve_two_stage(
        days, wardrobe_by_category, style_profile, max_reuse, locks, cpsat_config
    )
    cp_wall_time = cp_result.stage1.wall_time_seconds + (
        cp_result.stage2.wall_time_seconds if cp_result.stage2 else 0.0
    )

    return ComparisonResult(
        wardrobe_size=wardrobe_size,
        num_days=len(days),
        backtracking_status=bt_result.status,
        backtracking_time_seconds=bt_wall_time,
        backtracking_states_explored=bt_result.states_explored,
        backtracking_distinct_garments=bt_result.distinct_garments_used,
        backtracking_score=bt_result.total_compatibility_score,
        cpsat_status=cp_result.plan_status,
        cpsat_time_seconds=cp_wall_time,
        cpsat_distinct_garments=cp_result.distinct_garments_used,
        cpsat_score=cp_result.total_compatibility_score,
    )


def run_scaling_sweep(
    wardrobe_sizes: list[int],
    day_counts: list[int],
    instance_factory,
) -> list[ComparisonResult]:
    """Runs run_comparison across a grid of (wardrobe_size, num_days) to produce
    the scaling curves shown in the Optimization Lab (docs/roadmap.md Phase 7).

    `instance_factory(wardrobe_size, num_days)` must return a tuple of
    (days, wardrobe_by_category, style_profile, max_reuse, locks) -- typically
    a synthetic-data generator for benchmark purposes.
    """
    results = []
    for wardrobe_size in wardrobe_sizes:
        for num_days in day_counts:
            days, wardrobe_by_category, style_profile, max_reuse, locks = instance_factory(
                wardrobe_size, num_days
            )
            results.append(
                run_comparison(days, wardrobe_by_category, style_profile, max_reuse, locks)
            )
    return results
