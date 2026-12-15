# Backtracking Baseline — Design

`backend/optimization/backtracking.py` implements an independent, interpretable
search that mirrors the same constraints as the CP-SAT model (§`docs/math-formulation.md`).
It exists for three reasons: (1) as a correctness oracle for CP-SAT on small,
hand-verifiable instances, (2) as the "classical algorithms" baseline the
Optimization Lab benchmarks CP-SAT against, and (3) because it is genuinely
useful on its own for tiny wardrobes/short plans where its simplicity and full
transparency outweigh CP-SAT's setup cost.

## 1. Search-space formulation

The search assigns garments day-by-day, category-by-category, in a fixed order
(e.g. day 1's `top`, then day 1's `bottom`, ..., then day 2's `top`, ...). Each
node in the search tree represents a partial assignment. A **branch** at a node
tries each remaining candidate garment for the current (day, category) slot; a
**leaf** is reached once every (day, category) slot in the plan has an
assignment.

State carried through the recursion:
- `assignment: dict[(day, category) -> garment]` — the partial plan so far.
- `usage_count: dict[garment -> int]` — how many days each garment has been used,
  to check reuse limits incrementally.
- `used_garments: set[garment]` — for the running distinct-garment count.
- `outfits_so_far: list[tuple]` — completed days' garment-tuples, to check the
  no-duplicate-outfit constraint as soon as a day completes.

## 2. Candidate generation & validity pruning

At each (day, category) slot, candidates are **pre-filtered** before branching
(mirroring CP-SAT's variable-pruning in constraint C3):

```python
candidates = [
    g for g in wardrobe_by_category[category]
    if g.is_available
    and is_suitable(g, day.occasion, day.weather)          # occasion/weather mask
    and usage_count[g] < max_reuse(g)                       # reuse limit not yet hit
    and not locked_elsewhere(g, day, category)               # respects user locks
]
if locked[day, category] is not None:
    candidates = [locked[day, category]]                    # lock forces a single choice
```

This is **forward checking**: constraints are applied before a branch is taken,
not after, so invalid branches are never explored rather than being explored and
discarded.

## 3. Pruning rules (branch-and-bound)

Because the backtracking search must ultimately match the same two-stage
objective as CP-SAT, it tracks a running best `(distinct_garment_count,
total_compat_score)` found so far (lexicographically compared: fewer distinct
garments always wins; compat score only breaks ties) and prunes a partial branch
when:

1. **Outfit-completion check** — as soon as a day's full outfit is assigned,
   check it against every previously completed day's outfit for exact
   duplication; if it duplicates, backtrack immediately (constraint C5).
2. **Lower-bound pruning** — the number of distinct garments already committed
   to (`len(used_garments)`) can only stay the same or grow as the search
   continues; if it has already met or exceeded the best complete solution's
   garment count, the branch cannot improve Stage 1 and is pruned unless it can
   still tie and potentially improve Stage 2's score (tracked separately).
3. **Score upper-bound pruning** — since `compat_score` is bounded per slot
   (maximum possible sub-score sum is a known constant, e.g. 1.0 per slot), the
   search maintains an optimistic upper bound on the best achievable score for
   the remaining unassigned slots; if `current_partial_score + optimistic_remaining
   <= best_found_score` (at equal garment count), the branch is pruned.
4. **Reuse/availability infeasibility** — if any remaining (day, category) slot
   has zero candidates after filtering, the branch is dead; backtrack
   immediately rather than recursing into it.

## 4. Pseudocode (mirrors the real implementation's structure)

```python
def search(slot_index, assignment, usage_count, used_garments, completed_outfits,
           best, states_explored):
    states_explored[0] += 1
    if states_explored[0] > MAX_STATES or time_exceeded():
        raise SearchBudgetExceeded()

    if slot_index == len(all_slots):
        score = total_score(assignment)
        candidate = (len(used_garments), score)
        if is_better(candidate, best[0]):          # lexicographic compare
            best[0] = candidate
            best[1] = dict(assignment)
        return

    day, category = all_slots[slot_index]
    for g in ordered_candidates(day, category, usage_count):   # see §5 ordering
        if violates_hard_constraint(g, day, category, assignment, usage_count):
            continue
        if bound_prunes(assignment, used_garments, best[0]):
            continue
        commit(assignment, usage_count, used_garments, day, category, g)
        if category_completes_a_day(day, category):
            outfit = extract_outfit(assignment, day)
            if is_duplicate(outfit, completed_outfits):
                undo(...); continue
            completed_outfits.append(outfit)
        search(slot_index + 1, assignment, usage_count, used_garments,
               completed_outfits, best, states_explored)
        undo(assignment, usage_count, used_garments, day, category, g)
        if category_completes_a_day(day, category):
            completed_outfits.pop()
```

## 5. Ordering heuristic

Candidates at each slot are tried in **descending `compat_score[d,c,g]` order**
(a greedy-first ordering). This does not change correctness, but in practice
finds a strong solution early, which makes bound-pruning (rule 3 above) much
more effective for the remainder of the search — a classic branch-and-bound
technique ("best-first within a slot").

## 6. Complexity

- **Branching factor:** up to `|G_c|` per (day, category) slot (candidates after
  filtering are typically a small fraction of the full wardrobe, but worst case
  is the whole category).
- **Depth:** `sum_d |R_d|` (total garment-slots across the whole plan).
- **Worst-case states:** `O(prod over all slots of |G_c|)` — exponential in the
  number of days and categories per day. For a 6-category template over a
  14-day plan with ~10 candidates per category per day, the naive search space
  is astronomically large (`10^84`-scale); pruning and forward-checking are
  what make the search tractable at all on realistic instances, and even then
  only up to a modest number of days/wardrobe size (see
  `backend/optimization/benchmark.py` and the Optimization Lab for the measured
  scaling curve).
- A hard `MAX_STATES` / time-limit cutoff (`ABYA_OPTIMIZER.BACKTRACKING_MAX_STATES`,
  `BACKTRACKING_TIME_LIMIT_SECONDS`) is enforced so the baseline degrades
  gracefully into "best found so far, budget exceeded" rather than hanging.

## 7. When backtracking is still the right tool

- **Small wardrobes / short plans** (e.g. ≤ 15 garments, ≤ 3 days): the search
  space is small enough that backtracking finds the *true* optimum quickly and
  with zero solver-setup overhead, and its result is used as the ground-truth
  oracle in unit tests for the CP-SAT model (Phase 6 test plan, see
  `docs/roadmap.md`).
- **Interpretability for users/debugging:** every pruning decision is a plain
  Python conditional, so a developer can step through exactly why a branch was
  rejected — useful when diagnosing unexpected CP-SAT infeasibility reports.
- **Not** intended as the production solver for realistically sized wardrobes
  or multi-week plans — that is exactly the gap CP-SAT is brought in to close,
  and exactly what the Optimization Lab's comparison is designed to demonstrate
  empirically (see `docs/roadmap.md` Phase 7).
