from django.apps import AppConfig


class OptimizationConfig(AppConfig):
    """Plain service module app — intentionally has no models/views/urls.

    backtracking.py, cpsat_model.py and benchmark.py are imported directly by
    planning/views.py; see docs/architecture.md.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "optimization"
