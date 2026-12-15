from django.apps import AppConfig


class ScoringAppConfig(AppConfig):
    """Plain service module app — intentionally has no models/views/urls.

    Registered in INSTALLED_APPS only so Django's app registry is consistent;
    see docs/architecture.md for why scoring stays out of the API layer.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "scoring_app"
