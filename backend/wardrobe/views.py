"""
Wardrobe API views (DRF).

Per docs/architecture.md, views stay thin: they handle auth/serialization
only. All optimization/scoring logic lives in backend/optimization and
backend/scoring_app, never here.
"""
from django.db.models import ProtectedError
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import StyleProfile, WardrobeItem
from .serializers import StyleProfileSerializer, WardrobeItemSerializer


class StyleProfileView(APIView):
    """GET/PUT /api/profile — the current user's StyleProfile."""

    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile, _ = StyleProfile.objects.get_or_create(user=self.request.user)
        return profile

    def get(self, request):
        serializer = StyleProfileSerializer(self.get_object())
        return Response(serializer.data)

    def put(self, request):
        serializer = StyleProfileSerializer(self.get_object(), data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class WardrobeListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/wardrobe — list and add WardrobeItems for the current user."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = WardrobeItemSerializer

    def get_queryset(self):
        queryset = WardrobeItem.objects.filter(user=self.request.user)
        category = self.request.query_params.get("category")
        is_available = self.request.query_params.get("is_available")
        colour_family = self.request.query_params.get("colour_family")
        if category:
            queryset = queryset.filter(category=category)
        if is_available is not None:
            queryset = queryset.filter(is_available=is_available.lower() in ("1", "true", "yes"))
        if colour_family:
            queryset = queryset.filter(colour_family=colour_family)
        return queryset.order_by("-created_at")


class WardrobeDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/DELETE /api/wardrobe/{id}."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = WardrobeItemSerializer

    def get_queryset(self):
        return WardrobeItem.objects.filter(user=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {"detail": "Cannot delete a garment referenced by a historical outfit plan."},
                status=409,
            )
        return Response(status=204)
