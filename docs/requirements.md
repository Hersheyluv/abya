# ABYA — Requirements & Problem Formulation

## 1. Vision

ABYA ("All 'Bout Your Aesthetics") is a personalized wardrobe-intelligence platform. A
user digitizes their wardrobe, defines a style profile, and tells the system what their
next few days look like (occasions, weather). ABYA then **computes** — not guesses — a
multi-day outfit plan that is valid (satisfies hard constraints), efficient (uses as few
distinct garments as possible), and aesthetically strong (maximizes a transparent,
rule-based compatibility score).

The engineering core of this project is **not** a CRUD wardrobe app. It is a
constraint-satisfaction / combinatorial-optimization system, with two independent
solvers (a backtracking baseline and a CP-SAT model) that are benchmarked against each
other. The web app exists to collect structured inputs and to make the optimizer's
decisions and trade-offs visible and explainable to the user.

## 2. The problem, stated formally

**Given:**
- A wardrobe `G` of garments, each with category, colour/colour-family, pattern, style
  tags, formality level, season suitability, weather suitability, warmth rating, and a
  boolean availability (clean/ironed/not currently unavailable).
- A plan horizon of `n` days `D = {1, ..., n}`, each day annotated with an occasion
  (e.g. "office", "wedding", "gym", "casual outing") and a weather forecast (temperature
  band + condition, e.g. "cold-rainy", "hot-sunny").
- An outfit **template** per day: the set of garment categories required to form a
  complete outfit for that occasion (e.g. {top, bottom, footwear} or {dress, footwear},
  optionally + outerwear/accessory).
- A user style profile: preferred colour families, preferred style tags, preferred
  formality range, and per-category reuse tolerance.
- Optional hard user locks: "garment X must appear on day Y".

**Decide:**
- For every day `d` and every required category `c` in that day's template, which single
  garment `g ∈ G_c` (garments belonging to category `c`) is worn.

**Subject to (hard constraints — a plan that violates any of these is infeasible):**
1. Exactly one garment chosen per required category per day (or a one-piece/dress
   substituting for top+bottom where the template allows it).
2. A garment can only be chosen if it is currently available.
3. A garment can only be chosen for a day if it is suitable for that day's occasion and
   weather (precomputed per-garment feasibility, not a soft preference).
4. Each garment may be reused across days only up to its configured `max_reuse` limit
   (wardrobe realism — e.g. you don't wear unwashed gym wear twice in a week).
5. No two days in the plan may produce an **identical full outfit** (same garment in
   every category).
6. Any user-locked garment-day-category assignment is respected exactly.

**Optimize (in strict priority order — lexicographic, not weighted):**
1. **Primary objective:** minimize the number of *distinct* garments used across the
   whole plan (a smaller "working wardrobe" is more practical to lay out, pack, and
   launder, and is the signal of a genuinely efficient plan).
2. **Secondary objective**, computed only among plans that already achieve that minimum
   garment count: maximize the total compatibility score, summed across every
   garment-slot in the plan, where the score is a deterministic, explainable,
   rule-based function of colour harmony, style compatibility, occasion suitability,
   weather suitability, pattern compatibility, and user preference match (see
   `docs/scoring-model.md`).

This is precisely a **constraint-satisfaction problem with a hierarchical (lexicographic)
two-stage objective**, which is why it is modeled with Google OR-Tools CP-SAT (an exact
combinatorial solver), with a hand-written backtracking search used as an independent,
interpretable baseline/oracle on small instances.

## 3. Functional scope, per screen

| Screen | Responsibility |
|---|---|
| **Dashboard** | Summary: upcoming plan, wardrobe stats, quick actions. |
| **My Closet** | CRUD over `WardrobeItem`s: add/edit/retire garments, tag colour/pattern/style/formality/season/weather/warmth, mark availability, upload a photo. |
| **My Aesthetic** | Edit `StyleProfile`: preferred colours, style tags, formality range, reuse tolerance. |
| **Outfit Planner** | Define a plan: date range, per-day occasion + weather, optional per-day/category locks. Triggers `generate`. |
| **Outfit Board** | View the generated plan, per day, per garment, with a compatibility-score breakdown per sub-score; lock a garment and regenerate; swap/regenerate a single day. |
| **Optimization Lab** | Run the backtracking baseline and CP-SAT solver side by side on the same plan/wardrobe and compare: execution time, states explored, feasibility, garment count achieved, total compatibility score, and how these scale as wardrobe size / plan length grow. |
| **Wardrobe Insights** | Analytics: utilization per garment, colour/style distribution, underused items, category gaps. |

## 4. Explicit non-goals

- **No ML-trained stylist.** All scoring is deterministic and rule-based (explicit rule
  tables / formulas), not learned from data. This is a deliberate choice: it keeps every
  recommendation explainable ("why was this picked?" has a literal, inspectable answer),
  and it keeps the project's technical centre of gravity on combinatorial optimization
  rather than on ML, which better matches the stated engineering goals of this project.
- **No shopping / e-commerce features.** ABYA does not recommend garments to buy, does
  not integrate with retailers, and has no purchase flow.
- **No social features.** No sharing outfits publicly, no following other users, no
  feed.
- **No real image recognition/auto-tagging of garment photos in the initial scope** —
  garments are tagged manually by the user through structured fields; the photo is
  for the user's own visual reference on the Outfit Board.
- **No mobile native app** — web only (Next.js), responsive.

## 5. Success criteria for this project as a portfolio piece

1. CP-SAT model correctly reports `OPTIMAL` / `FEASIBLE` / `INFEASIBLE` /
   `UNKNOWN` and the system never mislabels a merely feasible solution as optimal.
2. Backtracking baseline agrees with CP-SAT on small, hand-verified test instances
   (used as unit tests / correctness oracle).
3. Benchmark suite demonstrates and visualizes exponential blow-up of backtracking vs.
   near-constant practical CP-SAT performance as wardrobe size and plan length scale up.
4. Every compatibility score shown to the user is traceable to an explicit rule/weight,
   with no opaque black box in the loop.
