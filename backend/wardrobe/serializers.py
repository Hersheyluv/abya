"""
DRF serializers for the wardrobe app.

Validation here encodes the invariants documented in docs/data-model.md and
the value ranges docs/scoring-model.md's formulas assume (e.g. `formality`
and `warmth_rating` are 1-5 integers; `colour_family` is one of the 12 buckets
`scoring_app.scoring.COLOUR_WHEEL` knows how to place on the colour wheel).
"""
from rest_framework import serializers

from scoring_app.scoring import COLOUR_WHEEL

from .models import StyleProfile, WardrobeItem

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


class StyleProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StyleProfile
        fields = [
            "id",
            "preferred_colour_families",
            "preferred_style_tags",
            "min_formality",
            "max_formality",
            "default_max_reuse_per_garment",
        ]
        read_only_fields = ["id"]

    def validate_preferred_colour_families(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Must be a list of colour family names.")
        unknown = sorted(set(value) - set(COLOUR_WHEEL))
        if unknown:
            raise serializers.ValidationError(
                f"Unknown colour family/families: {unknown}. Must be one of {COLOUR_WHEEL}."
            )
        return value

    def validate_preferred_style_tags(self, value):
        if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
            raise serializers.ValidationError("Must be a list of strings.")
        return value

    def validate(self, attrs):
        min_formality = attrs.get(
            "min_formality", getattr(self.instance, "min_formality", 1)
        )
        max_formality = attrs.get(
            "max_formality", getattr(self.instance, "max_formality", 5)
        )
        if not (1 <= min_formality <= 5) or not (1 <= max_formality <= 5):
            raise serializers.ValidationError("min_formality/max_formality must be between 1 and 5.")
        if min_formality > max_formality:
            raise serializers.ValidationError("min_formality cannot exceed max_formality.")
        return attrs


class WardrobeItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = WardrobeItem
        fields = [
            "id",
            "name",
            "category",
            "colour",
            "colour_family",
            "pattern",
            "style_tags",
            "formality",
            "season",
            "weather_suitability",
            "warmth_rating",
            "is_available",
            "max_reuse_override",
            "image",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_colour_family(self, value):
        if value not in COLOUR_WHEEL:
            raise serializers.ValidationError(f"Must be one of {COLOUR_WHEEL}.")
        return value

    def validate_style_tags(self, value):
        if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
            raise serializers.ValidationError("Must be a list of strings.")
        return value

    def validate_weather_suitability(self, value):
        if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
            raise serializers.ValidationError("Must be a list of strings.")
        return value

    def validate_formality(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Must be between 1 and 5.")
        return value

    def validate_warmth_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Must be between 1 and 5.")
        return value

    def validate_max_reuse_override(self, value):
        if value is not None and value < 1:
            raise serializers.ValidationError("Must be a positive integer when set.")
        return value

    def validate_image(self, value):
        if value is None:
            return value
        if value.size > MAX_IMAGE_SIZE_BYTES:
            raise serializers.ValidationError(
                f"Image too large ({value.size} bytes); max is {MAX_IMAGE_SIZE_BYTES} bytes."
            )
        content_type = getattr(value, "content_type", None)
        if content_type is not None and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise serializers.ValidationError(
                f"Unsupported image type '{content_type}'. Allowed: {sorted(ALLOWED_IMAGE_CONTENT_TYPES)}."
            )
        return value

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        return super().create(validated_data)
