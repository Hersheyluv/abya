"""
Planning API routes (plans + the optimizer entry points).

Views here call into backend/optimization services; they never implement
solving logic themselves. See docs/architecture.md and docs/api-design.md.
"""
from django.urls import path

from . import views

urlpatterns = [
    path("plans", views.PlanListCreateView.as_view(), name="plan-list"),
    path("plans/<int:pk>", views.PlanDetailView.as_view(), name="plan-detail"),
    path("plans/<int:pk>/generate", views.PlanGenerateView.as_view(), name="plan-generate"),
    path("plans/<int:pk>/lock", views.PlanLockView.as_view(), name="plan-lock"),
    path("plans/<int:pk>/regenerate", views.PlanRegenerateView.as_view(), name="plan-regenerate"),
    path("analytics/wardrobe", views.WardrobeAnalyticsView.as_view(), name="wardrobe-analytics"),
    path("optimizer/benchmark", views.OptimizerBenchmarkView.as_view(), name="optimizer-benchmark"),
]
