"""
Wardrobe domain models.

See docs/data-model.md for the ER diagram and docs/scoring-model.md for how
these fields feed into compat_score computation.
"""
from django.conf import settings
from django.db import models


class StyleProfile(models.Model):
    """A user's aesthetic preferences. One-to-one with the user.

    These fields parameterize the `preference_match` sub-score and the
    default formality/reuse constraints used by the optimizer.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="style_profile"
    )
    preferred_colour_families = models.JSONField(
        default=list, help_text="Ordered list of preferred colour families, e.g. ['navy', 'earth-tones']."
    )
    preferred_style_tags = models.JSONField(
        default=list, help_text="e.g. ['minimalist', 'smart-casual']."
    )
    min_formality = models.PositiveSmallIntegerField(default=1, help_text="1 (very casual) - 5 (very formal).")
    max_formality = models.PositiveSmallIntegerField(default=5)
    default_max_reuse_per_garment = models.PositiveSmallIntegerField(
        default=2, help_text="Default cap on how many times a garment may repeat within one plan."
    )

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"StyleProfile(user={self.user_id})"


class WardrobeItem(models.Model):
    """A single garment in a user's digitized wardrobe."""

    class Category(models.TextChoices):
        TOP = "top", "Top"
        BOTTOM = "bottom", "Bottom"
        DRESS = "dress", "Dress"
        OUTERWEAR = "outerwear", "Outerwear"
        FOOTWEAR = "footwear", "Footwear"
        ACCESSORY = "accessory", "Accessory"

    class Pattern(models.TextChoices):
        SOLID = "solid", "Solid"
        STRIPED = "striped", "Striped"
        CHECKED = "checked", "Checked"
        PRINTED = "printed", "Printed"
        TEXTURED = "textured", "Textured"

    class Season(models.TextChoices):
        ALL = "all", "All seasons"
        SUMMER = "summer", "Summer"
        WINTER = "winter", "Winter"
        MONSOON = "monsoon", "Monsoon"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wardrobe_items")
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=20, choices=Category.choices)
    colour = models.CharField(max_length=40, help_text="Specific colour name, e.g. 'navy blue'.")
    colour_family = models.CharField(
        max_length=20, help_text="Bucketed colour-wheel family used for colour-harmony scoring, e.g. 'blue'."
    )
    pattern = models.CharField(max_length=20, choices=Pattern.choices, default=Pattern.SOLID)
    style_tags = models.JSONField(default=list, help_text="e.g. ['formal', 'minimalist'].")
    formality = models.PositiveSmallIntegerField(help_text="1 (very casual) - 5 (very formal).")
    season = models.CharField(max_length=10, choices=Season.choices, default=Season.ALL)
    weather_suitability = models.JSONField(
        default=list,
        help_text="List of weather-condition tags this garment suits, e.g. ['hot-sunny', 'mild-cloudy'].",
    )
    warmth_rating = models.PositiveSmallIntegerField(default=2, help_text="1 (light) - 5 (very warm).")
    is_available = models.BooleanField(default=True, help_text="False = dirty/under repair/lent out/retired.")
    max_reuse_override = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Per-garment override of StyleProfile.default_max_reuse_per_garment."
    )
    image = models.ImageField(upload_to="wardrobe_items/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["user", "category"])]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.name} ({self.category})"
