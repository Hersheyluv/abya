"""
Backtracking baseline solver.

Mirrors the constraints in docs/math-formulation.md via forward-checking and
branch-and-bound pruning, as designed in docs/backtracking-design.md. Used as
(a) a correctness oracle for cpsat_model.py on small instances, and (b) the
classical-algorithms side of the Optimization Lab comparison in benchmark.py.

Numeric search logic is TODO-stubbed; data shapes, recursion structure, and
pruning hooks are final and match docs/backtracking-design.md §4 exactly.
"""
import time
from dataclasses import dataclass, field
from typing import Optional

from scoring_app.scoring import GarmentLike, StyleProfileLike, compat_score, is_suitable


@dataclass
class DaySpec:
    """One day's planning input: mirrors planning.models.PlanDay."""

    day_index: int
    occasion: str
    weather_condition: str
    required_categories: list[str]


@dataclass
class SolveConfig:
    max_states: int = 2_000_000
    time_limit_seconds: float = 15.0


@dataclass
class SolveResult:
    status: str  # "optimal_for_search_space" | "budget_exceeded" | "infeasible"
    assignment: Optional[dict[tuple[int, str], GarmentLike]]
    distinct_garments_used: Optional[int]
    total_compatibility_score: Optional[float]
    states_explored: int
    solve_time_seconds: float


class SearchBudgetExceeded(Exception):
    """Raised internally when states_explored or the time limit is hit."""


@dataclass
class _SearchState:
    assignment: dict[tuple[int, str], GarmentLike] = field(default_factory=dict)
    usage_count: dict[int, int] = field(default_factory=dict)
    used_garments: set[int] = field(default_factory=set)
    completed_outfits: list[tuple] = field(default_factory=list)
    best_candidate: Optional[tuple[int, float]] = None  # (distinct_count, score), lexicographic
    best_assignment: Optional[dict[tuple[int, str], GarmentLike]] = None
    states_explored: int = 0
    partial_score: float = 0.0
    score_stack: list[float] = field(default_factory=list)


def solve(
    days: list[DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    max_reuse: dict[int, int],
    locks: dict[tuple[int, str], int],
    config: SolveConfig = SolveConfig(),
) -> SolveResult:
    """Entry point mirroring cpsat_model.solve_two_stage's signature/shape.

    `locks` maps (day_index, category) -> garment_id for user-locked slots
    (docs/math-formulation.md constraint C6).
    """
    start_time = time.monotonic()
    all_slots = [(day.day_index, c) for day in days for c in day.required_categories]
    state = _SearchState()
    deadline = start_time + config.time_limit_seconds

    try:
        _search(
            slot_index=0,
            all_slots=all_slots,
            days_by_index={d.day_index: d for d in days},
            wardrobe_by_category=wardrobe_by_category,
            style_profile=style_profile,
            max_reuse=max_reuse,
            locks=locks,
            state=state,
            config=config,
            deadline=deadline,
        )
        status = "optimal_for_search_space" if state.best_assignment else "infeasible"
    except SearchBudgetExceeded:
        status = "budget_exceeded" if state.best_assignment else "infeasible"

    distinct_count, score = state.best_candidate if state.best_candidate else (None, None)
    return SolveResult(
        status=status,
        assignment=state.best_assignment,
        distinct_garments_used=distinct_count,
        total_compatibility_score=score,
        states_explored=state.states_explored,
        solve_time_seconds=time.monotonic() - start_time,
    )


def _ordered_candidates(
    day: DaySpec,
    category: str,
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    usage_count: dict[int, int],
    max_reuse: dict[int, int],
    outfit_so_far: list[GarmentLike],
) -> list[GarmentLike]:
    """Forward-checked, score-descending candidate list (docs/backtracking-design.md §2, §5)."""
    candidates = []
    for g in wardrobe_by_category.get(category, []):
        if usage_count.get(g.id, 0) >= max_reuse.get(g.id, 0):
            continue
        if not is_suitable(g, day.occasion, day.weather_condition):
            continue
        candidates.append(g)
    scored = [
        (compat_score(g, outfit_so_far, day.occasion, day.weather_condition, style_profile)[0], g)
        for g in candidates
    ]
    scored.sort(key=lambda t: t[0], reverse=True)
    return [g for _, g in scored]


def _bound_prunes(state: _SearchState, remaining_slots: int) -> bool:
    """Branch-and-bound pruning rules 2/3 from docs/backtracking-design.md §3.

    Compares `len(state.used_garments)` [+ optimistic remaining score] against
    `state.best_candidate` and returns True if this branch cannot improve on
    it, lexicographically ((distinct_count, score), fewer garments wins first).
    """
    if state.best_candidate is None:
        return False
    best_count, best_score = state.best_candidate
    current_count = len(state.used_garments)
    if current_count > best_count:
        # Rule 2: distinct-garment count only ever grows along a branch, so once
        # it has already exceeded the best complete solution's count, this
        # branch cannot win on the primary (lexicographically dominant) key.
        return True
    if current_count == best_count:
        # Rule 3: optimistic upper bound on the remaining score (each unfilled
        # slot can contribute at most 1.0, since compat_score's weights sum to 1).
        optimistic_upper = state.partial_score + remaining_slots * 1.0
        if optimistic_upper <= best_score:
            return True
    return False


def _is_duplicate_outfit(outfit: tuple, completed_outfits: list[tuple]) -> bool:
    return outfit in completed_outfits


def _search(
    slot_index: int,
    all_slots: list[tuple[int, str]],
    days_by_index: dict[int, DaySpec],
    wardrobe_by_category: dict[str, list[GarmentLike]],
    style_profile: StyleProfileLike,
    max_reuse: dict[int, int],
    locks: dict[tuple[int, str], int],
    state: _SearchState,
    config: SolveConfig,
    deadline: float,
) -> None:
    """Recursive branch-and-bound search. See docs/backtracking-design.md §4."""
    state.states_explored += 1
    if state.states_explored > config.max_states or time.monotonic() > deadline:
        raise SearchBudgetExceeded()

    if slot_index == len(all_slots):
        candidate = (len(state.used_garments), state.partial_score)
        is_better = state.best_candidate is None or (
            candidate[0] < state.best_candidate[0]
            or (candidate[0] == state.best_candidate[0] and candidate[1] > state.best_candidate[1])
        )
        if is_better:
            state.best_candidate = candidate
            state.best_assignment = dict(state.assignment)
        return

    day_index, category = all_slots[slot_index]
    day = days_by_index[day_index]
    locked_garment_id = locks.get((day_index, category))

    outfit_so_far = [
        state.assignment[(day_index, c)]
        for c in day.required_categories
        if (day_index, c) in state.assignment
    ]
    candidates = _ordered_candidates(
        day, category, wardrobe_by_category, style_profile, state.usage_count, max_reuse, outfit_so_far
    )
    if locked_garment_id is not None:
        candidates = [g for g in candidates if g.id == locked_garment_id]

    remaining_slots = len(all_slots) - slot_index
    for g in candidates:
        if _bound_prunes(state, remaining_slots):
            continue

        score, _ = compat_score(g, outfit_so_far, day.occasion, day.weather_condition, style_profile)

        # commit
        state.assignment[(day_index, category)] = g
        state.usage_count[g.id] = state.usage_count.get(g.id, 0) + 1
        is_new_garment = g.id not in state.used_garments
        if is_new_garment:
            state.used_garments.add(g.id)
        state.partial_score += score
        state.score_stack.append(score)

        day_completed = all(
            (day_index, c) in state.assignment for c in day.required_categories
        )
        outfit_tuple = None
        if day_completed:
            outfit_tuple = tuple(
                state.assignment[(day_index, c)].id for c in day.required_categories
            )
            if _is_duplicate_outfit(outfit_tuple, state.completed_outfits):
                # undo and skip this candidate (docs/backtracking-design.md constraint C5)
                state.partial_score -= state.score_stack.pop()
                state.usage_count[g.id] -= 1
                if is_new_garment:
                    state.used_garments.discard(g.id)
                del state.assignment[(day_index, category)]
                continue
            state.completed_outfits.append(outfit_tuple)

        _search(
            slot_index + 1,
            all_slots,
            days_by_index,
            wardrobe_by_category,
            style_profile,
            max_reuse,
            locks,
            state,
            config,
            deadline,
        )

        # undo
        if day_completed:
            state.completed_outfits.pop()
        state.partial_score -= state.score_stack.pop()
        state.usage_count[g.id] -= 1
        if is_new_garment:
            state.used_garments.discard(g.id)
        del state.assignment[(day_index, category)]
