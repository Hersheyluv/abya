"""
Wardrobe API routes.

Full ViewSet implementations (GET/PUT /api/profile, GET/POST /api/wardrobe,
GET/PUT/DELETE /api/wardrobe/{id}) are Phase 3 work — see docs/roadmap.md and
docs/api-design.md for the target contract. This file is a structurally
correct, importable placeholder so the Django project runs end-to-end today.
"""
from django.urls import path

from . import views

urlpatterns = [
    path("profile", views.StyleProfileView.as_view(), name="style-profile"),
    path("wardrobe", views.WardrobeListCreateView.as_view(), name="wardrobe-list"),
    path("wardrobe/<int:pk>", views.WardrobeDetailView.as_view(), name="wardrobe-detail"),
]
