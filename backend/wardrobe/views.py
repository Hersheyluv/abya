"""
Wardrobe API views (DRF).

Per docs/architecture.md, views stay thin: they handle auth/serialization
only. All optimization/scoring logic lives in backend/optimization and
backend/scoring_app, never here. Full implementations are Phase 3 work
(see docs/roadmap.md); these are structurally correct placeholders.
"""
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import StyleProfile, WardrobeItem


class StyleProfileView(APIView):
    """GET/PUT /api/profile — the current user's StyleProfile."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # TODO (Phase 3): serialize request.user.style_profile
        return Response({"detail": "not implemented yet"}, status=501)

    def put(self, request):
        # TODO (Phase 3): validate + update request.user.style_profile
        return Response({"detail": "not implemented yet"}, status=501)


class WardrobeListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/wardrobe — list and add WardrobeItems for the current user."""

    permission_classes = [permissions.IsAuthenticated]
    queryset = WardrobeItem.objects.none()  # TODO (Phase 3): scope to request.user + add serializer_class

    def get_queryset(self):
        return WardrobeItem.objects.filter(user=self.request.user)


class WardrobeDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/DELETE /api/wardrobe/{id}."""

    permission_classes = [permissions.IsAuthenticated]
    queryset = WardrobeItem.objects.none()  # TODO (Phase 3): add serializer_class

    def get_queryset(self):
        return WardrobeItem.objects.filter(user=self.request.user)
