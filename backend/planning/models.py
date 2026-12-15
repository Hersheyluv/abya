"""
Planning domain models: a multi-day OutfitPlan made up of PlanDays, each
realized (after solving) as an Outfit made up of OutfitItems.

See docs/math-formulation.md for how these map onto the CP-SAT decision
variables x[d, c, g] and u[g].
"""
from django.conf import settings
from django.db import models

from wardrobe.models import WardrobeItem


class OutfitPlan(models.Model):
    """A request for (and, once solved, the result of) a multi-day outfit plan."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SOLVING = "solving", "Solving"
        OPTIMAL = "optimal", "Optimal"
        FEASIBLE = "feasible", "Feasible (time-limited, not proven optimal)"
        INFEASIBLE = "infeasible", "Infeasible"
        ERROR = "error", "Error"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="outfit_plans")
    name = models.CharField(max_length=120, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    solver_used = models.CharField(
        max_length=20,
        choices=[("cpsat", "CP-SAT"), ("backtracking", "Backtracking")],
        default="cpsat",
    )
    distinct_garments_used = models.PositiveSmallIntegerField(null=True, blank=True)
    total_compatibility_score = models.FloatField(null=True, blank=True)
    solve_time_seconds = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"OutfitPlan({self.user_id}, {self.start_date}..{self.end_date}, {self.status})"


class PlanDay(models.Model):
    """One day within an OutfitPlan: its occasion/weather context and required template."""

    plan = models.ForeignKey(OutfitPlan, on_delete=models.CASCADE, related_name="days")
    date = models.DateField()
    occasion = models.CharField(max_length=60, help_text="e.g. 'office', 'wedding', 'gym', 'casual'.")
    weather_condition = models.CharField(max_length=40, help_text="e.g. 'cold-rainy', 'hot-sunny'.")
    required_categories = models.JSONField(
        default=list,
        help_text="Outfit template for this day, e.g. ['top', 'bottom', 'footwear'] or ['dress', 'footwear'].",
    )

    class Meta:
        ordering = ["date"]
        unique_together = [("plan", "date")]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"PlanDay({self.plan_id}, {self.date}, {self.occasion})"


class Outfit(models.Model):
    """The solved outfit for a single PlanDay."""

    plan_day = models.OneToOneField(PlanDay, on_delete=models.CASCADE, related_name="outfit")
    compatibility_score = models.FloatField(default=0.0)
    is_locked = models.BooleanField(default=False, help_text="If true, regenerate must not change this day.")

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"Outfit(day={self.plan_day_id})"


class OutfitItem(models.Model):
    """One garment-slot assignment within a solved Outfit: x[d, c, g] = 1."""

    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE, related_name="items")
    category = models.CharField(max_length=20)
    garment = models.ForeignKey(WardrobeItem, on_delete=models.PROTECT, related_name="outfit_appearances")
    is_locked = models.BooleanField(default=False)
    score_breakdown = models.JSONField(
        default=dict,
        help_text="Per-sub-score breakdown, e.g. {'colour_harmony': 0.8, 'style_match': 0.6, ...}.",
    )

    class Meta:
        unique_together = [("outfit", "category")]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"OutfitItem(outfit={self.outfit_id}, category={self.category}, garment={self.garment_id})"
