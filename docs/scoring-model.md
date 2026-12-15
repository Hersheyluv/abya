# Compatibility Scoring Model

`compat_score[d,c,g]` is a deterministic, rule-based, explainable function — no
ML, no learned weights. This document defines it precisely enough to implement
directly in `backend/optimization/scoring.py`.

## 1. Hard constraints vs. soft/scored factors

**Hard (validity — decide whether `x[d,c,g]` may be 1 at all; zero score impact):**
- Availability (`is_available`).
- Occasion/weather suitability mask (`suitable[d,g]`): formality within the
  occasion's required range, season/weather tag match, warmth adequate for
  forecast temperature band.
- Reuse limit not exceeded.
- Not violating a user lock on another garment for the same slot.
- Not completing an outfit identical to a previously completed day.

**Soft (contribute to `compat_score`, computed only for garments that already
pass every hard check):**
- Colour harmony
- Style compatibility
- Occasion fit (gradient beyond the hard pass/fail — e.g. a "smart-casual" top
  is valid for "office" but scores lower than a "formal" top)
- Weather fit (gradient beyond the hard pass/fail — e.g. a warmth rating that
  exactly matches vs. merely clears the forecast)
- Pattern compatibility (with the rest of that day's outfit)
- User preference match (colour family / style tag / formality band preference)

## 2. Score formula

For a candidate garment `g` in category `c` on day `d`, given the other
garments already fixed for day `d`'s outfit (`outfit_so_far_d`):

```
compat_score[d,c,g] =
      w_colour     * colour_harmony(g, outfit_so_far_d)
    + w_style       * style_match(g, outfit_so_far_d)
    + w_occasion    * occasion_fit(g, day_d.occasion)
    + w_weather     * weather_fit(g, day_d.weather_condition)
    + w_pattern     * pattern_compat(g, outfit_so_far_d)
    + w_preference  * preference_match(g, user.style_profile)
```
Each sub-score is normalized to `[0, 1]`; the weights sum to 1 so
`compat_score ∈ [0, 1]` per slot (the CP-SAT objective in Stage 2 then sums
this across all `n * |R_d|` slots in the plan).

> **Note on outfit-dependence:** because `colour_harmony`, `style_match`, and
> `pattern_compat` depend on the *other* garments already chosen for the same
> day, the true per-slot score is not known until a full outfit is fixed. The
> system handles this in two ways: (a) the backtracking search naturally
> computes these incrementally since it assigns a day's slots in sequence
> (§`docs/backtracking-design.md` §4); (b) CP-SAT requires scores to be
> precomputed constants per `(d,c,g)` triple for linearity, so `cpsat_model.py`
> precomputes `compat_score[d,c,g]` against a **category-pairwise approximation**:
> each sub-score that depends on "the rest of the outfit" is computed as an
   average over the most-compatible garment in each *other* required category
   for that day (an upper-bound surrogate), which keeps the model exactly
   linear while remaining a faithful, inspectable proxy. This approximation
   and its justification are documented in code comments in `scoring.py`.

## 3. Default weights

| Sub-score | Weight |
|---|---|
| `colour_harmony` | 0.25 |
| `style_match` | 0.20 |
| `occasion_fit` | 0.20 |
| `weather_fit` | 0.15 |
| `pattern_compat` | 0.10 |
| `preference_match` | 0.10 |

(Configurable per-deployment in `backend/scoring_app/scoring.py`'s `DEFAULT_WEIGHTS`,
but these are the defaults used throughout docs and tests.)

## 4. Sub-score rules

### 4.1 `colour_harmony(g, outfit_so_far)`
Uses a 12-point colour-wheel adjacency table over `colour_family` buckets
(red, orange, yellow, green, teal, blue, navy, purple, pink, brown/earth, grey,
black/white/neutral). For each already-chosen garment `g'` in `outfit_so_far`:

| Relationship | Score |
|---|---|
| Same family (monochrome) | 1.0 |
| Neutral paired with anything (`grey`, `black/white/neutral`) | 0.9 |
| Analogous (adjacent on the 12-point wheel, distance 1) | 0.8 |
| Complementary (opposite on the wheel, distance 6) | 0.7 |
| Triadic (distance 4) | 0.6 |
| Everything else | 0.3 |

`colour_harmony(g, outfit_so_far) = mean` of the pairwise score across all
`g'` in `outfit_so_far` (1.0 — i.e. neutral/no penalty — if `outfit_so_far` is
empty, e.g. scoring the first garment of the day).

### 4.2 `style_match(g, outfit_so_far)`
Jaccard similarity of `g.style_tags` against the union of tags already in
`outfit_so_far`: `|g.style_tags ∩ other_tags| / |g.style_tags ∪ other_tags|`,
clipped to `[0,1]`; `1.0` if `outfit_so_far` is empty.

### 4.3 `occasion_fit(g, occasion)`
A lookup table mapping `occasion -> ideal formality value`
(e.g. `office -> 4`, `wedding -> 5`, `gym -> 1`, `casual -> 2`), then
`occasion_fit = 1 - |g.formality - ideal_formality| / 4` (4 = max possible gap
on the 1–5 scale), clipped to `[0,1]`. (Garments already outside the occasion's
*acceptable* formality band were excluded by the hard suitability mask; this
sub-score grades how close to ideal — not just acceptable — the fit is.)

### 4.4 `weather_fit(g, weather_condition)`
`weather_condition` decomposes into a temperature band (`cold`/`mild`/`hot`) and
a condition tag (`sunny`/`cloudy`/`rainy`/`snowy`). 
```
weather_fit = 0.6 * warmth_match + 0.4 * condition_match
warmth_match    = 1 - |g.warmth_rating - ideal_warmth(temperature_band)| / 4
condition_match = 1.0 if condition in g.weather_suitability else 0.5
```
where `ideal_warmth` maps `cold -> 5, mild -> 3, hot -> 1`.

### 4.5 `pattern_compat(g, outfit_so_far)`
```
if g.pattern == "solid": 1.0           # solids are universally safe
elif no other patterned garment in outfit_so_far: 0.9
elif exactly one other patterned garment and patterns differ in scale/type: 0.5
else (two+ clashing patterns): 0.2
```

### 4.6 `preference_match(g, style_profile)`
```
preference_match = 0.5 * colour_pref + 0.5 * style_pref
colour_pref = 1.0 if g.colour_family in style_profile.preferred_colour_families else 0.4
style_pref  = |g.style_tags ∩ style_profile.preferred_style_tags| / max(1, |style_profile.preferred_style_tags|),
              clipped to [0,1]
```

## 5. Explainability

`OutfitItem.score_breakdown` (see `backend/planning/models.py`) stores each
sub-score individually (not just the weighted total), so the Outfit Board can
render "why was this picked?" as a literal bar/list of the six sub-scores and
their weights — satisfying the project's no-black-box goal.
