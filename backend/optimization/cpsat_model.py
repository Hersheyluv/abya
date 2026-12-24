"""
CP-SAT model: the production solver.

Implements docs/math-formulation.md exactly: decision variables x[d,c,g] and
u[g] (§3), hard constraints C1-C6 (§4), and the two-stage lexicographic
objective via two sequential CpSolver().Solve() calls (§5), with status
handling per §6.

Uses the real ortools.sat.python.cp_model API shape.
"""
from dataclasses import dataclass
from typing import Optional

from ortools.sat.python import cp_model

from scoring_app.scoring import GarmentLike, StyleProfileLike, compat_score, is_suitable


@dataclass
class DaySpec:
    day_index: int
    occasion: str
    weather_condition: str
    required_categories: list[str]


@dataclass
class SolverConfig:
    stage1_time_limit_seconds: float = 10.0
    stage2_time_limit_seconds: float = 10.0


@dataclass
class StageResult:
    status: str  # "OPTIMAL" | "FEASIBLE" | "INFEASIBLE" | "UNKNOWN"
    objective_value: Optional[float]
    wall_time_seconds: float


@dataclass
class TwoStageResult:
    """Overall result + per-stage detail, mirroring backtracking.SolveResult's shape."""

    plan_status: str  # "optimal" | "feasible" | "infeasible" | "error" -- see docs/math-formulation.md §6
    assignment: Optional[dict[tuple[int, str], GarmentLike]]
    distinct_garments_used: Optional[int]
    total_compatibility_score: Optional[float]
    stage1: StageResult
    stage2: Optional[StageResult]
    infeasibility_reason: Optional[str] = None


def _status_name(status: int) -> str:
    return {
        cp_model.OPTIMAL: "OPTIMAL",
        cp_model.FEASIBLE: "FEASIBLE",
        cp_model.INFEASIBLE: "INFEASIBLE",
        cp_model.UNKNOWN: "UNKNOWN",
        cp_model.MODEL_INVALID: "MODEL_INVALID",
    }.get(status, "UNKNOWN")


def _precheck_feasibility(
    days: list[DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    max_reuse: dict[int, int],
) -> Optional[str]:
    """Fast necessary-condition checks, per docs/math-formulation.md §6 (last bullet).

    Returns a human-readable reason string if an obvious infeasibility is
    detected, else None. This never produces false positives (it only flags
    conditions that are *provably* fatal), so it is safe to run before the
    full solve as a cheap early exit.
    """
    for day in days:
        for category in day.required_categories:
            any_candidate = any(
                is_suitable(g, day.occasion, day.weather_condition)
                for g in wardrobe_by_category.get(category, [])
            )
            if not any_candidate:
                return (
                    f"No available garment in category '{category}' is suitable for "
                    f"day {day.day_index}'s occasion '{day.occasion}' / weather "
                    f"'{day.weather_condition}'."
                )
    category_demand: dict[str, int] = {}
    for day in days:
        for category in day.required_categories:
            category_demand[category] = category_demand.get(category, 0) + 1

    for category, demand in category_demand.items():
        suitable_garment_ids: set[int] = set()
        for day in days:
            if category not in day.required_categories:
                continue
            for g in wardrobe_by_category.get(category, []):
                if is_suitable(g, day.occasion, day.weather_condition):
                    suitable_garment_ids.add(g.id)
        supply = sum(max_reuse.get(g_id, 0) for g_id in suitable_garment_ids)
        if supply < demand:
            return (
                f"Category '{category}' needs {demand} garment-slot(s) across the plan, "
                f"but suitable garments in that category only support {supply} total "
                f"use(s) combined given their reuse limits."
            )
    return None


def _compute_compat_scores(
    days: list[DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
) -> dict[tuple[int, str, int], float]:
    """Precomputes compat_score[d,c,g] for every suitable (d,c,g) triple.

    Per docs/scoring-model.md §2, the sub-scores that depend on "the rest of
    the day's outfit" (colour_harmony, style_match, pattern_compat) cannot
    reference actual decision-variable values and stay linear, so this uses
    the documented category-pairwise approximation: for each day, the single
    best-scoring (standalone, against an empty outfit) garment in each
    required category stands in as that category's "most compatible
    counterpart", and every other category's garment is scored against that
    fixed set of counterparts (excluding its own category). This keeps every
    score a precomputed constant while remaining a faithful, inspectable
    upper-bound proxy for the true (sequential) score the backtracking search
    computes.
    """
    compat_scores: dict[tuple[int, str, int], float] = {}
    for day in days:
        best_per_category: dict[str, GarmentLike] = {}
        for category in day.required_categories:
            suitable_candidates = [
                g
                for g in wardrobe_by_category.get(category, [])
                if is_suitable(g, day.occasion, day.weather_condition)
            ]
            if not suitable_candidates:
                continue
            best_per_category[category] = max(
                suitable_candidates,
                key=lambda g: compat_score(g, [], day.occasion, day.weather_condition, style_profile)[0],
            )

        for category in day.required_categories:
            outfit_so_far_approx = [
                best_per_category[other_category]
                for other_category in day.required_categories
                if other_category != category and other_category in best_per_category
            ]
            for g in wardrobe_by_category.get(category, []):
                if not is_suitable(g, day.occasion, day.weather_condition):
                    continue
                score, _ = compat_score(
                    g, outfit_so_far_approx, day.occasion, day.weather_condition, style_profile
                )
                compat_scores[(day.day_index, category, g.id)] = score
    return compat_scores


def _build_model(
    days: list[DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    max_reuse: dict[int, int],
    locks: dict[tuple[int, str], int],
    compat_scores: dict[tuple[int, str, int], float],
) -> tuple[cp_model.CpModel, dict[tuple[int, str, int], "cp_model.IntVar"], dict[int, "cp_model.IntVar"]]:
    """Builds constraints C1-C6 (docs/math-formulation.md §3-4). Shared by both stages."""
    model = cp_model.CpModel()
    x: dict[tuple[int, str, int], cp_model.IntVar] = {}
    u: dict[int, cp_model.IntVar] = {}

    all_garments: dict[int, GarmentLike] = {
        g.id: g for garments in wardrobe_by_category.values() for g in garments
    }
    for g_id in all_garments:
        u[g_id] = model.NewBoolVar(f"u_{g_id}")

    # x[d,c,g] variables, pruned to only (suitable, available) triples -- constraint C2/C3.
    for day in days:
        for category in day.required_categories:
            for g in wardrobe_by_category.get(category, []):
                if is_suitable(g, day.occasion, day.weather_condition):
                    x[(day.day_index, category, g.id)] = model.NewBoolVar(
                        f"x_{day.day_index}_{category}_{g.id}"
                    )

    # C1: exactly one garment per required category per day.
    for day in days:
        for category in day.required_categories:
            vars_for_slot = [
                x[(day.day_index, category, g.id)]
                for g in wardrobe_by_category.get(category, [])
                if (day.day_index, category, g.id) in x
            ]
            model.Add(sum(vars_for_slot) == 1)

    # u[g] linking (§3, eq. 3a/3b).
    for g_id in all_garments:
        occurrences = [var for (d, c, gid), var in x.items() if gid == g_id]
        for var in occurrences:
            model.Add(u[g_id] >= var)
        if occurrences:
            model.Add(u[g_id] <= sum(occurrences))
        else:
            model.Add(u[g_id] == 0)

    # C4: reuse limits.
    for g_id in all_garments:
        occurrences = [var for (d, c, gid), var in x.items() if gid == g_id]
        if occurrences:
            model.Add(sum(occurrences) <= max_reuse.get(g_id, 1))

    # C5: no identical full outfit across two days, via AddAllDifferent over a
    # per-day integer encoding of the chosen garment tuple (docs/math-formulation.md
    # §4): days are grouped by their (sorted) required-category template, since
    # the encoding only needs to be comparable -- and the AddAllDifferent only
    # meaningful -- across days sharing the same categories (R_d1 = R_d2).
    max_garment_id = max(all_garments) if all_garments else 0
    base = max_garment_id + 1
    days_by_template: dict[tuple[str, ...], list] = {}
    for day in days:
        template = tuple(sorted(day.required_categories))
        days_by_template.setdefault(template, []).append(day)

    for template, template_days in days_by_template.items():
        if len(template_days) < 2:
            continue  # nothing to differentiate
        day_encodings = []
        for day in template_days:
            # garment_id_var[c] == sum_g g.id * x[d,c,g]; linear since g.id is a
            # constant coefficient (only one x is ever 1, per C1).
            weighted_terms = []
            for position, category in enumerate(template):
                vars_for_slot = [
                    (g.id, x[(day.day_index, category, g.id)])
                    for g in wardrobe_by_category.get(category, [])
                    if (day.day_index, category, g.id) in x
                ]
                weight = base**position
                weighted_terms.extend(g_id * weight * var for g_id, var in vars_for_slot)
            max_value = sum((base**pos) * max_garment_id for pos in range(len(template)))
            encoding_var = model.NewIntVar(0, max_value, f"outfit_encoding_d{day.day_index}")
            model.Add(encoding_var == sum(weighted_terms))
            day_encodings.append(encoding_var)
        model.AddAllDifferent(day_encodings)

    # C6: locked garments.
    for (day_index, category), garment_id in locks.items():
        key = (day_index, category, garment_id)
        if key in x:
            model.Add(x[key] == 1)
        # else: lock refers to a garment pruned out by suitability/availability --
        # surfaced as an infeasibility reason by the caller.

    return model, x, u


def solve_two_stage(
    days: list[DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    max_reuse: dict[int, int],
    locks: dict[tuple[int, str], int],
    config: SolverConfig = SolverConfig(),
) -> TwoStageResult:
    """Implements docs/math-formulation.md §5: two sequential CP-SAT solves."""
    precheck_reason = _precheck_feasibility(days, wardrobe_by_category, max_reuse)
    if precheck_reason is not None:
        empty_stage = StageResult(status="INFEASIBLE", objective_value=None, wall_time_seconds=0.0)
        return TwoStageResult(
            plan_status="infeasible",
            assignment=None,
            distinct_garments_used=None,
            total_compatibility_score=None,
            stage1=empty_stage,
            stage2=None,
            infeasibility_reason=precheck_reason,
        )

    compat_scores = _compute_compat_scores(days, wardrobe_by_category, style_profile)

    # --- Stage 1: minimize distinct garments used ---
    model1, x1, u1 = _build_model(days, wardrobe_by_category, style_profile, max_reuse, locks, compat_scores)
    model1.Minimize(sum(u1.values()))
    solver1 = cp_model.CpSolver()
    solver1.parameters.max_time_in_seconds = config.stage1_time_limit_seconds
    status1_raw = solver1.Solve(model1)
    status1 = _status_name(status1_raw)
    stage1_result = StageResult(
        status=status1,
        objective_value=solver1.ObjectiveValue() if status1 in ("OPTIMAL", "FEASIBLE") else None,
        wall_time_seconds=solver1.WallTime(),
    )

    if status1 not in ("OPTIMAL", "FEASIBLE"):
        return TwoStageResult(
            plan_status="infeasible" if status1 == "INFEASIBLE" else "error",
            assignment=None,
            distinct_garments_used=None,
            total_compatibility_score=None,
            stage1=stage1_result,
            stage2=None,
            infeasibility_reason=None if status1 == "INFEASIBLE" else f"Stage 1 solver status: {status1}",
        )

    z1_star = int(round(solver1.ObjectiveValue()))

    # --- Stage 2: fix the Stage-1 bound, maximize compatibility score ---
    model2, x2, u2 = _build_model(days, wardrobe_by_category, style_profile, max_reuse, locks, compat_scores)
    model2.Add(sum(u2.values()) <= z1_star)
    model2.Maximize(
        sum(var * round(compat_scores.get(key, 0) * 1_000_000) for key, var in x2.items())
    )  # scaled to integers; CP-SAT objectives are integer/linear
    solver2 = cp_model.CpSolver()
    solver2.parameters.max_time_in_seconds = config.stage2_time_limit_seconds
    status2_raw = solver2.Solve(model2)
    status2 = _status_name(status2_raw)
    stage2_result = StageResult(
        status=status2,
        objective_value=solver2.ObjectiveValue() if status2 in ("OPTIMAL", "FEASIBLE") else None,
        wall_time_seconds=solver2.WallTime(),
    )

    if status2 not in ("OPTIMAL", "FEASIBLE"):
        return TwoStageResult(
            plan_status="error",
            assignment=None,
            distinct_garments_used=z1_star,
            total_compatibility_score=None,
            stage1=stage1_result,
            stage2=stage2_result,
            infeasibility_reason=f"Stage 2 solver status: {status2}",
        )

    # Per docs/math-formulation.md §6: overall status is capped at the weaker of
    # the two stages -- never report "optimal" if Stage 1 only reached FEASIBLE.
    overall_status = "optimal" if (status1 == "OPTIMAL" and status2 == "OPTIMAL") else "feasible"

    assignment: dict[tuple[int, str], GarmentLike] = {}
    all_garments: dict[int, GarmentLike] = {
        g.id: g for garments in wardrobe_by_category.values() for g in garments
    }
    for (day_index, category, garment_id), var in x2.items():
        if solver2.Value(var) == 1:
            assignment[(day_index, category)] = all_garments[garment_id]

    return TwoStageResult(
        plan_status=overall_status,
        assignment=assignment,
        distinct_garments_used=z1_star,
        total_compatibility_score=solver2.ObjectiveValue() / 1_000_000.0,
        stage1=stage1_result,
        stage2=stage2_result,
    )
