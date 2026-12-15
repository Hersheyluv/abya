# Mathematical Formulation (CP-SAT Model)

This is the authoritative model. `backend/optimization/cpsat_model.py` implements
exactly this (structurally; numeric constraint-building is TODO-stubbed per
docs/roadmap.md Phase 6).

## 1. Sets and indices

| Symbol | Meaning |
|---|---|
| `D = {1, ..., n}` | Days in the plan horizon. |
| `C = {top, bottom, dress, outerwear, footwear, accessory}` | Garment categories. |
| `G` | All garments in the user's wardrobe. |
| `G_c ⊆ G` | Garments belonging to category `c ∈ C`. |
| `R_d ⊆ C` | Required categories for day `d` (its outfit template). E.g. `R_d = {top, bottom, footwear}`, or `R_d = {dress, footwear}` for a one-piece-substitutes-top+bottom template. |

## 2. Data (precomputed, constant for a given solve)

- `availability[g] ∈ {0,1}` — whether garment `g` is currently wearable.
- `suitable[d,g] ∈ {0,1}` — precomputed feasibility mask: 1 if garment `g` is
  suitable for day `d`'s occasion **and** weather (formality within range,
  season/weather tags match, warmth adequate). This is computed once per solve
  from the garment's static attributes and the day's occasion/weather — it is a
  **hard** filter, not part of the scored objective.
- `max_reuse[g] ∈ ℤ≥0` — the maximum number of days garment `g` may appear in
  across the whole plan (from `WardrobeItem.max_reuse_override` or
  `StyleProfile.default_max_reuse_per_garment`).
- `locked[d,c] ∈ G_c ∪ {None}` — a user-locked garment for day `d`, category `c`,
  or `None` if unlocked.
- `compat_score[d,c,g] ∈ ℝ` — the precomputed compatibility score for placing
  garment `g` in category `c` on day `d` (see `docs/scoring-model.md`). Computed
  once, up front, for every `(d,c,g)` with `suitable[d,g] = 1`; this keeps the
  CP-SAT model's objective linear in the decision variables.

## 3. Decision variables

```
x[d, c, g] ∈ {0, 1}   for d in D, c in R_d, g in G_c
    = 1 iff garment g is worn in category c on day d

u[g] ∈ {0, 1}          for g in G
    = 1 iff garment g is used anywhere in the plan
```

`u[g]` is linked to `x` by:

```
u[g] >= x[d, c, g]                     for every d, c, g       (3a)
u[g] <= sum_{d in D, c in R_d} x[d, c, g]                       (3b)
```

(3a) forces `u[g] = 1` whenever `g` is used at least once; (3b) forces `u[g] = 0`
when `g` is never used. Together they make `u[g]` exactly the indicator of "g is
used somewhere", which is what the Stage-1 objective counts.

## 4. Hard constraints

**(C1) Exactly one garment per required category per day**

```
sum_{g in G_c} x[d, c, g] = 1        for all d in D, c in R_d
```

**(C2) Availability**

```
x[d, c, g] <= availability[g]         for all d, c, g
```
(In practice this is enforced by simply excluding unavailable garments from the
candidate set rather than adding a redundant inequality — both are equivalent;
the inequality form is kept here for completeness/auditability.)

**(C3) Occasion/weather suitability**

```
x[d, c, g] = 0   whenever suitable[d, g] = 0
```
Implemented by never creating the variable `x[d,c,g]` for infeasible `(d,g)`
pairs (variable pruning) rather than adding a constraint on a variable that
exists — this also shrinks the model size substantially.

**(C4) Reuse limits**

```
sum_{d in D} x[d, c, g] <= max_reuse[g]     for all c, g   (summed over the c for
                                                             which g ∈ G_c; a
                                                             garment belongs to
                                                             exactly one category
                                                             in this model)
```

**(C5) No identical full outfit across two days**

For each unordered pair of days `(d1, d2)`, we must not have the same garment in
every required category of both days (when `R_d1 = R_d2`). We introduce an
auxiliary boolean `same[d1,d2,c]` per shared category:

```
same[d1,d2,c] = 1  iff  exists g: x[d1,c,g] = x[d2,c,g] = 1
```
modeled with, for every candidate `g`:
```
same[d1,d2,c] >= x[d1,c,g] + x[d2,c,g] - 1
```
and then the outfit-level equality indicator `outfit_equal[d1,d2]`:
```
outfit_equal[d1,d2] <= same[d1,d2,c]   for every c in R_d1 ∩ R_d2
```
Finally we forbid full duplication:
```
outfit_equal[d1,d2] = 0   =>   NOT (all same[d1,d2,c] = 1)
```
In practice this is implemented more directly in CP-SAT using
`model.Add(sum(x[d1,c,g]*x[d2,c,g] for shared g) ...)`-style linearizations, or
more simply by hashing each day's chosen garment-tuple with an `AddAllDifferent`
over an integer encoding of the tuple when `R_d1 = R_d2` for all days (the
common case for same-template plans). Both approaches are equivalent; the
tuple-hash + `AddAllDifferent` form is what `cpsat_model.py` targets because it
is far cheaper to build than the pairwise auxiliary-boolean form above.

**(C6) Locked garments**

```
x[d, c, locked[d,c]] = 1    whenever locked[d,c] is not None
```
(equivalently, fix the variable's bound to `[1,1]` rather than adding a
constraint — cheaper for the solver).

## 5. Objective — two-stage (lexicographic) optimization

**Why lexicographic, not a single weighted sum:** a weighted objective like
`minimize (W * distinct_garments - compat_score)` requires picking a weight `W`
large enough that garment-count always dominates compatibility, but not so large
that it causes numerical issues or masks meaningful trade-offs; getting `W` right
requires trial and error and is never provably "correct". The two-stage
(lexicographic) approach makes the priority *exact and inspectable*: garment
count is primary by construction, not by a tuned coefficient. OR-Tools CP-SAT
does support native multi-objective search via weighted sums, but we deliberately
avoid it here for this reason — it would trade a small amount of solver
convenience for a model whose priority ordering is no longer provably correct.

**Stage 1 — minimize distinct garments used:**

```
minimize  Z1 = sum_{g in G} u[g]
subject to constraints C1–C6
```
Solve. Let `Z1* `be the optimal objective value (requires CP-SAT status
`OPTIMAL`, see §6).

**Stage 2 — maximize compatibility, subject to the Stage-1 optimum:**

```
maximize  Z2 = sum_{d in D, c in R_d, g in G_c} x[d,c,g] * compat_score[d,c,g]
subject to constraints C1–C6
           AND  sum_{g in G} u[g] <= Z1*
```
(We use `<=` rather than `=` so that, if Stage 1 only reached `FEASIBLE` within
its time limit rather than `OPTIMAL`, Stage 2 can still legally do at least as
well — see §6.)

**Implementation shape — two sequential `CpSolver().Solve()` calls:**

```python
model1 = build_model(...)                       # constraints C1-C6 + u[g] linking
model1.Minimize(sum(u[g] for g in garments))
status1 = solver.Solve(model1)
z1_star = solver.ObjectiveValue(model1)          # only trustworthy if status1 == OPTIMAL

model2 = build_model(...)                        # same constraints, fresh model
model2.Add(sum(u[g] for g in garments) <= int(z1_star))
model2.Maximize(sum(x[d,c,g] * compat_score[d,c,g] for ...))
status2 = solver.Solve(model2)
```

This is the standard, defensible way to implement hierarchical/lexicographic
multi-objective optimization in CP-SAT: solve stage `k`, freeze its optimal value
as a constraint for stage `k+1`, and solve again. It generalizes to any number of
strictly-prioritized objectives.

## 6. Solver configuration & status handling

- Each stage is given an explicit time limit
  (`ABYA_OPTIMIZER.CPSAT_TIME_LIMIT_SECONDS_STAGE1/2` in `backend/config/settings.py`).
- CP-SAT returns one of four statuses per solve: `OPTIMAL`, `FEASIBLE`,
  `INFEASIBLE`, `UNKNOWN`. The system's handling:

| Status | Meaning | API/UI behavior |
|---|---|---|
| `OPTIMAL` | Provably best solution found within the model as given. | Use the result; mark `OutfitPlan.status = "optimal"`. For Stage 1, this is a *prerequisite* for trusting `Z1*` as a hard bound in Stage 2. |
| `FEASIBLE` | A valid solution was found but the time limit hit before optimality could be proven. | Use the result but mark `OutfitPlan.status = "feasible"` and surface "not guaranteed optimal, time-limited" in the UI. The system **never** relabels this as optimal. |
| `INFEASIBLE` | No assignment satisfies all hard constraints. | Return a 422-style response identifying likely conflicting constraints (e.g. "no garment satisfies both the occasion and weather mask for day 3 in category footwear", or "reuse limits force fewer than `|R_d|` distinct garments across `n` days") and suggest a concrete relaxation (raise `max_reuse`, relax a lock, or shorten the plan). |
| `UNKNOWN` | Solver made no determination before the time limit (can happen on very large instances before even a feasible solution is found). | Treat as a solve failure; return an error status and suggest retrying with a longer time limit or a smaller instance; never fabricate a result. |

- If Stage 1 does not return `OPTIMAL`, Stage 2 is still run (using the best
  `Z1` found so far as an upper bound, per §5), but the final plan's status is
  capped at `FEASIBLE` even if Stage 2 itself reaches `OPTIMAL`, since the
  overall two-stage result can only be as strong as its weakest stage.
- Infeasibility diagnosis in `cpsat_model.py` first checks a small set of fast,
  interpretable necessary conditions before invoking the solver (e.g.: does
  every day have at least one available+suitable garment per required
  category? is `sum(max_reuse[g] for g suitable across all needed categories)`
  large enough to cover `n` days?) so that the most common infeasibility causes
  can be reported precisely rather than just "infeasible".
